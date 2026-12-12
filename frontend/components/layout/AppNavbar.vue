<script setup lang="ts">
const authStore = useAuthStore();
const featureFlagStore = useFeatureFlagStore();
const route = useRoute();
const menuOpen = ref(false);
const mobileNavOpen = ref(false);
const blogMenuOpen = ref(false);
const mobileBlogOpen = ref(false);
const blogMenuRef = ref<HTMLElement | null>(null);

// Sub-items del menú "Blog": cada uno filtra el listado por el slug de una
// categoría (ver apps/blog/migrations/0002 y 0008). Al elegir una categoría
// al publicar un blog, ese blog aparece automáticamente en su enlace.
// "Alimentación Complementaria" y "Vacunas" usan las categorías ya existentes
// "Alimentación" (alimentacion) y "Salud y vacunas" (salud-y-vacunas).
const BLOG_SUBMENU = [
  { label: "Emprendimiento", to: "/blog?category=emprendimiento" },
  { label: "Encuentros", to: "/blog?category=encuentros" },
  { label: "Fit", to: "/blog?category=fit" },
  { label: "Lecturas", to: "/blog?category=lecturas" },
  { label: "12-24+", to: "/blog?category=12-24" },
  { label: "Alimentación Complementaria", to: "/blog?category=alimentacion" },
  { label: "Vacunas", to: "/blog?category=salud-y-vacunas" },
  { label: "Sueño", to: "/blog?category=sueno" },
  { label: "Iniciativas Sociales", to: "/blog?category=iniciativas-sociales" },
  { label: "Las Encendidas", to: "/blog?category=las-encendidas" },
  { label: "Embarazo", to: "/blog?category=embarazo" },
];

// El blog puede tener activación programada (ver /admin/lanzamiento): se
// oculta del menú hasta esa fecha, salvo para el equipo admin que necesita
// entrar a prepararlo antes de que se revele.
// Primera página del panel a la que puede entrar una madrina.
const adminHome = computed(() => {
  if (authStore.hasModule("blog")) return "/admin/blog";
  if (authStore.hasModule("usuarios")) return "/admin/users";
  if (authStore.hasModule("festejos")) return "/admin/festejos";
  if (authStore.hasModule("eventos")) return "/admin/eventos";
  if (authStore.hasModule("alimentacion")) return "/admin/alimentacion";
  if (authStore.hasModule("informacion")) return "/admin/informacion";
  if (authStore.hasModule("directorio")) return "/admin/directorio";
  return authStore.treasury ? "/admin/tesoreria" : "/admin/prestamos";
});

// Módulo portal (Mi tarjeta y Portal de emprendimientos): mismo criterio de lanzamiento.
const portalVisible = computed(() => featureFlagStore.isPortalLive || authStore.isAdmin);

// Alimentación complementaria: el ítem siempre se ve; mientras el módulo no esté
// lanzado muestra "¡Próximamente!" y no abre nada (solo el equipo del módulo entra a prepararlo).
const alimentacionOpen = computed(() => featureFlagStore.isAlimentacionLive || authStore.hasModule("alimentacion"));

// Eventos («Recuerdos»): se revela en el lanzamiento; antes solo lo ve quien lo administra.
const canSeeEvents = computed(() => featureFlagStore.isEventsLive || authStore.hasModule("eventos"));

// Información de interés: solo usuarias con sesión; se revela en el lanzamiento y antes solo la ve el equipo.
const canSeeInfo = computed(
  () => featureFlagStore.isInformacionPublic || (authStore.isAuthenticated && (featureFlagStore.isInformacionLive || authStore.hasModule("informacion")))
);

// Directorio de contactos: igual que información de interés.
const canSeeDirectory = computed(
  () => featureFlagStore.isDirectorioPublic || (authStore.isAuthenticated && (featureFlagStore.isDirectorioLive || authStore.hasModule("directorio")))
);

