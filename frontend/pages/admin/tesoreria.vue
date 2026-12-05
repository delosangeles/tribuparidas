<script setup lang="ts">
import { tesoreriaService } from "~/services/tesoreria.service";
import type { TreasuryAccount, TreasuryOptions } from "~/types/tesoreria";

definePageMeta({ layout: "admin", middleware: "tesoreria" });

const authStore = useAuthStore();
const accounts = ref<TreasuryAccount[]>([]);
const options = ref<TreasuryOptions | null>(null);
const error = ref("");
const tab = ref<"cuentas" | "movimientos" | "eventos" | "accesos">("cuentas");

async function load() {
  error.value = "";
  try {
    const [a, o] = await Promise.all([tesoreriaService.accounts.list(), tesoreriaService.options()]);
    accounts.value = a.data;
    options.value = o.data;
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}
await load();

const tabs = computed(() => {
  const pending = options.value?.pending_event_payments;
  return [
    { key: "cuentas" as const, label: "Cuentas" },
    { key: "movimientos" as const, label: "Movimientos" },
    { key: "eventos" as const, label: pending ? `Eventos (${pending} por registrar)` : "Eventos" },
    ...(authStore.isSuperAdmin ? [{ key: "accesos" as const, label: "Quién tiene acceso" }] : []),
  ];
});
</script>

<template>
  <div>
    <h1 class="text-2xl font-bold text-ink">Tesorería</h1>
    <p class="mt-1 text-sm text-muted">El dinero de la tribu: entradas, salidas, quién lo tiene y en qué entidad.</p>

    <div class="mt-4 flex flex-wrap gap-2 border-b border-line pb-3">
      <button v-for="t in tabs" :key="t.key" class="btn-outline" :class="tab === t.key && '!border-gold !text-gold'" @click="tab = t.key">{{ t.label }}</button>
    </div>

    <p v-if="error" class="mt-4 text-sm text-rose-500">{{ error }}</p>
    <div v-if="options" class="mt-6">
      <TreasuryAccounts v-if="tab === 'cuentas'" :accounts="accounts" :options="options" @changed="load" />
      <TreasuryMovements v-else-if="tab === 'movimientos'" :accounts="accounts" :options="options" @changed="load" />
      <TreasuryEvents v-else-if="tab === 'eventos'" :accounts="accounts" :options="options" @changed="load" />
      <TreasuryAccess v-else @changed="load" />
    </div>
  </div>
</template>
