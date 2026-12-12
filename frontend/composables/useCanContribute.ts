/** ¿Puede publicar o recomendar? Visitantes, cuentas sin aprobar y cuentas solo-portal únicamente leen
 *  (el servidor lo impone). `askToJoin` los lleva a iniciar sesión. */
export function useCanContribute() {
  const authStore = useAuthStore();
  const route = useRoute();
  const canContribute = computed(
    () => authStore.isAuthenticated && !authStore.isPortalAccount && (authStore.isAdmin || authStore.user?.is_approved !== false)
  );
  const askToJoin = () => navigateTo({ path: "/login", query: { redirect: route.fullPath } });
  return { canContribute, askToJoin };
}
