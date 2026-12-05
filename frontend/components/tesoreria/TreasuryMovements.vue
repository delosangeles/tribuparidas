<script setup lang="ts">
import { tesoreriaService } from "~/services/tesoreria.service";
import type { MovementKind, TreasuryAccount, TreasuryMovement, TreasuryOptions } from "~/types/tesoreria";
import { accountLabel, formatCOP, parseCOP, todayInColombia } from "~/utils/treasury";

const props = defineProps<{ accounts: TreasuryAccount[]; options: TreasuryOptions }>();
const emit = defineEmits<{ (e: "changed"): void }>();

const KINDS: Record<MovementKind, { label: string; cls: string; sign: string }> = {
  income: { label: "Entrada", cls: "bg-emerald-50 text-emerald-600", sign: "+" },
  expense: { label: "Salida", cls: "bg-rose-50 text-rose-600", sign: "−" },
  transfer: { label: "Traslado", cls: "bg-sky-50 text-sky-600", sign: "" },
};

const items = ref<TreasuryMovement[]>([]);
const loading = ref(false);
const error = ref("");
const page = ref(1);
const hasNext = ref(false);
const hasPrevious = ref(false);
const openId = ref<number | null>(null);
const filters = reactive({ kind: "", account: "" as number | "", event: "" as number | "", date_from: "", date_to: "", search: "" });

const activeFilters = () => Object.fromEntries(Object.entries(filters).filter(([, value]) => value !== ""));

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const { data } = await tesoreriaService.movements.list({ ...activeFilters(), page: page.value });
    items.value = data.results;
    hasNext.value = Boolean(data.next);
    hasPrevious.value = Boolean(data.previous);
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    loading.value = false;
  }
}
load();
watch(filters, () => {
  page.value = 1;
  load();
});

// ---- registrar / editar
const editing = ref<TreasuryMovement | "new" | null>(null);
const saving = ref(false);
const formError = ref("");
const receipt = ref<File | null>(null);
const form = reactive({ kind: "income" as MovementKind, date: "", amount: "", account: "" as number | "", to_account: "" as number | "", concept: "", category: "", counterparty: "", event: "" as number | "", notes: "" });

const fromPayment = computed(() => editing.value !== "new" && Boolean(editing.value?.registration));
const activeAccounts = computed(() => props.accounts.filter((a) => a.is_active));
/** Las cuentas activas más la que ya tenía el movimiento. */
function choices(current: number | "") {
  return props.accounts.filter((a) => a.is_active || a.id === current);
}

function openForm(kind: MovementKind, movement?: TreasuryMovement) {
  Object.assign(form, {
    kind: movement?.kind ?? kind,
    date: movement?.date ?? todayInColombia(),
    amount: movement ? String(movement.amount) : "",
    account: movement?.account ?? (activeAccounts.value.length === 1 ? activeAccounts.value[0].id : ""),
    to_account: movement?.to_account ?? "",
    concept: movement?.concept ?? "",
    category: movement?.category ?? "",
    counterparty: movement?.counterparty ?? "",
    event: movement?.event ?? "",
    notes: movement?.notes ?? "",
  });
  receipt.value = null;
  formError.value = "";
  editing.value = movement ?? "new";
}

