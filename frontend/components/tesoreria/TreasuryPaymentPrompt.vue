<script setup lang="ts">
/** Al verificar el pago de una inscripción: a qué cuenta de la tesorería llegó. */
import { tesoreriaService } from "~/services/tesoreria.service";
import type { TreasuryAccount } from "~/types/tesoreria";
import { accountLabel, parseCOP } from "~/utils/treasury";

const props = defineProps<{ name: string; feeAmount: number | null; busy: boolean }>();
const emit = defineEmits<{ (e: "verify", treasury: { account: number; amount: number } | null): void; (e: "cancel"): void }>();

const accounts = ref<TreasuryAccount[]>([]);
const account = ref<number | "">("");
const amount = ref(String(props.feeAmount ?? ""));
const error = ref("");

tesoreriaService.accounts
  .list()
  .then(({ data }) => {
    accounts.value = data.filter((a) => a.is_active);
  })
  .catch((err) => {
    error.value = useErrorMessage(err);
  });

function confirm() {
  const value = parseCOP(amount.value);
  if (!account.value || !value || value < 0) {
    error.value = "Elige la cuenta y escribe cuánto se recibió.";
    return;
  }
  emit("verify", { account: account.value, amount: value });
}
</script>

<template>
  <div class="space-y-2 rounded-lg border border-line bg-white p-3">
    <p class="text-sm font-medium text-ink">¿A dónde llegó el pago de {{ name }}?</p>
    <div class="grid gap-2 sm:grid-cols-[1fr_10rem]">
      <select v-model="account" class="field" aria-label="Cuenta que recibió">
        <option value="" disabled>Quién lo recibió y en qué entidad</option>
        <option v-for="a in accounts" :key="a.id" :value="a.id">{{ accountLabel(a) }}</option>
      </select>
      <input v-model="amount" inputmode="numeric" class="field" aria-label="Valor recibido" placeholder="Valor" />
    </div>
    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
    <div class="flex flex-wrap gap-2">
      <button type="button" class="btn-primary !px-3 !py-1 text-xs" :disabled="busy || !accounts.length" @click="confirm">Verificar y registrar</button>
      <button type="button" class="btn-outline !px-2 !py-1 text-xs" :disabled="busy" @click="emit('verify', null)">Solo verificar (registrar después)</button>
      <button type="button" class="btn-ghost !px-2 !py-1 text-xs" @click="emit('cancel')">Cancelar</button>
    </div>
  </div>
</template>
