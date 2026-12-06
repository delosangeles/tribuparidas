<script setup lang="ts">
import { infoAdminService } from "~/services/informacion.service";
import type { InfoCategory, InfoPost, InfoStatus } from "~/types";
import { INFO_STATUS, expiryLabel } from "~/utils/informacion";

definePageMeta({ layout: "admin", middleware: "admin", module: "informacion" });

const authStore = useAuthStore();
const can = (action: "add" | "approve" | "edit" | "delete") => authStore.can("informacion", action);

const tab = ref<"posts" | "categories">("posts");
const posts = ref<InfoPost[]>([]);
const categories = ref<InfoCategory[]>([]);
const summary = ref<Record<InfoStatus, number>>({ pending: 0, published: 0, rejected: 0 });
const statusFilter = ref<InfoStatus | "">("pending");
const categoryFilter = ref("");
const search = ref("");
const page = ref(1);
const hasNext = ref(false);
const hasPrevious = ref(false);
const loading = ref(false);
const error = ref("");

const form = ref<"new" | InfoPost | null>(null);
const saving = ref(false);
const formError = ref("");

let request = 0;
async function load() {
  const current = ++request;
  loading.value = true;
  error.value = "";
  try {
    const [list, counts] = await Promise.all([
      infoAdminService.list({ status: statusFilter.value, category: categoryFilter.value || undefined, q: search.value.trim() || undefined, page: page.value }),
      infoAdminService.summary(),
    ]);
    if (current !== request) return;
    posts.value = list.data.results;
    hasNext.value = Boolean(list.data.next);
    hasPrevious.value = Boolean(list.data.previous);
    summary.value = counts.data;
  } catch (err) {
    if (current === request) error.value = useErrorMessage(err);
  } finally {
    if (current === request) loading.value = false;
  }
}
async function loadCategories() {
  categories.value = (await infoAdminService.categories.list()).data;
}
try {
  await loadCategories();
} catch (err) {
  error.value = useErrorMessage(err);
}
// Si no hay nada por revisar, se abre en «Publicadas».
await load();
if (!posts.value.length && !summary.value.pending) {
  statusFilter.value = "published";
}
let timer: ReturnType<typeof setTimeout> | null = null;
watch([statusFilter, categoryFilter], () => {
  page.value = 1;
  load();
});
watch(search, () => {
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => {
    page.value = 1;
    load();
  }, 300);
});

