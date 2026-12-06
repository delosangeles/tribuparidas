<script setup lang="ts">
import type { InfoPost } from "~/types";
import { INFO_STATUS, expiryLabel } from "~/utils/informacion";

defineProps<{ post: InfoPost; showStatus?: boolean }>();
</script>

<template>
  <NuxtLink :to="`/informacion/${post.id}`" class="card flex overflow-hidden transition hover:!border-gold">
    <img v-if="post.images[0]" :src="post.images[0].image" :alt="post.title" class="h-auto w-28 shrink-0 object-cover sm:w-36" loading="lazy" />
    <span v-else class="flex w-28 shrink-0 items-center justify-center bg-gold-light text-gold sm:w-36"><AppIcon name="newspaper" :size="32" /></span>
    <span class="min-w-0 flex-1 space-y-1 p-4">
      <span class="flex flex-wrap items-center gap-2 text-xs">
        <span class="font-semibold uppercase tracking-wide text-muted">{{ post.category_name }}</span>
        <span v-if="showStatus" class="rounded-full px-2 py-0.5 font-medium" :class="INFO_STATUS[post.status].cls">{{ INFO_STATUS[post.status].label }}</span>
      </span>
      <span class="block font-semibold text-ink">{{ post.title }}</span>
      <span class="block text-sm text-muted line-clamp-2">{{ post.description }}</span>
      <span class="flex flex-wrap gap-x-3 text-xs text-gold-dark">
        <span v-if="post.price_text" class="font-semibold">{{ post.price_text }}</span>
        <span v-if="post.location">{{ post.location }}</span>
        <span v-if="post.expires_on" :class="post.is_expired && 'text-rose-500'">{{ expiryLabel(post.expires_on, post.is_expired) }}</span>
      </span>
    </span>
  </NuxtLink>
</template>
