<script setup lang="ts">
import type { InfoCategory, InfoPost } from "~/types";
import { compressImage } from "~/utils/compressImage";

const MAX_IMAGES = 5;
const props = defineProps<{ post: InfoPost | null; categories: InfoCategory[]; busy: boolean; error: string; submitLabel: string; notice?: string }>();
const emit = defineEmits<{ (e: "submit", data: FormData): void; (e: "cancel"): void }>();

const form = reactive({
  category: props.post?.category ?? ("" as number | ""),
  title: props.post?.title ?? "",
  description: props.post?.description ?? "",
  location: props.post?.location ?? "",
  price_text: props.post?.price_text ?? "",
  contact_name: props.post?.contact_name ?? "",
  contact_whatsapp: props.post?.contact_whatsapp ?? "",
  link: props.post?.link ?? "",
  expires_on: props.post?.expires_on ?? "",
});
const existing = ref([...(props.post?.images ?? [])]);
const removed = ref<number[]>([]);
const added = ref<{ file: File; url: string }[]>([]);
const imageError = ref("");
const processing = ref(false);

const room = computed(() => MAX_IMAGES - existing.value.length - added.value.length);
const today = new Date().toLocaleDateString("en-CA", { timeZone: "America/Bogota" });
// En edición la categoría actual puede estar desactivada: se sigue mostrando.
const options = computed(() => props.categories.filter((c) => c.is_active || c.id === props.post?.category));

async function pick(event: Event) {
  const input = event.target as HTMLInputElement;
  const files = Array.from(input.files ?? []).slice(0, Math.max(room.value, 0));
  input.value = "";
  imageError.value = "";
  processing.value = true;
  try {
    for (const file of files) {
      const compressed = await compressImage(file); // HEIC → JPEG y reduce el peso
      added.value.push({ file: compressed, url: URL.createObjectURL(compressed) });
    }
  } catch (err) {
    imageError.value = err instanceof Error ? err.message : "No se pudo preparar la foto.";
  } finally {
    processing.value = false;
  }
}

function dropExisting(id: number) {
  existing.value = existing.value.filter((i) => i.id !== id);
  removed.value.push(id);
}
function dropAdded(index: number) {
  URL.revokeObjectURL(added.value[index].url);
  added.value.splice(index, 1);
}
onBeforeUnmount(() => added.value.forEach((i) => URL.revokeObjectURL(i.url)));

function submit() {
  const data = new FormData();
  for (const [key, value] of Object.entries(form)) data.append(key, String(value ?? ""));
  for (const id of removed.value) data.append("remove_images", String(id));
  for (const image of added.value) data.append("new_images", image.file);
  emit("submit", data);
}
</script>

<template>
  <form class="card space-y-4 p-5" @submit.prevent="submit">
    <p class="text-lg font-semibold text-ink">{{ post ? "Editar publicación" : "Nueva publicación" }}</p>
    <p v-if="notice" class="rounded-xl2 bg-gold-light/50 px-4 py-3 text-sm text-ink">{{ notice }}</p>

    <label class="block text-sm font-medium text-ink">¿De qué se trata?
      <select v-model="form.category" required class="field mt-1">
        <option value="" disabled>Elige una categoría</option>
        <option v-for="c in options" :key="c.id" :value="c.id">{{ c.name }}</option>
      </select>
    </label>
    <label class="block text-sm font-medium text-ink">Título
      <input v-model="form.title" required minlength="4" maxlength="150" class="field mt-1" placeholder="Ej. Apartamento de 2 alcobas en Chipichape" />
    </label>
    <label class="block text-sm font-medium text-ink">Descripción
      <textarea v-model="form.description" required maxlength="4000" rows="5" class="field mt-1" />
    </label>
    <div class="grid gap-3 sm:grid-cols-2">
      <label class="block text-sm font-medium text-ink">Ciudad o barrio (opcional)
        <input v-model="form.location" maxlength="120" class="field mt-1" />
      </label>
      <label class="block text-sm font-medium text-ink">Valor o salario (opcional)
        <input v-model="form.price_text" maxlength="80" class="field mt-1" placeholder="$1.200.000 al mes · A convenir · Gratis" />
      </label>
      <label class="block text-sm font-medium text-ink">Nombre de contacto (opcional)
        <input v-model="form.contact_name" maxlength="100" class="field mt-1" />
      </label>
      <label class="block text-sm font-medium text-ink">WhatsApp de contacto (opcional)
        <input v-model="form.contact_whatsapp" inputmode="tel" maxlength="30" class="field mt-1" placeholder="300 123 4567" />
      </label>
      <label class="block text-sm font-medium text-ink">Enlace (opcional)
        <input v-model="form.link" type="url" maxlength="200" class="field mt-1" placeholder="https://…" />
      </label>
      <label class="block text-sm font-medium text-ink">Se muestra hasta (opcional)
        <input v-model="form.expires_on" type="date" :min="today" class="field mt-1" />
      </label>
    </div>

    <div>
      <p class="text-sm font-medium text-ink">Fotos (hasta {{ MAX_IMAGES }})</p>
      <div class="mt-2 flex flex-wrap gap-2">
        <div v-for="image in existing" :key="image.id" class="relative">
          <img :src="image.image" alt="" class="h-20 w-20 rounded-xl2 object-cover" />
          <button type="button" class="absolute -right-1 -top-1 rounded-full bg-white p-1 shadow" aria-label="Quitar foto" @click="dropExisting(image.id)"><AppIcon name="x" :size="12" /></button>
        </div>
        <div v-for="(image, i) in added" :key="image.url" class="relative">
          <img :src="image.url" alt="" class="h-20 w-20 rounded-xl2 object-cover" />
          <button type="button" class="absolute -right-1 -top-1 rounded-full bg-white p-1 shadow" aria-label="Quitar foto" @click="dropAdded(i)"><AppIcon name="x" :size="12" /></button>
        </div>
        <label v-if="room > 0" class="flex h-20 w-20 cursor-pointer flex-col items-center justify-center gap-1 rounded-xl2 border border-dashed border-line text-xs text-muted hover:border-gold hover:text-gold">
          <AppIcon name="camera" :size="18" /> {{ processing ? "…" : "Añadir" }}
          <input type="file" multiple accept="image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif" class="sr-only" :disabled="processing" @change="pick" />
        </label>
      </div>
      <p v-if="imageError" class="mt-1 text-sm text-rose-500">{{ imageError }}</p>
    </div>

    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
    <div class="flex justify-end gap-2">
      <button type="button" class="btn-ghost" @click="emit('cancel')">Cancelar</button>
      <button class="btn-primary" :disabled="busy || processing">{{ busy ? "Guardando..." : submitLabel }}</button>
    </div>
  </form>
</template>
