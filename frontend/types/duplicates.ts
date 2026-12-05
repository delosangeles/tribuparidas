/** Cuentas repetidas (solo Super Admin). */

export type DuplicateField =
  | "email" | "first_name" | "last_name" | "whatsapp" | "document_id" | "birth_date" | "photo" | "address" | "department" | "city";

export type DuplicateAccount = Record<Exclude<DuplicateField, "photo">, string> & {
  id: number;
  name: string;
  photo: string | null;
  last_login: string | null;
  created_at: string;
  is_active: boolean;
  is_staff: boolean;
  from_excel: boolean;
  registered: boolean;
  children: { name: string; birth_date: string | null }[];
  counts?: Record<string, number>;
};

export interface DuplicatePair {
  reasons: ("whatsapp" | "name" | "document")[];
  keep: number;
  accounts: [DuplicateAccount, DuplicateAccount];
}

export interface DuplicateComparison {
  keep: number;
  accounts: [DuplicateAccount, DuplicateAccount];
}

export interface MergeHistoryRow {
  id: number;
  kept: { id: number; name: string; email: string };
  removed: { id: number; name: string; email: string };
  created_at: string;
}
