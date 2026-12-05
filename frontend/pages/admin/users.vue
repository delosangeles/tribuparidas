<script setup lang="ts">
import { portalService } from "~/services/portal.service";
import { userService } from "~/services/user.service";
import type { User, UserRole } from "~/types";

definePageMeta({ layout: "admin", middleware: "admin", module: "usuarios" });

const authStore = useAuthStore();

const ROLE_LABELS: Record<UserRole, string> = {
  user: "Usuario",
  admin: "Administrador",
  super_admin: "Super Admin",
};

const search = ref("");
type UserFilter = "" | "review" | "pending" | "active" | "unregistered" | "excel";
const statusFilter = ref<UserFilter>("");
const summary = ref({ all: 0, active: 0, pending_review: 0, pending_approval: 0, unregistered: 0, from_excel: 0 });
async function loadSummary() {
  const { data } = await userService.adminSummary();
  summary.value = data;
}
loadSummary();
const page = ref(1);
const loading = ref(false);
const users = ref<User[]>([]);
const pagination = ref<{ next: string | null; previous: string | null }>({ next: null, previous: null });

async function load() {
  loading.value = true;
  try {
    const { data } = await userService.adminList({
      search: search.value || undefined,
      // "Inactivos / por aprobar" = se registraron en la plataforma y esperan aprobación;
      // "Sin registrarse" = precargadas desde el Excel; "Datos del Excel" = cualquiera con datos del formulario.
      is_approved: statusFilter.value === "pending" ? false : statusFilter.value === "active" ? true : undefined,
      registration_status:
        statusFilter.value === "unregistered" ? "pending_registration" : statusFilter.value === "pending" ? "registered" : undefined,
      needs_review: statusFilter.value === "review" ? true : undefined,
      has_excel_data: statusFilter.value === "excel" ? true : undefined,
      page: page.value,
    });
    users.value = data.results;
    pagination.value = { next: data.next, previous: data.previous };
  } finally {
    loading.value = false;
  }
}
await load();

watch([search, statusFilter], () => {
  page.value = 1;
  load();
});

const USER_FILTERS: { key: UserFilter; label: string; count: keyof typeof summary.value; hint: string }[] = [
  { key: "", label: "Todos", count: "all", hint: "Todas las cuentas" },
  { key: "review", label: "Pendientes de revisar", count: "pending_review", hint: "Se registraron, ya usan la página y falta que confirmes que están en el grupo de WhatsApp" },
  { key: "pending", label: "Por aprobar", count: "pending_approval", hint: "Se registraron y esperan que confirmes que están en el grupo de WhatsApp" },
  { key: "active", label: "Aprobados", count: "active", hint: "Pertenecen al grupo de WhatsApp y ya usan la plataforma" },
  { key: "unregistered", label: "Sin registrarse", count: "unregistered", hint: "Vienen del Excel y aún no se registran" },
  { key: "excel", label: "Datos del Excel", count: "from_excel", hint: "Tienen datos del formulario de inscripción" },
];

function formatDay(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  return new Intl.DateTimeFormat("es-CO", { day: "numeric", month: "short", year: "numeric" }).format(new Date(y, m - 1, d));
}

// ---- Ficha de la usuaria (modal con pestañas) ----
const FICHA_TABS = [
  { key: "principal", label: "Datos principales" },
  { key: "ubicacion", label: "Ubicación" },
  { key: "festejos", label: "Festejos" },
  { key: "conocernos", label: "Cuéntanos de ti" },
];
const fichaTab = ref("principal");

// Las respuestas abiertas se muestran en solo lectura, todas (también las
// vacías, como "—", para que se vea qué falta).
const fichaAnswers = computed(() => {
  const profile = (editTarget.value?.member_profile || {}) as Record<string, unknown>;
  return PROFILE_QUESTION_GROUPS.map((group) => ({
    title: group.title,
    items: group.questions.map((q) => ({ label: q.label, long: q.long, value: String(profile[q.key] || "") })),
  }));
});
const answeredCount = computed(() => fichaAnswers.value.flatMap((g) => g.items).filter((item) => item.value).length);
const totalQuestions = PROFILE_QUESTION_GROUPS.reduce((total, group) => total + group.questions.length, 0);

function formatDateTime(iso: string) {
  return new Intl.DateTimeFormat("es-CO", { day: "numeric", month: "short", year: "numeric" }).format(new Date(iso));
}

function waLink(whatsapp: string) {
  return `https://wa.me/${whatsapp.replace(/\D/g, "")}`;
}

