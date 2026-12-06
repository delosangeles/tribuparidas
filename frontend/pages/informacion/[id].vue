<script setup lang="ts">
import { infoService } from "~/services/informacion.service";
import type { InfoCategory, InfoPost } from "~/types";
import { INFO_STATUS, expiryLabel, infoWhatsappUrl, safeLink } from "~/utils/informacion";
import { trackUsage } from "~/utils/usage";

definePageMeta({ middleware: "informacion" });

const route = useRoute();
const id = Number(route.params.id);
const post = ref<InfoPost | null>(null);
const categories = ref<InfoCategory[]>([]);
const notFound = ref(false);
const error = ref("");
const editing = ref(false);
const saving = ref(false);
const formError = ref("");
const current = ref(0);

try {
  post.value = (await infoService.get(id)).data;
} catch (err: any) {
  if (err?.response?.status === 404) notFound.value = true;
  else error.value = useErrorMessage(err);
}
useHead({ meta: [{ name: "robots", content: "noindex" }] });

const whatsapp = computed(() => (post.value ? infoWhatsappUrl(post.value.contact_whatsapp, post.value.title) : ""));
const link = computed(() => (post.value ? safeLink(post.value.link) : ""));

async function startEdit() {
  if (!categories.value.length) categories.value = (await infoService.categories()).data;
  editing.value = true;
}

async function save(data: FormData) {
  if (!post.value) return;
  saving.value = true;
  formError.value = "";
  try {
    post.value = (await infoService.update(post.value.id, data)).data;
    current.value = 0;
    editing.value = false;
  } catch (err) {
    formError.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}

async function remove() {
  if (!post.value || !window.confirm("¿Eliminar esta publicación?")) return;
  try {
    await infoService.remove(post.value.id);
    await navigateTo("/informacion");
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}
</script>

<template>
  <div class="mx-auto max-w-3xl space-y-5 px-4 py-8 sm:px-6">
    <NuxtLink to="/informacion" class="inline-flex items-center gap-1 text-sm text-muted hover:text-gold">
      <AppIcon name="arrow" :size="14" class="rotate-180" /> Volver a información de interés
    </NuxtLink>

    <EmptyState v-if="notFound" icon="newspaper" title="No encontramos esta publicación" description="Pudo vencer o haber sido retirada." />
    <p v-else-if="error" class="rounded-xl2 bg-rose-50 px-4 py-3 text-sm text-rose-600">{{ error }}</p>

    <InfoPostForm
      v-else-if="post && editing"
      :post="post"
      :categories="categories"
      :busy="saving"
      :error="formError"
      submit-label="Guardar cambios"
      notice="Al guardar, el equipo vuelve a revisarla antes de mostrarla."
      @submit="save"
      @cancel="editing = false"
    />

    <article v-else-if="post" class="space-y-5">
      <div v-if="post.is_mine && post.status !== 'published'" class="rounded-xl2 px-4 py-3 text-sm" :class="INFO_STATUS[post.status].cls" role="status">
        <template v-if="post.status === 'pending'">Tu publicación está por revisar: todavía no la ve la tribu.</template>
        <template v-else>El equipo no la publicó: {{ post.review_note }}. Puedes corregirla y enviarla de nuevo.</template>
      </div>

      <header class="space-y-2">
        <p class="text-xs font-semibold uppercase tracking-wide text-muted">{{ post.category_name }}</p>
        <h1 class="font-display text-3xl text-ink">{{ post.title }}</h1>
        <p class="flex flex-wrap gap-x-4 text-sm text-gold-dark">
          <span v-if="post.price_text" class="font-semibold">{{ post.price_text }}</span>
          <span v-if="post.location">{{ post.location }}</span>
          <span v-if="post.expires_on" :class="post.is_expired && 'text-rose-500'">{{ expiryLabel(post.expires_on, post.is_expired) }}</span>
        </p>
      </header>

      <div v-if="post.images.length" class="space-y-2">
        <img :src="post.images[current]?.image" :alt="post.title" class="max-h-[28rem] w-full rounded-xl2 border border-line object-contain" />
        <div v-if="post.images.length > 1" class="flex flex-wrap gap-2">
          <button v-for="(image, i) in post.images" :key="image.id" type="button" :aria-label="`Ver foto ${i + 1}`" class="overflow-hidden rounded-xl2 border-2" :class="i === current ? 'border-gold' : 'border-transparent'" @click="current = i">
            <img :src="image.image" alt="" class="h-16 w-16 object-cover" />
          </button>
        </div>
      </div>

      <p class="whitespace-pre-line text-ink">{{ post.description }}</p>

      <div v-if="whatsapp || link || post.contact_name" class="card space-y-3 p-4">
        <p class="font-semibold text-ink">Contacto</p>
        <p v-if="post.contact_name" class="text-sm text-ink">{{ post.contact_name }}<template v-if="post.contact_whatsapp"> · {{ post.contact_whatsapp }}</template></p>
        <div class="flex flex-wrap gap-2">
          <a v-if="whatsapp" :href="whatsapp" target="_blank" rel="noopener noreferrer" class="btn-primary" @click="trackUsage('informacion', 'whatsapp', post.id)"><AppIcon name="whatsapp" :size="16" /> Escribir por WhatsApp</a>
          <a v-if="link" :href="link" target="_blank" rel="noopener noreferrer nofollow" class="btn-outline" @click="trackUsage('informacion', 'link', post.id)"><AppIcon name="globe" :size="16" /> Abrir enlace</a>
        </div>
      </div>

      <p class="text-xs text-muted">Publicado por {{ post.author_name }}. Esta información la comparte la tribu: confírmala antes de decidir.</p>

      <div v-if="post.is_mine" class="flex flex-wrap gap-2">
        <button class="btn-outline" @click="startEdit">Editar</button>
        <button class="btn-outline !text-rose-500" @click="remove">Eliminar</button>
      </div>
    </article>
  </div>
</template>
