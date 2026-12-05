import type { TreasuryAccount } from "~/types/tesoreria";

const COP = new Intl.NumberFormat("es-CO", { style: "currency", currency: "COP", maximumFractionDigits: 0 });

export function formatCOP(value: number): string {
  return COP.format(value);
}

/** Lo que escribe la persona («$ 1.250.000») a pesos enteros; null si no hay número. */
export function parseCOP(text: string | number): number | null {
  const raw = String(text).trim();
  const digits = raw.replace(/\D/g, "");
  if (!digits) return null;
  return (raw.startsWith("-") ? -1 : 1) * Number(digits);
}

/** Hoy en Colombia (AAAA-MM-DD), que es la zona del servidor. */
export function todayInColombia(now: Date = new Date()): string {
  return now.toLocaleDateString("en-CA", { timeZone: "America/Bogota" });
}

export function accountLabel(account: Pick<TreasuryAccount, "holder_name" | "entity" | "reference">): string {
  return [account.holder_name, account.entity, account.reference].filter(Boolean).join(" · ");
}

/** Saldo sumado por persona o por entidad, de mayor a menor (sin distinguir mayúsculas). */
export function totalsBy(accounts: TreasuryAccount[], key: "holder_name" | "entity"): { label: string; total: number }[] {
  const groups = new Map<string, { label: string; total: number }>();
  for (const account of accounts) {
    const label = account[key].trim();
    const group = groups.get(label.toLowerCase()) ?? { label, total: 0 };
    group.total += account.balance;
    groups.set(label.toLowerCase(), group);
  }
  return [...groups.values()].sort((a, b) => b.total - a.total);
}
