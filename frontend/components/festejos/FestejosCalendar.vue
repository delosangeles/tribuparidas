<script setup lang="ts">
/** Vista general: un mes en cuadrícula o los doce meses del año. */
import type { Festejo } from "~/types";
import { KIND_STYLE, MONTH_NAMES, WEEKDAYS, countByKind, groupByDay, monthMatrix } from "~/utils/festejosCalendar";
import { todayInColombia } from "~/utils/treasury";

const props = defineProps<{ view: "month" | "year"; year: number; month: number; items: Festejo[]; selected: string }>();
const emit = defineEmits<{ (e: "select", day: string): void; (e: "open-month", month: number): void }>();

const today = todayInColombia();
const days = computed(() => groupByDay(props.items));
const weeks = computed(() => monthMatrix(props.year, props.month));
const legend = computed(() => countByKind(props.items));
const dayNumber = (iso: string) => Number(iso.slice(8));
const months = computed(() =>
  MONTH_NAMES.map((name, index) => {
    const prefix = `${props.year}-${String(index + 1).padStart(2, "0")}-`;
    const items = props.items.filter((f) => f.event_date.startsWith(prefix));
    return { index, name, weeks: monthMatrix(props.year, index), counts: countByKind(items), total: items.length };
  }),
);
const label = (iso: string) => {
  const total = days.value.get(iso)?.length ?? 0;
  return `${dayNumber(iso)} de ${MONTH_NAMES[Number(iso.slice(5, 7)) - 1].toLowerCase()}: ${total} ${total === 1 ? "festejo" : "festejos"}`;
};
</script>

<template>
  <div class="space-y-3">
    <ul v-if="legend.length" class="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
      <li v-for="row in legend" :key="row.kind" class="flex items-center gap-1.5">
        <span class="h-2.5 w-2.5 rounded-full" :class="KIND_STYLE[row.kind].dot" /> {{ KIND_STYLE[row.kind].label }} ({{ row.total }})
      </li>
    </ul>

    <div v-if="view === 'month'" class="overflow-hidden rounded-xl2 border border-line bg-white">
      <div class="grid grid-cols-7 border-b border-line text-center text-xs font-semibold text-muted">
        <span v-for="(d, i) in WEEKDAYS" :key="i" class="py-2">{{ d }}</span>
      </div>
      <div v-for="(week, w) in weeks" :key="w" class="grid grid-cols-7 divide-x divide-line border-b border-line last:border-b-0">
        <template v-for="(day, i) in week" :key="day ?? `v-${w}-${i}`">
          <button
            v-if="day"
            type="button"
            class="flex min-h-[3.5rem] min-w-0 flex-col items-stretch gap-1 p-1 text-left transition hover:bg-gold-light/30 sm:min-h-[6.5rem] sm:p-1.5"
            :class="selected === day && 'bg-gold-light/60'"
            :aria-label="label(day)"
            :aria-pressed="selected === day"
            @click="emit('select', selected === day ? '' : day)"
          >
            <span class="self-start rounded-full px-1.5 text-xs font-semibold" :class="day === today ? 'bg-gold text-white' : 'text-ink'">{{ dayNumber(day) }}</span>
            <!-- Celular: puntos. Pantalla grande: nombres. -->
            <span v-if="days.get(day)" class="flex flex-wrap items-center gap-0.5 sm:hidden">
              <span v-for="f in days.get(day)!.slice(0, 4)" :key="f.id" class="h-2 w-2 rounded-full" :class="[KIND_STYLE[f.kind].dot, f.status === 'pending' && 'opacity-40']" />
              <span v-if="days.get(day)!.length > 4" class="text-[10px] text-muted">+{{ days.get(day)!.length - 4 }}</span>
            </span>
            <span v-if="days.get(day)" class="hidden flex-col gap-0.5 sm:flex">
              <span
                v-for="f in days.get(day)!.slice(0, 3)"
                :key="f.id"
                class="truncate rounded px-1 text-[11px] leading-4"
                :class="[KIND_STYLE[f.kind].chip, f.status === 'pending' && 'border border-dashed border-amber-400']"
                :title="f.headline"
              >{{ f.headline }}</span>
              <span v-if="days.get(day)!.length > 3" class="px-1 text-[11px] text-muted">+{{ days.get(day)!.length - 3 }} más</span>
            </span>
          </button>
          <span v-else class="min-h-[3.5rem] bg-vanilla/50 sm:min-h-[6.5rem]" />
        </template>
      </div>
    </div>

    <div v-else class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      <button v-for="m in months" :key="m.index" type="button" class="card flex flex-col items-stretch p-3 text-left transition hover:!border-gold" :aria-label="`Ver ${m.name} ${year}: ${m.total} festejos`" @click="emit('open-month', m.index)">
        <span class="flex items-baseline justify-between">
          <span class="font-semibold text-ink">{{ m.name }}</span>
          <span class="text-xs text-muted">{{ m.total }}</span>
        </span>
        <span class="mt-2 grid grid-cols-7 gap-y-0.5 text-center text-[11px]" aria-hidden="true">
          <span v-for="(d, i) in WEEKDAYS" :key="i" class="text-muted">{{ d }}</span>
          <template v-for="(week, w) in m.weeks" :key="w">
            <span v-for="(day, i) in week" :key="day ?? `v-${w}-${i}`" class="flex flex-col items-center">
              <template v-if="day">
                <span class="rounded-full px-1" :class="day === today ? 'bg-gold text-white' : days.get(day) ? 'font-semibold text-ink' : 'text-muted'">{{ dayNumber(day) }}</span>
                <span class="h-1.5 w-1.5 rounded-full" :class="days.get(day) ? KIND_STYLE[days.get(day)![0].kind].dot : ''" />
              </template>
            </span>
          </template>
        </span>
        <span v-if="m.counts.length" class="mt-2 flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted">
          <span v-for="row in m.counts" :key="row.kind" class="flex items-center gap-1" :title="KIND_STYLE[row.kind].label">
            <span class="h-2 w-2 rounded-full" :class="KIND_STYLE[row.kind].dot" /> {{ row.total }}
          </span>
        </span>
      </button>
    </div>
  </div>
</template>