const canSeeBlog = computed(() => featureFlagStore.isBlogLive || authStore.isAdmin);
// Igual que el blog: los festejos se revelan en la fecha de lanzamiento, pero
// el equipo admin los ve siempre para ir aprobándolos antes.
// Además son completamente privados: sin sesión no se muestran.
const canSeeFestejos = computed(
  () => authStore.isAuthenticated && (featureFlagStore.isFestejosLive || authStore.isAdmin)
);

// Cerrar al hacer click fuera. Antes usaba @mouseleave en el contenedor,
// pero el gap (mt-2) entre el botón y el desplegable hacía que el mouse
// "saliera" del contenedor al bajar y el menú se cerraba antes de poder
// hacer click en un sub-item.
function handleClickOutsideBlogMenu(event: MouseEvent) {
  if (blogMenuOpen.value && blogMenuRef.value && !blogMenuRef.value.contains(event.target as Node)) {
    blogMenuOpen.value = false;
  }
}

onMounted(() => document.addEventListener("click", handleClickOutsideBlogMenu));
onBeforeUnmount(() => document.removeEventListener("click", handleClickOutsideBlogMenu));

async function handleLogout() {
  await authStore.logout();
  menuOpen.value = false;
  mobileNavOpen.value = false;
  navigateTo("/");
}
</script>

