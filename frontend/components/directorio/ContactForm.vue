<script setup lang="ts">
import type { ContactCategory, ContactPayload, DirectoryContact } from "~/types";
import { parseContact } from "~/utils/sharedContact";

const props = defineProps<{ contact: DirectoryContact | null; categories: Pick<ContactCategory, "id" | "name" | "is_active">[]; busy: boolean; error: string; submitLabel: string; notice?: string }>();
const emit = defineEmits<{ (e: "submit", payload: ContactPayload): void; (e: "cancel"): void }>();

const form = reactive<ContactPayload>({
  name: props.contact?.name ?? "",
  phone: props.contact?.phone ?? "",
  category: props.contact?.category ?? "",
  service: props.contact?.service ?? "",
  city: props.contact?.city ?? "",
  notes: props.contact?.notes ?? "",
});
const pasted = ref("");
const pasteMessage = ref("");

// En edición la categoría actual puede estar desactivada: se sigue mostrando.
const options = computed(() => props.categories.filter((c) => c.is_active || c.id === props.contact?.category));

/** Rellena nombre y teléfono con lo que se pegó tal como llega por WhatsApp. */
function readPasted() {
  const found = parseContact(pasted.value);
  if (!found) {
    pasteMessage.value = "No encontramos un teléfono en ese texto. Escríbelo abajo.";
    return;
  }
  if (found.name) form.name = found.name;
  form.phone = found.phone;
  pasteMessage.value = `Listo: ${found.name || "sin nombre"} · ${found.phone}. Revisa que esté bien.`;
}
</script>

<template>
  <form class="card space-y-4 p-5" @submit.prevent="emit('submit', { ...form })">
    <p class="text-lg font-semibold text-ink">{{ contact ? "Editar contacto" : "Agregar un contacto" }}</p>
    <p v-if="notice" class="rounded-xl2 bg-gold-light/50 px-4 py-3 text-sm text-ink">{{ notice }}</p>

    <div v-if="!contact" class="space-y-2 rounded-xl2 border border-dashed border-line p-3">
      <label class="block text-sm font-medium text-ink">¿Te lo enviaron por WhatsApp? Pégalo aquí
        <textarea v-model="pasted" rows="3" class="field mt-1" placeholder="Juan Pérez&#10;+57 300 123 4567" @paste="$nextTick(readPasted)" />
      </label>
      <div class="flex flex-wrap items-center gap-3">
        <button type="button" class="btn-outline !px-3 !py-1 text-xs" :disabled="!pasted.trim()" @click="readPasted">Rellenar nombre y teléfono</button>
        <span v-if="pasteMessage" class="text-xs text-muted" role="status">{{ pasteMessage }}</span>
      </div>
    </div>

    <div class="grid gap-3 sm:grid-cols-2">
      <label class="block text-sm font-medium text-ink">Nombre
        <input v-model="form.name" required minlength="2" maxlength="120" class="field mt-1" />
      </label>
      <label class="block text-sm font-medium text-ink">Teléfono
        <input v-model="form.phone" required inputmode="tel" maxlength="30" class="field mt-1" placeholder="300 123 4567" />
      </label>
    </div>
    <label class="block text-sm font-medium text-ink">¿Qué tipo de servicio es?
      <select v-model="form.category" required class="field mt-1">
        <option value="" disabled>Elige una categoría</option>
        <option v-for="c in options" :key="c.id" :value="c.id">{{ c.name }}</option>
      </select>
    </label>
    <label class="block text-sm font-medium text-ink">¿Qué ofrece? (opcional)
      <input v-model="form.service" maxlength="150" class="field mt-1" placeholder="Ej. Domiciliario en moto, 24 horas" />
    </label>
    <label class="block text-sm font-medium text-ink">Ciudad o zona (opcional)
      <input v-model="form.city" maxlength="100" class="field mt-1" placeholder="Cali" />
    </label>
    <label class="block text-sm font-medium text-ink">Notas (opcional)
      <textarea v-model="form.notes" maxlength="500" rows="3" class="field mt-1" placeholder="Horario, precios, cómo te atendió…" />
    </label>

    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
    <div class="flex justify-end gap-2">
      <button type="button" class="btn-ghost" @click="emit('cancel')">Cancelar</button>
      <button class="btn-primary" :disabled="busy">{{ busy ? "Guardando..." : submitLabel }}</button>
    </div>
  </form>
</template>
