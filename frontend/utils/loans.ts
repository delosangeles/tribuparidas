import type { InstallmentStatus, LoanFrequency, LoanPaymentStatus, LoanStatus } from "~/types/prestamos";

export const FREQUENCY_LABELS: Record<LoanFrequency, string> = { weekly: "Semanal", biweekly: "Quincenal", monthly: "Mensual" };

export const LOAN_STATUS: Record<LoanStatus, { label: string; cls: string }> = {
  active: { label: "Al día", cls: "bg-sky-50 text-sky-600" },
  overdue: { label: "En mora", cls: "bg-rose-50 text-rose-600" },
  paid: { label: "Pagado", cls: "bg-emerald-50 text-emerald-600" },
  voided: { label: "Anulado", cls: "bg-gray-100 text-gray-500" },
};

export const INSTALLMENT_STATUS: Record<InstallmentStatus, { label: string; cls: string }> = {
  pending: { label: "Pendiente", cls: "bg-gray-100 text-gray-500" },
  partial: { label: "Abonada", cls: "bg-amber-50 text-amber-700" },
  overdue: { label: "Vencida", cls: "bg-rose-50 text-rose-600" },
  paid: { label: "Pagada", cls: "bg-emerald-50 text-emerald-600" },
};

export const PAYMENT_STATUS: Record<LoanPaymentStatus, { label: string; cls: string }> = {
  pending: { label: "Por revisar", cls: "bg-amber-50 text-amber-700" },
  approved: { label: "Aprobado", cls: "bg-emerald-50 text-emerald-600" },
  rejected: { label: "Rechazado", cls: "bg-rose-50 text-rose-600" },
  voided: { label: "Anulado", cls: "bg-gray-100 text-gray-500" },
};

/** Cuota aproximada: monto más interés total, dividido entre las cuotas (lo que sobra va en la última). */
export function installmentPreview(amount: number, interest: number, count: number): { each: number; last: number } | null {
  if (!amount || count < 1 || !Number.isInteger(count)) return null;
  const principal = Math.floor(amount / count);
  const extra = Math.floor(interest / count);
  const each = principal + extra;
  return { each, last: amount + interest - each * (count - 1) };
}

export function interestFromPercent(amount: number, percent: number): number {
  return Math.round((amount * percent) / 100);
}

/** Descarga un archivo que llegó con la sesión (no se puede usar un enlace directo). */
export function saveBlob(blob: Blob, baseName: string) {
  const extension = blob.type.includes("pdf") ? "pdf" : blob.type.split("/")[1] || "jpg";
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${baseName}.${extension}`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
