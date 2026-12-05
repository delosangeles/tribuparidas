import type { AdminLoan, LoanAccessRow, LoanPayload, LoanPerson, LoanSummary, MyLoan } from "~/types/prestamos";

const BASE = "/admin/loans";
const multipart = { headers: { "Content-Type": "multipart/form-data" } };

/** Administración de préstamos. El servidor vuelve a validar el acceso en cada llamada. */
export const prestamosService = {
  summary() {
    return useApi().get<LoanSummary>(`${BASE}/summary/`);
  },
  list(search = "") {
    return useApi().get<AdminLoan[]>(`${BASE}/items/`, { params: search ? { search } : {} });
  },
  get(id: number) {
    return useApi().get<AdminLoan>(`${BASE}/items/${id}/`);
  },
  create(payload: LoanPayload) {
    return useApi().post<AdminLoan>(`${BASE}/items/`, payload);
  },
  update(id: number, payload: Partial<LoanPayload>) {
    return useApi().patch<AdminLoan>(`${BASE}/items/${id}/`, payload);
  },
  void(id: number, reason: string) {
    return useApi().post<AdminLoan>(`${BASE}/items/${id}/void/`, { reason });
  },
  dueDates(id: number, dates: Record<number, string>) {
    return useApi().post<AdminLoan>(`${BASE}/items/${id}/due-dates/`, { dates });
  },
  addPayment(id: number, data: FormData) {
    return useApi().post<AdminLoan>(`${BASE}/items/${id}/payments/`, data, multipart);
  },
  reviewPayment(paymentId: number, action: "approve" | "reject" | "void", body: { note?: string; reason?: string } = {}) {
    return useApi().post<AdminLoan>(`${BASE}/payments/${paymentId}/${action}/`, body);
  },
  receipt(paymentId: number) {
    return useApi().get<Blob>(`${BASE}/payments/${paymentId}/receipt/`, { responseType: "blob" });
  },
  people(search: string) {
    return useApi().get<LoanPerson[]>(`${BASE}/people/`, { params: { search } });
  },
  access: {
    list() {
      return useApi().get<LoanAccessRow[]>(`${BASE}/access/`);
    },
    save(userId: number, payload: Pick<LoanAccessRow, "can_add" | "can_approve" | "can_edit" | "can_void">) {
      return useApi().put<LoanAccessRow>(`${BASE}/access/${userId}/`, payload);
    },
    remove(userId: number) {
      return useApi().delete(`${BASE}/access/${userId}/`);
    },
  },
};

/** «Mis préstamos»: solo lo propio. */
export const myLoansService = {
  list() {
    return useApi().get<MyLoan[]>("/me/loans/");
  },
  pay(loanId: number, data: FormData) {
    return useApi().post<MyLoan>(`/me/loans/${loanId}/payments/`, data, multipart);
  },
  receipt(paymentId: number) {
    return useApi().get<Blob>(`/me/loan-payments/${paymentId}/receipt/`, { responseType: "blob" });
  },
};
