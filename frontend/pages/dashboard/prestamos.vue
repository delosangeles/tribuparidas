<script setup lang="ts">
import { myLoansService } from "~/services/prestamos.service";
import type { LoanPayment, MyLoan } from "~/types/prestamos";
import { FREQUENCY_LABELS, LOAN_STATUS, PAYMENT_STATUS, saveBlob } from "~/utils/loans";
import { formatCOP, parseCOP, todayInColombia } from "~/utils/treasury";

definePageMeta({ layout: "dashboard" });

const loans = ref<MyLoan[]>([]);
const loading = ref(true);
const error = ref("");
const sent = ref("");
const busy = ref(false);
const payingId = ref<number | null>(null);
const payment = reactive({ date: todayInColombia(), amount: "", note: "" });
const receipt = ref<File | null>(null);

try {
  loans.value = (await myLoansService.list()).data;
} catch (err) {
  error.value = useErrorMessage(err);
} finally {
  loading.value = false;
}

function openPayment(loan: MyLoan) {
  Object.assign(payment, { date: todayInColombia(), amount: String(loan.next_due_amount ?? ""), note: "" });
  receipt.value = null;
  error.value = "";
  sent.value = "";
  payingId.value = loan.id;
}

async function send(loan: MyLoan) {
  const amount = parseCOP(payment.amount);
  if (!amount || amount < 0) {
    error.value = "Escribe cuánto pagaste.";
    return;
  }
  if (!receipt.value) {
    error.value = "Sube la foto o el PDF del comprobante.";
    return;
  }
  const data = new FormData();
  data.append("date", payment.date);
  data.append("amount", String(amount));
  data.append("note", payment.note);
  data.append("receipt", receipt.value);
  busy.value = true;
  error.value = "";
  try {
    Object.assign(loan, (await myLoansService.pay(loan.id, data)).data);
    payingId.value = null;
    sent.value = "Recibimos tu comprobante. El equipo lo revisará y aquí verás la respuesta.";
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    busy.value = false;
  }
}

async function download(item: LoanPayment) {
  error.value = "";
  try {
    saveBlob((await myLoansService.receipt(item.id)).data, `comprobante-pago-${item.id}`);
  } catch {
    error.value = "No se pudo descargar el comprobante.";
  }
}
</script>

<template>
  <div class="max-w-4xl">
    <h1 class="text-2xl font-bold text-ink">Mis préstamos</h1>
    <p class="mt-1 text-sm text-muted">El detalle de tus cuotas y los comprobantes de tus pagos.</p>

    <p v-if="sent" class="mt-4 rounded-xl2 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{{ sent }}</p>
    <p v-if="error && !payingId" class="mt-4 text-sm text-rose-500">{{ error }}</p>
    <LoadingSpinner v-if="loading" />
    <p v-else-if="!loans.length && !error" class="card mt-6 p-6 text-sm text-muted">No tienes préstamos registrados.</p>

    <article v-for="loan in loans" :key="loan.id" class="mt-6 space-y-4">
      <div class="card p-5">
        <div class="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p class="font-semibold text-ink">{{ loan.concept || "Préstamo" }}</p>
            <p class="text-sm text-muted">Entregado el {{ loan.disbursed_on }} · {{ loan.installments_count }} cuotas · {{ FREQUENCY_LABELS[loan.frequency] }}</p>
          </div>
          <span class="rounded-full px-3 py-1 text-xs font-medium" :class="LOAN_STATUS[loan.status].cls">{{ LOAN_STATUS[loan.status].label }}</span>
        </div>
        <dl class="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div><dt class="text-xs uppercase text-muted">Prestado</dt><dd class="font-semibold text-ink">{{ formatCOP(loan.amount) }}</dd></div>
          <div><dt class="text-xs uppercase text-muted">Interés total</dt><dd class="font-semibold text-ink">{{ formatCOP(loan.total_interest) }}</dd></div>
          <div><dt class="text-xs uppercase text-muted">Has pagado</dt><dd class="font-semibold text-emerald-600">{{ formatCOP(loan.paid) }}</dd></div>
          <div><dt class="text-xs uppercase text-muted">Te falta</dt><dd class="font-semibold text-ink">{{ formatCOP(loan.balance) }}</dd></div>
        </dl>
        <p v-if="loan.next_due_date" class="mt-3 text-sm" :class="loan.overdue ? 'text-rose-500' : 'text-ink'">
          <template v-if="loan.overdue">Tienes {{ formatCOP(loan.overdue) }} en cuotas vencidas.</template>
          <template v-else>Próxima cuota: {{ formatCOP(loan.next_due_amount ?? 0) }} el {{ loan.next_due_date }}.</template>
        </p>
        <button v-if="loan.balance > 0 && payingId !== loan.id" class="btn-primary mt-4" @click="openPayment(loan)">
          <AppIcon name="upload" :size="16" /> Subir comprobante de pago
        </button>

        <form v-if="payingId === loan.id" class="mt-4 space-y-3 border-t border-line pt-4" @submit.prevent="send(loan)">
          <div class="grid gap-3 sm:grid-cols-2">
            <label class="block text-sm font-medium text-ink">Día en que pagaste
              <input v-model="payment.date" type="date" required :max="todayInColombia()" class="field mt-1" />
            </label>
            <label class="block text-sm font-medium text-ink">Valor pagado (COP)
              <input v-model="payment.amount" inputmode="numeric" required class="field mt-1" />
            </label>
          </div>
          <label class="block text-sm font-medium text-ink">Comprobante (foto o PDF)
            <input type="file" accept="image/jpeg,image/png,image/webp,application/pdf" class="mt-1 block w-full text-sm" @change="receipt = ($event.target as HTMLInputElement).files?.[0] ?? null" />
          </label>
          <label class="block text-sm font-medium text-ink">Nota (opcional)
            <input v-model="payment.note" maxlength="300" class="field mt-1" />
          </label>
          <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
          <div class="flex justify-end gap-2">
            <button type="button" class="btn-ghost" @click="payingId = null">Cancelar</button>
            <button class="btn-primary" :disabled="busy">{{ busy ? "Enviando..." : "Enviar comprobante" }}</button>
          </div>
        </form>
      </div>

      <LoanInstallments :installments="loan.installments" />

      <div v-if="loan.payments.length" class="divide-y divide-line rounded-xl2 border border-line bg-white">
        <div v-for="item in loan.payments" :key="item.id" class="flex flex-wrap items-center gap-3 px-4 py-3 text-sm">
          <span class="min-w-0 flex-1 text-ink">
            <span class="font-semibold">{{ formatCOP(item.amount) }}</span> · pagado el {{ item.date }}
            <span v-if="item.review_note" class="block text-xs text-rose-500">{{ item.review_note }}</span>
          </span>
          <span class="rounded-full px-2.5 py-1 text-xs font-medium" :class="PAYMENT_STATUS[item.status].cls">{{ PAYMENT_STATUS[item.status].label }}</span>
          <button v-if="item.has_receipt" class="btn-outline !px-2 !py-1 text-xs" @click="download(item)">Comprobante</button>
        </div>
      </div>
    </article>
  </div>
</template>
