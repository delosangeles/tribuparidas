<script setup lang="ts">
import { directorioService } from "~/services/directorio.service";
import type { ContactPayload, DirectoryContact, DirectoryFacets, DirectorySearch } from "~/types";

definePageMeta({ middleware: "directorio" });

const route = useRoute();
const router = useRouter();
const authStore = useAuthStore();
const { canContribute, askToJoin } = useCanContribute();
useHead({ meta: [{ name: "robots", content: "noindex" }] });

const SIZES = [12, 24, 48];
const ORDERS: Record<NonNullable<DirectorySearch["orden"]>, string> = { recomendados: "Más recomendados", nombre: "Nombre (A–Z)", reciente: "Más recientes" };
const one = (value: unknown) => (Array.isArray(value) ? String(value[0] ?? "") : String(value ?? ""));

// Lo que se busca vive en la dirección: se puede compartir, volver atrás y recargar sin perderlo.
const view = ref<"all" | "mine">("all");
const q = ref(one(route.query.q));
const category = ref(one(route.query.category));
const city = ref(one(route.query.city));
const orden = ref((one(route.query.orden) || "recomendados") as NonNullable<DirectorySearch["orden"]>);
const pageSize = ref(SIZES.includes(Number(route.query.size)) ? Number(route.query.size) : 24);
const page = ref(Math.max(1, Number(route.query.page) || 1));

const contacts = ref<DirectoryContact[]>([]);
const total = ref(0);
const hasNext = ref(false);
const hasPrevious = ref(false);
const facets = ref<DirectoryFacets>({ categories: [], cities: [], total: 0 });
const loading = ref(false);
const error = ref("");
const message = ref("");
const busyId = ref<number | null>(null);
const results = ref<HTMLElement | null>(null);

const form = ref<"new" | DirectoryContact | null>(null);
const saving = ref(false);
const formError = ref("");
const direct = computed(() => authStore.isAdmin || Boolean(authStore.moduleAccess?.directorio?.add));
const categories = ref<{ id: number; name: string; is_active: boolean }[]>([]);

function syncUrl() {
  const query: Record<string, string> = {};
  if (q.value.trim()) query.q = q.value.trim();
  if (category.value) query.category = category.value;
  if (city.value) query.city = city.value;
  if (orden.value !== "recomendados") query.orden = orden.value;
  if (pageSize.value !== 24) query.size = String(pageSize.value);
  if (page.value > 1) query.page = String(page.value);
  router.replace({ query });
}

let request = 0;
async function load() {
  const current = ++request;
  loading.value = true;
  error.value = "";
  try {
    if (view.value === "mine") {
      const { data } = await directorioService.mine(page.value);
      if (current !== request) return;
      pageState(data);
      return;
    }
    const [list, counts] = await Promise.all([
      directorioService.list({ q: q.value.trim(), category: category.value, city: city.value, orden: orden.value, page: page.value, page_size: pageSize.value }),
      directorioService.facets({ q: q.value.trim(), city: city.value }),
    ]);
    if (current !== request) return;
    pageState(list.data);
    facets.value = counts.data;
  } catch (err) {
    if (current === request) error.value = useErrorMessage(err);
  } finally {
    if (current === request) loading.value = false;
  }
}
function pageState(data: { results: DirectoryContact[]; count: number; next: string | null; previous: string | null }) {
  contacts.value = data.results;
  total.value = data.count;
  hasNext.value = Boolean(data.next);
  hasPrevious.value = Boolean(data.previous);
}

try {
  categories.value = (await directorioService.facets({})).data.categories.map((c) => ({ id: c.id, name: c.name, is_active: true }));
} catch (err) {
  error.value = useErrorMessage(err);
}
await load();

let timer: ReturnType<typeof setTimeout> | null = null;
watch(q, () => {
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => {
    page.value = 1;
    syncUrl();
    load();
  }, 300);
});
watch([category, city, orden, pageSize, view], () => {
  page.value = 1;
  syncUrl();
  load();
});

function goTo(n: number) {
  page.value = n;
  syncUrl();
  load().then(() => results.value?.scrollIntoView({ behavior: "smooth", block: "start" }));
}

const filtered = computed(() => Boolean(q.value.trim() || category.value || city.value));
function clearFilters() {
  q.value = "";
  category.value = "";
  city.value = "";
}

async function recommend(contact: DirectoryContact) {
  if (!canContribute.value) return askToJoin();
  busyId.value = contact.id;
  try {
    Object.assign(contact, (await directorioService.recommend(contact.id, !contact.recommended_by_me)).data);
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    busyId.value = null;
  }
}