async function run(task: () => Promise<unknown>) {
  error.value = "";
  try {
    await task();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
  await load();
}

const approve = (post: InfoPost) => run(() => infoAdminService.approve(post.id));
function reject(post: InfoPost) {
  const note = window.prompt("¿Por qué no se publica? La persona verá este mensaje.")?.trim();
  if (note) run(() => infoAdminService.reject(post.id, note));
}
function remove(post: InfoPost) {
  if (window.confirm(`¿Eliminar «${post.title}»? No se puede deshacer.`)) run(() => infoAdminService.remove(post.id));
}

async function save(data: FormData) {
  saving.value = true;
  formError.value = "";
  try {
    if (form.value === "new") await infoAdminService.create(data);
    else if (form.value) await infoAdminService.update(form.value.id, data);
    form.value = null;
    await Promise.all([load(), loadCategories()]);
  } catch (err) {
    formError.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}

// ---- categorías
const newCategory = reactive({ name: "", description: "", order: 0 });
const catError = ref("");
async function addCategory() {
  catError.value = "";
  try {
    await infoAdminService.categories.create({ ...newCategory, order: Number(newCategory.order) || 0 });
    Object.assign(newCategory, { name: "", description: "", order: 0 });
    await loadCategories();
  } catch (err) {
    catError.value = useErrorMessage(err);
  }
}
async function patchCategory(category: InfoCategory, payload: Partial<InfoCategory>) {
  catError.value = "";
  try {
    await infoAdminService.categories.update(category.id, payload);
  } catch (err) {
    catError.value = useErrorMessage(err);
  }
  await loadCategories();
}
async function removeCategory(category: InfoCategory) {
  if (!window.confirm(`¿Eliminar la categoría «${category.name}»?`)) return;
  catError.value = "";
  try {
    await infoAdminService.categories.remove(category.id);
  } catch (err) {
    catError.value = useErrorMessage(err);
  }
  await loadCategories();
}
</script>

<template>
  <div>
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 class="text-2xl font-bold text-ink">Información de interés</h1>
        <p class="mt-1 text-sm text-muted">
          Ofertas de trabajo, alquileres, colegios y más. Las usuarias envían publicaciones y tú las apruebas; las verán en
          <NuxtLink to="/informacion" class="text-gold underline">la sección</NuxtLink>.
        </p>
      </div>
      <button v-if="can('add') && tab === 'posts' && !form" class="btn-primary" @click="form = 'new'; formError = ''"><AppIcon name="plus" :size="16" /> Nueva publicación</button>
    </div>

    <div class="mt-4 flex flex-wrap gap-2 border-b border-line pb-3">
      <button class="btn-outline" :class="tab === 'posts' && '!border-gold !text-gold'" @click="tab = 'posts'">Publicaciones</button>
      <button v-if="can('edit')" class="btn-outline" :class="tab === 'categories' && '!border-gold !text-gold'" @click="tab = 'categories'">Categorías</button>
    </div>

    <p v-if="error" class="mt-4 text-sm text-rose-500">{{ error }}</p>

    <div v-if="tab === 'posts'" class="mt-5">
      <InfoPostForm
        v-if="form"
        :key="form === 'new' ? 'new' : form.id"
        :post="form === 'new' ? null : form"
        :categories="categories"
        :busy="saving"
        :error="formError"
        :submit-label="form === 'new' ? 'Publicar' : 'Guardar cambios'"
        @submit="save"
        @cancel="form = null"
      />
      <template v-else>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="(label, key) in { pending: 'Por revisar', published: 'Publicadas', rejected: 'Rechazadas' }"
            :key="key"
            class="btn-outline !px-3 !py-1 text-xs"
            :class="statusFilter === key && '!border-gold !text-gold'"
            @click="statusFilter = key"
          >
            {{ label }} ({{ summary[key] }})
          </button>
          <button class="btn-outline !px-3 !py-1 text-xs" :class="statusFilter === '' && '!border-gold !text-gold'" @click="statusFilter = ''">Todas</button>
        </div>
        <div class="mt-3 grid gap-2 sm:grid-cols-2">
          <input v-model="search" type="search" class="field" placeholder="Buscar…" aria-label="Buscar" />
          <select v-model="categoryFilter" class="field" aria-label="Categoría">
            <option value="">Todas las categorías</option>
            <option v-for="c in categories" :key="c.id" :value="c.slug">{{ c.name }}</option>
          </select>
        </div>

        <LoadingSpinner v-if="loading" />
        <div v-else class="mt-4 divide-y divide-line rounded-xl2 border border-line bg-white">
          <div v-for="post in posts" :key="post.id" class="space-y-2 px-4 py-3">
            <div class="flex flex-wrap items-start gap-3">
              <div class="min-w-0 flex-1 basis-56">
                <p class="font-medium text-ink">{{ post.title }}</p>
                <p class="text-xs text-muted">
                  {{ post.category_name }} · por {{ post.author_name }} · {{ new Date(post.created_at).toLocaleDateString("es-CO") }}
                  <template v-if="post.expires_on"> · {{ expiryLabel(post.expires_on, post.is_expired) }}</template>
                </p>
              </div>
              <span class="rounded-full px-2.5 py-1 text-xs font-medium" :class="INFO_STATUS[post.status].cls">{{ INFO_STATUS[post.status].label }}</span>
            </div>
            <p class="text-sm text-muted line-clamp-2">{{ post.description }}</p>
            <p v-if="post.review_note" class="text-xs text-rose-500">Motivo del rechazo: {{ post.review_note }}</p>
            <div class="flex flex-wrap gap-2">
              <NuxtLink :to="`/informacion/${post.id}`" class="btn-ghost !px-2 !py-1 text-xs">Ver</NuxtLink>
              <button v-if="post.status !== 'published' && can('approve')" class="btn-outline !px-2 !py-1 text-xs !text-emerald-600" @click="approve(post)">Aprobar</button>
              <button v-if="post.status === 'pending' && can('approve')" class="btn-outline !px-2 !py-1 text-xs !text-rose-500" @click="reject(post)">Rechazar</button>
              <button v-if="post.status === 'published' && can('approve')" class="btn-ghost !px-2 !py-1 text-xs" @click="reject(post)">Retirar</button>
              <button v-if="can('edit')" class="btn-outline !px-2 !py-1 text-xs" @click="form = post; formError = ''">Editar</button>
              <button v-if="can('delete')" class="btn-ghost !px-2 !py-1 text-xs !text-rose-500" @click="remove(post)">Eliminar</button>
            </div>
          </div>
          <p v-if="!posts.length" class="py-8 text-center text-sm text-muted">No hay publicaciones con este filtro.</p>
        </div>
        <Pagination v-if="hasNext || hasPrevious" :page="page" :has-next="hasNext" :has-previous="hasPrevious" @update:page="(n: number) => { page = n; load(); }" />
      </template>
    </div>

    <div v-else class="mt-5 space-y-4">
      <p class="max-w-2xl text-sm text-muted">Una categoría con publicaciones no se elimina: desactívala y deja de ofrecerse para publicar.</p>
      <p v-if="catError" class="text-sm text-rose-500">{{ catError }}</p>
      <div class="divide-y divide-line rounded-xl2 border border-line bg-white">
        <div v-for="c in categories" :key="c.id" class="flex flex-wrap items-center gap-2 px-4 py-3">
          <input class="field !w-52" :value="c.name" maxlength="80" aria-label="Nombre" @change="patchCategory(c, { name: ($event.target as HTMLInputElement).value })" />
          <input class="field min-w-0 flex-1 basis-48" :value="c.description" maxlength="200" aria-label="Descripción" placeholder="Descripción" @change="patchCategory(c, { description: ($event.target as HTMLInputElement).value })" />
          <input class="field !w-20" type="number" min="0" :value="c.order" aria-label="Orden" @change="patchCategory(c, { order: Number(($event.target as HTMLInputElement).value) })" />
          <label class="flex items-center gap-1 text-sm text-ink"><input type="checkbox" :checked="c.is_active" class="h-4 w-4 rounded border-line" @change="patchCategory(c, { is_active: ($event.target as HTMLInputElement).checked })" /> Activa</label>
          <span class="text-xs text-muted">{{ c.posts_count }} publicaciones</span>
          <button v-if="can('delete')" class="btn-ghost !px-2 !py-1 text-xs !text-rose-500" @click="removeCategory(c)">Eliminar</button>
        </div>
      </div>
      <form v-if="can('add')" class="card flex flex-wrap items-end gap-2 p-4" @submit.prevent="addCategory">
        <label class="block text-sm font-medium text-ink">Nueva categoría
          <input v-model="newCategory.name" required maxlength="80" class="field mt-1 !w-56" />
        </label>
        <label class="block min-w-0 flex-1 basis-48 text-sm font-medium text-ink">Descripción
          <input v-model="newCategory.description" maxlength="200" class="field mt-1" />
        </label>
        <button class="btn-primary">Agregar</button>
      </form>
    </div>
  </div>
</template>
