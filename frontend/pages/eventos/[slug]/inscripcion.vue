<script setup lang="ts">
import { eventRegistrationService } from "~/services/events.service";
import type { PublicEventPage } from "~/types";

// Pública: usuarias y visitantes. Con ?token= se edita una inscripción ya enviada.
const route = useRoute();
const router = useRouter();
const authStore = useAuthStore();
const slug = String(route.params.slug);
const storageKey = `tp_inscripcion_${slug}`;

const page = ref<PublicEventPage | null>(null);
const loading = ref(true);
const loadError = ref("");
const saving = ref(false);
const errors = ref<Record<string, string>>({});
const sent = ref("");
const copied = ref(false);

const form = reactive({ name: "", whatsapp: "", website: "" });
const answers = reactive<Record<string, any>>({});
const files = reactive<Record<string, File>>({});
const proof = ref<File | null>(null);

const registration = computed(() => page.value?.registration ?? null);
const locked = computed(() => registration.value?.status === "rejected");
const closed = computed(() => !page.value?.event.registration_open);
/** Con inscripciones cerradas quien ya se inscribió solo puede subir el comprobante. */
const dataDisabled = computed(() => locked.value || closed.value);
const proofVerified = computed(() => registration.value?.payment_status === "verified");

const editLink = computed(() => {
  if (!registration.value || !import.meta.client) return "";
  const href = router.resolve({ path: `/eventos/${slug}/inscripcion`, query: { token: registration.value.edit_token } }).href;
  return `${window.location.origin}${href}`;
});

// El navegador puede bloquear el almacenamiento (modo privado): nunca debe romper el formulario.
function remembered(): string {
  try {
    return localStorage.getItem(storageKey) ?? "";
  } catch {
    return "";
  }
}
function remember(token: string) {
  try {
    if (token) localStorage.setItem(storageKey, token);
    else localStorage.removeItem(storageKey);
  } catch {
    /* sin almacenamiento: queda el enlace privado en pantalla */
  }
}

const isSystem = (kind: string) => ["my_business", "business", "category"].includes(kind);

function fill(data: PublicEventPage) {
  page.value = data;
  const reg = data.registration;
  form.name = reg?.name ?? data.prefill?.name ?? "";
  form.whatsapp = reg?.whatsapp ?? data.prefill?.whatsapp ?? "";
  for (const key of Object.keys(answers)) delete answers[key];
  for (const key of Object.keys(files)) delete files[key];
  proof.value = null;
  for (const field of data.fields) {
    let saved: unknown = reg?.answers[String(field.id)];
    if (isSystem(field.kind) && saved && typeof saved === "object") {
      const chosen = saved as { id: number; name: string };
      if (!field.choices.some((c) => c.id === chosen.id)) field.choices.push(chosen); // ya no está disponible: se conserva
      saved = chosen.id;
    }
    // «Mi emprendimiento» con uno solo: queda elegido.
    if (saved === undefined && !reg && field.kind === "my_business" && field.choices.length === 1) saved = field.choices[0].id;
    answers[field.id] = saved ?? (field.kind === "multi" ? [] : field.kind === "yes_no" ? null : "");
  }
}

async function load() {
  loading.value = true;
  loadError.value = "";
  const fromLink = String(route.query.token ?? "");
  const token = fromLink || (authStore.isAuthenticated ? "" : remembered());
  try {
    if (token) {
      try {
        const { data } = await eventRegistrationService.byToken(token);
        if (data.event.slug === slug) return fill(data);
      } catch (err) {
        if (fromLink) throw err;
      }
      remember("");
    }
    fill((await eventRegistrationService.form(slug)).data);
  } catch (err: any) {
    loadError.value = err?.response?.status === 404 ? "Este formulario no está disponible todavía o el enlace no es válido." : useErrorMessage(err);
  } finally {
    loading.value = false;
  }
}
onMounted(load);