async function toggleActive(user: User) {
  const { data } = await userService.setApproved(user.id, !user.is_approved);
  user.is_approved = data.is_approved;
  user.is_active = data.is_active;
  user.needs_review = data.needs_review;
  loadSummary();
  if (statusFilter.value === "review") load();
}

// "Marcar revisada": confirma que la usuaria está bien y la saca de "Pendientes de revisar".
async function markReviewed(user: User) {
  const { data } = await userService.markReviewed(user.id);
  user.needs_review = data.needs_review;
  loadSummary();
  if (statusFilter.value === "review") load();
}

// Eliminar usuaria (con confirmación).
const deleteTarget = ref<User | null>(null);
const deleteLoading = ref(false);
const deleteError = ref("");

function askDelete(user: User) {
  deleteTarget.value = user;
  deleteError.value = "";
}

async function confirmDelete() {
  if (!deleteTarget.value) return;
  deleteLoading.value = true;
  deleteError.value = "";
  try {
    await userService.adminDelete(deleteTarget.value.id);
    users.value = users.value.filter((u) => u.id !== deleteTarget.value?.id);
    deleteTarget.value = null;
    loadSummary();
  } catch (err) {
    deleteError.value = useErrorMessage(err);
  } finally {
    deleteLoading.value = false;
  }
}

// Cuentas "solo portal": un admin las pasa a usuaria de la página (ven todo el sitio).
const convertLoading = ref<number | null>(null);
async function convertToMember(user: User) {
  convertLoading.value = user.id;
  try {
    const { data } = await portalService.adminConvertToMember(user.id);
    user.account_type = data.account_type;
  } finally {
    convertLoading.value = null;
  }
}

const roleActionLoading = ref<number | null>(null);
async function toggleRole(user: User) {
  roleActionLoading.value = user.id;
  try {
    const { data } = await userService.setRole(user.id, !user.is_staff);
    user.is_staff = data.is_staff;
    user.role = data.role;
  } finally {
    roleActionLoading.value = null;
  }
}

function changePage(next: number) {
  page.value = next;
  load();
}

const resetTarget = ref<User | null>(null);
const resetPassword = ref("");
const resetLoading = ref(false);
const copied = ref(false);

async function confirmResetPassword() {
  if (!resetTarget.value) return;
  resetLoading.value = true;
  try {
    const { data } = await userService.resetPassword(resetTarget.value.id);
    resetPassword.value = data.new_password;
  } finally {
    resetLoading.value = false;
  }
}

async function copyPassword() {
  await navigator.clipboard.writeText(resetPassword.value);
  copied.value = true;
}

function closeReset() {
  resetTarget.value = null;
  resetPassword.value = "";
  copied.value = false;
}

const showCreate = ref(false);
const createForm = reactive({ email: "", first_name: "", last_name: "", whatsapp: "", is_staff: false });
const createLoading = ref(false);
const createError = ref("");
const createdPassword = ref("");
const createdCopied = ref(false);

function openCreate() {
  createForm.email = "";
  createForm.first_name = "";
  createForm.last_name = "";
  createForm.whatsapp = "";
  createForm.is_staff = false;
  createError.value = "";
  createdPassword.value = "";
  createdCopied.value = false;
  showCreate.value = true;
}

async function submitCreate() {
  createLoading.value = true;
  createError.value = "";
  try {
    const { data } = await userService.adminCreate({ ...createForm });
    createdPassword.value = data.new_password;
    page.value = 1;
    await load();
  } catch (err) {
    createError.value = useErrorMessage(err);
  } finally {
    createLoading.value = false;
  }
}

async function copyCreatedPassword() {
  await navigator.clipboard.writeText(createdPassword.value);
  createdCopied.value = true;
}

function closeCreate() {
  showCreate.value = false;
}

const editTarget = ref<User | null>(null);
const editForm = reactive({ first_name: "", last_name: "", whatsapp: "", document_id: "" });
const editLocation = ref({ department: "", city: "", address: "" });
const editFestejos = ref(emptyFestejosForm());
const editLoading = ref(false);
const editError = ref("");

function openEdit(user: User) {
  editTarget.value = user;
  editForm.first_name = user.first_name;
  editForm.last_name = user.last_name;
  editForm.whatsapp = user.whatsapp;
  editForm.document_id = user.document_id || "";
  editLocation.value = { department: user.department || "", city: user.city || "", address: user.address || "" };
  editFestejos.value = festejosFormFromUser(user);
  fichaTab.value = "principal";
  editError.value = "";
}

