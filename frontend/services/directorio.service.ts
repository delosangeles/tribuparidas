import type { BulkResult, ContactCategory, ContactPayload, ContactStatus, DirectoryContact, DirectoryFacets, DirectorySearch, Paginated } from "~/types";

const clean = <T extends object>(params: T) => Object.fromEntries(Object.entries(params).filter(([, v]) => v !== "" && v !== undefined)) as Partial<T>;

/** Lo que ve y envía la tribu (usuarias aprobadas). */
export const directorioService = {
  facets(params: Pick<DirectorySearch, "q" | "city">) {
    return useApi().get<DirectoryFacets>("/directory/facets/", { params: clean(params) });
  },
  list(params: DirectorySearch) {
    return useApi().get<Paginated<DirectoryContact>>("/directory/contacts/", { params: clean(params) });
  },
  mine(page = 1) {
    return useApi().get<Paginated<DirectoryContact>>("/directory/contacts/mine/", { params: { page } });
  },
  create(payload: ContactPayload) {
    return useApi().post<DirectoryContact>("/directory/contacts/", payload);
  },
  update(id: number, payload: Partial<ContactPayload>) {
    return useApi().patch<DirectoryContact>(`/directory/contacts/${id}/`, payload);
  },
  remove(id: number) {
    return useApi().delete(`/directory/contacts/${id}/`);
  },
  recommend(id: number, on: boolean) {
    const url = `/directory/contacts/${id}/recommend/`;
    return on ? useApi().post<DirectoryContact>(url) : useApi().delete<DirectoryContact>(url);
  },
};

/** Panel del equipo. */
export const directorioAdminService = {
  list(params: { status?: ContactStatus | ""; category?: string; q?: string; page?: number }) {
    return useApi().get<Paginated<DirectoryContact>>("/admin/directory/contacts/", { params: clean(params) });
  },
  summary() {
    return useApi().get<Record<ContactStatus, number>>("/admin/directory/contacts/summary/");
  },
  create(payload: ContactPayload) {
    return useApi().post<DirectoryContact>("/admin/directory/contacts/", payload);
  },
  update(id: number, payload: Partial<ContactPayload>) {
    return useApi().patch<DirectoryContact>(`/admin/directory/contacts/${id}/`, payload);
  },
  remove(id: number) {
    return useApi().delete(`/admin/directory/contacts/${id}/`);
  },
  approve(id: number) {
    return useApi().post<DirectoryContact>(`/admin/directory/contacts/${id}/approve/`);
  },
  reject(id: number, note: string) {
    return useApi().post<DirectoryContact>(`/admin/directory/contacts/${id}/reject/`, { note });
  },
  bulk(payload: { category: number; city: string; contacts: { name: string; phone: string; service?: string }[] }) {
    return useApi().post<BulkResult>("/admin/directory/contacts/bulk/", payload);
  },
  categories: {
    list() {
      return useApi().get<ContactCategory[]>("/admin/directory/categories/");
    },
    create(payload: Pick<ContactCategory, "name" | "order">) {
      return useApi().post<ContactCategory>("/admin/directory/categories/", payload);
    },
    update(id: number, payload: Partial<Pick<ContactCategory, "name" | "order" | "is_active">>) {
      return useApi().patch<ContactCategory>(`/admin/directory/categories/${id}/`, payload);
    },
    remove(id: number) {
      return useApi().delete(`/admin/directory/categories/${id}/`);
    },
  },
};