async function save() {
  const amount = parseCOP(form.amount);
  if (!amount || amount < 0) {
    formError.value = "Escribe un valor mayor que cero.";
    return;
  }
  const data = new FormData();
  for (const [key, value] of Object.entries({ ...form, amount })) {
    if (key === "to_account" && form.kind !== "transfer") continue;
    if (key === "event" && form.kind === "transfer") continue;
    data.append(key, String(value));
  }
  if (receipt.value) data.append("receipt", receipt.value);
  saving.value = true;
  formError.value = "";
  try {
    if (editing.value === "new") await tesoreriaService.movements.create(data);
    else if (editing.value) await tesoreriaService.movements.update(editing.value.id, data);
    editing.value = null;
    emit("changed");
    await load();
  } catch (err) {
    formError.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}

async function voidMovement(movement: TreasuryMovement) {
  const reason = window.prompt(`Vas a anular «${movement.concept}» por ${formatCOP(movement.amount)}. Queda en el historial, pero deja de contar.\n\n¿Por qué se anula?`)?.trim();
  if (!reason) return;
  try {
    await tesoreriaService.movements.void(movement.id, reason);
    emit("changed");
    await load();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

// ---- descargas (van con la sesión, por eso no son enlaces directos)
function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

const downloading = ref(false);
async function exportExcel() {
  downloading.value = true;
  error.value = "";
  try {
    const { data } = await tesoreriaService.movements.export(activeFilters());
    saveBlob(data, `tesoreria-${todayInColombia()}.xlsx`);
  } catch {
    error.value = "No se pudo descargar el Excel. Revisa los filtros e intenta de nuevo.";
  } finally {
    downloading.value = false;
  }
}

async function downloadReceipt(movement: TreasuryMovement) {
  error.value = "";
  try {
    const { data } = await tesoreriaService.movements.receipt(movement.id);
    const extension = data.type.includes("pdf") ? "pdf" : data.type.split("/")[1] || "jpg";
    saveBlob(data, `comprobante-${movement.id}.${extension}`);
  } catch {
    error.value = "No se pudo descargar el comprobante.";
  }
}
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div v-if="options.permissions.add" class="flex flex-wrap gap-2">
        <button class="btn-primary" :disabled="!activeAccounts.length" @click="openForm('income')"><AppIcon name="plus" :size="16" /> Entrada</button>
        <button class="btn-primary" :disabled="!activeAccounts.length" @click="openForm('expense')"><AppIcon name="plus" :size="16" /> Salida</button>
        <button class="btn-outline" :disabled="activeAccounts.length < 2" @click="openForm('transfer')">Traslado entre cuentas</button>
      </div>
      <button class="btn-outline ml-auto" :disabled="downloading" @click="exportExcel">{{ downloading ? "Descargando..." : "Descargar Excel" }}</button>
    </div>
    <p v-if="options.permissions.add && !activeAccounts.length" class="text-sm text-muted">Primero crea una cuenta en la pestaña «Cuentas».</p>

    <div class="grid gap-2 sm:grid-cols-3">
      <input v-model="filters.search" type="search" class="field" placeholder="Buscar concepto o persona…" />
      <select v-model="filters.kind" class="field" aria-label="Tipo">
        <option value="">Todos los tipos</option>
        <option v-for="(kind, key) in KINDS" :key="key" :value="key">{{ kind.label }}</option>
      </select>
      <select v-model="filters.account" class="field" aria-label="Cuenta">
        <option value="">Todas las cuentas</option>
        <option v-for="a in accounts" :key="a.id" :value="a.id">{{ accountLabel(a) }}</option>
      </select>
      <select v-model="filters.event" class="field" aria-label="Evento">
        <option value="">Todos los eventos</option>
        <option v-for="e in options.events" :key="e.id" :value="e.id">{{ e.name }}</option>
      </select>
      <label class="flex items-center gap-2 text-sm text-muted">Desde <input v-model="filters.date_from" type="date" class="field" /></label>
      <label class="flex items-center gap-2 text-sm text-muted">Hasta <input v-model="filters.date_to" type="date" class="field" /></label>
    </div>

    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
    <LoadingSpinner v-if="loading" />
    <div v-else class="divide-y divide-line rounded-xl2 border border-line bg-white">
      <div v-for="m in items" :key="m.id" class="px-4 py-3">
        <button type="button" class="flex w-full flex-wrap items-center gap-3 text-left" :aria-expanded="openId === m.id" @click="openId = openId === m.id ? null : m.id">
          <span class="rounded-full px-2.5 py-1 text-xs font-medium" :class="KINDS[m.kind].cls">{{ KINDS[m.kind].label }}</span>
          <span class="min-w-0 flex-1 basis-40">
            <span class="block font-medium text-ink" :class="m.voided_at && 'line-through opacity-60'">{{ m.concept }}</span>
            <span class="block text-xs text-muted">{{ m.date }} · {{ m.account_label }}<template v-if="m.to_account_label"> → {{ m.to_account_label }}</template></span>
          </span>
          <span v-if="m.voided_at" class="badge-rejected">Anulado</span>
          <span class="font-semibold text-ink" :class="m.voided_at && 'line-through opacity-60'">{{ KINDS[m.kind].sign }} {{ formatCOP(m.amount) }}</span>
        </button>
        <div v-if="openId === m.id" class="mt-3 space-y-2 rounded-lg bg-surface/50 p-3 text-sm text-ink">
          <p v-if="m.counterparty">{{ m.kind === "expense" ? "Pagado a" : "Recibido de" }}: {{ m.counterparty }}</p>
          <p v-if="m.category">Categoría: {{ m.category }}</p>
          <p v-if="m.event_name">Evento: {{ m.event_name }}</p>
          <p v-if="m.notes" class="whitespace-pre-line">{{ m.notes }}</p>
          <p class="text-xs text-muted">Registró {{ m.created_by_name ?? "—" }}<template v-if="m.updated_by_name"> · editó {{ m.updated_by_name }}</template></p>
          <p v-if="m.voided_at" class="text-xs text-rose-500">Anulado por {{ m.voided_by_name ?? "—" }}: {{ m.void_reason }}</p>
          <div class="flex flex-wrap gap-2">
            <button v-if="m.has_receipt" class="btn-outline !px-2 !py-1 text-xs" @click="downloadReceipt(m)">Descargar comprobante</button>
            <button v-if="options.permissions.edit && !m.voided_at" class="btn-outline !px-2 !py-1 text-xs" @click="openForm(m.kind, m)">Editar</button>
            <button v-if="options.permissions.void && !m.voided_at" class="btn-outline !px-2 !py-1 text-xs !text-rose-500" @click="voidMovement(m)">Anular</button>
          </div>
        </div>
      </div>
      <p v-if="!items.length" class="py-8 text-center text-sm text-muted">No hay movimientos con este filtro.</p>
    </div>
    <Pagination v-if="hasNext || hasPrevious" :page="page" :has-next="hasNext" :has-previous="hasPrevious" @update:page="(n: number) => { page = n; load(); }" />

    <Teleport to="body">
      <div v-if="editing" class="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 px-4 py-8">
        <form class="card max-h-[90vh] w-full max-w-lg space-y-3 overflow-y-auto p-6" @submit.prevent="save">
          <p class="text-lg font-semibold text-ink">{{ editing === "new" ? "Registrar" : "Editar" }} {{ KINDS[form.kind].label.toLowerCase() }}</p>
          <p v-if="fromPayment" class="text-xs text-muted">Viene del pago de una inscripción: puedes corregir el valor, la fecha o la cuenta.</p>
          <div class="grid gap-3 sm:grid-cols-2">
            <label class="block text-sm font-medium text-ink">Valor (COP)
              <input v-model="form.amount" inputmode="numeric" required class="field mt-1" />
              <span v-if="parseCOP(form.amount)" class="mt-1 block text-xs font-normal text-muted">{{ formatCOP(parseCOP(form.amount)!) }}</span>
            </label>
            <label class="block text-sm font-medium text-ink">Fecha
              <input v-model="form.date" type="date" required :max="todayInColombia()" class="field mt-1" />
            </label>
          </div>
          <label class="block text-sm font-medium text-ink">{{ form.kind === "income" ? "¿A qué cuenta llegó?" : "¿De qué cuenta salió?" }}
            <select v-model="form.account" required class="field mt-1">
              <option value="" disabled>Elige una cuenta</option>
              <option v-for="a in choices(form.account)" :key="a.id" :value="a.id">{{ accountLabel(a) }} ({{ formatCOP(a.balance) }})</option>
            </select>
          </label>
          <label v-if="form.kind === 'transfer'" class="block text-sm font-medium text-ink">¿A qué cuenta pasó?
            <select v-model="form.to_account" required class="field mt-1">
              <option value="" disabled>Elige una cuenta</option>
              <option v-for="a in choices(form.to_account).filter((c) => c.id !== form.account)" :key="a.id" :value="a.id">{{ accountLabel(a) }}</option>
            </select>
          </label>
          <label class="block text-sm font-medium text-ink">Concepto
            <input v-model="form.concept" required maxlength="200" class="field mt-1" placeholder="Ej. alquiler de sillas" />
          </label>
          <div v-if="form.kind !== 'transfer'" class="grid gap-3 sm:grid-cols-2">
            <label class="block text-sm font-medium text-ink">Categoría (opcional)
              <input v-model="form.category" maxlength="60" list="treasury-categories" class="field mt-1" />
              <datalist id="treasury-categories"><option v-for="c in options.categories" :key="c" :value="c" /></datalist>
            </label>
            <label class="block text-sm font-medium text-ink">{{ form.kind === "income" ? "De quién" : "A quién" }} (opcional)
              <input v-model="form.counterparty" maxlength="150" class="field mt-1" />
            </label>
          </div>
          <label v-if="form.kind !== 'transfer'" class="block text-sm font-medium text-ink">Evento (opcional)
            <select v-model="form.event" class="field mt-1" :disabled="fromPayment">
              <option value="">Ninguno</option>
              <option v-for="e in options.events" :key="e.id" :value="e.id">{{ e.name }}</option>
            </select>
          </label>
          <label class="block text-sm font-medium text-ink">Comprobante (foto o PDF, opcional)
            <input type="file" accept="image/jpeg,image/png,image/webp,application/pdf" class="mt-1 block w-full text-sm" @change="receipt = ($event.target as HTMLInputElement).files?.[0] ?? null" />
            <span v-if="editing !== 'new' && editing.has_receipt" class="mt-1 block text-xs font-normal text-muted">Ya tiene uno; si subes otro, lo reemplaza.</span>
          </label>
          <label class="block text-sm font-medium text-ink">Notas (opcional)
            <textarea v-model="form.notes" rows="2" class="field mt-1" />
          </label>
          <p v-if="formError" class="text-sm text-rose-500">{{ formError }}</p>
          <div class="flex justify-end gap-2">
            <button type="button" class="btn-ghost" @click="editing = null">Cancelar</button>
            <button class="btn-primary" :disabled="saving">{{ saving ? "Guardando..." : "Guardar" }}</button>
          </div>
        </form>
      </div>
    </Teleport>
  </div>
</template>
