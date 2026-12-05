<script setup lang="ts">
import { prestamosService } from "~/services/prestamos.service";
import type { AdminLoan, LoanPayment, LoanPermissions } from "~/types/prestamos";
import { FREQUENCY_LABELS, LOAN_STATUS, PAYMENT_STATUS, saveBlob } from "~/utils/loans";
import { formatCOP, parseCOP, todayInColombia } from "~/utils/treasury";

const props = defineProps<{ loan: AdminLoan; permissions: LoanPermissions }>();
const emit = defineEmits<{ (e: "updated", loan: AdminLoan): void; (e: "back"): void; (e: "edit"): void }>();

const error = ref("");
const busy = ref(false);
const dates = ref<Record<number, string>>({});
const editingDates = ref(false);
const paying = ref(false);
const payment = reactive({ date: todayInColombia(), amount: "", note: "" });
const receipt = ref<File | null>(null);

const active = computed(() => !props.loan.voided_at);

async function run(task: () => Promise<{ data: AdminLoan }>, done?: () => void) {
  busy.value = true;
  error.value = "";
  try {
    emit("updated", (await task()).data);
    done?.();
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    busy.value = false;
  }
}

function saveDates() {
  if (!Object.keys(dates.value).length) {
    editingDates.value = false;
    return;
  }
  run(() => prestamosService.dueDates(props.loan.id, dates.value), () => {
    editingDates.value = false;
    dates.value = {};
  });
}

function openPayment() {
  Object.assign(payment, { date: todayInColombia(), amount: String(props.loan.next_due_amount ?? ""), note: "" });
  receipt.value = null;
  paying.value = true;
}

function savePayment() {
  const amount = parseCOP(payment.amount);
  if (!amount || amount < 0) {
    error.value = "Escribe cuánto pagó.";
    return;
  }
  const data = new FormData();
  data.append("date", payment.date);
  data.append("amount", String(amount));
  data.append("note", payment.note);
  if (receipt.value) data.append("receipt", receipt.value);
  run(() => prestamosService.addPayment(props.loan.id, data), () => (paying.value = false));
}

function approve(item: LoanPayment) {
  run(() => prestamosService.reviewPayment(item.id, "approve"));
}

function reject(item: LoanPayment) {
  const note = window.prompt("¿Por qué se rechaza? La persona verá este mensaje.")?.trim();
  if (note) run(() => prestamosService.reviewPayment(item.id, "reject", { note }));
}

function voidPayment(item: LoanPayment) {
  const reason = window.prompt(`Vas a anular el pago de ${formatCOP(item.amount)}. Deja de contar.\n\n¿Por qué se anula?`)?.trim();
  if (reason) run(() => prestamosService.reviewPayment(item.id, "void", { reason }));
}

function voidLoan() {
  const reason = window.prompt(`Vas a anular el préstamo de ${props.loan.borrower_name}. Dejará de verlo.\n\n¿Por qué se anula?`)?.trim();
  if (reason) run(() => prestamosService.void(props.loan.id, reason));
}

async function download(item: LoanPayment) {
  error.value = "";
  try {
    saveBlob((await prestamosService.receipt(item.id)).data, `comprobante-pago-${item.id}`);
  } catch {
    error.value = "No se pudo descargar el comprobante.";
  }
}
</script>

