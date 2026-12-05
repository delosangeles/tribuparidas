<script setup lang="ts">
import { prestamosService } from "~/services/prestamos.service";
import type { AdminLoan, LoanSummary } from "~/types/prestamos";
import { LOAN_STATUS } from "~/utils/loans";
import { formatCOP } from "~/utils/treasury";

definePageMeta({ layout: "admin", middleware: "prestamos" });

const authStore = useAuthStore();
const summary = ref<LoanSummary | null>(null);
const loans = ref<AdminLoan[]>([]);
const selected = ref<AdminLoan | null>(null);
/** null = sin formulario; "new" = crear; "edit" = editar el seleccionado. */
const form = ref<"new" | "edit" | null>(null);
const tab = ref<"prestamos" | "accesos">("prestamos");
const search = ref("");
const statusFilter = ref("");
const error = ref("");

async function load() {
  error.value = "";
  try {
    const [s, l] = await Promise.all([prestamosService.summary(), prestamosService.list(search.value.trim())]);
    summary.value = s.data;
    loans.value = l.data;
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}
await load();

let timer: ReturnType<typeof setTimeout> | null = null;
watch(search, () => {
  if (timer) clearTimeout(timer);
  timer = setTimeout(load, 300);
});

const visible = computed(() => {
  if (statusFilter.value === "review") return loans.value.filter((l) => l.pending_review);
  return statusFilter.value ? loans.value.filter((l) => l.status === statusFilter.value) : loans.value;
});

async function open(loan: AdminLoan) {
  error.value = "";
  try {
    selected.value = (await prestamosService.get(loan.id)).data;
    form.value = null;
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

function updated(loan: AdminLoan) {
  selected.value = loan;
  form.value = null;
  load();
}

const cards = computed(() => {
  const s = summary.value;
  if (!s) return [];
  return [
    { label: "Prestado", value: formatCOP(s.lent), hint: `${s.active} con saldo` },
    { label: "Recaudado", value: formatCOP(s.collected), hint: `Interés pactado ${formatCOP(s.interest)}` },
    { label: "Por cobrar", value: formatCOP(s.balance), hint: s.pending_review ? `${s.pending_review} comprobantes por revisar` : "Sin comprobantes por revisar" },
    { label: "En mora", value: formatCOP(s.overdue), hint: "Cuotas vencidas", danger: s.overdue > 0 },
  ];
});
</script>

<template>
  <div>
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 class="text-2xl font-bold text-ink">Préstamos</h1>
        <p class="mt-1 text-sm text-muted">Lo que se presta, sus cuotas, el interés y los días de pago.</p>
      </div>
      <button v-if="summary?.permissions.add && tab === 'prestamos' && !selected && !form" class="btn-primary" @click="form = 'new'">
        <AppIcon name="plus" :size="16" /> Nuevo préstamo
      </button>
    </div>

    <div v-if="authStore.isSuperAdmin" class="mt-4 flex flex-wrap gap-2 border-b border-line pb-3">
      <button class="btn-outline" :class="tab === 'prestamos' && '!border-gold !text-gold'" @click="tab = 'prestamos'">Préstamos</button>
      <button class="btn-outline" :class="tab === 'accesos' && '!border-gold !text-gold'" @click="tab = 'accesos'">Quién tiene acceso</button>
    </div>

    <p v-if="error" class="mt-4 text-sm text-rose-500">{{ error }}</p>

    <div class="mt-6">
      <LoansAccess v-if="tab === 'accesos'" />
      <LoanForm
        v-else-if="form"
        :loan="form === 'edit' ? selected : null"
        @saved="updated"
        @cancel="form = null"
      />
      <LoanDetail
        v-else-if="selected && summary"
        :key="selected.id"
        :loan="selected"
        :permissions="summary.permissions"
        @updated="updated"
        @back="selected = null"
        @edit="form = 'edit'"
      />
      <div v-else class="space-y-5">
        <div class="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div v-for="card in cards" :key="card.label" class="card p-5">
            <p class="text-xs font-semibold uppercase tracking-wide text-muted">{{ card.label }}</p>
            <p class="mt-2 text-2xl font-bold" :class="card.danger ? 'text-rose-500' : 'text-ink'">{{ card.value }}</p>
            <p class="text-xs text-muted">{{ card.hint }}</p>
          </div>
        </div>
        <div class="flex flex-wrap gap-2">
          <input v-model="search" type="search" class="field sm:!max-w-xs" placeholder="Buscar por persona o motivo…" />
          <select v-model="statusFilter" class="field sm:!max-w-[14rem]" aria-label="Estado">
            <option value="">Todos</option>
            <option value="overdue">En mora</option>
            <option value="active">Al día</option>
            <option value="review">Con comprobantes por revisar</option>
            <option value="paid">Pagados</option>
            <option value="voided">Anulados</option>
          </select>
        </div>
        <div class="divide-y divide-line rounded-xl2 border border-line bg-white">
          <button v-for="loan in visible" :key="loan.id" type="button" class="flex w-full flex-wrap items-center gap-3 px-4 py-3 text-left hover:bg-gold-light/30" @click="open(loan)">
            <span class="min-w-0 flex-1 basis-48">
              <span class="block font-medium text-ink">{{ loan.borrower_name }}</span>
              <span class="block text-xs text-muted">
                {{ formatCOP(loan.amount) }} en {{ loan.installments_count }} cuotas
                <template v-if="loan.next_due_date"> · próxima {{ loan.next_due_date }} ({{ formatCOP(loan.next_due_amount ?? 0) }})</template>
              </span>
            </span>
            <span v-if="loan.pending_review" class="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700">{{ loan.pending_review }} por revisar</span>
            <span class="rounded-full px-2.5 py-1 text-xs font-medium" :class="LOAN_STATUS[loan.status].cls">{{ LOAN_STATUS[loan.status].label }}</span>
            <span class="w-28 text-right text-sm font-semibold text-ink">{{ loan.status === "voided" ? "—" : formatCOP(loan.balance) }}</span>
          </button>
          <p v-if="!visible.length" class="py-8 text-center text-sm text-muted">No hay préstamos para mostrar.</p>
        </div>
      </div>
    </div>
  </div>
</template>
