import type { EventSummaryGroup } from "~/types";

export interface MessageOptions {
  title: string;
  /** Nombre del campo por el que se agrupa (ej. «Sede»); vacío si no se agrupa. */
  groupLabel: string;
  intro: string;
  footer: string;
  /** Campo numérico que dice cuántas personas lleva cada inscrita; null = una por inscrita. */
  countFieldId: number | null;
  /** Cómo se llama lo que se cuenta, en el total (ej. «personas adultas»). */
  unit: string;
}

/** «Cantidad de personas ADULTAS» → «personas adultas»: sirve de unidad para el total. */
export function unitFromLabel(label: string): string {
  return label.replace(/^\s*cantidad de\s+/i, "").trim().toLowerCase() || "personas";
}

const key = (id: number | null) => (id === null ? "" : String(id));

/** Total del grupo: suma del campo numérico elegido o, sin él, una persona por inscrita. */
export function groupTotal(group: EventSummaryGroup, countFieldId: number | null): number {
  return countFieldId === null ? group.people.length : group.totals[key(countFieldId)] ?? 0;
}

/** Texto de WhatsApp de un grupo (negritas con *asteriscos*, como en WhatsApp). */
export function buildMessage(group: EventSummaryGroup, o: MessageOptions): string {
  const lines = [`🎄 *${o.title}* 🤍`];
  if (o.groupLabel) lines.push(`📍 ${o.groupLabel}: *${group.name}*`);
  if (o.intro.trim()) lines.push("", o.intro.trim());
  lines.push("");
  if (!group.people.length) {
    lines.push("Todavía no hay inscritas.");
  } else {
    group.people.forEach((person, index) => {
      const extra = o.countFieldId === null ? 0 : (person.counts[key(o.countFieldId)] ?? 1) - 1;
      lines.push(`${index + 1}. ${person.name}${extra > 0 ? ` (+${extra})` : ""}`);
    });
  }
  lines.push("", `👥 Total: *${groupTotal(group, o.countFieldId)} ${o.unit.trim() || "personas"}*`);
  if (o.footer.trim()) lines.push("", o.footer.trim());
  return lines.join("\n");
}
