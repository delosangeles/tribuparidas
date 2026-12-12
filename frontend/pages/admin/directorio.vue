<script setup lang="ts">
import { directorioAdminService } from "~/services/directorio.service";
import type { BulkResult, ContactCategory, ContactPayload, ContactStatus, DirectoryContact } from "~/types";
import { parseContacts } from "~/utils/sharedContact";

definePageMeta({ layout: "admin", middleware: "admin", module: "directorio" });

const authStore = useAuthStore();
const can = (action: "add" | "approve" | "edit" | "delete") => authStore.can("directorio", action);

const STATUS = {
  pending: { label: "Por revisar", cls: "bg-amber-50 text-amber-700" },
  published: { label: "Publicado", cls: "bg-emerald-50 text-emerald-600" },
  rejected: { label: "Rechazado", cls: "bg-rose-50 text-rose-600" },
} as const;

const tab = ref<"contacts" | "bulk" | "categories">("contacts");
const contacts = ref<DirectoryContact[]>([]);
const categories = ref<ContactCategory[]>([]);
const summary = ref<Record<ContactStatus, number>>({ pending: 0, published: 0, rejected: 0 });
const statusFilter = ref<ContactStatus | "">("pending");
const categoryFilter = ref("");
const search = ref("");
const page = ref(1);
const hasNext = ref(false);
const hasPrevious = ref(false);
const loading = ref(false);
const error = ref("");

const form = ref<"new" | DirectoryContact | null>(null);
const saving = ref(false);
const formError = ref("");

