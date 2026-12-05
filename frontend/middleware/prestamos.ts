// Administración de préstamos: ser administradora no basta, hace falta acceso explícito.
export default defineNuxtRouteMiddleware(async () => {
  const authStore = useAuthStore();

  if (!authStore.isAuthenticated) {
    return navigateTo("/login");
  }

  // Se pide de nuevo: el acceso pudo darse o quitarse después de iniciar sesión.
  await authStore.fetchMe();

  if (!authStore.loans) {
    return navigateTo(authStore.isAdmin ? "/admin" : "/emprendimientos");
  }
});
