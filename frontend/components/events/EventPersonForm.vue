<script setup lang="ts">
import type { EventField, TeamPersonPayload } from "~/types";

/** Agregar o corregir una persona a mano (sin pasar por el formulario público). */
const props = defineProps<{
  fields: EventField[];
  initial?: { name: string; whatsapp: string; answers: Record<string, unknown> } | null;
  saving?: boolean;
  submitLabel: string;
}>();
const emit = defineEmits<{ (e: "submit", payload: TeamPersonPayload): void; (e: "cancel"): void }>();

const KINDS = ["yes_no", "choice", "number", "text"];
const editable = computed(() => props.fields.filter((f) => f.is_active && KINDS.includes(f.kind)));

const name = ref(props.initial?.name ?? "");
const whatsapp = ref(props.initial?.whatsapp ?? "");
const answers = reactive<Record<string, unknown>>({});
for (const f of editable.value) answers[String(f.id)] = props.initial?.answers?.[String(f.id)] ?? "";

function submit() {
  const clean: Record<string, unknown> = {};
  for (const f of editable.value) {
    const value = answers[String(f.id)];
    clean[String(f.id)] = value === "" || value === null ? null : f.kind === "number" ? Number(value) : value;
  }
  emit("submit", { name: name.value.trim(), whatsapp: whatsapp.value.trim(), answers: clean });
}
</script>

<template>
  <form class="grid gap-3 rounded-xl2 border border-gold/50 p-3 sm:grid-cols-2" @submit.prevent="submit">
    <label class="text-sm">
      <span class="text-muted">Nombre</span>
      <input v-model="name" required maxlength="200" class="input mt-1 w-full" />
    </label>
    <label class="text-sm">
      <span class="text-muted">WhatsApp (opcional)</span>
      <input v-model="whatsapp" inputmode="tel" class="input mt-1 w-full" placeholder="300 123 4567" />
    </label>
    <label v-for="f in editable" :key="f.id" class="text-sm">
      <span class="text-muted">{{ f.label }}</span>
      <select v-if="f.kind === 'choice'" v-model="answers[String(f.id)]" class="input mt-1 w-full">
        <option value="">—</option>
        <option v-for="o in f.options" :key="o" :value="o">{{ o }}</option>
      </select>
      <select v-else-if="f.kind === 'yes_no'" v-model="answers[String(f.id)]" class="input mt-1 w-full">
        <option value="">—</option>
        <option :value="true">Sí</option>
        <option :value="false">No</option>
      </select>
      <input v-else-if="f.kind === 'number'" v-model="answers[String(f.id)]" type="number" min="0" class="input mt-1 w-full" />
      <input v-else v-model="answers[String(f.id)]" maxlength="300" class="input mt-1 w-full" />
    </label>
    <div class="flex gap-2 sm:col-span-2">
      <button class="btn-primary !px-3 !py-1 text-xs" :disabled="saving">{{ saving ? "Guardando…" : submitLabel }}</button>
      <button type="button" class="btn-outline !px-3 !py-1 text-xs" @click="emit('cancel')">Cancelar</button>
    </div>
  </form>
</template>