async function save(payload: ContactPayload) {
  saving.value = true;
  formError.value = "";
  try {
    const editing = form.value !== "new" ? form.value : null;
    const { data } = editing ? await directorioService.update(editing.id, payload) : await directorioService.create(payload);
    form.value = null;
    message.value = data.status === "published" ? "Contacto agregado." : "Recibimos el contacto. El equipo lo revisará y aparecerá en el directorio cuando lo apruebe.";
    if (data.status !== "published") view.value = "mine";
    await load();
  } catch (err) {
    formError.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}

async function remove(contact: DirectoryContact) {
  if (!window.confirm(`¿Eliminar a ${contact.name} del directorio?`)) return;
  try {
    await directorioService.remove(contact.id);
    await load();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}
</script>

<template>
  <div class="mx-auto max-w-6xl px-4 py-8 sm:px-6">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 class="text-2xl font-bold text-ink">Directorio de contactos</h1>
        <p class="mt-1 text-sm text-muted">¿Conoces a alguien que haga domicilios, alquile sillas y mesas o tenga motocarro? Búscalo aquí o comparte tu contacto con la tribu.</p>
      </div>
      <button v-if="!form" class="btn-primary" @click="canContribute ? ((form = 'new'), (formError = ''), (message = '')) : askToJoin()"><AppIcon name="plus" :size="16" /> Agregar contacto</button>
    </div>

    <p v-if="message" class="mt-4 rounded-xl2 bg-emerald-50 px-4 py-3 text-sm text-emerald-700" role="status">{{ message }}</p>

    <ContactForm
      v-if="form"
      :key="form === 'new' ? 'new' : form.id"
      class="mt-5"
      :contact="form === 'new' ? null : form"
      :categories="categories"
      :busy="saving"
      :error="formError"
      :submit-label="form === 'new' ? 'Enviar contacto' : 'Guardar cambios'"
      :notice="direct ? '' : form === 'new' ? 'El equipo revisa cada contacto antes de publicarlo. Agrega solo a quien te atendió o conoces.' : 'Al guardar, el equipo vuelve a revisarlo.'"
      @submit="save"
      @cancel="form = null"
    />

    <template v-else>
      <div v-if="canContribute" class="mt-5 flex gap-2">
        <button class="btn-outline" :class="view === 'all' && '!border-gold !text-gold'" @click="view = 'all'">Directorio</button>
        <button class="btn-outline" :class="view === 'mine' && '!border-gold !text-gold'" @click="view = 'mine'">Mis contactos</button>
      </div>

      <div v-if="view === 'all'" class="mt-4 space-y-3">
        <div class="relative">
          <AppIcon name="search" :size="18" class="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-muted" />
          <input v-model="q" type="search" class="field !pl-11" placeholder="Busca: domicilio, sillas, motocarro Cali…" aria-label="Buscar en el directorio" autocomplete="off" />
        </div>

        <div class="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:px-0" role="group" aria-label="Categorías">
          <button class="btn-outline shrink-0 !px-3 !py-1 text-xs" :class="!category && '!border-gold !text-gold'" @click="category = ''">Todas ({{ facets.total }})</button>
          <button
            v-for="c in facets.categories"
            :key="c.id"
            class="btn-outline shrink-0 !px-3 !py-1 text-xs"
            :class="[category === c.slug && '!border-gold !text-gold', !c.contacts_count && category !== c.slug && 'opacity-50']"
            @click="category = c.slug"
          >
            {{ c.name }} ({{ c.contacts_count }})
          </button>
        </div>

        <div class="grid gap-2 sm:grid-cols-3">
          <select v-model="city" class="field" aria-label="Ciudad o zona">
            <option value="">Todas las ciudades</option>
            <option v-for="name in facets.cities" :key="name" :value="name">{{ name }}</option>
          </select>
          <select v-model="orden" class="field" aria-label="Ordenar por">
            <option v-for="(label, key) in ORDERS" :key="key" :value="key">{{ label }}</option>
          </select>
          <select v-model.number="pageSize" class="field" aria-label="Contactos por página">
            <option v-for="n in SIZES" :key="n" :value="n">{{ n }} por página</option>
          </select>
        </div>
      </div>

      <div ref="results" class="mt-5 scroll-mt-24">
        <div class="flex flex-wrap items-center justify-between gap-2 text-sm text-muted" aria-live="polite">
          <span v-if="!loading">{{ total }} {{ total === 1 ? "contacto" : "contactos" }}<template v-if="filtered && view === 'all'"> con esa búsqueda</template></span>
          <button v-if="filtered && view === 'all'" class="text-xs text-gold" @click="clearFilters">Quitar filtros</button>
        </div>

        <p v-if="error" class="mt-3 text-sm text-rose-500">{{ error }}</p>
        <LoadingSpinner v-if="loading" />
        <template v-else>
          <div v-if="contacts.length" class="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <ContactCard
              v-for="c in contacts"
              :key="c.id"
              :contact="c"
              :mode="view === 'mine' ? 'mine' : 'browse'"
              :busy="busyId === c.id"
              @recommend="recommend"
              @edit="form = $event; formError = ''; message = ''"
              @remove="remove"
            />
          </div>
          <EmptyState
            v-else
            icon="search"
            :title="view === 'mine' ? 'Todavía no has agregado contactos' : filtered ? 'No encontramos nada con esa búsqueda' : 'Aún no hay contactos'"
            :description="view === 'mine' ? 'Toca «Agregar contacto» para compartir uno con la tribu.' : 'Prueba con otra palabra o quita los filtros. ¿Conoces a alguien? Agrégalo con el botón de arriba.'"
            class="mt-6"
          />
          <Pagination v-if="hasNext || hasPrevious" :page="page" :has-next="hasNext" :has-previous="hasPrevious" @update:page="goTo" />
        </template>
      </div>
    </template>
  </div>
</template>
