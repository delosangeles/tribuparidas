<script setup lang="ts">
import { eventMemoriesService } from "~/services/events.service";
import type { EventMemoriesPage, EventPhoto } from "~/types";

const route = useRoute();
const authStore = useAuthStore();
const slug = String(route.params.slug);

const page = ref<EventMemoriesPage | null>(null);
const loading = ref(true);
const loadError = ref("");
const isPrivate = ref(false);

const text = ref("");
const files = ref<File[]>([]);
const inputKey = ref(0);
const preparing = ref(false);
const sending = ref(false);
const error = ref("");
const sent = ref("");
const opened = ref<EventPhoto | null>(null);
const liking = ref(false);

async function toggleLike() {
  if (!page.value) return;
  if (!authStore.isAuthenticated) return navigateTo({ path: "/login", query: { redirect: route.fullPath } });
  liking.value = true;
  error.value = "";
  try {
    Object.assign(page.value, (await eventMemoriesService.like(slug, !page.value.liked)).data);
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    liking.value = false;
  }
}

async function load() {
  try {
    page.value = (await eventMemoriesService.get(slug)).data;
  } catch (err: any) {
    isPrivate.value = err?.response?.status === 403;
    loadError.value = err?.response?.status === 404 ? "Esta página todavía no está disponible." : useErrorMessage(err);
  } finally {
    loading.value = false;
  }
}
onMounted(load);

async function pick(change: Event) {
  const picked = Array.from((change.target as HTMLInputElement).files ?? []);
  error.value = "";
  files.value = [];
  if (picked.length > (page.value?.max_photos ?? 6)) {
    error.value = `Elige máximo ${page.value?.max_photos} fotos por envío.`;
    inputKey.value++;
    return;
  }
  preparing.value = true;
  try {
    files.value = await Promise.all(picked.map((file) => compressImage(file, 1400, 0.8)));
  } catch (err) {
    error.value = err instanceof Error ? err.message : "No pudimos leer las fotos.";
    inputKey.value++;
  } finally {
    preparing.value = false;
  }
}

async function send() {
  error.value = "";
  sent.value = "";
  if (!text.value.trim() && !files.value.length) {
    error.value = "Escribe tu reseña o agrega al menos una foto.";
    return;
  }
  sending.value = true;
  const data = new FormData();
  data.append("text", text.value.trim());
  for (const file of files.value) data.append("photos", file);
  try {
    sent.value = (await eventMemoriesService.send(slug, data)).data.detail;
    text.value = "";
    files.value = [];
    inputKey.value++;
    await load();
  } catch (err: any) {
    const body = err?.response?.data;
    error.value =
      err?.response?.status === 413
        ? "Las fotos pesan demasiado juntas. Envía menos cada vez."
        : body?.photos ? String([body.photos].flat()[0]) : body?.text ? String([body.text].flat()[0]) : useErrorMessage(err);
  } finally {
    sending.value = false;
  }
}

const day = (value: string) => new Date(`${value}T00:00:00`).toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" });
</script>

