<script setup lang="ts">
import { prestamosService } from "~/services/prestamos.service";
import type { AdminLoan, LoanFrequency, LoanPayload, LoanPerson } from "~/types/prestamos";
import { FREQUENCY_LABELS, installmentPreview, interestFromPercent } from "~/utils/loans";
import { formatCOP, parseCOP, todayInColombia } from "~/utils/treasury";

const props = defineProps<{ loan: AdminLoan | null }>();
const emit = defineEmits<{ (e: "saved", loan: AdminLoan): void; (e: "cancel"): void }>();

// Con pagos (aprobados o por revisar) el plan de cuotas ya no cambia.
const locked = computed(() => Boolean(props.loan?.payments?.some((p) => p.status === "approved" || p.status === "pending")));

const form = reactive({
  borrower: props.loan?.borrower ?? null,
  borrower_name: props.loan?.borrower_name ?? "",
  concept: props.loan?.concept ?? "",
  amount: props.loan ? String(props.loan.amount) : "",
  total_interest: props.loan ? String(props.loan.total_interest) : "0",
  installments_count: props.loan?.installments_count ?? 1,
  frequency: (props.loan?.frequency ?? "monthly") as LoanFrequency,
  disbursed_on: props.loan?.disbursed_on ?? todayInColombia(),
  first_due_date: props.loan?.first_due_date ?? "",
  notes: props.loan?.notes ?? "",
});
const linked = ref(props.loan?.borrower_email ?? "");
const percent = ref("");
const search = ref("");
const results = ref<LoanPerson[]>([]);
const saving = ref(false);
const error = ref("");

let timer: ReturnType<typeof setTimeout> | null = null;
watch(search, (value) => {
  if (timer) clearTimeout(timer);
  if (value.trim().length < 2) {
    results.value = [];
    return;
  }
  timer = setTimeout(async () => {
    try {
      results.value = (await prestamosService.people(value.trim())).data;
    } catch (err) {
      error.value = useErrorMessage(err);
    }
  }, 300);
});

function pick(person: LoanPerson) {
  form.borrower = person.id;
  form.borrower_name = person.name;
  linked.value = person.email;
  search.value = "";
  results.value = [];
}

function unlink() {
  form.borrower = null;
  linked.value = "";
}

function applyPercent() {
  const value = Number(percent.value.replace(",", "."));
  const amount = parseCOP(form.amount);
  if (amount && Number.isFinite(value) && value >= 0) form.total_interest = String(interestFromPercent(amount, value));
}

const preview = computed(() => installmentPreview(parseCOP(form.amount) ?? 0, parseCOP(form.total_interest) ?? 0, Number(form.installments_count)));

