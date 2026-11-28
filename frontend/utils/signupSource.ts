// Origen del registro (para medir eventos y campañas): se toma de ?ref= o
// ?utm_source= del enlace o QR con el que llegó la persona. Gana el primero
// (first-touch) y se guarda en este navegador hasta que se registre.

const KEY = "tp_signup_source";

export function cleanSignupSource(value: unknown): string {
  const raw = Array.isArray(value) ? value[0] : value;
  return String(raw ?? "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9._-]/g, "")
    .slice(0, 60);
}

export function rememberSignupSource(query: Record<string, unknown>): void {
  const source = cleanSignupSource(query.ref || query.utm_source);
  if (!source) return;
  try {
    if (!localStorage.getItem(KEY)) localStorage.setItem(KEY, source);
  } catch {
    // navegador sin almacenamiento: se pierde el origen, no pasa nada
  }
}

export function getSignupSource(): string {
  try {
    return localStorage.getItem(KEY) || "";
  } catch {
    return "";
  }
}
