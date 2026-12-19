<script setup lang="ts">
import { eventsService } from "~/services/events.service";
import type { EventField, EventFieldKind } from "~/types";

const props = defineProps<{ eventId: number; hasFee: boolean; readonly?: boolean }>();

const KINDS: { value: EventFieldKind; label: string }[] = [
  { value: "yes_no", label: "Sí / No" },
  { value: "choice", label: "Elegir una opción" },
  { value: "attendance", label: "Asistencia (Sí, obvio / No puedo / Aún no sé)" },
  { value: "multi", label: "Elegir varias opciones" },
  { value: "number", label: "Número" },
  { value: "text", label: "Texto corto" },
  { value: "textarea", label: "Texto largo" },
  { value: "date", label: "Fecha" },
  { value: "file", label: "Archivo o imagen" },
  { value: "my_business", label: "Mi emprendimiento (solo su dueña)" },
  { value: "business", label: "Emprendimiento del directorio" },
  { value: "category", label: "Categoría de emprendimientos" },
];
const kindLabel = (kind: EventFieldKind) => KINDS.find((k) => k.value === kind)?.label ?? kind;

const fields = ref<EventField[]>([]);
const loading = ref(false);
const error = ref("");
const saving = ref(false);

const editingId = ref<number | null>(null);
const showForm = ref(false);
const draft = reactive({
  label: "",
  kind: "text" as EventFieldKind,
  optionsText: "",
  required: false,
  help_text: "",
  is_active: true,
});
const needsOptions = computed(() => draft.kind === "choice" || draft.kind === "multi");

async function load() {
  loading.value = true;
  try {
    fields.value = (await eventsService.fields.list(props.eventId)).data;
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    loading.value = false;
  }
}
load();
watch(() => props.eventId, load);

function openCreate() {
  editingId.value = null;
  Object.assign(draft, { label: "", kind: "text", optionsText: "", required: false, help_text: "", is_active: true });
  error.value = "";
  showForm.value = true;
}

function openEdit(field: EventField) {
  editingId.value = field.id;
  Object.assign(draft, {
    label: field.label,
    kind: field.kind,
    optionsText: field.options.join("\n"),
    required: field.required,
    help_text: field.help_text,
    is_active: field.is_active,
  });
  error.value = "";
  showForm.value = true;
}

