<script setup lang="ts">
import { eventsService } from "~/services/events.service";
import type { AdminEvent, EventStats } from "~/types";

const props = defineProps<{ event: AdminEvent }>();

const stats = ref<EventStats | null>(null);
const error = ref("");

async function load() {
  try {
    stats.value = (await eventsService.stats(props.event.id)).data;
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}
load();

const PAYMENT_LABELS = { missing: "Falta comprobante", uploaded: "Por revisar", verified: "Verificado", rejected: "Rechazado" } as const;

const groups = computed(() => {
  const s = stats.value;
  if (!s) return [];
  return [
    {
      title: "Formulario e inscripciones",
      items: [
        ["Visitas al formulario", s.form.views],
        ["Visitantes distintos", s.form.visitors],
        ["Inscripciones", s.registrations.total],
        ["Aprobadas", s.registrations.status.approved],
        ["Pendientes", s.registrations.status.pending],
        ["Rechazadas", s.registrations.status.rejected],
        ["Con cuenta", s.registrations.with_account],
        ["Sin cuenta", s.registrations.visitors],
      ],
    },
    ...(s.attendance
      ? [{
          title: "Asistencia",
          items: [
            ["Van a asistir", s.attendance.yes],
            ...(s.attendance.yes_people !== null ? [[s.attendance.people_label || "Personas que van", s.attendance.yes_people]] : []),
            ["No van", s.attendance.no],
            ["Aún no saben", s.attendance.maybe],
            ["Sin responder", s.attendance.none],
          ],
        }]
      : []),
    ...(s.registrations.payment
      ? [{ title: "Pagos", items: Object.entries(PAYMENT_LABELS).map(([key, label]) => [label, s.registrations.payment![key as keyof typeof PAYMENT_LABELS]]) }]
      : []),
    {
      title: "Recuerdo",
      items: [
        ["Visitas", s.memory.views],
        ["Visitantes distintos", s.memory.visitors],
        ["Me gusta", s.memory.likes],
        ["Reseñas publicadas", s.memory.reviews.approved],
        ["Reseñas por revisar", s.memory.reviews.pending],
        ["Fotos del equipo", s.memory.team_photos],
        ["Fotos de usuarias", s.memory.user_photos],
      ],
    },
    {
      title: "Expositores (en las fechas del evento)",
      items: [
        ["Inscritos en la lista", s.exhibitors.listed],
        ["Enlazados a un emprendimiento", s.exhibitors.linked],
        ["Visitas a sus tarjetas", s.exhibitors.visits],
        ["Clics de contacto", s.exhibitors.clicks],
        ["Descuentos aplicados", s.exhibitors.discounts],
      ],
    },
  ];
});

const share = (count: number, options: { count: number }[]) => {
  const top = Math.max(...options.map((o) => o.count), 1);
  return `${Math.round((count / top) * 100)}%`;
};
</script>

<template>
  <div class="space-y-6">
    <p v-if="error" class="text-sm text-rose-500" role="alert">{{ error }}</p>
    <LoadingSpinner v-else-if="!stats" />
    <template v-else>
      <section v-for="group in groups" :key="group.title">
        <h3 class="font-semibold text-ink">{{ group.title }}</h3>
        <dl class="mt-2 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div v-for="[label, value] in group.items" :key="label" class="rounded-xl2 border border-line p-3">
            <dt class="text-xs text-muted">{{ label }}</dt>
            <dd class="text-xl font-semibold text-ink">{{ value }}</dd>
          </div>
        </dl>
      </section>

      <section v-if="stats.answers.length">
        <h3 class="font-semibold text-ink">Respuestas del formulario</h3>
        <p class="text-xs text-muted">Sin contar las inscripciones rechazadas.</p>
        <div class="mt-2 grid gap-3 sm:grid-cols-2">
          <div v-for="answer in stats.answers" :key="answer.label" class="rounded-xl2 border border-line p-3 text-sm">
            <p class="font-medium text-ink">{{ answer.label }}</p>
            <p v-if="answer.kind === 'number'" class="text-xl font-semibold text-ink">{{ answer.total }} <span class="text-xs font-normal text-muted">en total</span></p>
            <ul v-else class="mt-1 space-y-1">
              <li v-for="option in answer.options" :key="option.label">
                <div class="flex justify-between gap-2"><span>{{ option.label }}</span><span class="font-semibold">{{ option.count }}</span></div>
                <div class="h-1.5 rounded-full bg-gold-light"><div class="h-full rounded-full bg-gold" :style="{ width: share(option.count, answer.options) }" /></div>
              </li>
              <li v-if="!answer.options.length" class="text-muted">Sin respuestas todavía.</li>
            </ul>
          </div>
        </div>
      </section>

      <section v-if="stats.exhibitors.ranking.length">
        <h3 class="font-semibold text-ink">Ranking de expositores</h3>
        <div class="mt-2 overflow-x-auto rounded-xl2 border border-line">
          <table class="w-full text-left text-sm">
            <thead class="text-xs uppercase text-muted">
              <tr><th class="px-3 py-2">Emprendimiento</th><th class="px-3 py-2">Descuentos</th><th class="px-3 py-2">Visitas</th><th class="px-3 py-2">Clics</th></tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr v-for="row in stats.exhibitors.ranking" :key="row.id">
                <td class="px-3 py-2 text-ink">{{ row.name }}</td>
                <td class="px-3 py-2">{{ row.discounts }}</td>
                <td class="px-3 py-2">{{ row.visits }}</td>
                <td class="px-3 py-2">{{ row.clicks }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>
</template>
