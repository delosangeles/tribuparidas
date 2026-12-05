<script setup lang="ts">
import { duplicatesService } from "~/services/duplicates.service";
import { userService } from "~/services/user.service";
import type { User } from "~/types";
import type { DuplicatePair, MergeHistoryRow } from "~/types/duplicates";

definePageMeta({ layout: "admin", middleware: "superadmin" });

const REASONS = { whatsapp: "mismo WhatsApp", name: "mismo nombre", document: "misma cédula" } as const;

const pairs = ref<DuplicatePair[]>([]);
const history = ref<MergeHistoryRow[]>([]);
const open = ref<{ a: number; b: number } | null>(null);
const loading = ref(false);
const error = ref("");
const message = ref("");

async function load() {
  loading.value = !pairs.value.length;
  try {
    const [p, h] = await Promise.all([duplicatesService.list(), duplicatesService.history()]);
    pairs.value = p.data;
    history.value = h.data;
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    loading.value = false;
  }
}
await load();

function done(text = "") {
  open.value = null;
  message.value = text;
  load();
}

// Comparar a mano dos cuentas que el sistema no sugirió.
const manual = ref<User[]>([]);
const search = ref("");
const results = ref<User[]>([]);
let timer: ReturnType<typeof setTimeout> | null = null;
watch(search, (value) => {
  if (timer) clearTimeout(timer);
  if (value.trim().length < 2) {
    results.value = [];
    return;
  }
  timer = setTimeout(async () => {
    try {
      const { data } = await userService.adminList({ search: value.trim() });
      results.value = data.results.filter((u) => !manual.value.some((m) => m.id === u.id));
    } catch (err) {
      error.value = useErrorMessage(err);
    }
  }, 300);
});
const fullName = (u: User) => `${u.first_name} ${u.last_name}`.trim() || u.email;
function pick(user: User) {
  manual.value.push(user);
  search.value = "";
  results.value = [];
  if (manual.value.length === 2) {
    open.value = { a: manual.value[0].id, b: manual.value[1].id };
    manual.value = [];
    message.value = "";
  }
}
</script>

<template>
  <div>
    <h1 class="text-2xl font-bold text-ink">Cuentas repetidas</h1>
    <p class="mt-1 max-w-2xl text-sm text-muted">
      Revisa cada pareja y fusiónala solo si es la misma persona. Compartir WhatsApp no siempre significa que lo sea.
    </p>
    <p v-if="message" class="mt-4 rounded-xl2 bg-emerald-50 px-4 py-3 text-sm text-emerald-700" role="status">{{ message }}</p>
    <p v-if="error" class="mt-4 text-sm text-rose-500">{{ error }}</p>

    <DuplicateCompare v-if="open" :key="`${open.a}-${open.b}`" :a="open.a" :b="open.b" class="mt-5" @back="open = null" @merged="done" @dismissed="done('Pareja descartada.')" />
    <LoadingSpinner v-else-if="loading" />
    <div v-else class="mt-5 space-y-8">
      <section>
        <p class="font-semibold text-ink">Posibles repetidas ({{ pairs.length }})</p>
        <p v-if="!pairs.length" class="mt-2 text-sm text-muted">No quedan parejas por revisar.</p>
        <div v-else class="mt-3 divide-y divide-line rounded-xl2 border border-line bg-white">
          <div v-for="pair in pairs" :key="`${pair.accounts[0].id}-${pair.accounts[1].id}`" class="flex flex-wrap items-center gap-3 px-4 py-3">
            <div class="min-w-0 flex-1 basis-64">
              <p v-for="account in pair.accounts" :key="account.id" class="break-all text-sm text-ink">
                {{ account.name }} <span class="text-xs text-muted">{{ account.email }}{{ account.last_login ? "" : " · nunca ha entrado" }}</span>
              </p>
            </div>
            <span v-for="reason in pair.reasons" :key="reason" class="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700">{{ REASONS[reason] }}</span>
            <button class="btn-outline !px-3 !py-1 text-xs" @click="open = { a: pair.accounts[0].id, b: pair.accounts[1].id }; message = ''">Revisar</button>
          </div>
        </div>
      </section>

      <section class="max-w-lg">
        <p class="font-semibold text-ink">Comparar otras dos cuentas</p>
        <p v-if="manual.length" class="mt-2 flex items-center justify-between rounded-xl2 border border-line px-3 py-2 text-sm text-ink">
          {{ fullName(manual[0]) }} <button class="text-xs text-gold" @click="manual = []">Quitar</button>
        </p>
        <input v-model="search" type="search" class="field mt-2" :placeholder="manual.length ? 'Busca la segunda cuenta…' : 'Busca la primera cuenta…'" />
        <ul v-if="results.length" class="mt-1 max-h-48 overflow-y-auto rounded-xl2 border border-line bg-white text-sm">
          <li v-for="u in results" :key="u.id">
            <button type="button" class="w-full px-3 py-2 text-left hover:bg-gold-light" @click="pick(u)">{{ fullName(u) }} <span class="text-xs text-muted">{{ u.email }}</span></button>
          </li>
        </ul>
      </section>

      <section v-if="history.length">
        <p class="font-semibold text-ink">Fusiones hechas</p>
        <ul class="mt-2 space-y-1 text-sm text-muted">
          <li v-for="row in history" :key="row.id" class="break-all">
            {{ new Date(row.created_at).toLocaleDateString("es-CO") }} · {{ row.removed.email }} → {{ row.kept.name }} ({{ row.kept.email }})
          </li>
        </ul>
      </section>
    </div>
  </div>
</template>
