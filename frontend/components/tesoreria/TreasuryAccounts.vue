<script setup lang="ts">
import { tesoreriaService } from "~/services/tesoreria.service";
import type { AccountKind, BalanceConfirmation, TreasuryAccount, TreasuryAccountPayload, TreasuryOptions } from "~/types/tesoreria";
import { formatCOP, parseCOP, totalsBy } from "~/utils/treasury";

const props = defineProps<{ accounts: TreasuryAccount[]; options: TreasuryOptions }>();
const emit = defineEmits<{ (e: "changed"): void }>();

const KINDS: Record<AccountKind, string> = { bank: "Cuenta bancaria", wallet: "Billetera digital", cash: "Efectivo", other: "Otro" };

const total = computed(() => props.accounts.reduce((sum, a) => sum + a.balance, 0));
const summaries = computed(() => [
  { title: "Quién lo tiene", rows: totalsBy(props.accounts, "holder_name") },
  { title: "En qué entidad", rows: totalsBy(props.accounts, "entity") },
]);
// Las inactivas solo se muestran si todavía tienen saldo, o si se piden.
const showInactive = ref(false);
const visible = computed(() => props.accounts.filter((a) => a.is_active || a.balance !== 0 || showInactive.value));
const hiddenCount = computed(() => props.accounts.length - visible.value.length);

const error = ref("");
const saving = ref(false);

// ---- crear / editar cuenta
const editing = ref<number | "new" | null>(null);
const emptyForm = () => ({ holder_name: "", holder: null as number | null, entity: "", kind: "wallet" as AccountKind, reference: "", opening_balance: "0", is_active: true, notes: "" });
const form = reactive(emptyForm());

function openForm(account?: TreasuryAccount) {
  Object.assign(form, emptyForm(), account ? { ...account, opening_balance: String(account.opening_balance) } : {});
  editing.value = account?.id ?? "new";
  error.value = "";
}

async function run(task: () => Promise<unknown>, done: () => void) {
  saving.value = true;
  error.value = "";
  try {
    await task();
    done();
    emit("changed");
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    saving.value = false;
  }
}

function save() {
  const payload: TreasuryAccountPayload = {
    holder_name: form.holder_name,
    holder: form.holder,
    entity: form.entity,
    kind: form.kind,
    reference: form.reference,
    opening_balance: parseCOP(form.opening_balance) ?? 0,
    is_active: form.is_active,
    notes: form.notes,
  };
  const id = editing.value;
  run(
    () => (id === "new" ? tesoreriaService.accounts.create(payload) : tesoreriaService.accounts.update(id as number, payload)),
    () => (editing.value = null),
  );
}

function remove(account: TreasuryAccount) {
  if (!window.confirm(`¿Eliminar la cuenta «${account.holder_name} · ${account.entity}»?`)) return;
  run(() => tesoreriaService.accounts.remove(account.id), () => {});
}

// ---- confirmar saldo
const confirming = ref<TreasuryAccount | null>(null);
const declared = ref("");
const note = ref("");

function openConfirm(account: TreasuryAccount) {
  confirming.value = account;
  declared.value = "";
  note.value = "";
  error.value = "";
}

function sendConfirm() {
  const account = confirming.value;
  const value = parseCOP(declared.value);
  if (!account) return;
  if (value === null) {
    error.value = "Escribe cuánto hay en esa cuenta.";
    return;
  }
  run(() => tesoreriaService.accounts.confirm(account.id, { declared_balance: value, note: note.value }), () => (confirming.value = null));
}

