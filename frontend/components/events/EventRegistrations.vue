<script setup lang="ts">
import { eventsService } from "~/services/events.service";
import type { EventRegistration, EventPaymentStatus, EventRegistrationStatus, WhatsappTemplateKey } from "~/types";

const props = defineProps<{ eventId: number; hasFee: boolean; feeAmount?: number | null; canApprove?: boolean; canEdit?: boolean; canDelete?: boolean }>();
const emit = defineEmits<{ (e: "changed"): void }>();

const STATUS: Record<EventRegistrationStatus, { label: string; cls: string }> = {
  pending: { label: "Pendiente", cls: "bg-amber-50 text-amber-700" },
  approved: { label: "Aprobada", cls: "bg-emerald-50 text-emerald-600" },
  rejected: { label: "Rechazada", cls: "bg-rose-50 text-rose-600" },
};
const PAYMENT: Record<EventPaymentStatus, { label: string; cls: string }> = {
  not_required: { label: "Sin cuota", cls: "bg-gray-100 text-gray-500" },
  missing: { label: "Falta comprobante", cls: "bg-amber-50 text-amber-700" },
  uploaded: { label: "Comprobante por revisar", cls: "bg-sky-50 text-sky-600" },
  verified: { label: "Pago verificado", cls: "bg-emerald-50 text-emerald-600" },
  rejected: { label: "Comprobante rechazado", cls: "bg-rose-50 text-rose-600" },
};

const items = ref<EventRegistration[]>([]);
const loading = ref(false);
const error = ref("");
const statusFilter = ref("");
const paymentFilter = ref("");
const attendanceFilter = ref("");
const hasAttendance = ref(false);
eventsService.fields.list(props.eventId).then(({ data }) => {
  hasAttendance.value = data.some((f) => f.kind === "attendance" && f.is_active);
});
const ATTENDANCE = {
  yes: { label: "Va a asistir", cls: "bg-emerald-50 text-emerald-600" },
  no: { label: "No va", cls: "bg-rose-50 text-rose-600" },
  maybe: { label: "Aún no sabe", cls: "bg-amber-50 text-amber-700" },
} as const;
const search = ref("");
const page = ref(1);
const hasNext = ref(false);
const hasPrevious = ref(false);
const openId = ref<number | null>(null);
const actingId = ref<number | null>(null);
const notes = reactive<Record<number, string>>({});

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const params: Record<string, unknown> = { event: props.eventId, page: page.value };
    if (statusFilter.value) params.status = statusFilter.value;
    if (paymentFilter.value) params.payment_status = paymentFilter.value;
    if (attendanceFilter.value) params.attendance = attendanceFilter.value;
    if (search.value.trim()) params.search = search.value.trim();
    const { data } = await eventsService.registrations.list(params);
    items.value = data.results;
    hasNext.value = Boolean(data.next);
    hasPrevious.value = Boolean(data.previous);
    for (const item of data.results) notes[item.id] ??= item.admin_notes;
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    loading.value = false;
  }
}
load();
watch([statusFilter, paymentFilter, attendanceFilter, search], () => {
  page.value = 1;
  load();
});
watch(() => props.eventId, () => {
  page.value = 1;
  openId.value = null;
  load();
});

const authStore = useAuthStore();
/** Inscripción para la que se está preguntando a qué cuenta llegó el pago. */
const payingId = ref<number | null>(null);

function verifyPayment(item: EventRegistration) {
  if (authStore.treasury?.add) payingId.value = item.id;
  else review(item, "verify-payment");
}

async function review(
  item: EventRegistration,
  action: "approve" | "reject" | "verify-payment" | "reject-payment",
  treasury?: { account: number; amount: number } | null,
) {
  actingId.value = item.id;
  error.value = "";
  try {
    Object.assign(item, (await eventsService.registrations.review(item.id, action, treasury ? { treasury } : undefined)).data);
    payingId.value = null;
    emit("changed");
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    actingId.value = null;
  }
}

