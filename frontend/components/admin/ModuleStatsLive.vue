<script setup lang="ts">
/** Estadísticas por módulo de un mes, con los datos de hoy. En la analítica el mes se puede cambiar; en un reporte viene fijo. */
import { analyticsService } from "~/services/analytics.service";
import type { ModuleStatsResponse } from "~/types";

const props = defineProps<{ year?: number; month?: number; navigable?: boolean }>();
const MONTHS = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];

const now = new Date();
const year = ref(props.year ?? now.getFullYear());
const month = ref(props.month ?? now.getMonth() + 1);
const data = ref<ModuleStatsResponse | null>(null);
const loading = ref(false);
const error = ref("");
let request = 0;

async function load() {
  const current = ++request;
  loading.value = true;
  error.value = "";
  try {
    const { data: response } = await analyticsService.modules(year.value, month.value);
    if (current === request) data.value = response;
  } catch (err) {
    if (current === request) error.value = useErrorMessage(err);
  } finally {
    if (current === request) loading.value = false;
  }
}
load();
watch([year, month], load);

function shift(delta: number) {
  const next = new Date(year.value, month.value - 1 + delta, 1);
  year.value = next.getFullYear();
  month.value = next.getMonth() + 1;
}
const isCurrent = computed(() => year.value === now.getFullYear() && month.value === now.getMonth() + 1);
</script>

<template>
  <div class="space-y-4">
    <div v-if="navigable" class="flex items-center gap-2">
      <button class="btn-outline !px-2 !py-1" aria-label="Mes anterior" @click="shift(-1)"><AppIcon name="chevron" :size="16" class="rotate-180" /></button>
      <p class="min-w-[10rem] text-center text-sm font-semibold text-gold-dark" aria-live="polite">{{ MONTHS[month - 1] }} {{ year }}</p>
      <button class="btn-outline !px-2 !py-1" aria-label="Mes siguiente" :disabled="isCurrent" @click="shift(1)"><AppIcon name="chevron" :size="16" /></button>
      <span v-if="isCurrent" class="text-xs text-muted">El mes sigue en curso: los números cambian cada día.</span>
    </div>
    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
    <LoadingSpinner v-if="loading && !data" />
    <ModuleStatsPanel v-else-if="data" :modules="data.modules" :deployments="data.deployments" :class="loading && 'opacity-60'" />
  </div>
</template>
