<script setup lang="ts">
import { eventsService } from "~/services/events.service";
import type { EventField, FoundMember, TeamPersonPayload } from "~/types";

/** Agregar o corregir una persona a mano (sin pasar por el formulario público). */
const props = defineProps<{
  fields: EventField[];
  initial?: { name: string; whatsapp: string; linked?: boolean; answers: Record<string, unknown> } | null;
  /** Al agregar, la persona se busca entre las de la página (su nombre y WhatsApp vienen de ahí). */
  eventId?: number;
  saving?: boolean;
  submitLabel: string;
}>();
const emit = defineEmits<{ (e: "submit", payload: TeamPersonPayload): void; (e: "cancel"): void }>();

const KINDS = ["yes_no", "choice", "attendance", "number", "text"];
const editable = computed(() => props.fields.filter((f) => f.is_active && KINDS.includes(f.kind)));

const name = ref(props.initial?.name ?? "");
const whatsapp = ref(props.initial?.whatsapp ?? "");
// Agregar: se elige a alguien de la página; solo si no está se escribe a mano.
// Con cuenta en la página, nombre y WhatsApp vienen de la cuenta.
const linked = computed(() => !!props.initial?.linked);
const searchMode = computed(() => !props.initial && !!props.eventId);
const manual = ref(false);
const query = ref("");
const results = ref<FoundMember[]>([]);
const chosen = ref<FoundMember | null>(null);
const searchError = ref("");
let timer: ReturnType<typeof setTimeout> | null = null;

watch(query, (text) => {
  if (timer) clearTimeout(timer);
  results.value = [];
  if (text.trim().length < 2) return;
  timer = setTimeout(async () => {
    try {
      results.value = (await eventsService.findMembers(props.eventId!, text.trim())).data;
      searchError.value = "";
    } catch (err) {
      searchError.value = useErrorMessage(err);
    }
  }, 300);
});

function choose(member: FoundMember) {
  if (member.already) return;
  chosen.value = member;
  name.value = member.name;
  whatsapp.value = member.whatsapp;
  results.value = [];
  query.value = "";
}

function clearChoice() {
  chosen.value = null;
  name.value = whatsapp.value = "";
}

const answers = reactive<Record<string, unknown>>({});
for (const f of editable.value) answers[String(f.id)] = props.initial?.answers?.[String(f.id)] ?? "";

function submit() {
  const clean: Record<string, unknown> = {};
  for (const f of editable.value) {
    const value = answers[String(f.id)];
    clean[String(f.id)] = value === "" || value === null ? null : f.kind === "number" ? Number(value) : value;
  }
  emit("submit", { ...(chosen.value ? { user: chosen.value.id } : {}), name: name.value.trim(), whatsapp: whatsapp.value.trim(), answers: clean });
}
</script>

<template>
  <form class="grid gap-3 rounded-xl2 border border-gold/50 p-3 sm:grid-cols-2" @submit.prevent="submit">
    <template v-if="searchMode && !manual">
      <div v-if="chosen" class="flex flex-wrap items-center justify-between gap-2 rounded-xl2 bg-gold-light/40 px-3 py-2 text-sm sm:col-span-2">
        <span class="text-ink"><strong>{{ chosen.name }}</strong> <span class="text-muted">· {{ chosen.whatsapp || "sin WhatsApp" }}</span></span>
        <button type="button" class="text-xs text-gold" @click="clearChoice">Cambiar</button>
      </div>
      <div v-else class="text-sm sm:col-span-2">
        <span class="text-muted">Buscar en la página (nombre, correo o WhatsApp)</span>
        <input v-model="query" class="input mt-1 w-full" placeholder="Escribe al menos 2 letras" autocomplete="off" />
        <p v-if="searchError" class="mt-1 text-xs text-rose-500">{{ searchError }}</p>
        <ul v-if="results.length" class="mt-1 divide-y divide-line rounded-xl2 border border-line">
          <li v-for="m in results" :key="m.id">
            <button type="button" class="flex w-full justify-between gap-2 px-3 py-2 text-left hover:bg-gold-light/40 disabled:opacity-50" :disabled="m.already" @click="choose(m)">
              <span class="text-ink">{{ m.name }}</span>
              <span class="text-xs text-muted">{{ m.already ? "ya está inscrita" : m.whatsapp }}</span>
            </button>
          </li>
        </ul>
        <p v-else-if="query.trim().length >= 2" class="mt-1 text-xs text-muted">Nadie coincide.</p>
        <button type="button" class="mt-1 text-xs text-gold" @click="manual = true">¿No está en la página? Escribirla a mano</button>
      </div>
    </template>
    <template v-else>
      <label class="text-sm">
        <span class="text-muted">Nombre</span>
        <input v-model="name" required maxlength="200" class="input mt-1 w-full" :readonly="linked" :class="linked && 'bg-gray-50 text-muted'" />
      </label>
      <label class="text-sm">
        <span class="text-muted">WhatsApp{{ linked ? "" : " (opcional)" }}</span>
        <input v-model="whatsapp" inputmode="tel" class="input mt-1 w-full" placeholder="300 123 4567" :readonly="linked" :class="linked && 'bg-gray-50 text-muted'" />
      </label>
      <p v-if="linked" class="text-xs text-muted sm:col-span-2">Es una cuenta de la página: el nombre y el WhatsApp salen de su perfil y no se editan aquí.</p>
      <button v-if="searchMode" type="button" class="text-left text-xs text-gold sm:col-span-2" @click="manual = false">Mejor buscarla en la página</button>
    </template>
    <label v-for="f in editable" :key="f.id" class="text-sm">
      <span class="text-muted">{{ f.label }}</span>
      <select v-if="f.kind === 'choice' || f.kind === 'attendance'" v-model="answers[String(f.id)]" class="input mt-1 w-full">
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
      <button class="btn-primary !px-3 !py-1 text-xs" :disabled="saving || (searchMode && !manual && !chosen)">{{ saving ? "Guardando…" : submitLabel }}</button>
      <button type="button" class="btn-outline !px-3 !py-1 text-xs" @click="emit('cancel')">Cancelar</button>
    </div>
  </form>
</template>
