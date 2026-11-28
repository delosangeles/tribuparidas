<script setup lang="ts">
import { businessService } from "~/services/business.service";
import type { AdminEvent, Business, BusinessStatus } from "~/types";

definePageMeta({ layout: "admin", middleware: "admin" });

const search = ref("");
const statusFilter = ref<BusinessStatus | "">("");
const eventFilter = ref<number | "">("");
const noOwnerOnly = ref(false);
const events = ref<AdminEvent[]>([]);
try {
  events.value = (await businessService.adminEvents()).data;
} catch {
  // sin eventos: no se muestra el filtro
}
const page = ref(1);
const loading = ref(false);
const businesses = ref<Business[]>([]);
const pagination = ref<{ next: string | null; previous: string | null }>({ next: null, previous: null });
const actingId = ref<number | null>(null);

const showForm = ref(false);
const editing = ref<Business | null>(null);
const formLoading = ref(false);
const formError = ref("");

async function load() {
  loading.value = true;
  try {
    const { data } = await businessService.adminList({
      search: search.value || undefined,
      status: statusFilter.value || undefined,
      event: eventFilter.value || undefined,
      has_owner: noOwnerOnly.value ? "false" : undefined,
      page: page.value,
      ordering: "-created_at",
    });
    businesses.value = data.results;
    pagination.value = { next: data.next, previous: data.previous };
  } finally {
    loading.value = false;
  }
}
await load();

watch([search, statusFilter, eventFilter, noOwnerOnly], () => {
  page.value = 1;
  load();
});

async function approve(business: Business) {
  actingId.value = business.id;
  try {
    await businessService.approve(business.id);
    business.status = "approved";
  } finally {
    actingId.value = null;
  }
}

async function reject(business: Business) {
  actingId.value = business.id;
  try {
    await businessService.reject(business.id);
    business.status = "rejected";
  } finally {
    actingId.value = null;
  }
}

async function remove(business: Business) {
  const confirmed = window.confirm(
    `¿Eliminar «${business.name}» para siempre?

` +
      "Se borran también sus imágenes, beneficio, accesos al portal, visitas, descuentos aplicados, reseñas y preguntas. " +
      "No se puede deshacer. Si solo quieres ocultarlo, usa «Rechazar»."
  );
  if (!confirmed) return;
  actingId.value = business.id;
  try {
    await businessService.adminRemove(business.id);
    if (editing.value?.id === business.id) showForm.value = false;
    await load();
  } catch (err) {
    window.alert(useErrorMessage(err));
  } finally {
    actingId.value = null;
  }
}

function changePage(next: number) {
  page.value = next;
  load();
}

function openCreate() {
  editing.value = null;
  formError.value = "";
  showForm.value = true;
}

function openEdit(business: Business) {
  editing.value = business;
  formError.value = "";
  showForm.value = true;
}

async function handleSubmit(payload: any) {
  formLoading.value = true;
  formError.value = "";
  try {
    if (editing.value) {
      await businessService.adminUpdate(editing.value.id, payload);
    } else {
      await businessService.adminCreate(payload);
    }
    showForm.value = false;
    await load();
  } catch (err) {
    formError.value = useErrorMessage(err);
  } finally {
    formLoading.value = false;
  }
}
</script>

