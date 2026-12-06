/** Anota algo que hizo la usuaria dentro de un módulo (tocar «WhatsApp», compartir…). No guarda quién fue.
 *  Nunca interrumpe lo que la persona está haciendo: si falla, no pasa nada. */
export function trackUsage(module: "directorio" | "festejos" | "informacion", action: string, objectId?: number) {
  try {
    useApi()
      .post("/analytics/event/", { module, action, object_id: objectId })
      .catch(() => {});
  } catch {
    // sin sesión o sin conexión: se ignora
  }
}