async function save() {
  saving.value = true;
  error.value = "";
  const payload = {
    event: props.eventId,
    label: draft.label.trim(),
    kind: draft.kind,
    options: needsOptions.value ? draft.optionsText.split("\n").map((o) => o.trim()).filter(Boolean) : [],
    required: draft.required,
    help_text: draft.help_text.trim(),
    is_active: draft.is_active,
  };
  try {
    if (editingId.value) await eventsService.fields.update(editingId.value, payload);
    else await eventsService.fields.create(payload);
    showForm.value = false;
    await load();
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}

async function toggleActive(field: EventField) {
  try {
    await eventsService.fields.update(field.id, { is_active: !field.is_active });
    await load();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

async function remove(field: EventField) {
  if (!window.confirm(`¿Eliminar el campo «${field.label}»? Las respuestas ya enviadas a este campo se dejarán de mostrar.`)) return;
  try {
    await eventsService.fields.remove(field.id);
    await load();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

async function move(index: number, delta: number) {
  const target = index + delta;
  if (target < 0 || target >= fields.value.length) return;
  const list = [...fields.value];
  [list[index], list[target]] = [list[target], list[index]];
  fields.value = list;
  try {
    await eventsService.fields.reorder(props.eventId, list.map((f) => f.id));
  } catch (err) {
    error.value = useErrorMessage(err);
    await load();
  }
}
</script>

<template>
  <div>
    <p class="text-sm text-muted">
      Nombre y WhatsApp siempre se piden. Agrega aquí las demás preguntas del formulario de inscripción.
    </p>
    <p v-if="hasFee" class="mt-2 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
      Este evento tiene cuota: el formulario público agrega solo el campo «Comprobante de pago» (no hace falta crearlo).
    </p>

    <p v-if="error" class="mt-3 text-sm text-rose-500">{{ error }}</p>

    <LoadingSpinner v-if="loading" />
    <ul v-else class="mt-4 divide-y divide-line rounded-xl2 border border-line bg-white">
      <li v-for="(field, index) in fields" :key="field.id" class="flex flex-wrap items-center gap-3 px-4 py-3">
        <div v-if="!readonly" class="flex flex-col">
          <button type="button" class="text-xs text-muted disabled:opacity-30" :disabled="index === 0" @click="move(index, -1)">▲</button>
          <button type="button" class="text-xs text-muted disabled:opacity-30" :disabled="index === fields.length - 1" @click="move(index, 1)">▼</button>
        </div>
        <div class="min-w-0 flex-1" :class="!field.is_active && 'opacity-50'">
          <p class="font-medium text-ink">
            {{ field.label }}<span v-if="field.required" class="text-rose-500"> *</span>
          </p>
          <p class="text-xs text-muted">
            {{ kindLabel(field.kind) }}<span v-if="field.options.length"> · {{ field.options.join(", ") }}</span>
          </p>
        </div>
        <template v-if="!readonly">
          <button class="btn-outline !px-2 !py-1 text-xs" @click="openEdit(field)">Editar</button>
          <button class="btn-outline !px-2 !py-1 text-xs" @click="toggleActive(field)">
            {{ field.is_active ? "Ocultar" : "Mostrar" }}
          </button>
          <button class="btn-outline !px-2 !py-1 text-xs !text-rose-500" @click="remove(field)">Eliminar</button>
        </template>
      </li>
      <li v-if="!fields.length" class="px-4 py-6 text-center text-sm text-muted">Aún no hay campos personalizados.</li>
    </ul>

    <button v-if="!showForm && !readonly" class="btn-primary mt-4" @click="openCreate">
      <AppIcon name="plus" :size="16" /> Agregar campo
    </button>

    <form v-else-if="showForm && !readonly" class="card mt-4 space-y-3 p-4" @submit.prevent="save">
      <p class="font-semibold text-ink">{{ editingId ? "Editar campo" : "Nuevo campo" }}</p>
      <label class="block text-sm">
        <span class="font-medium text-ink">Pregunta</span>
        <input v-model="draft.label" class="input mt-1" required maxlength="200" placeholder="Ej. ¿Vas a asistir?" />
      </label>
      <label class="block text-sm">
        <span class="font-medium text-ink">Tipo de respuesta</span>
        <select v-model="draft.kind" class="input mt-1">
          <option v-for="k in KINDS" :key="k.value" :value="k.value">{{ k.label }}</option>
        </select>
      </label>
      <p v-if="draft.kind === 'my_business'" class="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
        Cada persona elige entre sus propios emprendimientos aprobados, así que necesita iniciar sesión. Si lo marcas
        obligatorio, solo las dueñas podrán inscribirse.
      </p>
      <p v-else-if="draft.kind === 'business' || draft.kind === 'category'" class="text-xs text-muted">
        Las opciones salen solas del sistema; no hay que escribirlas.
      </p>
      <label v-if="needsOptions" class="block text-sm">
        <span class="font-medium text-ink">Opciones (una por línea)</span>
        <textarea v-model="draft.optionsText" class="input mt-1 !rounded-2xl" rows="3" placeholder="Cali&#10;Palmira" />
      </label>
      <label class="block text-sm">
        <span class="font-medium text-ink">Texto de ayuda (opcional)</span>
        <input v-model="draft.help_text" class="input mt-1" maxlength="300" />
      </label>
      <label class="flex items-center gap-2 text-sm"><input v-model="draft.required" type="checkbox" /> Obligatorio</label>
      <div class="flex gap-2">
        <button class="btn-primary" :disabled="saving">{{ saving ? "Guardando…" : "Guardar campo" }}</button>
        <button type="button" class="btn-ghost" @click="showForm = false">Cancelar</button>
      </div>
    </form>
  </div>
</template>
