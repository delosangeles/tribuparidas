import type { InfoStatus } from "~/types";

export const INFO_STATUS: Record<InfoStatus, { label: string; cls: string }> = {
  pending: { label: "Por revisar", cls: "bg-amber-50 text-amber-700" },
  published: { label: "Publicada", cls: "bg-emerald-50 text-emerald-600" },
  rejected: { label: "Rechazada", cls: "bg-rose-50 text-rose-600" },
};

/** wa.me al contacto de la publicación con un saludo ya escrito; "" si no hay número. */
export function infoWhatsappUrl(number: string, title: string): string {
  const digits = (number || "").replace(/\D/g, "");
  if (!digits) return "";
  return `https://wa.me/${digits}?text=${encodeURIComponent(`Hola, vi tu publicación «${title}» en Tribu Paridas y quisiera más información.`)}`;
}

/** Solo enlaces web: una publicación no puede llevar `javascript:` ni nada parecido. */
export function safeLink(url: string): string {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "http:" || parsed.protocol === "https:" ? parsed.href : "";
  } catch {
    return "";
  }
}

/** «Vence el 15 de enero» / «Vencida». */
export function expiryLabel(expiresOn: string | null, expired: boolean): string {
  if (!expiresOn) return "";
  if (expired) return "Vencida";
  const [y, m, d] = expiresOn.split("-").map(Number);
  return `Vence el ${new Intl.DateTimeFormat("es-CO", { day: "numeric", month: "long" }).format(new Date(y, m - 1, d))}`;
}
