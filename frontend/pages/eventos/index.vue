<script setup lang="ts">
import { eventMemoriesService } from "~/services/events.service";
import type { EventMemoriesList } from "~/types";

const page = ref<EventMemoriesList | null>(null);
const loading = ref(true);
const error = ref("");

onMounted(async () => {
  try {
    page.value = (await eventMemoriesService.list()).data;
  } catch (err: any) {
    error.value = err?.response?.status === 404 ? "¡Próximamente! Aquí verás los recuerdos de nuestros eventos." : useErrorMessage(err);
  } finally {
    loading.value = false;
  }
});

const day = (value: string) => new Date(`${value}T00:00:00`).toLocaleDateString("es-CO", { day: "numeric", month: "long", year: "numeric" });
</script>

<template>
  <div class="mx-auto w-full max-w-5xl px-4 py-8">
    <h1 class="text-2xl font-bold text-ink">Recuerdos</h1>
    <p class="mt-1 text-sm text-muted">Los eventos que ya vivimos en la tribu.</p>

    <LoadingSpinner v-if="loading" />
    <p v-else-if="error" class="card mt-6 p-6 text-center text-muted">{{ error }}</p>
    <template v-else-if="page">
      <p v-if="page.preview" class="mt-4 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
        Vista previa del equipo: el módulo de Eventos todavía no se ha lanzado.
      </p>
      <p v-if="!page.events.length" class="card mt-6 p-6 text-center text-muted">Todavía no hay eventos publicados.</p>
      <div class="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        <NuxtLink v-for="event in page.events" :key="event.slug" :to="`/eventos/${event.slug}/recuerdos`" class="card overflow-hidden transition hover:-translate-y-1">
          <img v-if="event.cover" :src="event.cover" :alt="event.name" loading="lazy" class="aspect-[4/3] w-full object-cover" />
          <div v-else class="flex aspect-[4/3] items-center justify-center bg-gold-light text-gold-dark"><AppIcon name="calendar" :size="32" /></div>
          <div class="p-4">
            <h2 class="font-semibold text-ink">{{ event.name }}</h2>
            <p class="text-xs text-muted">{{ day(event.starts_on) }}<span v-if="event.location"> · {{ event.location }}</span></p>
            <p class="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
              <span class="flex items-center gap-1"><AppIcon name="heart" :size="12" /> {{ event.likes_count }}</span>
              <span v-if="event.photos_count">{{ event.photos_count }} {{ event.photos_count === 1 ? "foto" : "fotos" }}</span>
              <span v-if="event.visibility === 'private'" class="badge bg-amber-50 text-amber-700">Privado</span>
            </p>
          </div>
        </NuxtLink>
      </div>
    </template>
  </div>
</template>