async function save() {
  const amount = parseCOP(form.amount);
  if (!amount || amount < 0) {
    error.value = "Escribe cuánto se presta.";
    return;
  }
  const payload: LoanPayload = { ...form, amount, total_interest: parseCOP(form.total_interest) ?? 0, installments_count: Number(form.installments_count) };
  saving.value = true;
  error.value = "";
  try {
    let data: AdminLoan;
    if (props.loan) {
      const { borrower, borrower_name, concept, notes, disbursed_on, ...plan } = payload;
      data = (await prestamosService.update(props.loan.id, { borrower, borrower_name, concept, notes, disbursed_on, ...(locked.value ? {} : plan) })).data;
    } else {
      data = (await prestamosService.create(payload)).data;
    }
    emit("saved", data);
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <form class="card space-y-4 p-5" @submit.prevent="save">
    <p class="text-lg font-semibold text-ink">{{ loan ? "Editar préstamo" : "Nuevo préstamo" }}</p>

    <div class="space-y-2">
      <p v-if="form.borrower" class="flex flex-wrap items-center justify-between gap-2 rounded-xl2 border border-line px-3 py-2 text-sm text-ink">
        <span>Cuenta enlazada: {{ linked }} (verá el préstamo y podrá subir comprobantes)</span>
        <button type="button" class="text-xs text-gold" @click="unlink">Quitar</button>
      </p>
      <div v-else>
        <input v-model="search" type="search" class="field" placeholder="Busca su cuenta por nombre o correo…" aria-label="Buscar cuenta" />
        <ul v-if="results.length" class="mt-1 max-h-40 overflow-y-auto rounded-xl2 border border-line bg-white text-sm">
          <li v-for="p in results" :key="p.id">
            <button type="button" class="w-full px-3 py-2 text-left hover:bg-gold-light" @click="pick(p)">{{ p.name }} <span class="text-xs text-muted">{{ p.email }}</span></button>
          </li>
        </ul>
        <p class="mt-1 text-xs text-muted">Sin cuenta enlazada la persona no puede ver el préstamo en la página.</p>
      </div>
      <label class="block text-sm font-medium text-ink">Nombre de quien recibe
        <input v-model="form.borrower_name" maxlength="150" :required="!form.borrower" class="field mt-1" />
      </label>
    </div>

    <label class="block text-sm font-medium text-ink">Motivo (opcional, lo ve la persona)
      <input v-model="form.concept" maxlength="200" class="field mt-1" />
    </label>

    <p v-if="locked" class="text-xs text-amber-700">Ya tiene pagos: el monto, el interés y las cuotas no se pueden cambiar. Las fechas de cada cuota se ajustan en el detalle.</p>
    <fieldset :disabled="locked" class="grid gap-3 sm:grid-cols-2">
      <label class="block text-sm font-medium text-ink">Monto prestado (COP)
        <input v-model="form.amount" inputmode="numeric" required class="field mt-1" />
        <span v-if="parseCOP(form.amount)" class="mt-1 block text-xs font-normal text-muted">{{ formatCOP(parseCOP(form.amount)!) }}</span>
      </label>
      <label class="block text-sm font-medium text-ink">Interés total (COP)
        <input v-model="form.total_interest" inputmode="numeric" class="field mt-1" />
        <span class="mt-1 flex items-center gap-2 text-xs font-normal text-muted">
          o calcular con
          <input v-model="percent" inputmode="decimal" class="field !w-20 !py-1" aria-label="Porcentaje de interés sobre el monto" @input="applyPercent" />
          % del monto
        </span>
      </label>
      <label class="block text-sm font-medium text-ink">Número de cuotas
        <input v-model.number="form.installments_count" type="number" min="1" max="120" required class="field mt-1" />
      </label>
      <label class="block text-sm font-medium text-ink">Cada cuánto paga
        <select v-model="form.frequency" class="field mt-1">
          <option v-for="(label, key) in FREQUENCY_LABELS" :key="key" :value="key">{{ label }}</option>
        </select>
      </label>
      <label class="block text-sm font-medium text-ink">Fecha de la primera cuota
        <input v-model="form.first_due_date" type="date" :min="form.disbursed_on" required class="field mt-1" />
      </label>
    </fieldset>
    <label class="block text-sm font-medium text-ink">Fecha en que se entregó el dinero
      <input v-model="form.disbursed_on" type="date" :max="todayInColombia()" required class="field mt-1 sm:max-w-xs" />
    </label>

    <p v-if="preview && !locked" class="rounded-xl2 bg-gold-light/50 px-4 py-3 text-sm text-ink">
      Total a pagar {{ formatCOP((parseCOP(form.amount) ?? 0) + (parseCOP(form.total_interest) ?? 0)) }}:
      {{ form.installments_count }} cuotas de {{ formatCOP(preview.each) }}<template v-if="preview.last !== preview.each"> (la última de {{ formatCOP(preview.last) }})</template>.
    </p>

    <label class="block text-sm font-medium text-ink">Notas internas (no las ve la persona)
      <textarea v-model="form.notes" rows="2" class="field mt-1" />
    </label>
    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
    <div class="flex justify-end gap-2">
      <button type="button" class="btn-ghost" @click="emit('cancel')">Cancelar</button>
      <button class="btn-primary" :disabled="saving">{{ saving ? "Guardando..." : "Guardar" }}</button>
    </div>
  </form>
</template>
