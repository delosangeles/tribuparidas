<script setup lang="ts">
import { portalService } from "~/services/portal.service";
import { siteSettingsService } from "~/services/site-settings.service";
import type { RedeemError } from "~/types";

definePageMeta({ layout: "portal", middleware: "portal" });

const { businessId } = usePortalBusiness(() => reset());

const code = ref("");
const loading = ref(false);
const failure = ref<RedeemError | null>(null);
const done = ref<{ name: string; percentage: number } | null>(null);
const externalEnabled = ref(false);
const externalMode = ref(false);
const external = reactive({ first_name: "", last_name: "" });

onMounted(async () => {
  try {
    externalEnabled.value = (await siteSettingsService.get()).data.external_discount_enabled === "1";
  } catch {
    externalEnabled.value = false;
  }
});

const scanner = ref<{ start: () => void; stop: () => void } | null>(null);

function reset() {
  code.value = "";
  failure.value = null;
  done.value = null;
  externalMode.value = false;
  external.first_name = external.last_name = "";
}

async function applyExternal() {
  loading.value = true;
  failure.value = null;
  try {
    const { data } = await portalService.redeemExternal(businessId.value, {
      first_name: external.first_name.trim(),
      last_name: external.last_name.trim(),
    });
    done.value = { name: data.name, percentage: data.percentage };
    externalMode.value = false;
  } catch (err) {
    fail(err);
  } finally {
    loading.value = false;
  }
}

function fail(err: unknown) {
  const data = (err as { response?: { data?: RedeemError; status?: number } }).response;
  if (data?.status === 429) {
    failure.value = { code: "rate_limited", detail: "Demasiados intentos. Espera un momento." };
  } else if (data?.data?.code) {
    failure.value = data.data;
  } else {
    failure.value = { code: "error", detail: useErrorMessage(err) };
  }
}

/** El QR o el código aplican el descuento de una vez: no hay paso intermedio de confirmación. */
async function redeem(payload: { token?: string; code?: string }) {
  if (loading.value) return;
  loading.value = true;
  failure.value = null;
  try {
    const { data } = await portalService.redeem(businessId.value, payload);
    done.value = { name: data.member.name, percentage: data.percentage };
  } catch (err) {
    fail(err);
  } finally {
    loading.value = false;
  }
}

const onScan = (value: string) => redeem({ token: value });
const submitCode = () => redeem({ code: code.value.replace(/\D/g, "") });
</script>

<template>
  <div class="mx-auto max-w-lg space-y-5">
    <header>
      <h1 class="text-2xl font-bold text-ink">Escanear tarjeta</h1>
      <p class="text-sm text-muted">Lee el QR de la usuaria o escribe su código de 6 dígitos. No necesitas su cédula ni su teléfono.</p>
    </header>

    <div v-if="done" class="card space-y-3 p-5 text-center">
      <AppIcon name="check-circle" :size="40" class="mx-auto text-emerald-600" />
      <p class="text-lg font-semibold text-ink">¡Descuento aplicado!</p>
      <p class="text-sm text-muted">{{ done.percentage }}% para {{ done.name }}. Ya le avisamos.</p>
      <button class="btn-primary" @click="reset">Escanear otra</button>
    </div>

    <template v-else>
      <form v-if="externalMode" class="card space-y-3 p-5" @submit.prevent="applyExternal">
        <p class="font-semibold text-ink">Aplicar descuento a cliente externo</p>
        <input v-model="external.first_name" required maxlength="80" autocomplete="off" class="input" placeholder="Nombre" aria-label="Nombre" />
        <input v-model="external.last_name" required maxlength="80" autocomplete="off" class="input" placeholder="Apellido" aria-label="Apellido" />
        <div class="flex gap-2">
          <button class="btn-primary flex-1" :disabled="loading || !external.first_name.trim() || !external.last_name.trim()">Aplicar descuento</button>
          <button type="button" class="btn-outline" :disabled="loading" @click="reset">Cancelar</button>
        </div>
      </form>

      <div v-else class="card space-y-4 p-5">
        <QrScanner ref="scanner" @scan="onScan" />
        <form class="flex gap-2" @submit.prevent="submitCode">
          <input
            v-model="code"
            inputmode="numeric"
            maxlength="7"
            autocomplete="off"
            class="input"
            placeholder="Código de 6 dígitos"
            aria-label="Código de respaldo"
          />
          <button class="btn-primary" :disabled="loading || code.replace(/\D/g, '').length !== 6">Aplicar descuento</button>
        </form>
        <button v-if="externalEnabled" type="button" class="btn-outline w-full" @click="externalMode = true; failure = null">
          Aplicar descuento a cliente externo
        </button>
      </div>

      <div v-if="failure" class="card border-rose-200 bg-rose-50 p-5" role="alert">
        <p class="flex items-center gap-2 font-semibold text-rose-600"><AppIcon name="x-circle" :size="20" /> {{ failure.detail }}</p>
        <p v-if="failure.member" class="mt-1 text-sm text-rose-500">{{ failure.member.name }}</p>
      </div>
    </template>
  </div>
</template>