async function saveNotes(item: EventRegistration) {
  actingId.value = item.id;
  try {
    Object.assign(item, (await eventsService.registrations.update(item.id, { admin_notes: notes[item.id] ?? "" })).data);
  } catch (err) {
    error.value = useErrorMessage(err);
  } finally {
    actingId.value = null;
  }
}

async function remove(item: EventRegistration) {
  if (!window.confirm(`¿Eliminar la inscripción de ${item.name}? No se puede deshacer.`)) return;
  try {
    await eventsService.registrations.remove(item.id);
    emit("changed");
    await load();
  } catch (err) {
    error.value = useErrorMessage(err);
  }
}

const MESSAGE_LABELS: Record<WhatsappTemplateKey, string> = {
  received: "Avisar que la recibimos",
  approved: "Avisar aprobación",
  missing_proof: "Pedir comprobante",
  rejected: "Avisar rechazo",
};

/** wa.me al número de la inscrita con el mensaje ya escrito; el equipo lo envía a mano. */
function whatsappUrl(item: EventRegistration, key: WhatsappTemplateKey): string {
  // «Pedir comprobante» solo tiene sentido si falta o hubo que rechazarlo.
  if (key === "missing_proof" && !["missing", "rejected"].includes(item.payment_status)) return "";
  const text = item.whatsapp_messages[key];
  return item.whatsapp_phone && text ? `https://wa.me/${item.whatsapp_phone}?text=${encodeURIComponent(text)}` : "";
}

function formatAnswer(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Sí" : "No";
  return Array.isArray(value) ? value.join(", ") : String(value);
}
</script>