async function pickFile(event: Event, assign: (file: File | null) => void, key: string) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0] ?? null;
  delete errors.value[key];
  if (!file) return assign(null);
  try {
    // Los PDF van tal cual; las fotos se comprimen (y HEIC se convierte) antes de subir.
    assign(file.type === "application/pdf" ? file : await compressImage(file));
  } catch (err) {
    input.value = "";
    assign(null);
    errors.value[key] = err instanceof Error ? err.message : "No pudimos leer el archivo.";
  }
}

function buildData(): FormData {
  const data = new FormData();
  if (!dataDisabled.value) {
    data.append("name", form.name.trim());
    data.append("whatsapp", form.whatsapp.trim());
    const clean = Object.fromEntries(
      (page.value?.fields ?? [])
        .filter((f) => f.kind !== "file")
        .map((f) => [f.id, answers[f.id]])
        .filter(([, value]) => value !== null && value !== "")
    );
    data.append("answers", JSON.stringify(clean));
    for (const [id, file] of Object.entries(files)) data.append(`file_${id}`, file);
  }
  if (proof.value) data.append("payment_proof", proof.value);
  return data;
}

async function submit() {
  errors.value = {};
  sent.value = "";
  if (dataDisabled.value && !proof.value) {
    errors.value.detail = "Elige tu comprobante para subirlo.";
    return;
  }
  saving.value = true;
  const editing = registration.value;
  try {
    const data = buildData();
    if (!editing) data.append("website", form.website);
    const response = editing
      ? await eventRegistrationService.update(editing.edit_token, data)
      : await eventRegistrationService.create(slug, data);
    fill(response.data);
    const token = response.data.registration!.edit_token;
    if (!authStore.isAuthenticated) remember(token);
    router.replace({ query: { token } });
    sent.value = editing ? "Guardamos tus cambios." : "¡Recibimos tu inscripción! Queda pendiente de aprobación.";
    window.scrollTo({ top: 0, behavior: "smooth" });
  } catch (err: any) {
    const body = err?.response?.data;
    if (body && typeof body === "object" && !body.detail) {
      errors.value = Object.fromEntries(Object.entries(body).map(([k, v]) => [k, Array.isArray(v) ? String(v[0]) : String(v)]));
      errors.value.detail = "Revisa los campos marcados.";
    } else if (err?.response?.status === 429) {
      errors.value.detail = "Hiciste muchos envíos seguidos. Intenta de nuevo en un rato.";
    } else {
      errors.value.detail = useErrorMessage(err);
    }
  } finally {
    saving.value = false;
  }
}

function registerAnother() {
  remember("");
  sent.value = "";
  router.replace({ query: {} }).then(load);
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(editLink.value);
    copied.value = true;
  } catch {
    copied.value = false;
  }
}

const STATUS_TEXT = {
  pending: "Tu inscripción está pendiente de aprobación.",
  approved: "Tu inscripción está aprobada. ¡Te esperamos!",
  rejected: "Tu inscripción no pudo ser aprobada. Escríbenos si tienes dudas.",
};
const PAYMENT_TEXT: Record<string, string> = {
  missing: "Nos falta tu comprobante de pago.",
  uploaded: "Recibimos tu comprobante; lo estamos revisando.",
  verified: "Tu pago está verificado.",
  rejected: "No pudimos validar tu comprobante: sube uno nuevo.",
};
const money = (value: number) => new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 }).format(value);
const day = (value: string) => new Date(`${value}T00:00:00`).toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" });
</script>

