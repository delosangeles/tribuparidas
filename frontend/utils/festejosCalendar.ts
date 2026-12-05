import type { Festejo, FestejoKind } from "~/types";

export const MONTH_NAMES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];
export const WEEKDAYS = ["L", "M", "M", "J", "V", "S", "D"];

export const KIND_STYLE: Record<FestejoKind, { label: string; dot: string; chip: string }> = {
  child_birthday: { label: "Cumpleaños de hijos", dot: "bg-amber-400", chip: "bg-amber-50 text-amber-800" },
  mother_birthday: { label: "Cumpleaños de mamás", dot: "bg-gold", chip: "bg-gold-light text-ink" },
  monthiversary: { label: "Mesversarios", dot: "bg-rose-400", chip: "bg-rose-50 text-rose-700" },
  manual: { label: "Otros festejos", dot: "bg-emerald-400", chip: "bg-emerald-50 text-emerald-700" },
};
const ORDER = Object.keys(KIND_STYLE) as FestejoKind[];

export function isoDay(year: number, month: number, day: number): string {
  return `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

/** Semanas del mes (`month` de 0 a 11), de lunes a domingo; null = casilla de otro mes. */
export function monthMatrix(year: number, month: number): (string | null)[][] {
  const lead = (new Date(year, month, 1).getDay() + 6) % 7;
  const days = new Date(year, month + 1, 0).getDate();
  const cells: (string | null)[] = [...Array(lead).fill(null), ...Array.from({ length: days }, (_, i) => isoDay(year, month, i + 1))];
  while (cells.length % 7) cells.push(null);
  return Array.from({ length: cells.length / 7 }, (_, i) => cells.slice(i * 7, i * 7 + 7));
}

/** Festejos de cada día; primero los cumpleaños, al final los demás. */
export function groupByDay(items: Festejo[]): Map<string, Festejo[]> {
  const days = new Map<string, Festejo[]>();
  for (const item of items) {
    const list = days.get(item.event_date) ?? [];
    list.push(item);
    days.set(item.event_date, list);
  }
  for (const list of days.values()) list.sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind));
  return days;
}

export function countByKind(items: Festejo[]): { kind: FestejoKind; total: number }[] {
  return ORDER.map((kind) => ({ kind, total: items.filter((f) => f.kind === kind).length })).filter((row) => row.total);
}