<template>
  <div>
    <div class="flex flex-wrap gap-2">
      <input v-model="search" type="search" placeholder="Buscar por nombre o WhatsApp…" class="input sm:max-w-xs" />
      <select v-model="statusFilter" class="input sm:max-w-[11rem]">
        <option value="">Todos los estados</option>
        <option value="pending">Pendientes</option>
        <option value="approved">Aprobadas</option>
        <option value="rejected">Rechazadas</option>
      </select>
      <select v-if="hasAttendance" v-model="attendanceFilter" class="input sm:max-w-[13rem]" aria-label="Asistencia">
        <option value="">Toda la asistencia</option>
        <option value="yes">Van a asistir</option>
        <option value="no">No van</option>
        <option value="maybe">Aún no saben</option>
        <option value="none">Sin responder</option>
      </select>
      <select v-if="hasFee" v-model="paymentFilter" class="input sm:max-w-[13rem]">
        <option value="">Todos los pagos</option>
        <option value="missing">Falta comprobante</option>
        <option value="uploaded">Por revisar</option>
        <option value="verified">Verificado</option>
        <option value="rejected">Rechazado</option>
      </select>
    </div>

    <p v-if="error" class="mt-3 text-sm text-rose-500">{{ error }}</p>

    <LoadingSpinner v-if="loading" />
    <div v-else class="mt-4 divide-y divide-line rounded-xl2 border border-line bg-white">
      <div v-for="item in items" :key="item.id" class="px-4 py-3">
        <div class="flex flex-wrap items-center gap-3">
          <div class="min-w-0 flex-1">
            <p class="font-medium text-ink">{{ item.name }}</p>
            <p class="text-xs text-muted">
              {{ item.whatsapp }} · {{ item.user ? "Con cuenta" : "Visitante" }} ·
              {{ new Date(item.created_at).toLocaleString("es-CO") }}
            </p>
          </div>
          <span class="rounded-full px-2.5 py-1 text-xs font-medium" :class="STATUS[item.status].cls">
            {{ STATUS[item.status].label }}
          </span>
          <span v-if="item.attendance" class="rounded-full px-2.5 py-1 text-xs font-medium" :class="ATTENDANCE[item.attendance].cls">
            {{ ATTENDANCE[item.attendance].label }}
          </span>
          <span v-if="hasFee" class="rounded-full px-2.5 py-1 text-xs font-medium" :class="PAYMENT[item.payment_status].cls">
            {{ PAYMENT[item.payment_status].label }}
          </span>
          <button class="btn-outline !px-2 !py-1 text-xs" @click="openId = openId === item.id ? null : item.id">
            {{ openId === item.id ? "Cerrar" : "Ver" }}
          </button>
        </div>

        <div v-if="openId === item.id" class="mt-3 space-y-3 rounded-lg bg-surface/50 p-3 text-sm">
          <dl v-if="item.answers_display.length" class="grid gap-x-6 gap-y-2 sm:grid-cols-2">
            <div v-for="answer in item.answers_display" :key="answer.field">
              <dt class="text-xs text-muted">{{ answer.label }}</dt>
              <dd class="text-ink">
                <a v-if="answer.kind === 'file' && answer.value" :href="String(answer.value)" target="_blank" rel="noopener noreferrer" class="text-gold underline">Ver archivo</a>
                <template v-else>{{ formatAnswer(answer.value) }}</template>
              </dd>
            </div>
          </dl>
          <p v-else class="text-xs text-muted">Sin respuestas adicionales.</p>

          <div v-if="hasFee">
            <p class="text-xs text-muted">Comprobante de pago</p>
            <a v-if="item.payment_proof" :href="item.payment_proof" target="_blank" rel="noopener noreferrer" class="text-gold underline">Ver comprobante</a>
            <span v-else class="text-muted">Todavía no lo ha subido.</span>
          </div>

          <div v-if="canApprove" class="flex flex-wrap gap-2">
            <button class="btn-outline !px-2 !py-1 text-xs !text-emerald-600" :disabled="actingId === item.id || item.status === 'approved'" @click="review(item, 'approve')">Aprobar</button>
            <button class="btn-outline !px-2 !py-1 text-xs !text-rose-500" :disabled="actingId === item.id || item.status === 'rejected'" @click="review(item, 'reject')">Rechazar</button>
            <template v-if="hasFee && item.payment_proof">
              <button class="btn-outline !px-2 !py-1 text-xs !text-emerald-600" :disabled="actingId === item.id || item.payment_status === 'verified'" @click="verifyPayment(item)">Verificar pago</button>
              <button class="btn-outline !px-2 !py-1 text-xs !text-rose-500" :disabled="actingId === item.id || item.payment_status === 'rejected'" @click="review(item, 'reject-payment')">Rechazar comprobante</button>
            </template>
          </div>

          <TreasuryPaymentPrompt
            v-if="payingId === item.id"
            :name="item.name"
            :fee-amount="feeAmount ?? null"
            :busy="actingId === item.id"
            @verify="(treasury) => review(item, 'verify-payment', treasury)"
            @cancel="payingId = null"
          />

          <div class="flex flex-wrap gap-2">
            <template v-for="(label, key) in MESSAGE_LABELS" :key="key">
              <a
                v-if="whatsappUrl(item, key)"
                :href="whatsappUrl(item, key)"
                target="_blank"
                rel="noopener noreferrer"
                class="btn-ghost !px-2 !py-1 text-xs"
              >
                WhatsApp: {{ label }}
              </a>
            </template>
          </div>

          <label class="block">
            <span class="text-xs text-muted">Notas del equipo (no las ve la persona)</span>
            <textarea v-model="notes[item.id]" class="input mt-1 !rounded-2xl" rows="2" :disabled="!canEdit" />
          </label>
          <div class="flex gap-2">
            <button v-if="canEdit" class="btn-outline !px-2 !py-1 text-xs" :disabled="actingId === item.id" @click="saveNotes(item)">Guardar notas</button>
            <button v-if="canDelete" class="btn-outline !px-2 !py-1 text-xs !text-rose-500" @click="remove(item)">Eliminar inscripción</button>
          </div>
        </div>
      </div>
      <p v-if="!items.length" class="py-8 text-center text-sm text-muted">No hay inscripciones con este filtro.</p>
    </div>

    <Pagination
      v-if="hasNext || hasPrevious"
      :page="page"
      :has-next="hasNext"
      :has-previous="hasPrevious"
      class="mt-4"
      @update:page="(n: number) => { page = n; load(); }"
    />
  </div>
</template>