<template>
  <div class="mx-auto w-full max-w-2xl px-4 py-8">
    <LoadingSpinner v-if="loading" />
    <p v-else-if="loadError" class="card p-6 text-center text-muted">{{ loadError }}</p>

    <template v-else-if="page">
      <p v-if="page.preview" class="mb-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
        Vista previa del equipo: el módulo de Eventos todavía no se ha lanzado.
      </p>

      <h1 class="text-2xl font-bold text-ink">{{ page.event.name }}</h1>
      <p class="mt-1 text-sm text-muted">
        {{ day(page.event.starts_on) }}<span v-if="page.event.ends_on"> al {{ day(page.event.ends_on) }}</span>
        <span v-if="page.event.location"> · {{ page.event.location }}</span>
      </p>
      <p v-if="page.event.description" class="mt-3 whitespace-pre-line text-sm text-ink">{{ page.event.description }}</p>

      <div v-if="sent" class="mt-4 rounded-lg bg-emerald-50 px-4 py-3 text-sm text-emerald-700" role="status">{{ sent }}</div>

      <div v-if="registration" class="card mt-4 space-y-2 p-4 text-sm">
        <p class="font-medium text-ink">{{ STATUS_TEXT[registration.status] }}</p>
        <p v-if="PAYMENT_TEXT[registration.payment_status] && !locked" class="text-muted">{{ PAYMENT_TEXT[registration.payment_status] }}</p>
        <p class="text-muted">Guarda este enlace privado para ver o editar tu inscripción. No lo compartas.</p>
        <p class="break-all text-xs text-ink">{{ editLink }}</p>
        <button type="button" class="btn-outline !px-2 !py-1 text-xs" @click="copyLink">{{ copied ? "Copiado" : "Copiar enlace" }}</button>
        <button v-if="!authStore.isAuthenticated && !closed" type="button" class="btn-ghost !px-2 !py-1 text-xs" @click="registerAnother">
          Inscribir a otra persona
        </button>
      </div>

      <p v-if="closed && !registration" class="card mt-4 p-6 text-center text-muted">Las inscripciones de este evento están cerradas.</p>

      <form v-else-if="!locked" class="card mt-4 space-y-4 p-5" @submit.prevent="submit">
        <p v-if="closed" class="text-sm text-muted">Las inscripciones están cerradas: solo puedes subir tu comprobante.</p>

        <fieldset :disabled="dataDisabled" class="space-y-4">
          <p v-if="!registration && page.prefill" class="text-xs text-muted">Tomamos tu nombre y WhatsApp de tu cuenta; puedes cambiarlos para este evento.</p>
          <p v-else-if="!registration && !authStore.isAuthenticated" class="text-xs text-muted">
            ¿Tienes cuenta?
            <NuxtLink :to="{ path: '/login', query: { redirect: route.fullPath } }" class="text-gold underline">Inicia sesión</NuxtLink>
            y llenamos tus datos.
          </p>
          <label class="block text-sm">
            <span class="font-medium text-ink">Nombre completo *</span>
            <input v-model="form.name" class="input mt-1" required maxlength="200" autocomplete="name" />
            <span v-if="errors.name" class="text-xs text-rose-500">{{ errors.name }}</span>
          </label>
          <label class="block text-sm">
            <span class="font-medium text-ink">WhatsApp *</span>
            <input v-model="form.whatsapp" type="tel" class="input mt-1" required maxlength="30" autocomplete="tel" placeholder="+57 300 000 0000" />
            <span v-if="errors.whatsapp" class="text-xs text-rose-500">{{ errors.whatsapp }}</span>
          </label>

          <div v-for="field in page.fields" :key="field.id" class="text-sm">
            <p class="font-medium text-ink">{{ field.label }}<span v-if="field.required"> *</span></p>
            <p v-if="field.help_text" class="text-xs text-muted">{{ field.help_text }}</p>

            <div v-if="field.kind === 'yes_no'" class="mt-1 flex gap-5">
              <label class="flex items-center gap-2"><input v-model="answers[field.id]" type="radio" :value="true" :name="`f${field.id}`" :required="field.required" /> Sí</label>
              <label class="flex items-center gap-2"><input v-model="answers[field.id]" type="radio" :value="false" :name="`f${field.id}`" /> No</label>
            </div>
            <div v-else-if="field.kind === 'choice' || field.kind === 'attendance'" class="mt-1 space-y-1">
              <label v-for="option in field.options" :key="option" class="flex items-center gap-2">
                <input v-model="answers[field.id]" type="radio" :value="option" :name="`f${field.id}`" :required="field.required" /> {{ option }}
              </label>
            </div>
            <div v-else-if="field.kind === 'multi'" class="mt-1 space-y-1">
              <label v-for="option in field.options" :key="option" class="flex items-center gap-2">
                <input v-model="answers[field.id]" type="checkbox" :value="option" /> {{ option }}
              </label>
            </div>
            <template v-else-if="isSystem(field.kind)">
              <p v-if="field.kind === 'my_business' && !field.choices.length" class="mt-1 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-800">
                <template v-if="!authStore.isAuthenticated && !registration">
                  <NuxtLink :to="{ path: '/login', query: { redirect: route.fullPath } }" class="font-medium underline">Inicia sesión</NuxtLink>
                  con la cuenta dueña de tu emprendimiento para elegirlo.
                </template>
                <template v-else>No tienes un emprendimiento registrado y aprobado en tu cuenta.</template>
              </p>
              <select v-else v-model="answers[field.id]" class="input mt-1" :required="field.required" :aria-label="field.label">
                <option value="">Elige una opción</option>
                <option v-for="choice in field.choices" :key="choice.id" :value="choice.id">{{ choice.name }}</option>
              </select>
            </template>
            <textarea v-else-if="field.kind === 'textarea'" v-model="answers[field.id]" class="input mt-1 !rounded-2xl" rows="3" maxlength="3000" :required="field.required" :aria-label="field.label" />
            <template v-else-if="field.kind === 'file'">
              <a v-if="registration?.files[field.id]" :href="registration.files[field.id]" target="_blank" rel="noopener noreferrer" class="block text-gold underline">Ver el archivo enviado</a>
              <input
                type="file"
                class="mt-1 block w-full text-sm"
                accept="image/*,.heic,.heif,application/pdf"
                :required="field.required && !registration?.files[field.id]"
                :aria-label="field.label"
                @change="pickFile($event, (f) => (f ? (files[field.id] = f) : delete files[field.id]), `field_${field.id}`)"
              />
            </template>
            <input
              v-else
              v-model="answers[field.id]"
              class="input mt-1"
              :type="field.kind === 'number' ? 'number' : field.kind === 'date' ? 'date' : 'text'"
              :min="field.kind === 'number' ? 0 : undefined"
              :maxlength="field.kind === 'text' ? 300 : undefined"
              :required="field.required"
              :aria-label="field.label"
            />
            <span v-if="errors[`field_${field.id}`]" class="text-xs text-rose-500">{{ errors[`field_${field.id}`] }}</span>
          </div>
        </fieldset>

        <div v-if="page.event.has_fee" class="rounded-xl2 border border-line p-4 text-sm">
          <p class="font-medium text-ink">
            Cuota<span v-if="page.event.fee_amount">: {{ money(page.event.fee_amount) }}</span>
          </p>
          <p v-if="page.event.payment_info" class="mt-1 whitespace-pre-line text-muted">{{ page.event.payment_info }}</p>
          <a v-if="registration?.payment_proof" :href="registration.payment_proof" target="_blank" rel="noopener noreferrer" class="mt-2 block text-gold underline">Ver el comprobante enviado</a>
          <template v-if="!proofVerified">
            <p class="mt-3 font-medium text-ink">Sube tu comprobante de pago</p>
            <p class="text-xs text-muted">Foto o PDF. Si todavía no has pagado, puedes enviarlo después.</p>
            <input :key="registration?.payment_proof ?? 'nuevo'" type="file" class="mt-1 block w-full text-sm" accept="image/*,.heic,.heif,application/pdf" aria-label="Comprobante de pago" @change="pickFile($event, (f) => (proof = f), 'payment_proof')" />
          </template>
          <span v-if="errors.payment_proof" class="text-xs text-rose-500">{{ errors.payment_proof }}</span>
        </div>

        <!-- Campo trampa anti-bots: invisible para las personas. -->
        <input v-model="form.website" type="text" name="website" tabindex="-1" autocomplete="off" aria-hidden="true" class="absolute -left-[9999px] h-0 w-0" />

        <p v-if="errors.detail" class="text-sm text-rose-500" role="alert">{{ errors.detail }}</p>
        <button v-if="!closed || (page.event.has_fee && !proofVerified)" class="btn-primary w-full justify-center" :disabled="saving">
          {{ saving ? "Enviando…" : registration ? "Guardar cambios" : "Enviar inscripción" }}
        </button>
      </form>
    </template>
  </div>
</template>
