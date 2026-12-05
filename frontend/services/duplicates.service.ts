import type { DuplicateComparison, DuplicateField, DuplicatePair, MergeHistoryRow } from "~/types/duplicates";

const BASE = "/admin/duplicates";

export const duplicatesService = {
  list() {
    return useApi().get<DuplicatePair[]>(`${BASE}/`);
  },
  compare(a: number, b: number) {
    return useApi().get<DuplicateComparison>(`${BASE}/compare/`, { params: { a, b } });
  },
  merge(keep: number, remove: number, choices: Partial<Record<DuplicateField, "keep" | "remove">>) {
    return useApi().post<{ kept: number; left: Record<string, number> }>(`${BASE}/merge/`, { keep, remove, choices });
  },
  dismiss(a: number, b: number) {
    return useApi().post(`${BASE}/dismiss/`, { a, b });
  },
  history() {
    return useApi().get<MergeHistoryRow[]>(`${BASE}/history/`);
  },
};
