import { defineStore } from "pinia";
import { featureFlagService } from "~/services/feature-flag.service";
import type { FeatureFlag } from "~/types";

// Interruptores con activación programada (ver apps/core/models.py
// FeatureFlag): código ya desplegado, oculto hasta la fecha que el Super
// Admin defina en /admin/lanzamiento. Se cargan una vez al iniciar sesión.
export const useFeatureFlagStore = defineStore("featureFlags", () => {
  const flags = ref<Record<string, FeatureFlag>>({});
  const loaded = ref(false);

  async function load() {
    try {
      const { data } = await featureFlagService.list();
      flags.value = Object.fromEntries(data.results.map((flag) => [flag.key, flag]));
    } catch {
      // Si falla, los módulos con lanzamiento programado simplemente quedan
      // ocultos — nunca debe tumbar el login ni el arranque de la app.
    } finally {
      loaded.value = true;
    }
  }

  function isActive(key: string) {
    return Boolean(flags.value[key]?.is_active);
  }

  const isBlogLive = computed(() => isActive("blog_module"));

  const isFestejosLive = computed(() => isActive("festejos_module"));

  const isPortalLive = computed(() => isActive("portal_module"));

  const isAlimentacionLive = computed(() => isActive("alimentacion_module"));

  const isEventsLive = computed(() => isActive("events_module"));

  const isInformacionLive = computed(() => isActive("informacion_module"));

  const isDirectorioLive = computed(() => isActive("directorio_module"));

  /** Apertura temporal: mientras sea verdadero, el módulo se puede leer sin sesión. */
  const isInformacionPublic = computed(() => Boolean(flags.value.informacion_module?.is_public));

  const isDirectorioPublic = computed(() => Boolean(flags.value.directorio_module?.is_public));

  return { flags, loaded, load, isActive, isInformacionPublic, isDirectorioPublic, isEventsLive, isInformacionLive, isDirectorioLive, isBlogLive, isFestejosLive, isPortalLive, isAlimentacionLive };
});
