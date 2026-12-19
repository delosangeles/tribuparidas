<script setup lang="ts">
import { eventsService } from "~/services/events.service";
import type { AdminEvent, EventField, EventSummary, TeamPersonPayload } from "~/types";
import { buildMessage, groupTotal, unitFromLabel } from "~/utils/eventSummary";

const props = defineProps<{ event: AdminEvent; canEdit?: boolean; canDelete?: boolean }>();

const fields = ref<EventField[]>([]);
const summary = ref<EventSummary | null>(null);
const error = ref("");
const loading = ref(true);

const groupId = ref<number | null>(null);
const filterId = ref<number | null>(null);
const filterValues = ref<string[]>([]);
const onlyApproved = ref(false);
const countId = ref<number | null>(null);
const title = ref(props.event.name.replace(/^[!¡\s]+|[!¡\s]+$/g, ""));
const intro = ref("¡Hermosas! Estas son las confirmadas hasta ahora:");
const footer = ref("Si alguien más quiere sumarse, escríbannos 💛");
const unit = ref("personas");
const copied = ref<string | null>(null);

const choiceFields = computed(() => fields.value.filter((f) => f.is_active && f.kind === "choice"));
// Para filtrar sirven las preguntas de opciones y la de asistencia (fija en todos los eventos).
const filterFields = computed(() => fields.value.filter((f) => f.is_active && (f.kind === "choice" || f.kind === "attendance")));
const numberFields = computed(() => fields.value.filter((f) => f.is_active && f.kind === "number"));
const filterField = computed(() => filterFields.value.find((f) => f.id === filterId.value) ?? null);
const groupField = computed(() => choiceFields.value.find((f) => f.id === groupId.value) ?? null);

async function loadFields() {
  try {
    fields.value = (await eventsService.fields.list(props.event.id)).data;
    // Valores iniciales razonables: agrupar por la primera pregunta de «sede/ciudad» si existe y contar el primer campo numérico.
    groupId.value = (choiceFields.value.find((f) => /sede|ciudad|lugar|grupo/i.test(f.label)) ?? null)?.id ?? null;
    // Si el evento tiene pregunta de asistencia, la lista y los mensajes son solo de quienes van.
    const attendance = fields.value.find((f) => f.is_active && f.kind === "attendance");
    if (attendance) {
      filterId.value = attendance.id;
      filterValues.value = [attendance.options[0]];
    }
    countId.value = numberFields.value[0]?.id ?? null;
    if (countId.value) unit.value = unitFromLabel(numberFields.value[0].label);
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    summary.value = (
      await eventsService.summary(props.event.id, {
        group_by: groupId.value ?? undefined,
        filter_field: filterValues.value.length ? filterId.value ?? undefined : undefined,
        filter_values: filterValues.value,
        only_approved: onlyApproved.value,
      })
    ).data;
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    loading.value = false;
  }
}

await loadFields();
load();
watch([groupId, filterValues, onlyApproved], load, { deep: true });
watch(filterId, () => (filterValues.value = []));
watch(countId, (id) => {
  const field = numberFields.value.find((f) => f.id === id);
  unit.value = field ? unitFromLabel(field.label) : "personas";
});

// Agregar o corregir personas a mano: las respuestas cambian y el resumen se recalcula.
const adding = ref(false);
const editingId = ref<number | null>(null);
const saving = ref(false);

