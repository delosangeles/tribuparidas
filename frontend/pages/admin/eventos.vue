<script setup lang="ts">
import { eventsService } from "~/services/events.service";
import type { AdminEvent, AdminEventPayload } from "~/types";

definePageMeta({ layout: "admin", middleware: "admin", module: "eventos" });

const authStore = useAuthStore();

const events = ref<AdminEvent[]>([]);
const loading = ref(false);
const error = ref("");
const saving = ref(false);

const selectedId = ref<number | null>(null);
const creating = ref(false);
const tab = ref<"datos" | "formulario" | "inscripciones" | "resumen" | "recuerdos" | "estadisticas">("datos");

const selected = computed(() => events.value.find((e) => e.id === selectedId.value) ?? null);

async function load() {
  // El indicador solo en la primera carga: al refrescar los contadores no se debe cerrar lo que se está revisando.
  loading.value = !events.value.length;
  try {
    events.value = (await eventsService.list()).data;
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    loading.value = false;
  }
}
await load();

function select(event: AdminEvent) {
  selectedId.value = event.id;
  creating.value = false;
  tab.value = "datos";
  error.value = "";
}

function startCreate() {
  selectedId.value = null;
  creating.value = true;
  error.value = "";
}

async function save(payload: AdminEventPayload) {
  saving.value = true;
  error.value = "";
  try {
    if (selected.value) {
      await eventsService.update(selected.value.id, payload);
      await load();
    } else {
      const { data } = await eventsService.create(payload);
      await load();
      select(data);
    }
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}

async function remove() {
  const event = selected.value;
  if (!event) return;
  const extra = event.registrations_count || event.participants_count
    ? ` Se borrarán también sus ${event.registrations_count} inscripciones y ${event.participants_count} inscritos de la lista.`
    : "";
  if (!window.confirm(`¿Eliminar el evento «${event.name}»?${extra} No se puede deshacer.`)) return;
  try {
    await eventsService.remove(event.id);
    selectedId.value = null;
    await load();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

const formKey = computed(() => `${selectedId.value ?? "nuevo"}-${creating.value}`);
</script>

<template>
  <div>
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-bold text-ink">Eventos</h1>
        <p class="mt-1 text-sm text-muted">
          Talleres y festivales: sus datos, el formulario de inscripción y las inscripciones recibidas.
        </p>
      </div>
      <button v-if="authStore.canCreateEvents()" class="btn-primary" @click="startCreate"><AppIcon name="plus" :size="16" /> Nuevo evento</button>
    </div>

    <p v-if="error" class="mt-4 text-sm text-rose-500">{{ error }}</p>
    <LoadingSpinner v-if="loading" />

    <div v-else class="mt-6 grid gap-6 lg:grid-cols-[18rem_1fr]">
      <ul class="space-y-2">
        <li v-for="event in events" :key="event.id">
          <button
            class="card w-full p-3 text-left"
            :class="selectedId === event.id && '!border-gold'"
            @click="select(event)"
          >
            <p class="font-medium text-ink">{{ event.name }}</p>
            <p class="text-xs text-muted">{{ event.starts_on }} · {{ event.registrations_count }} inscripciones</p>
            <span v-if="event.pending_count" class="mt-1 inline-flex rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700">
              {{ event.pending_count }} pendientes
            </span>
          </button>
        </li>
        <li v-if="!events.length" class="text-sm text-muted">Todavía no hay eventos.</li>
      </ul>

      <div>
        <div v-if="creating" class="card p-6">
          <p class="mb-4 font-semibold text-ink">Nuevo evento</p>
          <EventDetailsForm :key="formKey" :initial="null" :loading="saving" submit-label="Crear evento" @submit="save" />
        </div>

        <div v-else-if="selected" class="card p-6">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <p class="text-lg font-semibold text-ink">{{ selected.name }}</p>
            <button v-if="authStore.can('eventos', 'delete', undefined, selected.id)" class="btn-outline !px-2 !py-1 text-xs !text-rose-500" @click="remove">Eliminar evento</button>
          </div>

          <div class="mt-4 flex flex-wrap gap-2 border-b border-line pb-3">
            <button
              v-for="t in [
                { key: 'datos', label: 'Datos' },
                { key: 'formulario', label: 'Formulario' },
                { key: 'inscripciones', label: `Inscripciones (${selected.registrations_count})` },
                { key: 'resumen', label: 'Resumen y mensajes' },
                { key: 'recuerdos', label: selected.memories_pending ? `Recuerdos (${selected.memories_pending} por revisar)` : 'Recuerdos' },
                { key: 'estadisticas', label: 'Estadísticas' },
              ] as const"
              :key="t.key"
              class="btn-outline"
              :class="tab === t.key && '!border-gold !text-gold'"
              @click="tab = t.key"
            >
              {{ t.label }}
            </button>
          </div>

          <div class="mt-4">
            <EventDetailsForm
              v-if="tab === 'datos'"
              :key="formKey"
              :initial="selected"
              :loading="saving"
              :readonly="!authStore.can('eventos', 'edit', undefined, selected.id)"
              submit-label="Guardar cambios"
              @submit="save"
            />
            <EventFormBuilder v-else-if="tab === 'formulario'" :event-id="selected.id" :has-fee="selected.has_fee" :readonly="!authStore.can('eventos', 'edit', undefined, selected.id)" />
            <EventMemories
              v-else-if="tab === 'recuerdos'"
              :key="selected.id"
              :event="selected"
              :can-edit="authStore.can('eventos', 'edit', undefined, selected.id)"
              :can-approve="authStore.can('eventos', 'approve', undefined, selected.id)"
              :can-delete="authStore.can('eventos', 'delete', undefined, selected.id)"
              @changed="load"
            />
            <EventSummary v-else-if="tab === 'resumen'" :key="`summary-${selected.id}`" :event="selected" :can-edit="authStore.can('eventos', 'edit', undefined, selected.id)" :can-delete="authStore.can('eventos', 'delete', undefined, selected.id)" />
            <EventStatsPanel v-else-if="tab === 'estadisticas'" :key="`stats-${selected.id}`" :event="selected" />
            <EventRegistrations
              v-else
              :event-id="selected.id"
              :has-fee="selected.has_fee"
              :fee-amount="selected.fee_amount"
              :can-approve="authStore.can('eventos', 'approve', undefined, selected.id)"
              :can-edit="authStore.can('eventos', 'edit', undefined, selected.id)"
              :can-delete="authStore.can('eventos', 'delete', undefined, selected.id)"
              @changed="load"
            />
          </div>
        </div>

        <p v-else class="text-sm text-muted">Elige un evento de la lista{{ authStore.canCreateEvents() ? " o crea uno nuevo" : "" }}.</p>
      </div>
    </div>
  </div>
</template>
