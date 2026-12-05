<script setup lang="ts">
import { prestamosService } from "~/services/prestamos.service";
import { userService } from "~/services/user.service";
import type { User } from "~/types";
import type { LoanAccessRow } from "~/types/prestamos";

const PERMS = [
  { key: "can_add", label: "Crear y registrar pagos" },
  { key: "can_approve", label: "Aprobar comprobantes" },
  { key: "can_edit", label: "Editar" },
  { key: "can_void", label: "Anular" },
] as const;

const rows = ref<LoanAccessRow[]>([]);
const error = ref("");
const search = ref("");
const results = ref<User[]>([]);

async function load() {
  try {
    rows.value = (await prestamosService.access.list()).data;
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}
load();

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
      const taken = new Set(rows.value.map((r) => r.user));
      results.value = data.results.filter((u) => !u.is_superuser && !taken.has(u.id) && u.is_active !== false);
    } catch (err) {
      error.value = useErrorMessage(err);
    }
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

const permsOf = (row: LoanAccessRow) => ({ can_add: row.can_add, can_approve: row.can_approve, can_edit: row.can_edit, can_void: row.can_void });

function add(user: User) {
  search.value = "";
  results.value = [];
  // Entra solo a ver; lo demás se marca después.
  run(() => prestamosService.access.save(user.id, { can_add: false, can_approve: false, can_edit: false, can_void: false }));
}

function toggle(row: LoanAccessRow, key: (typeof PERMS)[number]["key"]) {
  run(() => prestamosService.access.save(row.user, { ...permsOf(row), [key]: !row[key] }));
}

function remove(row: LoanAccessRow) {
  if (window.confirm(`¿Quitarle a ${row.name} el acceso a préstamos?`)) run(() => prestamosService.access.remove(row.user));
}
</script>

<template>
  <div class="space-y-4">
    <p class="max-w-2xl text-sm text-muted">
      Solo tú y las personas de esta lista administran préstamos; ser administradora no basta. Quien está en la lista ve todos los préstamos y
      comprobantes. Quien recibe un préstamo solo ve el suyo. Mientras el módulo no esté activado en «Lanzamiento», solo lo ves tú.
    </p>
    <div class="max-w-lg">
      <input v-model="search" type="search" class="field" placeholder="Dar acceso: busca por nombre o correo…" />
      <ul v-if="results.length" class="mt-1 max-h-48 overflow-y-auto rounded-xl2 border border-line bg-white text-sm">
        <li v-for="u in results" :key="u.id">
          <button type="button" class="w-full px-3 py-2 text-left hover:bg-gold-light" @click="add(u)">
            {{ `${u.first_name} ${u.last_name}`.trim() || u.email }} <span class="text-xs text-muted">{{ u.email }}</span>
          </button>
        </li>
      </ul>
    </div>
    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>
    <div v-if="rows.length" class="divide-y divide-line rounded-xl2 border border-line bg-white">
      <div v-for="row in rows" :key="row.user" class="flex flex-wrap items-center gap-x-5 gap-y-2 px-4 py-3">
        <div class="min-w-0 flex-1 basis-48">
          <p class="font-medium text-ink">{{ row.name }}</p>
          <p class="text-xs text-muted">{{ row.email }} · puede ver</p>
        </div>
        <label v-for="p in PERMS" :key="p.key" class="flex items-center gap-2 text-sm text-ink">
          <input type="checkbox" class="h-4 w-4 rounded border-line" :checked="row[p.key]" @change="toggle(row, p.key)" /> {{ p.label }}
        </label>
        <button class="btn-outline !px-2 !py-1 text-xs !text-rose-500" @click="remove(row)">Quitar acceso</button>
      </div>
    </div>
    <p v-else class="text-sm text-muted">Todavía no le has dado acceso a nadie.</p>
  </div>
</template>