<template>
  <div>
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 class="text-2xl font-bold text-ink">Emprendimientos</h1>
        <p class="mt-1 text-sm text-muted">Aprueba, rechaza, edita, agrega o elimina emprendimientos directamente.</p>
      </div>
      <button class="btn-primary" @click="openCreate"><AppIcon name="plus" :size="16" /> Nuevo emprendimiento</button>
    </div>

    <div v-if="showForm" class="card mt-6 p-6">
      <p class="mb-4 font-semibold text-ink">{{ editing ? "Editar emprendimiento" : "Nuevo emprendimiento" }}</p>
      <p v-if="formError" class="mb-4 text-sm text-rose-500">{{ formError }}</p>
      <BusinessForm
        :initial="editing"
        show-status
        :submit-label="editing ? 'Guardar cambios' : 'Crear emprendimiento'"
        :loading="formLoading"
        @submit="handleSubmit"
      />
      <button type="button" class="btn-ghost mt-2" @click="showForm = false">Cancelar</button>
    </div>

    <div class="mt-6 flex items-center gap-2 rounded-full border border-line bg-white px-4 py-2.5 sm:max-w-sm">
      <AppIcon name="search" :size="16" class="text-muted" />
      <input v-model="search" type="text" placeholder="Buscar por nombre, dueño o ciudad..." class="w-full border-none bg-transparent text-sm outline-none" />
    </div>

    <div class="mt-3 flex flex-wrap gap-2">
      <button class="btn-outline" :class="statusFilter === '' && '!border-gold !text-gold'" @click="statusFilter = ''">Todos</button>
      <button class="btn-outline" :class="statusFilter === 'pending' && '!border-gold !text-gold'" @click="statusFilter = 'pending'">Pendientes</button>
      <button class="btn-outline" :class="statusFilter === 'approved' && '!border-gold !text-gold'" @click="statusFilter = 'approved'">Aprobados</button>
      <button class="btn-outline" :class="statusFilter === 'rejected' && '!border-gold !text-gold'" @click="statusFilter = 'rejected'">Rechazados</button>
      <span class="mx-1 hidden w-px self-stretch bg-line sm:block" />
      <button class="btn-outline" :class="noOwnerOnly && '!border-gold !text-gold'" @click="noOwnerOnly = !noOwnerOnly">Sin dueña</button>
      <select v-if="events.length" v-model="eventFilter" class="field !w-auto !py-2 text-sm" aria-label="Filtrar por evento">
        <option value="">Todos los eventos</option>
        <option v-for="e in events" :key="e.id" :value="e.id">{{ e.label }} · {{ e.name }} ({{ e.linked_count }}/{{ e.participants_count }})</option>
      </select>
    </div>

    <LoadingSpinner v-if="loading" />
    <div v-else class="mt-6 overflow-x-auto rounded-xl2 border border-line bg-white">
      <table class="w-full text-left text-sm">
        <thead class="border-b border-line text-xs uppercase text-muted">
          <tr>
            <th class="px-4 py-3">Emprendimiento</th>
            <th class="px-4 py-3">Dueño</th>
            <th class="px-4 py-3">Ciudad</th>
            <th class="px-4 py-3">Estado</th>
            <th class="px-4 py-3">Acciones</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-line">
          <tr v-for="business in businesses" :key="business.id">
            <td class="px-4 py-3">
              <p class="font-medium text-ink">{{ business.name }}</p>
              <div v-if="business.events?.length || business.has_owner === false" class="mt-1 flex flex-wrap gap-1">
                <span
                  v-for="e in business.events"
                  :key="e.id"
                  :title="`Participa en ${e.name}`"
                  class="rounded-full bg-gold px-2 py-0.5 text-[11px] font-semibold text-white"
                >{{ e.label }}</span>
                <NuxtLink
                  v-if="business.has_owner === false"
                  to="/admin/duenas"
                  title="No tiene dueña en el portal: asígnala en Portal de emprendimientos"
                  class="rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-semibold text-rose-600 hover:underline"
                >Sin dueña</NuxtLink>
              </div>
            </td>
            <td class="px-4 py-3 text-muted">{{ business.category?.name }}</td>
            <td class="px-4 py-3 text-muted">{{ business.city }}</td>
            <td class="px-4 py-3"><StatusBadge :status="business.status" /></td>
            <td class="px-4 py-3">
              <div class="flex flex-wrap gap-2">
                <NuxtLink
                  v-if="business.status === 'approved'"
                  :to="`/emprendimientos/${business.slug}`"
                  target="_blank"
                  class="btn-ghost !px-2 !py-1"
                >
                  Ver
                </NuxtLink>
                <button class="btn-outline !px-2 !py-1 text-xs" @click="openEdit(business)">Editar</button>
                <button
                  v-if="business.status !== 'approved'"
                  class="btn-outline !px-2 !py-1 text-xs !text-emerald-600"
                  :disabled="actingId === business.id"
                  @click="approve(business)"
                >
                  Aprobar
                </button>
                <button
                  v-if="business.status !== 'rejected'"
                  class="btn-outline !px-2 !py-1 text-xs !text-rose-500"
                  :disabled="actingId === business.id"
                  @click="reject(business)"
                >
                  Rechazar
                </button>
                <button
                  class="btn-ghost !px-2 !py-1 text-xs !text-rose-500"
                  :disabled="actingId === business.id"
                  @click="remove(business)"
                >
                  Eliminar
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-if="!businesses.length" class="py-8 text-center text-sm text-muted">No hay emprendimientos con este filtro.</p>
    </div>

    <Pagination
      v-if="pagination.next || pagination.previous"
      :page="page"
      :has-next="Boolean(pagination.next)"
      :has-previous="Boolean(pagination.previous)"
      class="mt-4"
      @update:page="changePage"
    />
  </div>
</template>
