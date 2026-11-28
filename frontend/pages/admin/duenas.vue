<script setup lang="ts">
import { businessService } from "~/services/business.service";
import { portalService } from "~/services/portal.service";
import { userService } from "~/services/user.service";
import type { AdminBenefit, Business, BusinessOwnerRow, User } from "~/types";

// Solo el equipo admin (is_staff) asigna dueñas/vendedoras y aprueba beneficios.
definePageMeta({ layout: "admin", middleware: "admin" });

const tab = ref<"owners" | "benefits">("owners");
const owners = ref<BusinessOwnerRow[]>([]);
const benefits = ref<AdminBenefit[]>([]);
const error = ref("");

async function loadOwners() {
  owners.value = (await portalService.adminOwners({ page_size: 100 })).data.results;
}
const benefitSearch = ref("");
const benefitPage = ref(1);
const benefitPages = ref({ next: false, previous: false });
const benefitCount = ref(0);
async function loadBenefits() {
  const { data } = await portalService.adminBenefits({
    search: benefitSearch.value.trim() || undefined,
    page: benefitPage.value,
    page_size: 20,
  });
  benefits.value = data.results;
  benefitPages.value = { next: Boolean(data.next), previous: Boolean(data.previous) };
  benefitCount.value = data.count;
  loadPendingCount();
}
let benefitSearchTimer: ReturnType<typeof setTimeout> | null = null;
watch(benefitSearch, () => {
  if (benefitSearchTimer) clearTimeout(benefitSearchTimer);
  benefitSearchTimer = setTimeout(() => {
    benefitPage.value = 1;
    loadBenefits();
  }, 300);
});
function changeBenefitPage(next: number) {
  benefitPage.value = next;
  loadBenefits();
}
await Promise.all([loadOwners(), loadBenefits()]);

// ---- asignar
const userSearch = ref("");
const businessSearch = ref("");
const userResults = ref<User[]>([]);
const businessResults = ref<Business[]>([]);
const picked = reactive<{ user: User | null; business: Business | null; role: "owner" | "seller" }>({ user: null, business: null, role: "owner" });

let userTimer: ReturnType<typeof setTimeout> | null = null;
watch(userSearch, (value) => {
  if (userTimer) clearTimeout(userTimer);
  if (value.trim().length < 2) return (userResults.value = []);
  userTimer = setTimeout(async () => {
    userResults.value = (await userService.adminList({ search: value.trim(), is_approved: true, page_size: 8 })).data.results;
  }, 300);
});
let bizTimer: ReturnType<typeof setTimeout> | null = null;
watch(businessSearch, (value) => {
  if (bizTimer) clearTimeout(bizTimer);
  if (value.trim().length < 2) return (businessResults.value = []);
  bizTimer = setTimeout(async () => {
    businessResults.value = (await businessService.adminList({ search: value.trim(), status: "approved", page_size: 8 })).data.results;
  }, 300);
});