async function submitEdit() {
  if (!editTarget.value) return;
  editLoading.value = true;
  editError.value = "";
  try {
    const { data } = await userService.adminUpdate(editTarget.value.id, {
      ...editForm,
      document_id: editForm.document_id.trim() || null,
      ...editLocation.value,
      ...festejosPayload(editFestejos.value),
    });
    Object.assign(editTarget.value, data);
    editTarget.value = null;
  } catch (err) {
    editError.value = useErrorMessage(err);
  } finally {
    editLoading.value = false;
  }
}

function closeEdit() {
  editTarget.value = null;
}
</script>

<template>
  <div>
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 class="text-2xl font-bold text-ink">Usuarios</h1>
        <p class="mt-1 text-sm text-muted">Quien se registra entra de una vez; aquí revisas que esté en el grupo de WhatsApp de la tribu.</p>
      </div>
      <div v-if="authStore.isSuperAdmin" class="flex flex-wrap gap-2">
        <NuxtLink to="/admin/duplicados" class="btn-outline">Cuentas repetidas</NuxtLink>
        <button class="btn-primary" @click="openCreate"><AppIcon name="users" :size="16" /> Crear usuario</button>
      </div>
    </div>

    <div class="mt-4 flex flex-wrap items-center gap-3">
      <div class="flex w-full items-center gap-2 rounded-full border border-line bg-white px-4 py-2.5 sm:w-auto sm:max-w-md sm:flex-1">
        <AppIcon name="search" :size="16" class="text-muted" />
        <input v-model="search" type="text" placeholder="Buscar por nombre, correo, cédula, teléfono o ciudad..." class="w-full border-none bg-transparent text-sm outline-none" />
      </div>
      <div class="flex flex-wrap gap-2">
        <button
          v-for="f in USER_FILTERS"
          :key="f.key"
          class="btn-outline"
          :class="statusFilter === f.key && '!border-gold !text-gold'"
          :title="f.hint"
          @click="statusFilter = f.key"
        >
          {{ f.label }} <span class="ml-1 text-xs opacity-70">({{ summary[f.count] }})</span>
        </button>
      </div>
    </div>

    <LoadingSpinner v-if="loading" />
    <div v-else class="mt-6 overflow-x-auto rounded-xl2 border border-line bg-white">
      <table class="w-full text-left text-sm">
        <thead class="border-b border-line text-xs uppercase text-muted">
          <tr>
            <th class="px-4 py-3">Usuario</th>
            <th class="px-4 py-3">Contacto</th>
            <th class="px-4 py-3">Festejos</th>
            <th class="px-4 py-3">Rol</th>
            <th class="px-4 py-3">Emprendimientos</th>
            <th class="px-4 py-3">Estado</th>
            <th class="px-4 py-3">Acciones</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-line">
          <tr v-for="user in users" :key="user.id">
            <td class="px-4 py-3">
              <div class="flex items-center gap-3">
                <UserAvatar :src="user.photo" :name="user.first_name || user.email" />
                <div class="min-w-0">
                  <p class="font-medium text-ink">{{ user.first_name }} {{ user.last_name }}</p>
                  <p class="text-xs text-muted">{{ user.email }}</p>
                  <span v-if="user.registration_status === 'pending_registration'" class="badge-pending mt-1">Pendiente de registrarse</span>
                  <span v-if="user.account_type === 'portal'" class="badge mt-1 bg-gold-light text-gold">Solo portal</span>
                </div>
              </div>
            </td>
            <td class="px-4 py-3 text-xs">
              <a v-if="user.whatsapp" :href="waLink(user.whatsapp)" target="_blank" class="inline-flex items-center gap-1 text-sm text-emerald-600 hover:underline">
                <AppIcon name="whatsapp" :size="14" />{{ user.whatsapp }}
              </a>
              <span v-else class="text-sm text-muted">Sin teléfono</span>
              <p class="mt-1 text-muted">CC: {{ user.document_id || "—" }}</p>
              <p class="text-muted">{{ [user.city, user.department].filter(Boolean).join(", ") || "Sin ubicación" }}</p>
            </td>
            <td class="px-4 py-3 text-xs text-muted">
              <p>Cumple: {{ user.birth_date ? formatDay(user.birth_date) : "—" }}</p>
              <p>
                {{ user.children?.length ?? 0 }} hijo{{ user.children?.length === 1 ? "" : "s" }}<template v-if="user.pregnancy">
                  · embarazo ({{ formatDay(user.pregnancy.due_date) }})</template>
              </p>
              <p v-if="user.missing_festejos_data?.length" class="text-amber-600">Falta: {{ user.missing_festejos_data.join(", ") }}</p>
            </td>
            <td class="px-4 py-3">
              <span class="text-muted">{{ ROLE_LABELS[user.role] }}</span>
              <span v-if="user.role === 'user' && user.is_entrepreneur" class="ml-1 text-xs text-muted">(emprendedora)</span>
            </td>
            <td class="px-4 py-3 text-muted">{{ user.businesses_count ?? 0 }}</td>
            <td class="px-4 py-3">
              <span v-if="user.needs_review" class="badge-pending">Pendiente de revisar</span>
              <span v-else :class="user.is_approved ? 'badge-approved' : 'badge-pending'">{{ user.is_approved ? "Aprobada" : "Por aprobar" }}</span>
              <span v-if="!user.is_active" class="badge-rejected ml-1">Inactiva</span>
            </td>
            <td class="px-4 py-3">
              <div class="flex flex-wrap gap-2">
                <button v-if="authStore.isAdmin || !user.is_staff" class="btn-outline !px-2 !py-1 text-xs" @click="openEdit(user)">Ver ficha</button>
                <button
                  v-if="user.needs_review && authStore.can('usuarios', 'approve')"
                  class="btn-outline !px-2 !py-1 text-xs !text-emerald-600"
                  @click="markReviewed(user)"
                >
                  Marcar revisada
                </button>
                <button
                  v-if="!user.is_staff && user.registration_status !== 'pending_registration' && authStore.can('usuarios', 'approve')"
                  class="btn-outline !px-2 !py-1 text-xs"
                  @click="toggleActive(user)"
                >
                  {{ user.is_approved ? "Quitar aprobación" : "Aprobar" }}
                </button>
                <button
                  v-if="!user.is_staff && user.registration_status !== 'pending_registration' && authStore.can('usuarios', 'edit')"
                  class="btn-outline !px-2 !py-1 text-xs"
                  @click="resetTarget = user"
                >
                  Resetear contraseña
                </button>
                <button
                  v-if="user.account_type === 'portal' && authStore.isAdmin"
                  class="btn-outline !px-2 !py-1 text-xs"
                  :disabled="convertLoading === user.id"
                  @click="convertToMember(user)"
                >
                  Pasar a usuaria de la página
                </button>
                <button
                  v-if="authStore.isSuperAdmin && !user.is_superuser"
                  class="btn-outline !px-2 !py-1 text-xs"
                  :disabled="roleActionLoading === user.id"
                  @click="toggleRole(user)"
                >
                  {{ user.is_staff ? "Quitar Administrador" : "Ascender a Administrador" }}
                </button>
                <button
                  v-if="!user.is_staff && !user.is_superuser && authStore.can('usuarios', 'delete')"
                  class="btn-outline !px-2 !py-1 text-xs !text-rose-500"
                  @click="askDelete(user)"
                >
                  Eliminar
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-if="!users.length" class="py-8 text-center text-sm text-muted">No se encontraron usuarios.</p>
    </div>

    <Pagination
      v-if="pagination.next || pagination.previous"
      :page="page"
      :has-next="Boolean(pagination.next)"
      :has-previous="Boolean(pagination.previous)"
      class="mt-4"
      @update:page="changePage"
    />

    <Teleport to="body">
      <div v-if="deleteTarget" class="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 px-4">
        <div class="card w-full max-w-sm p-6">
          <p class="text-lg font-semibold text-ink">¿Eliminar a {{ deleteTarget.first_name || deleteTarget.email }}?</p>
          <p class="mt-1 text-sm text-muted">
            Se borra su cuenta y todo lo suyo (comentarios, favoritos, hijos...). Esta acción no se puede deshacer.
            Si solo quieres que no entre, usa "Quitar aprobación".
          </p>
          <p v-if="deleteError" class="mt-3 text-sm text-rose-500">{{ deleteError }}</p>
          <div class="mt-6 flex justify-end gap-2">
            <button class="btn-ghost" @click="deleteTarget = null">Cancelar</button>
            <button class="btn-primary !bg-rose-500 hover:!bg-rose-600" :disabled="deleteLoading" @click="confirmDelete">
              {{ deleteLoading ? "Eliminando..." : "Sí, eliminar" }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>

    <Teleport to="body">
      <div v-if="resetTarget" class="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 px-4">
        <div class="card w-full max-w-sm p-6">
          <template v-if="resetPassword">
            <p class="text-lg font-semibold text-ink">Nueva contraseña generada</p>
            <p class="mt-1 text-sm text-muted">
              Cópiala y envíasela a {{ resetTarget.first_name }} por WhatsApp. No queda guardada en ningún otro lugar.
            </p>
            <div class="mt-4 flex items-center gap-2 rounded-xl2 border border-line bg-vanilla px-3 py-2">
              <code class="flex-1 break-all text-sm text-ink">{{ resetPassword }}</code>
              <button class="btn-outline shrink-0 !px-2 !py-1 text-xs" @click="copyPassword">
                {{ copied ? "¡Copiada!" : "Copiar" }}
              </button>
            </div>
            <a
              v-if="resetTarget.whatsapp"
              :href="waLink(resetTarget.whatsapp)"
              target="_blank"
              class="btn-primary mt-4 w-full"
            >
              <AppIcon name="whatsapp" :size="16" /> Abrir WhatsApp
            </a>
            <button class="btn-ghost mt-2 w-full" @click="closeReset">Cerrar</button>
          </template>
          <template v-else>
            <p class="text-lg font-semibold text-ink">¿Resetear la contraseña de {{ resetTarget.first_name }}?</p>
            <p class="mt-1 text-sm text-muted">Se genera una contraseña nueva al azar; la actual deja de servir.</p>
            <div class="mt-6 flex justify-end gap-2">
              <button class="btn-ghost" @click="closeReset">Cancelar</button>
              <button class="btn-primary" :disabled="resetLoading" @click="confirmResetPassword">
                {{ resetLoading ? "Generando..." : "Generar nueva contraseña" }}
              </button>
            </div>
          </template>
        </div>
      </div>
    </Teleport>

    <Teleport to="body">
      <div v-if="showCreate" class="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 px-4">
        <div class="card w-full max-w-sm p-6">
          <template v-if="createdPassword">
            <p class="text-lg font-semibold text-ink">Usuario creado</p>
            <p class="mt-1 text-sm text-muted">Cópiale esta contraseña y envíasela por WhatsApp. No queda guardada en ningún otro lugar.</p>
            <div class="mt-4 flex items-center gap-2 rounded-xl2 border border-line bg-vanilla px-3 py-2">
              <code class="flex-1 break-all text-sm text-ink">{{ createdPassword }}</code>
              <button class="btn-outline shrink-0 !px-2 !py-1 text-xs" @click="copyCreatedPassword">
                {{ createdCopied ? "¡Copiada!" : "Copiar" }}
              </button>
            </div>
            <button class="btn-primary mt-4 w-full" @click="closeCreate">Listo</button>
          </template>
          <template v-else>
            <p class="text-lg font-semibold text-ink">Crear usuario</p>
            <form class="mt-4 space-y-3" @submit.prevent="submitCreate">
              <div class="grid grid-cols-2 gap-3">
                <div>
                  <label class="mb-1 block text-sm font-medium text-ink">Nombre</label>
                  <input v-model="createForm.first_name" type="text" required class="field" />
                </div>
                <div>
                  <label class="mb-1 block text-sm font-medium text-ink">Apellido</label>
                  <input v-model="createForm.last_name" type="text" required class="field" />
                </div>
              </div>
              <div>
                <label class="mb-1 block text-sm font-medium text-ink">Correo</label>
                <input v-model="createForm.email" type="email" required class="field" placeholder="tu@email.com" />
              </div>
              <div>
                <label class="mb-1 block text-sm font-medium text-ink">WhatsApp</label>
                <input
                  v-model="createForm.whatsapp"
                  type="text"
                  :pattern="PHONE_PATTERN"
                  :title="PHONE_ERROR_MESSAGE"
                  class="field"
                  placeholder="+57 300 000 0000"
                />
              </div>
              <label class="flex items-center gap-2 text-sm text-ink">
                <input v-model="createForm.is_staff" type="checkbox" class="h-4 w-4 rounded border-line" />
                Crear como Administrador
              </label>
              <p v-if="createError" class="text-sm text-rose-500">{{ createError }}</p>
              <div class="flex justify-end gap-2 pt-2">
                <button type="button" class="btn-ghost" @click="closeCreate">Cancelar</button>
                <button type="submit" class="btn-primary" :disabled="createLoading">
                  {{ createLoading ? "Creando..." : "Crear usuario" }}
                </button>
              </div>
            </form>
          </template>
        </div>
      </div>
    </Teleport>

    <Teleport to="body">
      <div v-if="editTarget" class="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-ink/40 px-4 py-8">
        <div class="card max-h-[92vh] w-full max-w-4xl overflow-y-auto p-0">
          <header class="flex flex-wrap items-center gap-4 border-b border-line p-5">
            <UserAvatar :src="editTarget.photo" :name="editTarget.first_name || editTarget.email" size="lg" />
            <div class="min-w-0 flex-1">
              <p class="text-lg font-semibold text-ink">{{ editTarget.first_name }} {{ editTarget.last_name }}</p>
              <p class="text-sm text-muted">{{ editTarget.email }}</p>
              <div class="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
                <span :class="editTarget.is_approved ? 'badge-approved' : 'badge-pending'">{{ editTarget.is_approved ? "Aprobada" : "Por aprobar" }}</span>
                <span v-if="editTarget.registration_status === 'pending_registration'" class="badge-pending">Pendiente de registrarse</span>
                <span>{{ ROLE_LABELS[editTarget.role] }}</span>
                <span>Registro: {{ formatDateTime(editTarget.created_at) }}</span>
              </div>
            </div>
            <button type="button" class="btn-ghost !px-2" aria-label="Cerrar" @click="closeEdit">
              <AppIcon name="x" :size="18" />
            </button>
          </header>

          <form class="space-y-5 p-5" @submit.prevent="submitEdit">
            <ProfileTabs v-model="fichaTab" :tabs="FICHA_TABS" />

            <div v-show="fichaTab === 'principal'" class="grid gap-3 sm:grid-cols-3">
              <div>
                <label class="mb-1 block text-sm font-medium text-ink">Nombre</label>
                <input v-model="editForm.first_name" type="text" required class="field" />
              </div>
              <div>
                <label class="mb-1 block text-sm font-medium text-ink">Apellido</label>
                <input v-model="editForm.last_name" type="text" required class="field" />
              </div>
              <div>
                <label class="mb-1 block text-sm font-medium text-ink">Cédula</label>
                <input v-model="editForm.document_id" type="text" maxlength="30" class="field" placeholder="Sin cédula (sin acceso a descuentos)" />
              </div>
              <div>
                <label class="mb-1 block text-sm font-medium text-ink">Teléfono (WhatsApp)</label>
                <input
                  v-model="editForm.whatsapp"
                  type="text"
                  :pattern="PHONE_PATTERN"
                  :title="PHONE_ERROR_MESSAGE"
                  class="field"
                  placeholder="+57 300 000 0000"
                />
              </div>
              <div>
                <label class="mb-1 block text-sm font-medium text-ink">Correo</label>
                <input :value="editTarget.email" type="email" disabled class="field bg-line/40 text-muted" />
              </div>
              <div>
                <label class="mb-1 block text-sm font-medium text-ink">Emprendimientos</label>
                <input :value="editTarget.businesses_count ?? 0" type="text" disabled class="field bg-line/40 text-muted" />
              </div>
            </div>

            <div v-show="fichaTab === 'ubicacion'">
              <ProfileLocationFields v-model="editLocation" />
            </div>

            <div v-show="fichaTab === 'festejos'">
              <FestejosDataForm v-model="editFestejos" optional-birth-date />
            </div>

            <div v-show="fichaTab === 'conocernos'" class="space-y-5">
              <p class="text-xs text-muted">
                Solo lectura · {{ answeredCount }} de {{ totalQuestions }} respuestas completadas.
              </p>
              <section v-for="group in fichaAnswers" :key="group.title">
                <h3 class="mb-2 text-sm font-semibold text-ink">{{ group.title }}</h3>
                <dl class="grid gap-x-4 gap-y-3 sm:grid-cols-3">
                  <div v-for="item in group.items" :key="item.label" :class="item.long ? 'sm:col-span-3' : ''">
                    <dt class="text-xs font-semibold text-muted">{{ item.label }}</dt>
                    <dd class="whitespace-pre-line text-sm" :class="item.value ? 'text-ink' : 'text-muted'">{{ item.value || "—" }}</dd>
                  </div>
                </dl>
              </section>
            </div>

            <p v-if="editError" class="text-sm text-rose-500">{{ editError }}</p>
            <div class="flex justify-end gap-2 border-t border-line pt-4">
              <button type="button" class="btn-ghost" @click="closeEdit">Cancelar</button>
              <button type="submit" class="btn-primary" :disabled="editLoading">
                {{ editLoading ? "Guardando..." : "Guardar cambios" }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </Teleport>
  </div>
</template>