let request = 0;
async function load() {
  const current = ++request;
  loading.value = true;
  error.value = "";
  try {
    const [list, counts] = await Promise.all([
      directorioAdminService.list({ status: statusFilter.value, category: categoryFilter.value, q: search.value.trim(), page: page.value }),
      directorioAdminService.summary(),
    ]);
    if (current !== request) return;
    contacts.value = list.data.results;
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
  categories.value = (await directorioAdminService.categories.list()).data;
}
try {
  await loadCategories();
} catch (err) {
  error.value = useErrorMessage(err);
}
await load();
if (!contacts.value.length && !summary.value.pending) statusFilter.value = "published";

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
const approve = (c: DirectoryContact) => run(() => directorioAdminService.approve(c.id));
function reject(c: DirectoryContact) {
  const note = window.prompt("¿Por qué no se publica? Quien lo envió verá este mensaje.")?.trim();
  if (note) run(() => directorioAdminService.reject(c.id, note));
}
function remove(c: DirectoryContact) {
  if (window.confirm(`¿Eliminar a ${c.name}? No se puede deshacer.`)) run(() => directorioAdminService.remove(c.id));
}

async function save(payload: ContactPayload) {
  saving.value = true;
  formError.value = "";
  try {
    if (form.value === "new") await directorioAdminService.create(payload);
    else if (form.value) await directorioAdminService.update(form.value.id, payload);
    form.value = null;
    await Promise.all([load(), loadCategories()]);
  } catch (err) {
    formError.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}

// ---- cargar una lista pegada (de un chat de WhatsApp, por ejemplo)
const pasted = ref("");
const bulkCategory = ref<number | "">("");
const bulkCity = ref("");
const bulkResult = ref<BulkResult | null>(null);
const bulkBusy = ref(false);
const parsed = computed(() => parseContacts(pasted.value));
const bulkRows = ref<{ name: string; phone: string; service: string; use: boolean }[]>([]);
watch(parsed, (list) => {
  bulkRows.value = list.map((c) => ({ name: c.name, phone: c.phone, service: "", use: Boolean(c.name) }));
  // El resultado de la carga anterior se queda a la vista hasta que se pegue algo nuevo.
  if (list.length) bulkResult.value = null;
});
const selected = computed(() => bulkRows.value.filter((r) => r.use && r.name.trim()));

async function sendBulk() {
  if (!bulkCategory.value || !selected.value.length) return;
  bulkBusy.value = true;
  error.value = "";
  try {
    bulkResult.value = (
      await directorioAdminService.bulk({
        category: bulkCategory.value,
        city: bulkCity.value,
        contacts: selected.value.map(({ name, phone, service }) => ({ name, phone, service })),
      })
    ).data;
    pasted.value = "";
    await Promise.all([load(), loadCategories()]);
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    bulkBusy.value = false;
  }
}

// ---- categorías
const newCategory = reactive({ name: "", order: 0 });
const catError = ref("");
async function addCategory() {
  catError.value = "";
  try {
    await directorioAdminService.categories.create({ name: newCategory.name, order: Number(newCategory.order) || 0 });
    Object.assign(newCategory, { name: "", order: 0 });
    await loadCategories();
  } catch (err) {
    catError.value = useErrorMessage(err);
  }
}
async function patchCategory(c: ContactCategory, payload: Partial<ContactCategory>) {
  catError.value = "";
  try {
    await directorioAdminService.categories.update(c.id, payload);
  } catch (err) {
    catError.value = useErrorMessage(err);
  }
  await loadCategories();
}
async function removeCategory(c: ContactCategory) {
  if (!window.confirm(`¿Eliminar la categoría «${c.name}»?`)) return;
  catError.value = "";
  try {
    await directorioAdminService.categories.remove(c.id);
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
        <h1 class="text-2xl font-bold text-ink">Directorio de contactos</h1>
        <p class="mt-1 text-sm text-muted">
          Domiciliarios, alquiler de sillas y mesas, motocarros y más. Las usuarias envían contactos y tú los apruebas; los verán en
          <NuxtLink to="/directorio-contactos" class="text-gold underline">el directorio</NuxtLink>.
        </p>
      </div>
      <button v-if="can('add') && tab === 'contacts' && !form" class="btn-primary" @click="form = 'new'; formError = ''"><AppIcon name="plus" :size="16" /> Agregar contacto</button>
    </div>

    <div class="mt-4 flex flex-wrap gap-2 border-b border-line pb-3">
      <button class="btn-outline" :class="tab === 'contacts' && '!border-gold !text-gold'" @click="tab = 'contacts'">Contactos</button>
      <button v-if="can('add')" class="btn-outline" :class="tab === 'bulk' && '!border-gold !text-gold'" @click="tab = 'bulk'">Cargar una lista</button>
      <button v-if="can('edit')" class="btn-outline" :class="tab === 'categories' && '!border-gold !text-gold'" @click="tab = 'categories'">Categorías</button>
    </div>

    <p v-if="error" class="mt-4 text-sm text-rose-500">{{ error }}</p>

    <div v-if="tab === 'contacts'" class="mt-5">
      <ContactForm
        v-if="form"
        :key="form === 'new' ? 'new' : form.id"
        :contact="form === 'new' ? null : form"
        :categories="categories"
        :busy="saving"
        :error="formError"
        :submit-label="form === 'new' ? 'Agregar' : 'Guardar cambios'"
        @submit="save"
        @cancel="form = null"
      />
      <template v-else>
        <div class="flex flex-wrap gap-2">
          <button
            v-for="(label, key) in { pending: 'Por revisar', published: 'Publicados', rejected: 'Rechazados' }"
            :key="key"
            class="btn-outline !px-3 !py-1 text-xs"
            :class="statusFilter === key && '!border-gold !text-gold'"
            @click="statusFilter = key"
          >
            {{ label }} ({{ summary[key] }})
          </button>
          <button class="btn-outline !px-3 !py-1 text-xs" :class="statusFilter === '' && '!border-gold !text-gold'" @click="statusFilter = ''">Todos</button>
        </div>
        <div class="mt-3 grid gap-2 sm:grid-cols-2">
          <input v-model="search" type="search" class="field" placeholder="Buscar nombre, servicio o teléfono…" aria-label="Buscar" />
          <select v-model="categoryFilter" class="field" aria-label="Categoría">
            <option value="">Todas las categorías</option>
            <option v-for="c in categories" :key="c.id" :value="c.slug">{{ c.name }}</option>
          </select>
        </div>

        <LoadingSpinner v-if="loading" />
        <div v-else class="mt-4 divide-y divide-line rounded-xl2 border border-line bg-white">
          <div v-for="c in contacts" :key="c.id" class="space-y-2 px-4 py-3">
            <div class="flex flex-wrap items-start gap-3">
              <div class="min-w-0 flex-1 basis-56">
                <p class="font-medium text-ink">{{ c.name }} <span class="text-sm font-normal text-muted">· {{ c.phone }}</span></p>
                <p class="text-xs text-muted">{{ c.category_name }}<template v-if="c.city"> · {{ c.city }}</template> · por {{ c.added_by_name }} · {{ c.recommendations_count }} recomendaciones</p>
              </div>
              <span class="rounded-full px-2.5 py-1 text-xs font-medium" :class="STATUS[c.status].cls">{{ STATUS[c.status].label }}</span>
            </div>
            <p v-if="c.service" class="text-sm text-ink">{{ c.service }}</p>
            <p v-if="c.notes" class="text-sm text-muted">{{ c.notes }}</p>
            <p v-if="c.review_note" class="text-xs text-rose-500">Motivo del rechazo: {{ c.review_note }}</p>
            <div class="flex flex-wrap gap-2">
              <button v-if="c.status !== 'published' && can('approve')" class="btn-outline !px-2 !py-1 text-xs !text-emerald-600" @click="approve(c)">Aprobar</button>
              <button v-if="c.status === 'pending' && can('approve')" class="btn-outline !px-2 !py-1 text-xs !text-rose-500" @click="reject(c)">Rechazar</button>
              <button v-if="c.status === 'published' && can('approve')" class="btn-ghost !px-2 !py-1 text-xs" @click="reject(c)">Retirar</button>
              <button v-if="can('edit')" class="btn-outline !px-2 !py-1 text-xs" @click="form = c; formError = ''">Editar</button>
              <button v-if="can('delete')" class="btn-ghost !px-2 !py-1 text-xs !text-rose-500" @click="remove(c)">Eliminar</button>
            </div>
          </div>
          <p v-if="!contacts.length" class="py-8 text-center text-sm text-muted">No hay contactos con este filtro.</p>
        </div>
        <Pagination v-if="hasNext || hasPrevious" :page="page" :has-next="hasNext" :has-previous="hasPrevious" @update:page="(n: number) => { page = n; load(); }" />
      </template>
    </div>

    <div v-else-if="tab === 'bulk'" class="mt-5 space-y-4">
      <p class="max-w-2xl text-sm text-muted">
        Pega varios contactos tal como están en WhatsApp (un nombre y su teléfono por cada uno, o un chat exportado). Revisa la lista y se cargan de una vez, ya publicados.
        Los números que ya están o no parecen un teléfono se saltan y te los mostramos.
      </p>
      <textarea v-model="pasted" rows="6" class="field" placeholder="Juan Pérez&#10;+57 300 123 4567&#10;&#10;Sillas Doña Rosa 311 222 3344" aria-label="Contactos pegados" />
      <div v-if="bulkRows.length" class="space-y-3">
        <div class="grid gap-2 sm:grid-cols-2">
          <select v-model="bulkCategory" class="field" aria-label="Categoría para todos">
            <option value="" disabled>Categoría para todos</option>
            <option v-for="c in categories.filter((x) => x.is_active)" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
          <input v-model="bulkCity" class="field" placeholder="Ciudad o zona (opcional, para todos)" maxlength="100" aria-label="Ciudad para todos" />
        </div>
        <div class="divide-y divide-line rounded-xl2 border border-line bg-white">
          <div v-for="(row, i) in bulkRows" :key="i" class="flex flex-wrap items-center gap-2 px-3 py-2">
            <input v-model="row.use" type="checkbox" class="h-4 w-4 rounded border-line" :aria-label="`Cargar ${row.name || 'contacto'}`" />
            <input v-model="row.name" class="field min-w-0 flex-1 basis-40 !py-1.5" maxlength="120" placeholder="Nombre (falta)" aria-label="Nombre" />
            <span class="w-40 shrink-0 text-sm text-ink">{{ row.phone }}</span>
            <input v-model="row.service" class="field min-w-0 flex-1 basis-40 !py-1.5" maxlength="150" placeholder="Qué ofrece (opcional)" aria-label="Qué ofrece" />
          </div>
        </div>
        <button class="btn-primary" :disabled="bulkBusy || !bulkCategory || !selected.length" @click="sendBulk">
          {{ bulkBusy ? "Cargando..." : `Cargar ${selected.length} ${selected.length === 1 ? "contacto" : "contactos"}` }}
        </button>
      </div>
      <p v-else-if="pasted.trim()" class="text-sm text-muted">No encontramos teléfonos en ese texto.</p>
      <div v-if="bulkResult" class="rounded-xl2 bg-emerald-50 px-4 py-3 text-sm text-emerald-700" role="status">
        Se cargaron {{ bulkResult.created }} contactos.
        <ul v-if="bulkResult.skipped.length" class="mt-1 list-disc pl-5 text-amber-700">
          <li v-for="s in bulkResult.skipped" :key="s.name + s.reason">{{ s.name }}: {{ s.reason }}</li>
        </ul>
      </div>
    </div>

    <div v-else class="mt-5 space-y-4">
      <p class="max-w-2xl text-sm text-muted">Una categoría con contactos no se elimina: desactívala y deja de ofrecerse para agregar.</p>
      <p v-if="catError" class="text-sm text-rose-500">{{ catError }}</p>
      <div class="divide-y divide-line rounded-xl2 border border-line bg-white">
        <div v-for="c in categories" :key="c.id" class="flex flex-wrap items-center gap-2 px-4 py-3">
          <input class="field min-w-0 flex-1 basis-52" :value="c.name" maxlength="80" aria-label="Nombre" @change="patchCategory(c, { name: ($event.target as HTMLInputElement).value })" />
          <input class="field !w-20" type="number" min="0" :value="c.order" aria-label="Orden" @change="patchCategory(c, { order: Number(($event.target as HTMLInputElement).value) })" />
          <label class="flex items-center gap-1 text-sm text-ink"><input type="checkbox" :checked="c.is_active" class="h-4 w-4 rounded border-line" @change="patchCategory(c, { is_active: ($event.target as HTMLInputElement).checked })" /> Activa</label>
          <span class="text-xs text-muted">{{ c.contacts_count }} contactos</span>
          <button v-if="can('delete')" class="btn-ghost !px-2 !py-1 text-xs !text-rose-500" @click="removeCategory(c)">Eliminar</button>
        </div>
      </div>
      <form v-if="can('add')" class="card flex flex-wrap items-end gap-2 p-4" @submit.prevent="addCategory">
        <label class="block min-w-0 flex-1 basis-56 text-sm font-medium text-ink">Nueva categoría
          <input v-model="newCategory.name" required maxlength="80" class="field mt-1" />
        </label>
        <button class="btn-primary">Agregar</button>
      </form>
    </div>
  </div>
</template>
