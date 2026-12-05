<script setup lang="ts">
import { tesoreriaService } from "~/services/tesoreria.service";
import type { EventBalance, PendingEventPayment, TreasuryAccount, TreasuryOptions } from "~/types/tesoreria";
import { accountLabel, formatCOP, parseCOP, todayInColombia } from "~/utils/treasury";

const props = defineProps<{ accounts: TreasuryAccount[]; options: TreasuryOptions }>();
const emit = defineEmits<{ (e: "changed"): void }>();

const report = ref<EventBalance[]>([]);
const pending = ref<PendingEventPayment[]>([]);
const loading = ref(false);
const error = ref("");
const savingId = ref<number | null>(null);
const drafts = reactive<Record<number, { account: number | ""; amount: string; date: string }>>({});
const activeAccounts = computed(() => props.accounts.filter((a) => a.is_active));

async function load() {
  loading.value = !report.value.length && !pending.value.length;
  try {
    const [r, p] = await Promise.all([tesoreriaService.eventsReport(), tesoreriaService.eventPayments.list()]);
    for (const item of p.data) drafts[item.registration] ??= { account: "", amount: String(item.fee_amount ?? ""), date: todayInColombia() };
    report.value = r.data;
    pending.value = p.data;
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    loading.value = false;
  }
}
load();

async function record(item: PendingEventPayment) {
  const draft = drafts[item.registration];
  const amount = parseCOP(draft.amount);
  if (!draft.account || !amount || amount < 0) {
    error.value = `${item.name}: elige la cuenta y escribe cuánto se recibió.`;
    return;
  }
  savingId.value = item.registration;
  error.value = "";
  try {
    await tesoreriaService.eventPayments.record({ registration: item.registration, account: draft.account, amount, date: draft.date });
    emit("changed");
    await load();
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    savingId.value = null;
  }
}
</script>

<template>
  <div class="space-y-8">
    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
    <LoadingSpinner v-if="loading" />
    <template v-else>
      <section>
        <p class="font-semibold text-ink">Pagos verificados por registrar ({{ pending.length }})</p>
        <p class="mt-1 text-sm text-muted">Inscripciones con el pago verificado que todavía no entraron a ninguna cuenta. Indica quién recibió el dinero.</p>
        <p v-if="!pending.length" class="mt-3 text-sm text-muted">No hay pagos pendientes.</p>
        <div v-else class="mt-3 divide-y divide-line rounded-xl2 border border-line bg-white">
          <div v-for="item in pending" :key="item.registration" class="px-4 py-3">
            <p class="font-medium text-ink">{{ item.name }}</p>
            <p class="text-xs text-muted">{{ item.event_name }}</p>
            <div v-if="options.permissions.add && drafts[item.registration]" class="mt-2 grid gap-2 sm:grid-cols-[1fr_9rem_10rem_auto]">
              <select v-model="drafts[item.registration].account" class="field" aria-label="Cuenta que recibió">
                <option value="" disabled>¿A qué cuenta llegó?</option>
                <option v-for="a in activeAccounts" :key="a.id" :value="a.id">{{ accountLabel(a) }}</option>
              </select>
              <input v-model="drafts[item.registration].amount" inputmode="numeric" class="field" aria-label="Valor recibido" placeholder="Valor" />
              <input v-model="drafts[item.registration].date" type="date" :max="todayInColombia()" class="field" aria-label="Fecha en que se recibió" />
              <button class="btn-primary" :disabled="savingId === item.registration" @click="record(item)">Registrar</button>
            </div>
          </div>
        </div>
      </section>

      <section>
        <p class="font-semibold text-ink">Balance por evento</p>
        <p v-if="!report.length" class="mt-3 text-sm text-muted">Todavía no hay movimientos asociados a eventos.</p>
        <div v-else class="mt-3 overflow-x-auto rounded-xl2 border border-line bg-white">
          <table class="w-full min-w-[32rem] text-sm">
            <thead class="text-left text-xs uppercase text-muted">
              <tr>
                <th class="px-4 py-3">Evento</th>
                <th class="px-4 py-3 text-right">Entró</th>
                <th class="px-4 py-3 text-right">Salió</th>
                <th class="px-4 py-3 text-right">Quedó</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr v-for="row in report" :key="row.event">
                <td class="px-4 py-3 text-ink">
                  {{ row.name }}
                  <span class="block text-xs text-muted">{{ row.starts_on }}<template v-if="row.pending_payments"> · {{ row.pending_payments }} pagos sin registrar</template></span>
                </td>
                <td class="px-4 py-3 text-right text-emerald-600">{{ formatCOP(row.income) }}</td>
                <td class="px-4 py-3 text-right text-rose-500">{{ formatCOP(row.expense) }}</td>
                <td class="px-4 py-3 text-right font-semibold" :class="row.balance < 0 ? 'text-rose-500' : 'text-ink'">{{ formatCOP(row.balance) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>
