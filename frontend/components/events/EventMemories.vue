<script setup lang="ts">
import { eventGalleryService, eventsService } from "~/services/events.service";
import type { AdminEvent, AdminEventMemory, AdminEventPhoto } from "~/types";

const props = defineProps<{ event: AdminEvent; canEdit?: boolean; canApprove?: boolean; canDelete?: boolean }>();
const emit = defineEmits<{ (e: "changed"): void }>();

const show = ref(props.event.show_memories);
const visibility = ref(props.event.memories_visibility);
const recap = ref(props.event.recap);
const photos = ref<AdminEventPhoto[]>([]);
const memories = ref<AdminEventMemory[]>([]);
const page = ref(1);
const hasMore = ref(false);
const error = ref("");
const saved = ref(false);
const saving = ref(false);
const progress = ref("");

const STATUS = {
  pending: { label: "Por revisar", cls: "bg-amber-50 text-amber-700" },
  approved: { label: "Publicada", cls: "bg-emerald-50 text-emerald-600" },
  rejected: { label: "Rechazada", cls: "bg-rose-50 text-rose-600" },
};

async function loadMemories(reset = true) {
  if (reset) page.value = 1;
  const { data } = await eventGalleryService.memories(props.event.id, page.value);
  memories.value = reset ? data.results : [...memories.value, ...data.results];
  hasMore.value = Boolean(data.next);
}
async function load() {
  try {
    photos.value = (await eventGalleryService.photos(props.event.id)).data;
    await loadMemories();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}
load();

async function save() {
  saving.value = true;
  saved.value = false;
  error.value = "";
  try {
    await eventsService.update(props.event.id, { show_memories: show.value, memories_visibility: visibility.value, recap: recap.value.trim() });
    saved.value = true;
    emit("changed");
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}

async function upload(change: Event) {
  const input = change.target as HTMLInputElement;
  const picked = Array.from(input.files ?? []);
  error.value = "";
  const failed: string[] = [];
  for (const [index, file] of picked.entries()) {
    progress.value = `Subiendo ${index + 1} de ${picked.length}…`;
    try {
      photos.value.push((await eventGalleryService.upload(props.event.id, await compressImage(file))).data);
    } catch (err) {
      failed.push(`${file.name}: ${err instanceof Error && !("response" in err) ? err.message : useErrorMessage(err)}`);
    }
  }
  progress.value = "";
  input.value = "";
  if (failed.length) error.value = `No se pudieron subir: ${failed.join(" · ")}`;
}

async function run(task: () => Promise<unknown>) {
  error.value = "";
  try {
    await task();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

const saveCaption = (photo: AdminEventPhoto) => run(() => eventGalleryService.caption(photo.id, photo.caption));

function removePhoto(photo: AdminEventPhoto) {
  if (!window.confirm("¿Eliminar esta foto de la galería?")) return;
  run(async () => {
    await eventGalleryService.removePhoto(photo.id);
    photos.value = photos.value.filter((p) => p.id !== photo.id);
  });
}

const review = (memory: AdminEventMemory, action: "approve" | "reject") =>
  run(async () => {
    Object.assign(memory, (await eventGalleryService.review(memory.id, action)).data);
    emit("changed");
  });

function removeMemory(memory: AdminEventMemory) {
  if (!window.confirm(`¿Eliminar el recuerdo de ${memory.author} y sus fotos?`)) return;
  run(async () => {
    await eventGalleryService.removeMemory(memory.id);
    memories.value = memories.value.filter((m) => m.id !== memory.id);
    emit("changed");
  });
}

const more = () => run(async () => {
  page.value += 1;
  await loadMemories(false);
});
</script>

<template>
  <div class="space-y-6">
    <p v-if="error" class="text-sm text-rose-500" role="alert">{{ error }}</p>

    <section class="space-y-3">
      <label class="flex items-center gap-2 text-sm font-medium text-ink">
        <input v-model="show" type="checkbox" :disabled="!canEdit" /> Mostrar en «Recuerdos»
      </label>
      <p class="text-xs text-muted">
        Se publica cuando el evento ya pasó y el módulo de Eventos está lanzado.
        <NuxtLink :to="`/eventos/${event.slug}/recuerdos`" class="text-gold underline">Ver la página</NuxtLink>
      </p>
      <label class="block text-sm">
        <span class="font-medium text-ink">¿Quién puede verlo?</span>
        <select v-model="visibility" class="input mt-1 sm:max-w-sm" :disabled="!canEdit">
          <option value="private">Privado: solo la tribu (usuarias aprobadas con sesión)</option>
          <option value="public">Público: cualquier visitante</option>
        </select>
      </label>
      <label class="block text-sm">
        <span class="font-medium text-ink">Reseña del evento</span>
        <textarea v-model="recap" class="input mt-1 !rounded-2xl" rows="6" :disabled="!canEdit" placeholder="Cuenta cómo se vivió…" />
      </label>
      <div v-if="canEdit" class="flex items-center gap-3">
        <button type="button" class="btn-primary" :disabled="saving" @click="save">{{ saving ? "Guardando…" : "Guardar reseña" }}</button>
        <span v-if="saved" class="text-sm text-emerald-600" role="status">Guardado</span>
      </div>
    </section>

    <section>
      <p class="font-semibold text-ink">Galería del equipo ({{ photos.length }})</p>
      <label v-if="canEdit" class="mt-2 block text-sm">
        <span class="text-muted">Agregar fotos (puedes elegir varias)</span>
        <input type="file" multiple accept="image/*,.heic,.heif" class="mt-1 block w-full text-sm" :disabled="Boolean(progress)" @change="upload" />
      </label>
      <p v-if="progress" class="mt-1 text-sm text-muted" role="status">{{ progress }}</p>
      <div class="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-3">
        <figure v-for="photo in photos" :key="photo.id" class="space-y-1">
          <img :src="photo.image" :alt="photo.caption || 'Foto del evento'" loading="lazy" class="aspect-square w-full rounded-lg object-cover" />
          <template v-if="canEdit">
            <input v-model="photo.caption" class="input !py-1 text-xs" maxlength="200" placeholder="Pie de foto" @change="saveCaption(photo)" />
            <button type="button" class="btn-ghost !px-2 !py-1 text-xs !text-rose-500" @click="removePhoto(photo)">Eliminar</button>
          </template>
          <figcaption v-else class="text-xs text-muted">{{ photo.caption }}</figcaption>
        </figure>
      </div>
    </section>

    <section>
      <p class="font-semibold text-ink">Recuerdos enviados por usuarias</p>
      <div class="mt-2 divide-y divide-line rounded-xl2 border border-line bg-white">
        <article v-for="memory in memories" :key="memory.id" class="space-y-2 px-4 py-3 text-sm">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <p class="font-medium text-ink">{{ memory.author }}</p>
            <span class="rounded-full px-2.5 py-1 text-xs font-medium" :class="STATUS[memory.status].cls">{{ STATUS[memory.status].label }}</span>
          </div>
          <p v-if="memory.text" class="whitespace-pre-line text-ink">{{ memory.text }}</p>
          <div v-if="memory.photos.length" class="flex flex-wrap gap-2">
            <a v-for="photo in memory.photos" :key="photo.id" :href="photo.url" target="_blank" rel="noopener noreferrer">
              <img :src="photo.url" alt="Foto enviada" loading="lazy" class="h-20 w-20 rounded-lg object-cover" />
            </a>
          </div>
          <div class="flex flex-wrap gap-2">
            <template v-if="canApprove">
              <button type="button" class="btn-outline !px-2 !py-1 text-xs !text-emerald-600" :disabled="memory.status === 'approved'" @click="review(memory, 'approve')">Publicar</button>
              <button type="button" class="btn-outline !px-2 !py-1 text-xs !text-rose-500" :disabled="memory.status === 'rejected'" @click="review(memory, 'reject')">Rechazar</button>
            </template>
            <button v-if="canDelete" type="button" class="btn-ghost !px-2 !py-1 text-xs !text-rose-500" @click="removeMemory(memory)">Eliminar</button>
          </div>
        </article>
        <p v-if="!memories.length" class="py-6 text-center text-sm text-muted">Todavía nadie ha enviado recuerdos.</p>
      </div>
      <button v-if="hasMore" type="button" class="btn-outline mt-3" @click="more">Ver más</button>
    </section>
  </div>
</template>
