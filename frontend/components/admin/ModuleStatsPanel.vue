<script setup lang="ts">
import type { DeploymentItem, ModuleBlock, StatMetric } from "~/types";
import { formatCOP } from "~/utils/treasury";

defineProps<{ modules: ModuleBlock[]; deployments: DeploymentItem[] }>();

const PARTS = { backend: "Servidor", frontend: "Página" } as const;
const value = (metric: StatMetric) => (metric.format === "money" ? formatCOP(metric.value) : metric.value.toLocaleString("es-CO"));
const when = (iso: string) =>
  new Intl.DateTimeFormat("es-CO", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "America/Bogota" }).format(new Date(iso));
</script>

<template>
  <div class="space-y-8">
    <div class="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      <article v-for="block in modules" :key="block.key" class="card space-y-3 p-5">
        <h3 class="font-semibold text-ink">{{ block.label }}</h3>
        <p v-if="block.views || block.visitors" class="text-sm text-gold-dark">
          {{ block.views.toLocaleString("es-CO") }} {{ block.views === 1 ? "visita" : "visitas" }} · {{ block.visitors.toLocaleString("es-CO") }} {{ block.visitors === 1 ? "persona" : "personas" }}
        </p>
        <dl class="grid grid-cols-2 gap-x-3 gap-y-2">
          <div v-for="m in block.metrics" :key="m.label">
            <dd class="text-lg font-bold text-ink">{{ value(m) }}</dd>
            <dt class="text-xs text-muted">{{ m.label }}</dt>
          </div>
        </dl>
        <div v-for="list in block.lists" :key="list.title" class="border-t border-line pt-2">
          <p class="text-xs font-semibold uppercase tracking-wide text-muted">{{ list.title }}</p>
          <ol class="mt-1 space-y-0.5 text-sm text-ink">
            <li v-for="item in list.items.slice(0, 5)" :key="item.label" class="flex justify-between gap-3">
              <span class="min-w-0 truncate" :title="item.label">{{ item.label }}</span>
              <span class="shrink-0 text-muted">{{ item.value }}</span>
            </li>
          </ol>
        </div>
      </article>
    </div>

    <section>
      <h3 class="font-semibold text-ink">Despliegues del mes ({{ deployments.length }})</h3>
      <p v-if="!deployments.length" class="mt-2 text-sm text-muted">No se registraron despliegues en este mes.</p>
      <ul v-else class="mt-3 divide-y divide-line rounded-xl2 border border-line bg-white">
        <li v-for="(d, i) in deployments" :key="i" class="flex flex-wrap items-start gap-x-3 gap-y-1 px-4 py-3 text-sm">
          <span class="w-28 shrink-0 text-muted">{{ when(d.at) }}<span v-if="d.backfilled" title="Fecha tomada del historial: aproximada"> ≈</span></span>
          <span class="shrink-0 rounded-full px-2.5 py-0.5 text-xs font-medium" :class="d.part === 'backend' ? 'bg-sky-50 text-sky-600' : 'bg-gold-light text-gold-dark'">{{ PARTS[d.part] }}</span>
          <span class="min-w-0 flex-1 basis-56 text-ink">{{ d.summary }}</span>
          <code v-if="d.commit" class="text-xs text-muted">{{ d.commit }}</code>
        </li>
      </ul>
      <p class="mt-2 text-xs text-muted">«≈» = fecha aproximada, tomada del historial antes de que existiera el registro automático.</p>
    </section>
  </div>
</template>
