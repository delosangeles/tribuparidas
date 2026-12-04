<script setup lang="ts">
import type { AdminEvent, AdminEventPayload, EventKind, WhatsappTemplateKey } from "~/types";

const props = defineProps<{ initial: AdminEvent | null; loading: boolean; submitLabel: string; readonly?: boolean }>();
const emit = defineEmits<{ (e: "submit", payload: AdminEventPayload): void }>();

const TEMPLATES: { key: WhatsappTemplateKey; label: string; needsFee?: boolean }[] = [
  { key: "received", label: "Inscripción recibida" },
  { key: "approved", label: "Inscripción aprobada" },
  { key: "missing_proof", label: "Falta el comprobante de pago", needsFee: true },
  { key: "rejected", label: "Inscripción rechazada" },
];

const form = reactive({
  name: "",
  kind: "festival" as EventKind,
  short_label: "",
  starts_on: "",
  ends_on: "",
  location: "",
  description: "",
  registration_open: false,
  has_fee: false,
  fee_amount: "" as number | "",
  payment_info: "",
  templates: { received: "", approved: "", missing_proof: "", rejected: "" } as Record<WhatsappTemplateKey, string>,
});

watch(
  () => props.initial,
  (event) => {
    form.name = event?.name ?? "";
    form.kind = event?.kind ?? "festival";
    form.short_label = event?.short_label ?? "";
    form.starts_on = event?.starts_on ?? "";
    form.ends_on = event?.ends_on ?? "";
    form.location = event?.location ?? "";
    form.description = event?.description ?? "";
    form.registration_open = event?.registration_open ?? false;
    form.has_fee = event?.has_fee ?? false;
    form.fee_amount = event?.fee_amount ?? "";
    form.payment_info = event?.payment_info ?? "";
    for (const { key } of TEMPLATES) form.templates[key] = event?.whatsapp_templates?.[key] ?? "";
  },
  { immediate: true }
);

function submit() {
  emit("submit", {
    name: form.name.trim(),
    kind: form.kind,
    short_label: form.short_label.trim(),
    starts_on: form.starts_on,
    ends_on: form.ends_on || null,
    location: form.location.trim(),
    description: form.description.trim(),
    registration_open: form.registration_open,
    has_fee: form.has_fee,
    fee_amount: form.has_fee && form.fee_amount !== "" ? Number(form.fee_amount) : null,
    payment_info: form.has_fee ? form.payment_info.trim() : "",
    whatsapp_templates: Object.fromEntries(
      TEMPLATES.map(({ key }) => [key, form.templates[key].trim()]).filter(([, text]) => text)
    ),
  });
}
</script>

<template>
  <form class="space-y-4" @submit.prevent="submit">
   <fieldset :disabled="readonly" class="space-y-4">
    <div class="grid gap-4 sm:grid-cols-2">
      <label class="block text-sm sm:col-span-2">
        <span class="font-medium text-ink">Nombre del evento</span>
        <input v-model="form.name" class="input mt-1" required maxlength="150" />
      </label>
      <label class="block text-sm">
        <span class="font-medium text-ink">Tipo</span>
        <select v-model="form.kind" class="input mt-1">
          <option value="festival">Festival</option>
          <option value="taller">Taller</option>
          <option value="otro">Otro</option>
        </select>
      </label>
      <label class="block text-sm">
        <span class="font-medium text-ink">Etiqueta corta</span>
        <input v-model="form.short_label" class="input mt-1" maxlength="30" placeholder="Ej. Fest" />
      </label>
      <label class="block text-sm">
        <span class="font-medium text-ink">Fecha de inicio</span>
        <input v-model="form.starts_on" type="date" class="input mt-1" required />
      </label>
      <label class="block text-sm">
        <span class="font-medium text-ink">Fecha final (opcional)</span>
        <input v-model="form.ends_on" type="date" class="input mt-1" :min="form.starts_on" />
      </label>
      <label class="block text-sm sm:col-span-2">
        <span class="font-medium text-ink">Lugar</span>
        <input v-model="form.location" class="input mt-1" maxlength="200" />
      </label>
      <label class="block text-sm sm:col-span-2">
        <span class="font-medium text-ink">Descripción</span>
        <textarea v-model="form.description" class="input mt-1 !rounded-2xl" rows="3" />
      </label>
    </div>

    <div class="rounded-xl2 border border-line p-4">
      <label class="flex items-center gap-2 text-sm font-medium text-ink">
        <input v-model="form.registration_open" type="checkbox" />
        Inscripciones abiertas
      </label>
      <p class="mt-1 text-xs text-muted">Si está apagado, el formulario público no recibe inscripciones.</p>

      <label class="mt-4 flex items-center gap-2 text-sm font-medium text-ink">
        <input v-model="form.has_fee" type="checkbox" />
        El evento tiene cuota
      </label>
      <p class="mt-1 text-xs text-muted">
        Con cuota, el formulario muestra el campo para subir el comprobante de pago (se puede subir después).
      </p>

      <div v-if="form.has_fee" class="mt-3 grid gap-4 sm:grid-cols-2">
        <label class="block text-sm">
          <span class="font-medium text-ink">Valor de la cuota (COP)</span>
          <input v-model="form.fee_amount" type="number" min="0" class="input mt-1" />
        </label>
        <label class="block text-sm sm:col-span-2">
          <span class="font-medium text-ink">Datos para pagar</span>
          <textarea v-model="form.payment_info" class="input mt-1 !rounded-2xl" rows="2" placeholder="Banco, Nequi, titular…" />
        </label>
      </div>
    </div>

    <details class="rounded-xl2 border border-line p-4">
      <summary class="cursor-pointer text-sm font-medium text-ink">Mensajes de WhatsApp (opcional)</summary>
      <p class="mt-2 text-xs text-muted">
        Déjalos vacíos para usar el mensaje predeterminado. Puedes usar
        <code>{nombre}</code>, <code>{evento}</code> y <code>{enlace}</code>.
      </p>
      <label
        v-for="tpl in TEMPLATES.filter((t) => !t.needsFee || form.has_fee)"
        :key="tpl.key"
        class="mt-3 block text-sm"
      >
        <span class="font-medium text-ink">{{ tpl.label }}</span>
        <textarea v-model="form.templates[tpl.key]" class="input mt-1 !rounded-2xl" rows="2" />
      </label>
    </details>

    <button v-if="!readonly" class="btn-primary" :disabled="loading">{{ loading ? "Guardando…" : submitLabel }}</button>
   </fieldset>
    <p v-if="readonly" class="text-xs text-muted">Solo puedes ver los datos de este evento.</p>
  </form>
</template>
