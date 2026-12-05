<script setup lang="ts">
/** Calendario de la página de festejos (solo lo aprobado): mes o año, con el detalle del día. */
import { festejosService } from "~/services/festejos.service";
import type { Festejo } from "~/types";
import { MONTH_NAMES, isoDay } from "~/utils/festejosCalendar";
import { todayInColombia } from "~/utils/treasury";

const today = todayInColombia();
const view = ref<"month" | "year">("month");
const year = ref(Number(today.slice(0, 4)));
const month = ref(Number(today.slice(5, 7)) - 1);
const selected = ref("");
const items = ref<Festejo[]>([]);
const loading = ref(false);
const error = ref("");
let request = 0;

async function load() {
  const current = ++request;
  loading.value = true;
  error.value = "";
  try {
    const { data } = await festejosService.list({ scope: view.value, date: isoDay(year.value, month.value, 1), approved: true });
    if (current === request) items.value = data.results;
  } catch (err) {
    if (current === request) error.value = useErrorMessage(err);
  } finally {
    if (current === request) loading.value = false;
  }
}
load();
watch([view, year, month], () => {
  selected.value = "";
  load();
});

function shift(delta: number) {
  if (view.value === "year") {
    year.value += delta;
    return;
  }
  const next = new Date(year.value, month.value + delta, 1);
  year.value = next.getFullYear();
  month.value = next.getMonth();
}
function goToday() {
  year.value = Number(today.slice(0, 4));
  month.value = Number(today.slice(5, 7)) - 1;
}
function openMonth(index: number) {
  month.value = index;
  view.value = "month";
}

const title = computed(() => (view.value === "year" ? String(year.value) : `${MONTH_NAMES[month.value]} ${year.value}`));
const dayItems = computed(() => items.value.filter((f) => f.event_date === selected.value));
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center gap-3">
      <div class="flex gap-2">
        <button class="btn-outline !px-3 !py-1 text-xs" :class="view === 'month' && '!border-gold !text-gold'" @click="view = 'month'">Mes</button>
        <button class="btn-outline !px-3 !py-1 text-xs" :class="view === 'year' && '!border-gold !text-gold'" @click="view = 'year'">Año</button>
      </div>
      <div class="flex items-center gap-2">
        <button class="btn-outline !px-2 !py-1" aria-label="Anterior" @click="shift(-1)"><AppIcon name="chevron" :size="16" class="rotate-180" /></button>
        <p class="min-w-[10rem] text-center text-sm font-semibold text-gold-dark" aria-live="polite">{{ title }}</p>
        <button class="btn-outline !px-2 !py-1" aria-label="Siguiente" @click="shift(1)"><AppIcon name="chevron" :size="16" /></button>
        <button class="btn-ghost text-xs" @click="goToday">Hoy</button>
      </div>
    </div>

    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
    <LoadingSpinner v-if="loading" />
    <template v-else>
      <FestejosCalendar :view="view" :year="year" :month="month" :items="items" :selected="selected" @select="selected = $event" @open-month="openMonth" />
      <p v-if="!items.length" class="text-sm text-muted">Todavía no hay festejos publicados en este período.</p>
      <template v-else-if="view === 'month'">
        <p v-if="!selected" class="text-sm text-muted">Toca un día para ver sus festejos.</p>
        <p v-else-if="!dayItems.length" class="text-sm text-muted">Ese día no hay festejos.</p>
        <div v-else class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <FestejoCard v-for="f in dayItems" :key="f.id" :festejo="f" compact />
        </div>
      </template>
    </template>
  </div>
</template>