async function assign() {
  if (!picked.user || !picked.business) return;
  error.value = "";
  try {
    await portalService.adminAssign({ user: picked.user.id, business: picked.business.id, role: picked.role });
    picked.user = picked.business = null;
    userSearch.value = businessSearch.value = "";
    userResults.value = businessResults.value = [];
    await loadOwners();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

async function remove(row: BusinessOwnerRow) {
  await portalService.adminRemove(row.id);
  await loadOwners();
}
async function toggleRole(row: BusinessOwnerRow) {
  await portalService.adminSetRole(row.id, row.role === "owner" ? "seller" : "owner");
  await loadOwners();
}

// ---- beneficios
const BENEFIT_BADGE: Record<string, string> = { pending: "badge-pending", approved: "badge-approved", rejected: "badge-rejected" };
const BENEFIT_LABEL: Record<string, string> = { pending: "Pendiente", approved: "Aprobado", rejected: "Rechazado" };
async function review(benefit: AdminBenefit, approve: boolean) {
  const { data } = approve ? await portalService.adminApproveBenefit(benefit.id) : await portalService.adminRejectBenefit(benefit.id);
  Object.assign(benefit, data);
  loadPendingCount();
}
// Crear / editar / eliminar (lo que hace el admin queda aprobado de una vez).
const benefitForm = reactive({ percentage: 10, conditions: "", valid_from: "", valid_until: "" });
const benefitEditing = ref<AdminBenefit | null>(null);
const showBenefitForm = ref(false);
const benefitBusiness = ref<Business | null>(null);
const benefitBizSearch = ref("");
const benefitBizResults = ref<Business[]>([]);
const benefitError = ref("");
const benefitSaving = ref(false);

let benefitBizTimer: ReturnType<typeof setTimeout> | null = null;
watch(benefitBizSearch, (value) => {
  if (benefitBizTimer) clearTimeout(benefitBizTimer);
  if (value.trim().length < 2) return (benefitBizResults.value = []);
  benefitBizTimer = setTimeout(async () => {
    benefitBizResults.value = (await businessService.adminList({ search: value.trim(), page_size: 8 })).data.results;
  }, 300);
});

function openBenefitCreate() {
  benefitEditing.value = null;
  benefitBusiness.value = null;
  benefitBizSearch.value = "";
  Object.assign(benefitForm, { percentage: 10, conditions: "", valid_from: "", valid_until: "" });
  benefitError.value = "";
  showBenefitForm.value = true;
}

function openBenefitEdit(benefit: AdminBenefit) {
  benefitEditing.value = benefit;
  Object.assign(benefitForm, {
    percentage: benefit.percentage,
    conditions: benefit.conditions || "",
    valid_from: benefit.valid_from || "",
    valid_until: benefit.valid_until || "",
  });
  benefitError.value = "";
  showBenefitForm.value = true;
}

async function saveBenefit() {
  benefitError.value = "";
  const payload = {
    percentage: Number(benefitForm.percentage),
    conditions: benefitForm.conditions.trim(),
    valid_from: benefitForm.valid_from || null,
    valid_until: benefitForm.valid_until || null,
  };
  benefitSaving.value = true;
  try {
    if (benefitEditing.value) {
      await portalService.adminUpdateBenefit(benefitEditing.value.id, payload);
    } else {
      if (!benefitBusiness.value) {
        benefitError.value = "Elige el emprendimiento.";
        return;
      }
      await portalService.adminCreateBenefit({ ...payload, business: benefitBusiness.value.id });
    }
    showBenefitForm.value = false;
    await loadBenefits();
  } catch (err) {
    benefitError.value = useErrorMessage(err);
  } finally {
    benefitSaving.value = false;
  }
}

async function deleteBenefit(benefit: AdminBenefit) {
  if (!window.confirm(`¿Eliminar el beneficio de «${benefit.business_name}» (${benefit.percentage}%)? Deja de mostrarse y de poder aplicarse. Los descuentos ya aplicados se conservan.`)) return;
  try {
    await portalService.adminDeleteBenefit(benefit.id);
    if (benefitEditing.value?.id === benefit.id) showBenefitForm.value = false;
    await loadBenefits();
  } catch (err) {
    window.alert(useErrorMessage(err));
  }
}

// Pendientes en total (no solo los de la página visible).
const pendingCount = ref(0);
async function loadPendingCount() {
  try {
    pendingCount.value = (await portalService.adminBenefits({ status: "pending", page_size: 1 })).data.count;
  } catch {
    pendingCount.value = 0;
  }
}
const fullName = (u: User) => `${u.first_name} ${u.last_name}`.trim() || u.email;
</script>

<template>
  <div class="space-y-5">
    <header>
      <h1 class="text-2xl font-bold text-ink">Portal de emprendimientos</h1>
      <p class="text-sm text-muted">Asigna dueñas y vendedoras a sus emprendimientos; aprueba, crea, edita o elimina los beneficios.</p>
    </header>

    <div class="flex gap-2">
      <button class="btn-outline" :class="tab === 'owners' && '!border-gold !text-gold'" @click="tab = 'owners'">Accesos</button>
      <button class="btn-outline" :class="tab === 'benefits' && '!border-gold !text-gold'" @click="tab = 'benefits'">
        Beneficios <span v-if="pendingCount" class="rounded-full bg-gold px-2 text-xs text-white">{{ pendingCount }}</span>
      </button>
    </div>

    <template v-if="tab === 'owners'">
      <form class="card grid gap-3 p-5 md:grid-cols-4" @submit.prevent="assign">
        <div class="relative">
          <input v-model="userSearch" class="field" placeholder="Buscar persona (activa)" aria-label="Buscar persona" />
          <p v-if="picked.user" class="mt-1 text-xs text-emerald-600">✓ {{ fullName(picked.user) }}</p>
          <ul v-if="userResults.length" class="absolute z-10 mt-1 w-full rounded-xl2 border border-line bg-white p-1 shadow-soft">
            <li v-for="u in userResults" :key="u.id">
              <button type="button" class="w-full rounded-xl2 px-3 py-2 text-left text-sm hover:bg-gold-light" @click="picked.user = u; userResults = []">
                {{ fullName(u) }} <span class="text-xs text-muted">{{ u.email }}</span>
              </button>
            </li>
          </ul>
        </div>
        <div class="relative">
          <input v-model="businessSearch" class="field" placeholder="Buscar emprendimiento aprobado" aria-label="Buscar emprendimiento" />
          <p v-if="picked.business" class="mt-1 text-xs text-emerald-600">✓ {{ picked.business.name }}</p>
          <ul v-if="businessResults.length" class="absolute z-10 mt-1 w-full rounded-xl2 border border-line bg-white p-1 shadow-soft">
            <li v-for="b in businessResults" :key="b.id">
              <button type="button" class="w-full rounded-xl2 px-3 py-2 text-left text-sm hover:bg-gold-light" @click="picked.business = b; businessResults = []">{{ b.name }}</button>
            </li>
          </ul>
        </div>
        <select v-model="picked.role" class="field" aria-label="Rol">
          <option value="owner">Dueña (gestiona todo)</option>
          <option value="seller">Vendedora (escanea y ve estadísticas)</option>
        </select>
        <button class="btn-primary" :disabled="!picked.user || !picked.business">Asignar</button>
        <p v-if="error" class="text-sm text-rose-500 md:col-span-4">{{ error }}</p>
      </form>

      <div class="card overflow-x-auto">
        <table class="w-full min-w-[40rem] text-left text-sm">
          <thead class="border-b border-line text-xs uppercase tracking-wide text-muted">
            <tr><th class="p-3">Persona</th><th class="p-3">Emprendimiento</th><th class="p-3">Rol</th><th class="p-3">Cuenta</th><th class="p-3" /></tr>
          </thead>
          <tbody>
            <tr v-for="row in owners" :key="row.id" class="border-b border-line last:border-0">
              <td class="p-3"><p class="font-medium text-ink">{{ row.user_name }}</p><p class="text-xs text-muted">{{ row.user_email }}</p></td>
              <td class="p-3 text-ink">{{ row.business_name }}</td>
              <td class="p-3 text-muted">{{ row.role === "owner" ? "Dueña" : "Vendedora" }}</td>
              <td class="p-3 text-muted">{{ row.account_type === "portal" ? "Solo portal" : "Usuaria de la página" }}</td>
              <td class="space-x-1 p-3 text-right">
                <button class="btn-outline !px-2 !py-1 text-xs" @click="toggleRole(row)">Cambiar rol</button>
                <button class="btn-outline !px-2 !py-1 text-xs !text-rose-500" @click="remove(row)">Quitar</button>
              </td>
            </tr>
          </tbody>
        </table>
        <p v-if="!owners.length" class="py-8 text-center text-sm text-muted">Aún no hay accesos asignados.</p>
      </div>
    </template>

    <template v-else>
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2 rounded-full border border-line bg-white px-4 py-2.5 sm:w-80">
        <AppIcon name="search" :size="16" class="text-muted" />
        <input v-model="benefitSearch" type="text" placeholder="Buscar por emprendimiento..." aria-label="Buscar beneficio" class="w-full border-none bg-transparent text-sm outline-none" />
      </div>
      <button class="btn-primary" @click="openBenefitCreate"><AppIcon name="plus" :size="16" /> Nuevo beneficio</button>
    </div>

    <form v-if="showBenefitForm" class="card grid gap-3 p-5 md:grid-cols-4" @submit.prevent="saveBenefit">
      <p class="font-semibold text-ink md:col-span-4">
        {{ benefitEditing ? `Editar beneficio de «${benefitEditing.business_name}»` : "Nuevo beneficio" }}
      </p>
      <div v-if="!benefitEditing" class="relative md:col-span-4">
        <input v-model="benefitBizSearch" class="field" placeholder="Buscar emprendimiento" aria-label="Buscar emprendimiento" />
        <p v-if="benefitBusiness" class="mt-1 text-xs text-emerald-600">✓ {{ benefitBusiness.name }}</p>
        <ul v-if="benefitBizResults.length" class="absolute z-10 mt-1 w-full rounded-xl2 border border-line bg-white p-1 shadow-soft">
          <li v-for="b in benefitBizResults" :key="b.id">
            <button type="button" class="w-full rounded-xl2 px-3 py-2 text-left text-sm hover:bg-gold-light" @click="benefitBusiness = b; benefitBizResults = []; benefitBizSearch = ''">{{ b.name }}</button>
          </li>
        </ul>
      </div>
      <label>
        <span class="text-sm font-medium text-ink">Descuento (%)</span>
        <input v-model.number="benefitForm.percentage" type="number" min="1" max="100" required class="field mt-1" />
      </label>
      <label>
        <span class="text-sm font-medium text-ink">Desde (opcional)</span>
        <input v-model="benefitForm.valid_from" type="date" class="field mt-1" />
      </label>
      <label>
        <span class="text-sm font-medium text-ink">Hasta (opcional)</span>
        <input v-model="benefitForm.valid_until" type="date" class="field mt-1" />
      </label>
      <label class="md:col-span-4">
        <span class="text-sm font-medium text-ink">Condiciones</span>
        <textarea v-model="benefitForm.conditions" rows="2" class="field mt-1" placeholder="Ej: aplica en compras desde $50.000, no acumulable" />
      </label>
      <p class="text-xs text-muted md:col-span-4">Lo que guardas aquí queda aprobado y visible de inmediato.</p>
      <p v-if="benefitError" class="text-sm text-rose-500 md:col-span-4">{{ benefitError }}</p>
      <div class="flex gap-2 md:col-span-4">
        <button class="btn-primary" :disabled="benefitSaving">{{ benefitSaving ? "Guardando..." : "Guardar" }}</button>
        <button type="button" class="btn-ghost" @click="showBenefitForm = false">Cancelar</button>
      </div>
    </form>

    <div class="card overflow-x-auto">
      <table class="w-full min-w-[40rem] text-left text-sm">
        <thead class="border-b border-line text-xs uppercase tracking-wide text-muted">
          <tr><th class="p-3">Emprendimiento</th><th class="p-3">Descuento</th><th class="p-3">Vigencia</th><th class="p-3">Estado</th><th class="p-3" /></tr>
        </thead>
        <tbody>
          <tr v-for="b in benefits" :key="b.id" class="border-b border-line last:border-0 align-top">
            <td class="p-3 font-medium text-ink">{{ b.business_name }}</td>
            <td class="p-3"><p class="text-ink">{{ b.percentage }}%</p><p class="max-w-xs text-xs text-muted">{{ b.conditions }}</p></td>
            <td class="p-3 text-xs text-muted">{{ b.valid_from || "—" }} → {{ b.valid_until || "sin fin" }}</td>
            <td class="p-3"><span :class="BENEFIT_BADGE[b.status]">{{ BENEFIT_LABEL[b.status] }}</span></td>
            <td class="space-x-1 p-3 text-right">
              <button v-if="b.status !== 'approved'" class="btn-primary !px-3 !py-1 text-xs" @click="review(b, true)">Aprobar</button>
              <button v-if="b.status === 'pending'" class="btn-outline !px-3 !py-1 text-xs !text-rose-500" @click="review(b, false)">Rechazar</button>
              <button class="btn-outline !px-3 !py-1 text-xs" @click="openBenefitEdit(b)">Editar</button>
              <button class="btn-ghost !px-3 !py-1 text-xs !text-rose-500" @click="deleteBenefit(b)">Eliminar</button>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-if="!benefits.length" class="py-8 text-center text-sm text-muted">
        {{ benefitSearch ? "Ningún beneficio coincide con la búsqueda." : "Todavía no hay beneficios enviados." }}
      </p>
    </div>
    <Pagination
      v-if="benefitPages.next || benefitPages.previous"
      :page="benefitPage"
      :has-next="benefitPages.next"
      :has-previous="benefitPages.previous"
      @update:page="changeBenefitPage"
    />
    <p v-if="benefitCount" class="text-center text-xs text-muted">{{ benefitCount }} beneficios</p>
    </template>
  </div>
</template>
