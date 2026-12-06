<script setup lang="ts">
import type { DirectoryContact } from "~/types";
import { contactShareMessage, contactShareUrl, contactTelUrl, contactWhatsappUrl } from "~/utils/sharedContact";
import { trackUsage } from "~/utils/usage";

const props = defineProps<{ contact: DirectoryContact; mode?: "browse" | "mine"; busy?: boolean }>();
const emit = defineEmits<{ (e: "recommend", contact: DirectoryContact): void; (e: "edit", contact: DirectoryContact): void; (e: "remove", contact: DirectoryContact): void }>();

const STATUS = {
  pending: { label: "Por revisar", cls: "bg-amber-50 text-amber-700" },
  published: { label: "Publicado", cls: "bg-emerald-50 text-emerald-600" },
  rejected: { label: "Rechazado", cls: "bg-rose-50 text-rose-600" },
} as const;

const whatsapp = computed(() => contactWhatsappUrl(props.contact.phone, props.contact.name));
const shareUrl = computed(() => contactShareUrl(props.contact));

// Copiar el mismo mensaje, para pegarlo donde sea (Instagram, correo, otro chat).
const copied = ref(false);
async function copyMessage() {
  trackUsage("directorio", "copy", props.contact.id);
  try {
    await navigator.clipboard.writeText(contactShareMessage(props.contact));
    copied.value = true;
    setTimeout(() => (copied.value = false), 2500);
  } catch {
    window.prompt("Copia este mensaje:", contactShareMessage(props.contact));
  }
}
</script>

<template>
  <article class="card flex h-full flex-col gap-3 p-4">
    <div class="space-y-1">
      <div class="flex flex-wrap items-center gap-2 text-xs">
        <span class="font-semibold uppercase tracking-wide text-muted">{{ contact.category_name }}</span>
        <span v-if="mode === 'mine'" class="rounded-full px-2 py-0.5 font-medium" :class="STATUS[contact.status].cls">{{ STATUS[contact.status].label }}</span>
      </div>
      <h3 class="font-semibold text-ink">{{ contact.name }}</h3>
      <p v-if="contact.service" class="text-sm text-ink">{{ contact.service }}</p>
      <p v-if="contact.city" class="text-xs text-gold-dark">{{ contact.city }}</p>
      <p v-if="contact.notes" class="whitespace-pre-line text-sm text-muted">{{ contact.notes }}</p>
      <p v-if="mode === 'mine' && contact.review_note" class="text-xs text-rose-500">Motivo: {{ contact.review_note }}</p>
    </div>

    <p class="text-sm font-medium text-ink">{{ contact.phone }}</p>

    <div class="mt-auto flex flex-wrap items-center gap-2">
      <a v-if="whatsapp" :href="whatsapp" target="_blank" rel="noopener noreferrer" class="btn-primary !px-3 !py-1.5 text-xs" :aria-label="`Escribir por WhatsApp a ${contact.name}`" @click="trackUsage('directorio', 'whatsapp', contact.id)">
        <AppIcon name="whatsapp" :size="14" /> WhatsApp
      </a>
      <a :href="contactTelUrl(contact.phone)" class="btn-outline !px-3 !py-1.5 text-xs" :aria-label="`Llamar a ${contact.name}`" @click="trackUsage('directorio', 'call', contact.id)">Llamar</a>
      <a
        v-if="contact.status === 'published'"
        :href="shareUrl"
        target="_blank"
        rel="noopener noreferrer"
        class="btn-outline !px-3 !py-1.5 text-xs"
        :aria-label="`Compartir a ${contact.name} por WhatsApp`"
        @click="trackUsage('directorio', 'share', contact.id)"
      >
        <AppIcon name="share" :size="14" /> Compartir
      </a>
      <button
        v-if="contact.status === 'published'"
        type="button"
        class="ml-auto flex items-center gap-1 rounded-full border px-3 py-1.5 text-xs font-medium transition"
        :class="contact.recommended_by_me ? 'border-gold bg-gold-light text-gold-dark' : 'border-line text-muted hover:border-gold hover:text-gold'"
        :aria-pressed="contact.recommended_by_me"
        :disabled="busy"
        :title="contact.recommended_by_me ? 'Quitar mi recomendación' : 'Yo también lo recomiendo'"
        @click="emit('recommend', contact)"
      >
        <AppIcon name="heart" :size="14" /> {{ contact.recommendations_count }}
        <span class="sr-only">{{ contact.recommendations_count === 1 ? "recomendación" : "recomendaciones" }}</span>
      </button>
    </div>
    <button v-if="contact.status === 'published'" type="button" class="-mt-1 self-start text-[11px] text-muted underline decoration-dotted hover:text-gold" @click="copyMessage">
      {{ copied ? "Mensaje copiado ✓" : "Copiar el mensaje para compartir" }}
    </button>
    <p v-if="contact.status === 'published' && contact.recommendations_count === 0" class="-mt-1 text-[11px] text-muted">Sé la primera en recomendarlo.</p>
    <p v-else-if="mode !== 'mine'" class="-mt-1 text-[11px] text-muted">Agregado por {{ contact.added_by_name }}</p>

    <div v-if="mode === 'mine'" class="flex gap-2 border-t border-line pt-2">
      <button class="btn-outline !px-3 !py-1 text-xs" @click="emit('edit', contact)">Editar</button>
      <button class="btn-ghost !px-3 !py-1 text-xs !text-rose-500" @click="emit('remove', contact)">Eliminar</button>
    </div>
  </article>
</template>