async function savePerson(payload: TeamPersonPayload, registrationId?: number) {
  saving.value = true;
  error.value = "";
  try {
    if (registrationId) await eventsService.editPerson(registrationId, payload);
    else await eventsService.addPerson(props.event.id, payload);
    adding.value = false;
    editingId.value = null;
    await load();
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}

async function removePerson(person: { id: number; name: string }) {
  if (!window.confirm(`¿Eliminar la inscripción de ${person.name}? No se puede deshacer.`)) return;
  try {
    await eventsService.registrations.remove(person.id);
    editingId.value = null;
    await load();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

function toggleValue(option: string) {
  filterValues.value = filterValues.value.includes(option) ? filterValues.value.filter((v) => v !== option) : [...filterValues.value, option];
}

const options = computed(() => ({
  title: title.value,
  groupLabel: groupField.value?.label ?? "",
  intro: intro.value,
  footer: footer.value,
  countFieldId: countId.value,
  unit: unit.value,
}));
const messages = computed(() => (summary.value?.groups ?? []).map((group) => ({ group, text: buildMessage(group, options.value) })));
const manualText = reactive<Record<string, string>>({});
const textOf = (m: { group: { name: string }; text: string }) => manualText[`${m.group.name}|${m.text}`] ?? m.text;

async function copy(m: { group: { name: string }; text: string }) {
  try {
    await navigator.clipboard.writeText(textOf(m));
    copied.value = m.group.name;
    setTimeout(() => (copied.value = null), 2000);
  } catch {
    error.value = "No se pudo copiar; selecciona el texto y cópialo a mano.";
  }
}
const waLink = (m: { group: { name: string }; text: string }) => `https://wa.me/?text=${encodeURIComponent(textOf(m))}`;
</script>

<template>
  <div class="space-y-6">
    <p v-if="error" class="text-sm text-rose-500" role="alert">{{ error }}</p>

    <section class="rounded-xl2 border border-line p-4">
      <h3 class="font-semibold text-ink">¿Qué quieres resumir?</h3>
      <div class="mt-3 grid gap-3 sm:grid-cols-2">
        <label class="text-sm">
          <span class="text-muted">Separar por</span>
          <select v-model="groupId" class="input mt-1 w-full">
            <option :value="null">No separar (una sola lista)</option>
            <option v-for="f in choiceFields" :key="f.id" :value="f.id">{{ f.label }}</option>
          </select>
        </label>
        <label class="text-sm">
          <span class="text-muted">Contar personas con el campo numérico</span>
          <select v-model="countId" class="input mt-1 w-full">
            <option :value="null">Una persona por inscripción</option>
            <option v-for="f in numberFields" :key="f.id" :value="f.id">{{ f.label }}</option>
          </select>
        </label>
        <label class="text-sm">
          <span class="text-muted">Solo quienes respondieron…</span>
          <select v-model="filterId" class="input mt-1 w-full">
            <option :value="null">Todas las inscritas</option>
            <option v-for="f in filterFields" :key="f.id" :value="f.id">{{ f.label }}</option>
          </select>
        </label>
        <div v-if="filterField" class="text-sm">
          <span class="text-muted">…alguna de estas opciones</span>
          <div class="mt-1 flex flex-wrap gap-2">
            <button
              v-for="option in filterField.options"
              :key="option"
              type="button"
              class="btn-outline !px-2 !py-1 text-xs"
              :class="filterValues.includes(option) && '!border-gold !text-gold'"
              @click="toggleValue(option)"
            >
              {{ option }}
            </button>
          </div>
        </div>
      </div>
      <label class="mt-3 flex items-center gap-2 text-sm text-ink">
        <input v-model="onlyApproved" type="checkbox" /> Solo inscripciones aprobadas
      </label>
      <p class="mt-1 text-xs text-muted">Las inscripciones rechazadas nunca se cuentan.</p>
    </section>

    <LoadingSpinner v-if="loading && !summary" />
    <template v-else-if="summary">
      <section v-if="summary.attendance">
        <h3 class="font-semibold text-ink">Asistencia</h3>
        <dl class="mt-2 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div class="rounded-xl2 border border-emerald-200 p-3">
            <dt class="text-xs text-muted">Van a asistir</dt>
            <dd class="text-xl font-semibold text-ink">{{ summary.attendance.yes }}<span v-if="summary.attendance.yes_people !== null" class="text-xs font-normal text-muted"> · {{ summary.attendance.yes_people }} {{ summary.attendance.people_label.toLowerCase() }}</span></dd>
          </div>
          <div class="rounded-xl2 border border-line p-3"><dt class="text-xs text-muted">No van</dt><dd class="text-xl font-semibold text-ink">{{ summary.attendance.no }}</dd></div>
          <div class="rounded-xl2 border border-line p-3"><dt class="text-xs text-muted">Aún no saben</dt><dd class="text-xl font-semibold text-ink">{{ summary.attendance.maybe }}</dd></div>
          <div class="rounded-xl2 border border-line p-3"><dt class="text-xs text-muted">Sin responder</dt><dd class="text-xl font-semibold text-ink">{{ summary.attendance.none }}</dd></div>
        </dl>
      </section>

      <section>
        <h3 class="font-semibold text-ink">Totales</h3>
        <dl class="mt-2 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div class="rounded-xl2 border border-line p-3">
            <dt class="text-xs text-muted">Inscritas</dt>
            <dd class="text-xl font-semibold text-ink">{{ summary.people }}</dd>
          </div>
          <div v-for="f in summary.number_fields" :key="f.id" class="rounded-xl2 border border-line p-3">
            <dt class="text-xs text-muted">{{ f.label }}</dt>
            <dd class="text-xl font-semibold text-ink">{{ summary.totals[String(f.id)] }}</dd>
          </div>
        </dl>

        <div v-if="summary.groups.length > 1 || groupField" class="mt-4 overflow-x-auto rounded-xl2 border border-line">
          <table class="w-full text-left text-sm">
            <thead class="text-xs uppercase text-muted">
              <tr>
                <th class="px-3 py-2">{{ groupField?.label ?? "Grupo" }}</th>
                <th class="px-3 py-2">Inscritas</th>
                <th v-for="f in summary.number_fields" :key="f.id" class="px-3 py-2">{{ f.label }}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-line">
              <tr v-for="g in summary.groups" :key="g.name">
                <td class="px-3 py-2 font-medium text-ink">{{ g.name }}</td>
                <td class="px-3 py-2">{{ g.people.length }}</td>
                <td v-for="f in summary.number_fields" :key="f.id" class="px-3 py-2">{{ g.totals[String(f.id)] }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h3 class="font-semibold text-ink">Personas</h3>
          <button v-if="canEdit" class="btn-outline !px-3 !py-1 text-xs" @click="adding = !adding; editingId = null">
            <AppIcon name="plus" :size="14" /> Agregar persona
          </button>
        </div>
        <p class="text-xs text-muted">Corrige lo que respondió alguien (por ejemplo, «ya no va») o suma a quien no pasó por el formulario; el resumen y los mensajes se actualizan solos.</p>
        <EventPersonForm v-if="adding" class="mt-2" :event-id="event.id" :fields="fields" :saving="saving" submit-label="Agregar" @submit="savePerson($event)" @cancel="adding = false" />
        <div v-for="g in summary.groups" :key="`p-${g.name}`" class="mt-3">
          <p v-if="groupField" class="text-sm font-medium text-ink">{{ g.name }}</p>
          <ul class="mt-1 space-y-1 text-sm">
            <li v-for="p in g.people" :key="p.id">
              <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl2 border border-line px-3 py-2">
                <span class="text-ink">{{ p.name }} <span v-if="countId && (p.counts[String(countId)] ?? 1) > 1" class="text-muted">(+{{ p.counts[String(countId)] - 1 }})</span></span>
                <button v-if="canEdit" class="text-xs text-gold" @click="editingId = editingId === p.id ? null : p.id; adding = false">Editar</button>
              </div>
              <EventPersonForm v-if="editingId === p.id" :key="`e-${p.id}`" class="mt-1" :fields="fields" :initial="p" :saving="saving" submit-label="Guardar" @submit="savePerson($event, p.id)" @cancel="editingId = null" />
              <button v-if="editingId === p.id && canDelete" class="mt-1 text-xs text-rose-500" @click="removePerson(p)">Eliminar esta inscripción</button>
            </li>
            <li v-if="!g.people.length" class="text-muted">Nadie todavía.</li>
          </ul>
        </div>
      </section>

      <section>
        <h3 class="font-semibold text-ink">Mensajes de WhatsApp</h3>
        <div class="mt-2 grid gap-3 sm:grid-cols-2">
          <label class="text-sm sm:col-span-2">
            <span class="text-muted">Título</span>
            <input v-model="title" class="input mt-1 w-full" />
          </label>
          <label class="text-sm sm:col-span-2">
            <span class="text-muted">Texto de entrada</span>
            <input v-model="intro" class="input mt-1 w-full" />
          </label>
          <label class="text-sm">
            <span class="text-muted">Lo que se cuenta en el total</span>
            <input v-model="unit" class="input mt-1 w-full" />
          </label>
          <label class="text-sm">
            <span class="text-muted">Texto final</span>
            <input v-model="footer" class="input mt-1 w-full" />
          </label>
        </div>

        <div class="mt-4 grid gap-4 lg:grid-cols-2">
          <article v-for="m in messages" :key="m.group.name" class="rounded-xl2 border border-line p-3">
            <p class="text-sm font-medium text-ink">{{ m.group.name }} · {{ groupTotal(m.group, countId) }}</p>
            <textarea
              :value="textOf(m)"
              rows="14"
              class="input mt-2 w-full font-mono text-xs"
              @input="manualText[`${m.group.name}|${m.text}`] = ($event.target as HTMLTextAreaElement).value"
            />
            <div class="mt-2 flex flex-wrap gap-2">
              <button class="btn-primary !px-3 !py-1 text-xs" @click="copy(m)">{{ copied === m.group.name ? "¡Copiado!" : "Copiar mensaje" }}</button>
              <a :href="waLink(m)" target="_blank" rel="noopener" class="btn-outline !px-3 !py-1 text-xs">Abrir en WhatsApp</a>
            </div>
          </article>
        </div>
        <p class="mt-2 text-xs text-muted">Puedes ajustar el texto de cada mensaje antes de copiarlo; si cambias las opciones de arriba, se vuelve a generar.</p>
      </section>

      <section v-if="summary.others.length">
        <h3 class="font-semibold text-ink">Quedaron fuera ({{ summary.others.length }})</h3>
        <p class="text-xs text-muted">No respondieron una de las opciones elegidas; puedes corregir su respuesta con «Editar» si ya confirmaron.</p>
        <ul class="mt-2 space-y-1 text-sm">
          <li v-for="o in summary.others" :key="o.id">
            <div class="flex flex-wrap items-center justify-between gap-2 rounded-xl2 border border-line px-3 py-2">
              <span class="text-ink">{{ o.name }} <span class="text-muted">· {{ o.group }} · {{ o.answer }}</span></span>
              <button v-if="canEdit" class="text-xs text-gold" @click="editingId = editingId === o.id ? null : o.id; adding = false">Editar</button>
            </div>
            <EventPersonForm v-if="editingId === o.id" :key="`o-${o.id}`" class="mt-1" :fields="fields" :initial="o" :saving="saving" submit-label="Guardar" @submit="savePerson($event, o.id)" @cancel="editingId = null" />
            <button v-if="editingId === o.id && canDelete" class="mt-1 text-xs text-rose-500" @click="removePerson(o)">Eliminar esta inscripción</button>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
