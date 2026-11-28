// Guarda de dónde llegó la persona (?ref= / ?utm_source=) para enviarlo al registrarse.
export default defineNuxtPlugin(() => {
  const router = useRouter();
  rememberSignupSource(router.currentRoute.value.query);
  router.afterEach((to) => rememberSignupSource(to.query));
});