const history = ref<{ id: number; rows: BalanceConfirmation[] } | null>(null);
async function toggleHistory(account: TreasuryAccount) {
  if (history.value?.id === account.id) {
    history.value = null;
    return;
  }
  try {
    history.value = { id: account.id, rows: (await tesoreriaService.accounts.confirmations(account.id)).data };
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}
watch(() => props.accounts, () => (history.value = null));

const when = (iso: string) => new Date(iso).toLocaleDateString("es-CO", { day: "numeric", month: "short", year: "numeric" });
const differenceText = (c: BalanceConfirmation) => (c.difference === 0 ? "cuadra" : `${c.difference > 0 ? "sobran" : "faltan"} ${formatCOP(Math.abs(c.difference))}`);
</script>

<template>
  <div class="space-y-6">
    <div class="grid gap-4 md:grid-cols-3">
      <div class="card p-5">
        <p class="text-xs font-semibold uppercase tracking-wide text-muted">Dinero de la tribu</p>
        <p class="mt-2 text-3xl font-bold" :class="total < 0 ? 'text-rose-500' : 'text-ink'">{{ formatCOP(total) }}</p>
      </div>
      <div v-for="summary in summaries" :key="summary.title" class="card p-5">
        <p class="text-xs font-semibold uppercase tracking-wide text-muted">{{ summary.title }}</p>
        <ul class="mt-2 space-y-1 text-sm">
          <li v-for="row in summary.rows" :key="row.label" class="flex justify-between gap-3">
            <span class="truncate text-ink">{{ row.label }}</span>
            <span class="shrink-0 font-medium" :class="row.total < 0 ? 'text-rose-500' : 'text-ink'">{{ formatCOP(row.total) }}</span>
          </li>
          <li v-if="!summary.rows.length" class="text-muted">Sin cuentas todavía.</li>
        </ul>
      </div>
    </div>

    <div class="flex flex-wrap items-center justify-between gap-2">
      <p class="font-semibold text-ink">Cuentas</p>
      <button v-if="options.permissions.edit" class="btn-primary" @click="openForm()"><AppIcon name="plus" :size="16" /> Nueva cuenta</button>
    </div>
    <p v-if="error && !editing && !confirming" class="text-sm text-rose-500">{{ error }}</p>

    <p v-if="!accounts.length" class="card p-6 text-sm text-muted">
      Empieza creando una cuenta por cada lugar donde hay dinero de la tribu: quién lo tiene, en qué entidad y cuánto hay hoy.
    </p>
    <div v-else class="grid gap-4 md:grid-cols-2">
      <article v-for="account in visible" :key="account.id" class="card p-5">
        <div class="flex items-start justify-between gap-3">
          <div class="min-w-0">
            <p class="font-semibold text-ink">{{ account.holder_name }}</p>
            <p class="text-sm text-muted">{{ account.entity }}<template v-if="account.reference"> · {{ account.reference }}</template> · {{ KINDS[account.kind] }}</p>
          </div>
          <span v-if="!account.is_active" class="badge-rejected">Inactiva</span>
        </div>
        <p class="mt-3 text-2xl font-bold" :class="account.balance < 0 ? 'text-rose-500' : 'text-ink'">{{ formatCOP(account.balance) }}</p>
        <p v-if="account.balance < 0" class="text-xs text-rose-500">El saldo quedó en negativo: revisa si falta registrar una entrada.</p>
        <p v-if="account.last_confirmation" class="mt-1 text-xs" :class="account.last_confirmation.difference ? 'text-amber-700' : 'text-emerald-600'">
          Confirmado el {{ when(account.last_confirmation.created_at) }} por {{ account.last_confirmation.confirmed_by_name }}: {{ differenceText(account.last_confirmation) }}
        </p>
        <p v-else class="mt-1 text-xs text-muted">Saldo sin confirmar todavía.</p>
        <p v-if="account.notes" class="mt-2 text-xs text-muted">{{ account.notes }}</p>

        <div class="mt-3 flex flex-wrap gap-2">
          <button v-if="account.can_confirm" class="btn-outline !px-2 !py-1 text-xs" @click="openConfirm(account)">Confirmar saldo</button>
          <button v-if="account.last_confirmation" class="btn-ghost !px-2 !py-1 text-xs" @click="toggleHistory(account)">Historial</button>
          <template v-if="options.permissions.edit">
            <button class="btn-ghost !px-2 !py-1 text-xs" @click="openForm(account)">Editar</button>
            <button class="btn-ghost !px-2 !py-1 text-xs !text-rose-500" @click="remove(account)">Eliminar</button>
          </template>
        </div>
        <ul v-if="history?.id === account.id" class="mt-3 space-y-1 border-t border-line pt-3 text-xs text-muted">
          <li v-for="c in history.rows" :key="c.id">
            {{ when(c.created_at) }} · {{ c.confirmed_by_name }} declaró {{ formatCOP(c.declared_balance) }} ({{ differenceText(c) }})<template v-if="c.note">: {{ c.note }}</template>
          </li>
        </ul>
      </article>
    </div>
    <button v-if="hiddenCount || showInactive" class="text-sm text-gold" @click="showInactive = !showInactive">
      {{ showInactive ? "Ocultar inactivas" : `Ver inactivas (${hiddenCount})` }}
    </button>

    <Teleport to="body">
      <div v-if="editing !== null" class="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 px-4 py-8">
        <form class="card max-h-[90vh] w-full max-w-lg space-y-3 overflow-y-auto p-6" @submit.prevent="save">
          <p class="text-lg font-semibold text-ink">{{ editing === "new" ? "Nueva cuenta" : "Editar cuenta" }}</p>
          <label class="block text-sm font-medium text-ink">Quién tiene el dinero
            <input v-model="form.holder_name" required maxlength="120" class="field mt-1" placeholder="Nombre de la persona" />
          </label>
          <label class="block text-sm font-medium text-ink">Su cuenta en la página (opcional)
            <select v-model="form.holder" class="field mt-1">
              <option :value="null">Sin enlazar</option>
              <option v-for="person in options.team" :key="person.id" :value="person.id">{{ person.name }}</option>
            </select>
            <span class="mt-1 block text-xs font-normal text-muted">Enlazada, puede confirmar ella misma el saldo. Solo aparecen quienes tienen acceso a la tesorería.</span>
          </label>
          <div class="grid gap-3 sm:grid-cols-2">
            <label class="block text-sm font-medium text-ink">Entidad
              <input v-model="form.entity" required maxlength="80" class="field mt-1" placeholder="Nequi, Bancolombia, Efectivo…" />
            </label>
            <label class="block text-sm font-medium text-ink">Tipo
              <select v-model="form.kind" class="field mt-1">
                <option v-for="(label, key) in KINDS" :key="key" :value="key">{{ label }}</option>
              </select>
            </label>
            <label class="block text-sm font-medium text-ink">Referencia (opcional)
              <input v-model="form.reference" maxlength="60" class="field mt-1" placeholder="Terminada en 1234" />
            </label>
            <label class="block text-sm font-medium text-ink">Saldo inicial (COP)
              <input v-model="form.opening_balance" inputmode="numeric" class="field mt-1" />
              <span class="mt-1 block text-xs font-normal text-muted">Lo que había antes del primer movimiento que registres.</span>
            </label>
          </div>
          <label class="block text-sm font-medium text-ink">Notas
            <textarea v-model="form.notes" rows="2" class="field mt-1" />
          </label>
          <label class="flex items-center gap-2 text-sm text-ink"><input v-model="form.is_active" type="checkbox" class="h-4 w-4 rounded border-line" /> Cuenta activa</label>
          <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
          <div class="flex justify-end gap-2">
            <button type="button" class="btn-ghost" @click="editing = null">Cancelar</button>
            <button class="btn-primary" :disabled="saving">{{ saving ? "Guardando..." : "Guardar" }}</button>
          </div>
        </form>
      </div>

      <div v-if="confirming" class="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 px-4">
        <form class="card w-full max-w-sm space-y-3 p-6" @submit.prevent="sendConfirm">
          <p class="text-lg font-semibold text-ink">Confirmar saldo</p>
          <p class="text-sm text-muted">{{ confirming.holder_name }} · {{ confirming.entity }}. Según los registros hay {{ formatCOP(confirming.balance) }}.</p>
          <label class="block text-sm font-medium text-ink">¿Cuánto hay realmente?
            <input v-model="declared" inputmode="numeric" class="field mt-1" />
          </label>
          <label class="block text-sm font-medium text-ink">Nota (opcional)
            <input v-model="note" maxlength="300" class="field mt-1" />
          </label>
          <p class="text-xs text-muted">Confirmar no cambia el saldo: si no cuadra, queda anotada la diferencia para revisarla.</p>
          <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
          <div class="flex justify-end gap-2">
            <button type="button" class="btn-ghost" @click="confirming = null">Cancelar</button>
            <button class="btn-primary" :disabled="saving">Confirmar</button>
          </div>
        </form>
      </div>
    </Teleport>
  </div>
</template>
