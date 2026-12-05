import type { Paginated } from "~/types";
import type {
  BalanceConfirmation,
  EventBalance,
  PendingEventPayment,
  TreasuryAccessRow,
  TreasuryAccount,
  TreasuryAccountPayload,
  TreasuryMovement,
  TreasuryOptions,
} from "~/types/tesoreria";

const BASE = "/admin/treasury";
const multipart = { headers: { "Content-Type": "multipart/form-data" } };

/** Tesorería. El servidor vuelve a validar el acceso en cada llamada. */
export const tesoreriaService = {
  options() {
    return useApi().get<TreasuryOptions>(`${BASE}/options/`);
  },

  accounts: {
    list() {
      return useApi().get<TreasuryAccount[]>(`${BASE}/accounts/`);
    },
    create(payload: TreasuryAccountPayload) {
      return useApi().post<TreasuryAccount>(`${BASE}/accounts/`, payload);
    },
    update(id: number, payload: Partial<TreasuryAccountPayload>) {
      return useApi().patch<TreasuryAccount>(`${BASE}/accounts/${id}/`, payload);
    },
    remove(id: number) {
      return useApi().delete(`${BASE}/accounts/${id}/`);
    },
    confirm(id: number, payload: { declared_balance: number; note: string }) {
      return useApi().post<BalanceConfirmation>(`${BASE}/accounts/${id}/confirm/`, payload);
    },
    confirmations(id: number) {
      return useApi().get<BalanceConfirmation[]>(`${BASE}/accounts/${id}/confirmations/`);
    },
  },

  movements: {
    list(params: Record<string, unknown>) {
      return useApi().get<Paginated<TreasuryMovement>>(`${BASE}/movements/`, { params });
    },
    // Multipart por el comprobante; los vacíos se mandan para poder borrar un dato.
    create(data: FormData) {
      return useApi().post<TreasuryMovement>(`${BASE}/movements/`, data, multipart);
    },
    update(id: number, data: FormData) {
      return useApi().patch<TreasuryMovement>(`${BASE}/movements/${id}/`, data, multipart);
    },
    void(id: number, reason: string) {
      return useApi().post<TreasuryMovement>(`${BASE}/movements/${id}/void/`, { reason });
    },
    receipt(id: number) {
      return useApi().get<Blob>(`${BASE}/movements/${id}/receipt/`, { responseType: "blob" });
    },
    export(params: Record<string, unknown>) {
      return useApi().get<Blob>(`${BASE}/movements/export/`, { params, responseType: "blob" });
    },
  },

  eventPayments: {
    list() {
      return useApi().get<PendingEventPayment[]>(`${BASE}/event-payments/`);
    },
    record(payload: { registration: number; account: number; amount: number; date: string }) {
      return useApi().post<TreasuryMovement>(`${BASE}/event-payments/`, payload);
    },
  },

  eventsReport() {
    return useApi().get<EventBalance[]>(`${BASE}/events-report/`);
  },

  access: {
    list() {
      return useApi().get<TreasuryAccessRow[]>(`${BASE}/access/`);
    },
    save(userId: number, payload: Pick<TreasuryAccessRow, "can_add" | "can_edit" | "can_void">) {
      return useApi().put<TreasuryAccessRow>(`${BASE}/access/${userId}/`, payload);
    },
    remove(userId: number) {
      return useApi().delete(`${BASE}/access/${userId}/`);
    },
  },
};
