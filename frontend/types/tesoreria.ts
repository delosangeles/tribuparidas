/** Tipos de la Tesorería (solo personas autorizadas). Montos en pesos colombianos enteros. */

export interface TreasuryPermissions {
  add: boolean;
  edit: boolean;
  void: boolean;
}

export type AccountKind = "bank" | "wallet" | "cash" | "other";
export type MovementKind = "income" | "expense" | "transfer";

export interface BalanceConfirmation {
  id: number;
  system_balance: number;
  declared_balance: number;
  difference: number;
  note: string;
  confirmed_by_name: string | null;
  created_at: string;
}

export interface TreasuryAccount {
  id: number;
  holder_name: string;
  holder: number | null;
  entity: string;
  kind: AccountKind;
  reference: string;
  opening_balance: number;
  is_active: boolean;
  notes: string;
  balance: number;
  last_confirmation: BalanceConfirmation | null;
  can_confirm: boolean;
}

export type TreasuryAccountPayload = Pick<
  TreasuryAccount,
  "holder_name" | "holder" | "entity" | "kind" | "reference" | "opening_balance" | "is_active" | "notes"
>;

export interface TreasuryMovement {
  id: number;
  kind: MovementKind;
  date: string;
  amount: number;
  account: number;
  account_label: string;
  to_account: number | null;
  to_account_label: string | null;
  concept: string;
  category: string;
  counterparty: string;
  event: number | null;
  event_name: string | null;
  registration: number | null;
  has_receipt: boolean;
  notes: string;
  created_by_name: string | null;
  updated_by_name: string | null;
  voided_at: string | null;
  voided_by_name: string | null;
  void_reason: string;
}

export interface TreasuryOptions {
  permissions: TreasuryPermissions;
  team: { id: number; name: string }[];
  events: { id: number; name: string; starts_on: string }[];
  categories: string[];
  pending_event_payments: number;
}

export interface PendingEventPayment {
  registration: number;
  name: string;
  event: number;
  event_name: string;
  fee_amount: number | null;
  verified_at: string | null;
}

export interface EventBalance {
  event: number;
  name: string;
  starts_on: string;
  income: number;
  expense: number;
  balance: number;
  movements: number;
  pending_payments: number;
}

export interface TreasuryAccessRow {
  user: number;
  name: string;
  email: string;
  can_add: boolean;
  can_edit: boolean;
  can_void: boolean;
}
