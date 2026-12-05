<script setup lang="ts">
/** Dos cuentas lado a lado: cuál queda, qué dato se conserva y confirmación. */
import { duplicatesService } from "~/services/duplicates.service";
import type { DuplicateAccount, DuplicateComparison, DuplicateField } from "~/types/duplicates";

const props = defineProps<{ a: number; b: number }>();
const emit = defineEmits<{ (e: "merged", message: string): void; (e: "dismissed"): void; (e: "back"): void }>();

const FIELDS: { key: DuplicateField; label: string }[] = [
  { key: "email", label: "Correo para entrar" },
  { key: "first_name", label: "Nombres" },
  { key: "last_name", label: "Apellidos" },
  { key: "whatsapp", label: "WhatsApp" },
  { key: "document_id", label: "Cédula" },
  { key: "birth_date", label: "Cumpleaños" },
  { key: "photo", label: "Foto" },
  { key: "address", label: "Dirección" },
  { key: "department", label: "Departamento" },
  { key: "city", label: "Ciudad" },
];

const data = ref<DuplicateComparison | null>(null);
const keepId = ref(0);
/** Dato elegido por campo: id de la cuenta de la que se toma. */
const picked = reactive<Partial<Record<DuplicateField, number>>>({});
const error = ref("");
const busy = ref(false);

try {
  data.value = (await duplicatesService.compare(props.a, props.b)).data;
  keepId.value = data.value.keep;
} catch (err) {
  error.value = useErrorMessage(err);
}

const keep = computed(() => data.value?.accounts.find((u) => u.id === keepId.value));
const other = computed(() => data.value?.accounts.find((u) => u.id !== keepId.value));
const columns = computed(() => (keep.value && other.value ? [keep.value, other.value] : []));

const value = (account: DuplicateAccount, key: DuplicateField) => (key === "photo" ? (account.photo ?? "") : account[key]);
const rows = computed(() => FIELDS.filter((f) => columns.value.some((u) => value(u, f.key))));
/** Cuenta cuyo dato quedará: lo elegido, o el de la que queda (si está vacío, el de la otra). */
function chosen(key: DuplicateField): number {
  const [mine, theirs] = columns.value;
  const pick = picked[key];
  if (pick && value(columns.value.find((u) => u.id === pick)!, key)) return pick;
  return value(mine, key) || !value(theirs, key) ? mine.id : theirs.id;
}

async function merge() {
  const mine = keep.value;
  const theirs = other.value;
  if (!mine || !theirs) return;
  const choices = Object.fromEntries(rows.value.filter((f) => chosen(f.key) === theirs.id).map((f) => [f.key, "remove" as const]));
  const email = choices.email ? theirs.email : mine.email;
  if (!window.confirm(`Vas a fusionar las dos cuentas. La persona entrará con ${email} y la otra cuenta quedará desactivada. No hay botón para deshacerlo.\n\n¿Continuar?`)) return;
  busy.value = true;
  error.value = "";
  try {
    const { data: result } = await duplicatesService.merge(mine.id, theirs.id, choices);
    const left = Object.entries(result.left).map(([name, total]) => `${total} ${name}`);
    emit("merged", `Cuentas fusionadas en ${email}.${left.length ? ` Se quedaron en la cuenta desactivada por estar repetidos: ${left.join(", ")}.` : ""}`);
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    busy.value = false;
  }
}

async function dismiss() {
  if (!window.confirm("¿No son la misma persona? No se volverá a sugerir esta pareja.")) return;
  try {
    await duplicatesService.dismiss(props.a, props.b);
    emit("dismissed");
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

const when = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("es-CO", { day: "numeric", month: "short", year: "numeric" }) : "nunca");
</script>

<template>
  <div class="space-y-4">
    <button class="text-sm text-gold" @click="emit('back')">← Todas las parejas</button>
    <p v-if="error" class="text-sm text-rose-500">{{ error }}</p>

    <template v-if="data && columns.length">
      <div class="grid gap-3 sm:grid-cols-2">
        <label v-for="account in data.accounts" :key="account.id" class="card cursor-pointer p-4" :class="keepId === account.id && '!border-gold bg-gold-light/30'">
          <span class="flex items-center gap-2 text-sm font-semibold text-ink">
            <input v-model="keepId" type="radio" :value="account.id" :disabled="data.accounts.some((u) => u.id !== account.id && u.is_staff)" />
            {{ keepId === account.id ? "Esta cuenta queda" : "Dejar esta cuenta" }}
          </span>
          <span class="mt-2 block break-all text-sm text-ink">{{ account.name }} · {{ account.email }}</span>
          <span class="block text-xs text-muted">
            Último ingreso: {{ when(account.last_login) }} · creada {{ when(account.created_at) }}
            <template v-if="account.from_excel"> · datos del Excel</template>
            <template v-if="account.is_staff"> · administradora</template>
            <template v-if="!account.is_active"> · inactiva</template>
          </span>
          <span v-if="account.children.length" class="mt-2 block text-xs text-ink">
            Hijos: {{ account.children.map((c) => `${c.name}${c.birth_date ? ` (${c.birth_date})` : ""}`).join(", ") }}
          </span>
          <span v-if="account.counts && Object.keys(account.counts).length" class="mt-1 block text-xs text-muted">
            Tiene: {{ Object.entries(account.counts).map(([name, total]) => `${total} ${name}`).join(", ") }}
          </span>
        </label>
      </div>

      <div class="card divide-y divide-line">
        <p class="px-4 py-3 text-sm text-muted">Marca el dato que quieres conservar. Los vacíos se completan solos.</p>
        <fieldset v-for="field in rows" :key="field.key" class="px-4 py-3">
          <legend class="sr-only">{{ field.label }}</legend>
          <p class="text-xs font-semibold uppercase tracking-wide text-muted" aria-hidden="true">{{ field.label }}</p>
          <div class="mt-1 grid gap-2 sm:grid-cols-2">
            <label v-for="account in columns" :key="account.id" class="flex min-w-0 items-center gap-2 text-sm" :class="value(account, field.key) ? 'text-ink' : 'text-muted'">
              <input type="radio" :name="field.key" :checked="chosen(field.key) === account.id" :disabled="!value(account, field.key)" @change="picked[field.key] = account.id" />
              <img v-if="field.key === 'photo' && account.photo" :src="account.photo" alt="" class="h-10 w-10 rounded-full object-cover" />
              <span v-else class="break-all">{{ value(account, field.key) || "vacío" }}</span>
            </label>
          </div>
        </fieldset>
      </div>

      <p class="text-xs text-muted">
        Hijos, festejos, emprendimientos, inscripciones, préstamos y lo demás pasan a la cuenta que queda. Los hijos con el mismo primer nombre se unen
        (si no tienen fechas de nacimiento distintas). La contraseña es la de la cuenta que queda; si no la recuerda, puedes restablecerla en Usuarios.
      </p>
      <div class="flex flex-wrap gap-2">
        <button class="btn-primary" :disabled="busy" @click="merge">{{ busy ? "Fusionando..." : "Fusionar cuentas" }}</button>
        <button class="btn-outline" :disabled="busy" @click="dismiss">No son la misma persona</button>
      </div>
    </template>
  </div>
</template>