<template>
  <div class="mx-auto w-full max-w-3xl px-4 py-8">
    <NuxtLink to="/eventos" class="text-sm text-gold underline">Todos los recuerdos</NuxtLink>
    <LoadingSpinner v-if="loading" />
    <div v-else-if="loadError" class="card mt-4 p-6 text-center text-muted">
      <p>{{ loadError }}</p>
      <NuxtLink v-if="isPrivate && !authStore.isAuthenticated" :to="{ path: '/login', query: { redirect: route.fullPath } }" class="btn-primary mt-4">Iniciar sesión</NuxtLink>
    </div>

    <template v-else-if="page">
      <p v-if="page.preview" class="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
        Vista previa del equipo: esta página todavía no la ve el público.
      </p>
      <h1 class="mt-3 text-2xl font-bold text-ink">{{ page.event.name }}</h1>
      <p class="text-sm text-muted">{{ day(page.event.starts_on) }}<span v-if="page.event.location"> · {{ page.event.location }}</span></p>
      <div class="mt-3 flex flex-wrap items-center gap-3">
        <button type="button" class="btn-outline" :class="page.liked && '!border-gold !text-gold'" :aria-pressed="page.liked" :disabled="liking" @click="toggleLike">
          <AppIcon :name="page.liked ? 'heart-filled' : 'heart'" :size="16" :class="page.liked && 'fill-current'" />
          Me gusta · {{ page.likes_count }}
        </button>
        <span v-if="page.event.visibility === 'private'" class="badge bg-amber-50 text-amber-700">Privado · solo la tribu</span>
      </div>
      <p v-if="page.event.recap" class="mt-4 whitespace-pre-line leading-7 text-ink">{{ page.event.recap }}</p>

      <div v-if="page.photos.length" class="mt-6 grid grid-cols-2 gap-2 sm:grid-cols-3">
        <button v-for="photo in page.photos" :key="photo.id" type="button" @click="opened = photo">
          <img :src="photo.url" :alt="photo.caption || page.event.name" loading="lazy" class="aspect-square w-full rounded-lg object-cover" />
        </button>
      </div>

      <section class="mt-8">
        <h2 class="text-lg font-semibold text-ink">Así lo vivió la tribu</h2>
        <p v-if="!page.memories.length" class="mt-2 text-sm text-muted">Todavía no hay recuerdos publicados.</p>
        <article v-for="memory in page.memories" :key="memory.id" class="card mt-3 space-y-2 p-4">
          <p class="text-sm font-medium text-ink">{{ memory.author }}</p>
          <p v-if="memory.text" class="whitespace-pre-line text-sm text-ink">{{ memory.text }}</p>
          <div v-if="memory.photos.length" class="grid grid-cols-3 gap-2">
            <button v-for="photo in memory.photos" :key="photo.id" type="button" @click="opened = photo">
              <img :src="photo.url" :alt="`Foto de ${memory.author}`" loading="lazy" class="aspect-square w-full rounded-lg object-cover" />
            </button>
          </div>
        </article>
      </section>

      <section class="card mt-8 p-5">
        <h2 class="font-semibold text-ink">Comparte tu recuerdo</h2>
        <p v-if="!authStore.isAuthenticated" class="mt-2 text-sm text-muted">
          <NuxtLink :to="{ path: '/login', query: { redirect: route.fullPath } }" class="text-gold underline">Inicia sesión</NuxtLink>
          para escribir tu reseña y subir fotos.
        </p>
        <p v-else-if="!page.can_submit" class="mt-2 text-sm text-muted">Podrás compartirlo cuando el evento se haya realizado.</p>
        <form v-else class="mt-3 space-y-3" @submit.prevent="send">
          <label class="block text-sm">
            <span class="text-muted">¿Cómo lo viviste?</span>
            <textarea v-model="text" class="input mt-1 !rounded-2xl" rows="4" maxlength="2000" />
          </label>
          <label class="block text-sm">
            <span class="text-muted">Fotos (máximo {{ page.max_photos }})</span>
            <input :key="inputKey" type="file" multiple accept="image/*,.heic,.heif" class="mt-1 block w-full text-sm" @change="pick" />
          </label>
          <p class="text-xs text-muted">Se publica con tu nombre e inicial del apellido, cuando el equipo lo apruebe. Comparte solo fotos que puedas publicar.</p>
          <p v-if="page.my_pending" class="text-xs text-amber-700">Tienes {{ page.my_pending }} envío(s) esperando revisión.</p>
          <p v-if="sent" class="text-sm text-emerald-600" role="status">{{ sent }}</p>
          <p v-if="error" class="text-sm text-rose-500" role="alert">{{ error }}</p>
          <button class="btn-primary w-full justify-center" :disabled="sending || preparing">
            {{ preparing ? "Preparando fotos…" : sending ? "Enviando…" : "Enviar" }}
          </button>
        </form>
      </section>
    </template>

    <Teleport to="body">
      <div v-if="opened" class="fixed inset-0 z-50 flex flex-col items-center justify-center gap-3 bg-ink/90 p-4" role="dialog" aria-modal="true" @click="opened = null">
        <img :src="opened.url" :alt="opened.caption || 'Foto del evento'" class="max-h-[80vh] max-w-full rounded-lg object-contain" />
        <p v-if="opened.caption" class="text-sm text-white">{{ opened.caption }}</p>
        <button type="button" class="btn-primary">Cerrar</button>
      </div>
    </Teleport>
  </div>
</template>
