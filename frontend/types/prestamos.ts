/** Tipos de Préstamos. Montos en pesos colombianos enteros. */

export interface LoanPermissions {
  add: boolean;
  approve: boolean;
  edit: boolean;
  void: boolean;
}

export type LoanFrequency = "weekly" | "biweekly" | "monthly";
export type LoanStatus = "active" | "overdue" | "paid" | "voided";
export type InstallmentStatus = "pending" | "partial" | "overdue" | "paid";
export type LoanPaymentStatus = "pending" | "approved" | "rejected" | "voided";

export interface Installment {
  id: number;
  number: number;
  due_date: string;
  principal: number;
  interest: number;
  amount: number;
  paid: number;
  missing: number;
  status: InstallmentStatus;
  /** Día en que se completó el pago de la cuota. */
  paid_on: string | null;
  days_late: number;
}

export interface LoanPayment {
  id: number;
  date: string;
  amount: number;
  status: LoanPaymentStatus;
  has_receipt: boolean;
  note: string;
  review_note: string;
  submitted_by_name?: string | null;
  reviewed_by_name?: string | null;
  reviewed_at: string | null;
  created_at: string;
}

interface LoanBase {
  id: number;
  concept: string;
  amount: number;
  total_interest: number;
  total: number;
  installments_count: number;
  frequency: LoanFrequency;
  disbursed_on: string;
  status: LoanStatus;
  paid: number;
  balance: number;
  overdue: number;
  pending_review: number;
  next_due_date: string | null;
  next_due_amount: number | null;
}

/** Lo que ve quien recibió el préstamo. */
export interface MyLoan extends LoanBase {
  installments: Installment[];
  payments: LoanPayment[];
}

/** Vista de quien administra. `installments` y `payments` solo vienen en el detalle. */
export interface AdminLoan extends LoanBase {
  borrower: number | null;
  borrower_name: string;
  borrower_email: string | null;
  first_due_date: string;
  notes: string;
  created_by_name: string | null;
  voided_at: string | null;
  voided_by_name: string | null;
  void_reason: string;
  installments?: Installment[];
  payments?: LoanPayment[];
}

export interface LoanPayload {
  borrower: number | null;
  borrower_name: string;
  concept: string;
  amount: number;
  total_interest: number;
  installments_count: number;
  frequency: LoanFrequency;
  disbursed_on: string;
  first_due_date: string;
  notes: string;
}

export interface LoanSummary {
  permissions: LoanPermissions;
  lent: number;
  interest: number;
  collected: number;
  balance: number;
  overdue: number;
  active: number;
  pending_review: number;
}

export interface LoanPerson {
  id: number;
  name: string;
  email: string;
}

export interface LoanAccessRow {
  user: number;
  name: string;
  email: string;
  can_add: boolean;
  can_approve: boolean;
  can_edit: boolean;
  can_void: boolean;
}