<template>
  <div class="space-y-5">
    <button class="text-sm text-gold" @click="emit('back')">← Todos los préstamos</button>

    <div class="card p-5">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p class="text-lg font-semibold text-ink">{{ loan.borrower_name }}</p>
          <p class="text-sm text-muted">{{ loan.borrower_email ?? "Sin cuenta enlazada" }}<template v-if="loan.concept"> · {{ loan.concept }}</template></p>
          <p class="text-sm text-muted">Entregado el {{ loan.disbursed_on }} · {{ loan.installments_count }} cuotas · {{ FREQUENCY_LABELS[loan.frequency] }}</p>
        </div>
        <span class="rounded-full px-3 py-1 text-xs font-medium" :class="LOAN_STATUS[loan.status].cls">{{ LOAN_STATUS[loan.status].label }}</span>
      </div>
      <dl class="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-5">
        <div v-for="stat in [
          { label: 'Prestado', value: loan.amount },
          { label: 'Interés', value: loan.total_interest },
          { label: 'Total', value: loan.total },
          { label: 'Pagado', value: loan.paid },
          { label: 'Falta', value: loan.balance },
        ]" :key="stat.label">
          <dt class="text-xs uppercase text-muted">{{ stat.label }}</dt>
          <dd class="font-semibold text-ink">{{ formatCOP(stat.value) }}</dd>
        </div>
      </dl>
      <p v-if="loan.notes" class="mt-3 whitespace-pre-line text-sm text-muted">{{ loan.notes }}</p>
      <p v-if="loan.voided_at" class="mt-3 text-sm text-rose-500">Anulado por {{ loan.voided_by_name ?? "—" }}: {{ loan.void_reason }}</p>
      <div v-if="active" class="mt-4 flex flex-wrap gap-2">
        <button v-if="permissions.add && loan.balance > 0" class="btn-primary" @click="openPayment"><AppIcon name="plus" :size="16" /> Registrar pago</button>
        <button v-if="permissions.edit" class="btn-outline" @click="emit('edit')">Editar</button>
        <button v-if="permissions.void" class="btn-outline !text-rose-500" :disabled="busy" @click="voidLoan">Anular préstamo</button>
      </div>
    </div>

    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>

    <form v-if="paying" class="card space-y-3 p-5" @submit.prevent="savePayment">
      <p class="font-semibold text-ink">Registrar pago</p>
      <div class="grid gap-3 sm:grid-cols-2">
        <label class="block text-sm font-medium text-ink">Día en que pagó
          <input v-model="payment.date" type="date" required :max="todayInColombia()" class="field mt-1" />
        </label>
        <label class="block text-sm font-medium text-ink">Valor (COP)
          <input v-model="payment.amount" inputmode="numeric" required class="field mt-1" />
        </label>
      </div>
      <label class="block text-sm font-medium text-ink">Comprobante (foto o PDF, opcional)
        <input type="file" accept="image/jpeg,image/png,image/webp,application/pdf" class="mt-1 block w-full text-sm" @change="receipt = ($event.target as HTMLInputElement).files?.[0] ?? null" />
      </label>
      <label class="block text-sm font-medium text-ink">Nota (opcional, la ve la persona)
        <input v-model="payment.note" maxlength="300" class="field mt-1" />
      </label>
      <p v-if="!permissions.approve" class="text-xs text-muted">Quedará «por revisar» hasta que lo apruebe quien tenga ese permiso.</p>
      <div class="flex justify-end gap-2">
        <button type="button" class="btn-ghost" @click="paying = false">Cancelar</button>
        <button class="btn-primary" :disabled="busy">Guardar pago</button>
      </div>
    </form>

    <section>
      <div class="mb-2 flex flex-wrap items-center justify-between gap-2">
        <p class="font-semibold text-ink">Cuotas</p>
        <template v-if="active && permissions.edit">
          <button v-if="!editingDates" class="btn-ghost !px-2 !py-1 text-xs" @click="editingDates = true">Cambiar días de pago</button>
          <span v-else class="flex gap-2">
            <button class="btn-ghost !px-2 !py-1 text-xs" @click="editingDates = false; dates = {}">Cancelar</button>
            <button class="btn-primary !px-3 !py-1 text-xs" :disabled="busy" @click="saveDates">Guardar fechas</button>
          </span>
        </template>
      </div>
      <LoanInstallments v-model:dates="dates" :installments="loan.installments ?? []" :editable="editingDates" />
    </section>

    <section>
      <p class="mb-2 font-semibold text-ink">Pagos</p>
      <p v-if="!loan.payments?.length" class="text-sm text-muted">Todavía no hay pagos.</p>
      <div v-else class="divide-y divide-line rounded-xl2 border border-line bg-white">
        <div v-for="item in loan.payments" :key="item.id" class="space-y-2 px-4 py-3 text-sm">
          <div class="flex flex-wrap items-center gap-3">
            <span class="min-w-0 flex-1 text-ink"><span class="font-semibold">{{ formatCOP(item.amount) }}</span> · pagado el {{ item.date }}</span>
            <span class="rounded-full px-2.5 py-1 text-xs font-medium" :class="PAYMENT_STATUS[item.status].cls">{{ PAYMENT_STATUS[item.status].label }}</span>
          </div>
          <p class="text-xs text-muted">
            Lo subió {{ item.submitted_by_name ?? "—" }}<template v-if="item.reviewed_by_name"> · revisó {{ item.reviewed_by_name }}</template>
            <template v-if="item.note"> · «{{ item.note }}»</template>
          </p>
          <p v-if="item.review_note" class="text-xs text-rose-500">{{ item.review_note }}</p>
          <div class="flex flex-wrap gap-2">
            <button v-if="item.has_receipt" class="btn-outline !px-2 !py-1 text-xs" @click="download(item)">Descargar comprobante</button>
            <template v-if="item.status === 'pending' && permissions.approve">
              <button class="btn-outline !px-2 !py-1 text-xs !text-emerald-600" :disabled="busy" @click="approve(item)">Aprobar pago</button>
              <button class="btn-outline !px-2 !py-1 text-xs !text-rose-500" :disabled="busy" @click="reject(item)">Rechazar</button>
            </template>
            <button v-if="item.status === 'approved' && permissions.void" class="btn-ghost !px-2 !py-1 text-xs !text-rose-500" :disabled="busy" @click="voidPayment(item)">Anular pago</button>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>
