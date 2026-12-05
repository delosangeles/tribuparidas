<script setup lang="ts">
const authStore = useAuthStore();
</script>

<template>
  <div class="flex min-h-screen flex-col bg-vanilla md:flex-row">
    <AdminSidebar />
    <div class="min-w-0 flex-1">
      <header class="flex justify-end border-b border-line bg-white px-4 py-3 sm:px-6 lg:px-8">
        <!-- Los avisos son solo del equipo admin: pedirlos sin serlo (403) tumbaba el panel. -->
        <NotificationBell v-if="authStore.isAdmin" />
      </header>
      <main class="p-4 sm:p-6 lg:p-8">
        <slot />
      </main>
    </div>
  </div>
</template>
