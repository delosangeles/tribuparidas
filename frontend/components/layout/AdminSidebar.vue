<script setup lang="ts">
import { blogService } from "~/services/blog.service";
import { directorioAdminService } from "~/services/directorio.service";
import { infoAdminService } from "~/services/informacion.service";
import { userService } from "~/services/user.service";
import { groupOfPath, isActivePath, visibleMenu } from "~/utils/adminMenu";

const authStore = useAuthStore();
const route = useRoute();

const menu = computed(() =>
  visibleMenu({
    isSuperAdmin: authStore.isSuperAdmin,
    isAdmin: authStore.isAdmin,
    hasModule: authStore.hasModule,
    treasury: Boolean(authStore.treasury),
    loans: Boolean(authStore.loans),
  }),
);

// Contadores del menú; una madrina solo pide los de sus módulos.
const badges = reactive<Record<string, number>>({});
function count(path: string, load: () => Promise<number>) {
  load()
    .then((total) => {
      badges[path] = total;
    })
    .catch(() => {});
}
if (authStore.hasModule("usuarios")) count("/admin/users", async () => (await userService.adminList({ needs_review: true, page_size: 1 })).data.count);
if (authStore.hasModule("blog")) count("/admin/blog", async () => (await blogService.list({ status: "IN_REVIEW", page_size: 1 })).data.count);
if (authStore.hasModule("informacion")) count("/admin/informacion", async () => (await infoAdminService.summary()).data.pending);
if (authStore.hasModule("directorio")) count("/admin/directorio", async () => (await directorioAdminService.summary()).data.pending);

const groupBadge = (links: { to: string }[]) => links.reduce((sum, link) => sum + (badges[link.to] ?? 0), 0);

// Grupos desplegados: el de la página actual siempre; los demás, como los dejó la persona.
const STORAGE_KEY = "admin_menu_open";
const open = ref<string[]>([]);
try {
  open.value = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]");
} catch {
  // sin almacenamiento: arranca solo con el grupo actual
}
function reveal() {
  const current = groupOfPath(menu.value.groups, route.path);
  if (current && !open.value.includes(current)) open.value.push(current);
}
reveal();
function toggle(key: string) {
  open.value = open.value.includes(key) ? open.value.filter((k) => k !== key) : [...open.value, key];
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(open.value));
  } catch {
    // no pasa nada si no se puede recordar
  }
}

// En celular el menú va plegado para no empujar el contenido fuera de la primera pantalla.
const menuOpen = ref(false);
watch(
  () => route.fullPath,
  () => {
    menuOpen.value = false;
    reveal();
  },
);

async function handleLogout() {
  await authStore.logout();
  navigateTo("/");
}

const linkClass = "flex items-center justify-between rounded-xl2 px-3 py-2.5 text-sm font-medium text-muted transition hover:bg-gold-light hover:text-gold";
</script>

<template>
  <aside class="flex w-full shrink-0 flex-col gap-1 border-b border-line bg-white p-4 max-md:sticky max-md:top-0 max-md:z-40 max-md:max-h-screen max-md:overflow-y-auto md:h-full md:w-64 md:border-b-0 md:border-r">
    <div class="flex items-center justify-between md:block">
      <NuxtLink to="/" class="flex items-center gap-2 px-3 text-sm font-medium text-muted transition hover:text-gold md:mb-3">
        <img :src="useAssetUrl('logo-mark.png')" alt="Tribu Paridas" class="h-8 w-8" />
        Volver al inicio
      </NuxtLink>
      <button
        type="button"
        class="rounded-full border border-line p-2 text-ink md:hidden"
        :aria-label="menuOpen ? 'Cerrar menú del panel' : 'Abrir menú del panel'"
        :aria-expanded="menuOpen"
        @click="menuOpen = !menuOpen"
      >
        <AppIcon :name="menuOpen ? 'x' : 'menu'" :size="18" />
      </button>
    </div>
    <nav :class="[menuOpen ? 'flex' : 'hidden', 'flex-col gap-1 md:flex']" aria-label="Panel de administración">
      <p class="px-3 pb-2 pt-3 text-xs font-semibold uppercase tracking-wide text-muted md:pt-0">Panel de administración</p>

      <NuxtLink v-if="menu.dashboard" :to="menu.dashboard.to" :class="linkClass" :active-class="''" :exact-active-class="'!bg-gold-light !text-gold'">
        <span class="flex items-center gap-3"><AppIcon :name="menu.dashboard.icon" :size="18" /> {{ menu.dashboard.label }}</span>
      </NuxtLink>

      <div v-for="group in menu.groups" :key="group.key">
        <button
          type="button"
          class="flex w-full items-center justify-between rounded-xl2 px-3 py-2.5 text-sm font-semibold text-ink transition hover:bg-gold-light/60"
          :aria-expanded="open.includes(group.key)"
          :aria-controls="`menu-${group.key}`"
          @click="toggle(group.key)"
        >
          <span class="flex items-center gap-3"><AppIcon :name="group.icon" :size="18" class="text-gold" /> {{ group.label }}</span>
          <span class="flex items-center gap-2">
            <span v-if="!open.includes(group.key) && groupBadge(group.links) > 0" class="rounded-full bg-gold px-2 py-0.5 text-xs font-semibold text-white">{{ groupBadge(group.links) }}</span>
            <AppIcon name="chevron" :size="14" class="text-muted transition" :class="open.includes(group.key) ? 'rotate-90' : ''" />
          </span>
        </button>
        <div v-show="open.includes(group.key)" :id="`menu-${group.key}`" class="ml-4 flex flex-col gap-0.5 border-l border-line pl-2">
          <NuxtLink
            v-for="link in group.links"
            :key="link.to"
            :to="link.to"
            :class="[linkClass, isActivePath(route.path, link.to) && '!bg-gold-light !text-gold']"
            :aria-current="isActivePath(route.path, link.to) ? 'page' : undefined"
          >
            <span class="flex items-center gap-3">
              <AppIcon :name="link.icon" :size="16" />
              {{ link.label }}
            </span>
            <span v-if="(badges[link.to] ?? 0) > 0" class="rounded-full bg-gold px-2 py-0.5 text-xs font-semibold text-white">{{ badges[link.to] }}</span>
          </NuxtLink>
        </div>
      </div>

      <button
        class="mt-4 flex items-center gap-3 rounded-xl2 px-3 py-2.5 text-left text-sm font-medium text-rose-500 hover:bg-rose-50"
        @click="handleLogout"
      >
        <AppIcon name="logout" :size="18" /> Cerrar sesión
      </button>
    </nav>
  </aside>
</template>
