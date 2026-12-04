<script setup lang="ts">
import type { News } from "~/types";

// Clic en una noticia: si tiene evento abre su formulario de inscripción; si no, su enlace.
// Sin ninguno de los dos, el contenido se muestra sin enlace.
defineProps<{ item: News }>();
</script>

<template>
  <NuxtLink v-if="item.event_slug" :to="`/eventos/${item.event_slug}/inscripcion`">
    <slot />
  </NuxtLink>
  <a v-else-if="item.link" :href="item.link" target="_blank" rel="noopener noreferrer">
    <slot />
  </a>
  <div v-else>
    <slot />
  </div>
</template>