<template>
  <header class="sticky top-0 z-40 border-b border-line bg-white/90 backdrop-blur">
    <div class="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-4 sm:px-6">
      <NuxtLink to="/">
        <BrandMark />
      </NuxtLink>

      <nav class="hidden items-center gap-6 text-sm font-medium text-muted md:flex">
        <NuxtLink to="/" class="transition hover:text-gold" active-class="text-gold">Inicio</NuxtLink>
        <NuxtLink to="/emprendimientos" class="transition hover:text-gold" active-class="text-gold">Emprendimientos</NuxtLink>
        <NuxtLink to="/noticias" class="transition hover:text-gold" active-class="text-gold">Noticias</NuxtLink>
        <NuxtLink v-if="canSeeEvents" to="/eventos" class="transition hover:text-gold" active-class="text-gold">Eventos</NuxtLink>
        <NuxtLink v-if="canSeeFestejos" to="/festejos" class="transition hover:text-gold" active-class="text-gold">Festejos</NuxtLink>
        <NuxtLink v-if="canSeeInfo" to="/informacion" class="transition hover:text-gold" active-class="text-gold">Información de interés</NuxtLink>
        <NuxtLink v-if="canSeeDirectory" to="/directorio-contactos" class="transition hover:text-gold" active-class="text-gold">Directorio</NuxtLink>
        <NuxtLink v-if="alimentacionOpen" to="/alimentacion-complementaria" class="flex items-center gap-2 transition hover:text-gold" active-class="text-gold">
          Alimentación Complementaria
          <span v-if="!featureFlagStore.isAlimentacionLive" class="badge bg-gold-light text-gold-dark">Oculto al público</span>
        </NuxtLink>
        <span v-else class="flex cursor-default items-center gap-2" aria-disabled="true">
          Alimentación Complementaria
          <span class="badge bg-gold-light text-gold-dark">¡Próximamente!</span>
        </span>

        <div v-if="canSeeBlog" ref="blogMenuRef" class="relative">
          <button
            type="button"
            class="flex items-center gap-1 transition hover:text-gold"
            :class="route.path.startsWith('/blog') ? 'text-gold' : ''"
            @click="blogMenuOpen = !blogMenuOpen"
          >
            Blog
            <AppIcon name="chevron" :size="12" class="rotate-90" />
          </button>

          <div
            v-if="blogMenuOpen"
            class="absolute left-0 top-full z-10 mt-2 max-h-[70vh] w-64 overflow-y-auto rounded-xl2 border border-line bg-white p-2 text-left shadow-soft"
            @click="blogMenuOpen = false"
          >
            <NuxtLink to="/blog" class="block rounded-xl2 px-3 py-2 text-ink transition hover:bg-gold-light hover:text-gold">
              Todos los blogs
            </NuxtLink>
            <div class="my-1 border-t border-line" />
            <p class="px-3 py-1 text-xs font-semibold uppercase tracking-wide text-muted">Por categoría</p>
            <NuxtLink
              v-for="item in BLOG_SUBMENU"
              :key="item.label"
              :to="item.to"
              class="block rounded-xl2 px-3 py-2 text-ink transition hover:bg-gold-light hover:text-gold"
            >
              {{ item.label }}
            </NuxtLink>
          </div>
        </div>
      </nav>

      <div class="flex items-center gap-2">
        <button
          class="flex h-9 w-9 items-center justify-center rounded-full border border-line text-ink md:hidden"
          @click="mobileNavOpen = !mobileNavOpen"
        >
          <AppIcon :name="mobileNavOpen ? 'x' : 'menu'" :size="18" />
        </button>

        <template v-if="!authStore.isAuthenticated">
          <NuxtLink to="/login" class="btn-outline">Iniciar sesión</NuxtLink>
        </template>

        <div v-else class="relative">
          <button
            class="flex items-center gap-2 rounded-full border border-line px-3 py-1.5 text-sm font-medium text-ink hover:border-gold"
            @click="menuOpen = !menuOpen"
          >
            <UserAvatar
              :src="authStore.user?.photo"
              :name="authStore.user?.first_name || authStore.user?.email"
              size="sm"
            />
            {{ authStore.user?.first_name || "Mi cuenta" }}
          </button>

          <div
            v-if="menuOpen"
            class="absolute right-0 mt-2 w-52 rounded-xl2 border border-line bg-white p-2 shadow-soft"
            @click="menuOpen = false"
          >
            <NuxtLink v-if="authStore.canAccessAdmin" :to="authStore.isAdmin ? '/admin' : adminHome" class="flex items-center gap-2 rounded-xl2 px-3 py-2 text-sm text-ink hover:bg-gold-light">
              <AppIcon name="settings" :size="16" /> {{ authStore.isAdmin ? "Panel admin" : "Mi panel" }}
            </NuxtLink>
            <NuxtLink v-if="portalVisible && !authStore.isPortalAccount" to="/mi-tarjeta" class="flex items-center gap-2 rounded-xl2 px-3 py-2 text-sm text-ink hover:bg-gold-light">
              <AppIcon name="gift" :size="16" /> Mi tarjeta
            </NuxtLink>
            <NuxtLink v-if="portalVisible && authStore.hasPortalAccess" to="/portal" class="flex items-center gap-2 rounded-xl2 px-3 py-2 text-sm text-ink hover:bg-gold-light">
              <AppIcon name="briefcase" :size="16" /> Portal de mi emprendimiento
            </NuxtLink>
            <NuxtLink v-if="authStore.hasLoans && !authStore.isPortalAccount" to="/dashboard/prestamos" class="flex items-center gap-2 rounded-xl2 px-3 py-2 text-sm text-ink hover:bg-gold-light">
              <AppIcon name="wallet" :size="16" /> Mis préstamos
            </NuxtLink>
            <NuxtLink v-if="!authStore.isPortalAccount" to="/dashboard/settings" class="flex items-center gap-2 rounded-xl2 px-3 py-2 text-sm text-ink hover:bg-gold-light">
              <AppIcon name="users" :size="16" /> Mi perfil
            </NuxtLink>
            <button class="flex w-full items-center gap-2 rounded-xl2 px-3 py-2 text-left text-sm text-rose-500 hover:bg-rose-50" @click="handleLogout">
              <AppIcon name="logout" :size="16" /> Cerrar sesión
            </button>
          </div>
        </div>
      </div>
    </div>

    <nav
      v-if="mobileNavOpen"
      class="flex flex-col gap-1 border-t border-line px-4 py-3 text-sm font-medium text-muted md:hidden"
    >
      <NuxtLink
        to="/"
        class="rounded-xl2 px-3 py-2.5 transition hover:bg-gold-light hover:text-gold"
        active-class="!bg-gold-light !text-gold"
        @click="mobileNavOpen = false"
      >
        Inicio
      </NuxtLink>
      <NuxtLink
        to="/emprendimientos"
        class="rounded-xl2 px-3 py-2.5 transition hover:bg-gold-light hover:text-gold"
        active-class="!bg-gold-light !text-gold"
        @click="mobileNavOpen = false"
      >
        Emprendimientos
      </NuxtLink>
      <NuxtLink
        to="/noticias"
        class="rounded-xl2 px-3 py-2.5 transition hover:bg-gold-light hover:text-gold"
        active-class="!bg-gold-light !text-gold"
        @click="mobileNavOpen = false"
      >
        Noticias
      </NuxtLink>
      <NuxtLink
        v-if="canSeeEvents"
        to="/eventos"
        class="rounded-xl2 px-3 py-2.5 transition hover:bg-gold-light hover:text-gold"
        active-class="!bg-gold-light !text-gold"
        @click="mobileNavOpen = false"
      >
        Eventos
      </NuxtLink>
      <NuxtLink
        v-if="canSeeFestejos"
        to="/festejos"
        class="rounded-xl2 px-3 py-2.5 transition hover:bg-gold-light hover:text-gold"
        active-class="!bg-gold-light !text-gold"
        @click="mobileNavOpen = false"
      >
        Festejos
      </NuxtLink>
      <NuxtLink
        v-if="canSeeInfo"
        to="/informacion"
        class="rounded-xl2 px-3 py-2.5 transition hover:bg-gold-light hover:text-gold"
        active-class="!bg-gold-light !text-gold"
        @click="mobileNavOpen = false"
      >
        Información de interés
      </NuxtLink>
      <NuxtLink
        v-if="canSeeDirectory"
        to="/directorio-contactos"
        class="rounded-xl2 px-3 py-2.5 transition hover:bg-gold-light hover:text-gold"
        active-class="!bg-gold-light !text-gold"
        @click="mobileNavOpen = false"
      >
        Directorio de contactos
      </NuxtLink>
      <NuxtLink
        v-if="alimentacionOpen"
        to="/alimentacion-complementaria"
        class="flex items-center gap-2 rounded-xl2 px-3 py-2.5 transition hover:bg-gold-light hover:text-gold"
        active-class="!bg-gold-light !text-gold"
        @click="mobileNavOpen = false"
      >
        Alimentación Complementaria
        <span v-if="!featureFlagStore.isAlimentacionLive" class="badge bg-gold-light text-gold-dark">Oculto al público</span>
      </NuxtLink>
      <span v-else class="flex cursor-default items-center gap-2 rounded-xl2 px-3 py-2.5" aria-disabled="true">
        Alimentación Complementaria
        <span class="badge bg-gold-light text-gold-dark">¡Próximamente!</span>
      </span>
      <template v-if="canSeeBlog">
        <!-- Blog: al tocarlo se despliegan sus categorías (no ocupan espacio hasta entonces) -->
        <button
          type="button"
          class="flex items-center justify-between rounded-xl2 px-3 py-2.5 text-left transition hover:bg-gold-light hover:text-gold"
          :class="route.path.startsWith('/blog') ? '!bg-gold-light !text-gold' : ''"
          :aria-expanded="mobileBlogOpen"
          @click="mobileBlogOpen = !mobileBlogOpen"
        >
          Blog
          <AppIcon name="chevron" :size="12" :class="mobileBlogOpen ? '-rotate-90' : 'rotate-90'" />
        </button>
        <template v-if="mobileBlogOpen">
          <NuxtLink
            to="/blog"
            class="rounded-xl2 py-2.5 pl-6 pr-3 transition hover:bg-gold-light hover:text-gold"
            @click="mobileNavOpen = false"
          >
            Todos los blogs
          </NuxtLink>
          <NuxtLink
            v-for="item in BLOG_SUBMENU"
            :key="item.label"
            :to="item.to"
            class="rounded-xl2 py-2.5 pl-6 pr-3 transition hover:bg-gold-light hover:text-gold"
            @click="mobileNavOpen = false"
          >
            {{ item.label }}
          </NuxtLink>
        </template>
      </template>
    </nav>
  </header>
</template>
