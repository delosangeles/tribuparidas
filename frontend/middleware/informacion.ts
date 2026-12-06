// Información de interés: solo usuarias con sesión (y aprobadas, lo valida auth.global). Antes de la fecha
// de lanzamiento (/admin/lanzamiento) solo entra el equipo del módulo; la API también responde 404.
export default defineNuxtRouteMiddleware(async () => {
  const flags = useFeatureFlagStore();
  const authStore = useAuthStore();
  if (!flags.loaded) await flags.load();
  if (authStore.isAuthenticated && !authStore.user) await authStore.fetchMe();
  if (flags.isInformacionLive || authStore.hasModule("informacion")) return;
  return navigateTo("/");
});
