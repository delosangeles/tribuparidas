<script setup lang="ts">
import { infoService } from "~/services/informacion.service";
import type { InfoCategory, InfoPost } from "~/types";

definePageMeta({ middleware: "informacion" });

const authStore = useAuthStore();
const { canContribute, askToJoin } = useCanContribute();
useHead({ meta: [{ name: "robots", content: "noindex" }] });
const view = ref<"all" | "mine">("all");
const category = ref("");
const search = ref("");
const page = ref(1);
const posts = ref<InfoPost[]>([]);
const categories = ref<InfoCategory[]>([]);
const hasNext = ref(false);
const hasPrevious = ref(false);
const loading = ref(false);
const error = ref("");
const message = ref("");

const showForm = ref(false);
const saving = ref(false);
const formError = ref("");
// El equipo publica directo; el resto queda por revisar.
const direct = computed(() => authStore.isAdmin || Boolean(authStore.moduleAccess?.informacion?.add));

let request = 0;
async function load() {
  const current = ++request;
  loading.value = true;
  error.value = "";
  try {
    const { data } =
      view.value === "mine"
        ? await infoService.mine(page.value)
        : await infoService.list({ category: category.value || undefined, q: search.value.trim() || undefined, page: page.value });
    if (current !== request) return;
    posts.value = data.results;
    hasNext.value = Boolean(data.next);
    hasPrevious.value = Boolean(data.previous);
  } catch (err) {
    if (current === request) error.value = useErrorMessage(err);
  } finally {
    if (current === request) loading.value = false;
  }
}

try {
  categories.value = (await infoService.categories()).data;
} catch (err) {
  error.value = useErrorMessage(err);
}
await load();

let timer: ReturnType<typeof setTimeout> | null = null;
watch(search, () => {
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => {
    page.value = 1;
    load();
  }, 300);
});
watch([category, view], () => {
  page.value = 1;
  load();
});

async function create(data: FormData) {
  saving.value = true;
  formError.value = "";
  try {
    const { data: post } = await infoService.create(data);
    showForm.value = false;
    message.value = post.status === "published" ? "Publicación creada." : "Recibimos tu publicación. El equipo la revisará y te avisaremos aquí si queda publicada.";
    view.value = post.status === "published" ? "all" : "mine";
    await load();
  } catch (err) {
    formError.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}
</script>

<template>
  <div class="mx-auto max-w-5xl px-4 py-8 sm:px-6">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 class="text-2xl font-bold text-ink">Información de interés</h1>
        <p class="mt-1 text-sm text-muted">Ofertas de trabajo, alquileres, colegios, programas para los peques y más, compartido por la tribu.</p>
      </div>
      <button v-if="!showForm" class="btn-primary" @click="canContribute ? ((showForm = true), (message = '')) : askToJoin()"><AppIcon name="plus" :size="16" /> Publicar</button>
    </div>

    <p v-if="message" class="mt-4 rounded-xl2 bg-emerald-50 px-4 py-3 text-sm text-emerald-700" role="status">{{ message }}</p>

    <InfoPostForm
      v-if="showForm"
      class="mt-5"
      :post="null"
      :categories="categories"
      :busy="saving"
      :error="formError"
      submit-label="Publicar"
      :notice="direct ? '' : 'Antes de aparecer, el equipo revisa cada publicación. No compartas datos personales de otras personas.'"
      @submit="create"
      @cancel="showForm = false"
    />

    <template v-else>
      <div v-if="canContribute" class="mt-5 flex gap-2">
        <button class="btn-outline" :class="view === 'all' && '!border-gold !text-gold'" @click="view = 'all'">Todas</button>
        <button class="btn-outline" :class="view === 'mine' && '!border-gold !text-gold'" @click="view = 'mine'">Mis publicaciones</button>
      </div>

      <div v-if="view === 'all'" class="mt-4 space-y-3">
        <input v-model="search" type="search" class="field" placeholder="Buscar por palabra, ciudad o barrio…" aria-label="Buscar" />
        <div class="flex flex-wrap gap-2">
          <button class="btn-outline !px-3 !py-1 text-xs" :class="!category && '!border-gold !text-gold'" @click="category = ''">Todas</button>
          <button v-for="c in categories" :key="c.id" class="btn-outline !px-3 !py-1 text-xs" :class="category === c.slug && '!border-gold !text-gold'" :title="c.description" @click="category = c.slug">
            {{ c.name }} <span class="ml-1 opacity-70">({{ c.posts_count }})</span>
          </button>
        </div>
      </div>

      <p v-if="error" class="mt-4 text-sm text-rose-500">{{ error }}</p>
      <LoadingSpinner v-if="loading" />
      <template v-else>
        <div v-if="posts.length" class="mt-5 grid gap-3">
          <InfoCard v-for="p in posts" :key="p.id" :post="p" :show-status="view === 'mine'" />
        </div>
        <EmptyState
          v-else
          icon="newspaper"
          :title="view === 'mine' ? 'Todavía no has publicado nada' : 'No hay publicaciones con ese filtro'"
          :description="view === 'mine' ? 'Toca «Publicar» para compartir algo con la tribu.' : 'Prueba otra categoría o publica tú la primera.'"
          class="mt-6"
        />
        <Pagination v-if="hasNext || hasPrevious" :page="page" :has-next="hasNext" :has-previous="hasPrevious" @update:page="(n: number) => { page = n; load(); }" />
      </template>
    </template>
  </div>
</template>
