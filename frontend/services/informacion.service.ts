import type { InfoCategory, InfoPost, InfoStatus, Paginated } from "~/types";

const multipart = { headers: { "Content-Type": "multipart/form-data" } };

/** Lo que ve y envía la tribu (usuarias aprobadas). */
export const infoService = {
  categories() {
    return useApi().get<InfoCategory[]>("/info/categories/");
  },
  list(params: { category?: string; q?: string; page?: number }) {
    return useApi().get<Paginated<InfoPost>>("/info/posts/", { params });
  },
  mine(page = 1) {
    return useApi().get<Paginated<InfoPost>>("/info/posts/mine/", { params: { page } });
  },
  get(id: number) {
    return useApi().get<InfoPost>(`/info/posts/${id}/`);
  },
  create(data: FormData) {
    return useApi().post<InfoPost>("/info/posts/", data, multipart);
  },
  update(id: number, data: FormData) {
    return useApi().patch<InfoPost>(`/info/posts/${id}/`, data, multipart);
  },
  remove(id: number) {
    return useApi().delete(`/info/posts/${id}/`);
  },
};

/** Panel del equipo. */
export const infoAdminService = {
  list(params: { status?: InfoStatus | ""; category?: string; q?: string; page?: number }) {
    return useApi().get<Paginated<InfoPost>>("/admin/info/posts/", { params: { ...params, status: params.status || undefined } });
  },
  summary() {
    return useApi().get<Record<InfoStatus, number>>("/admin/info/posts/summary/");
  },
  create(data: FormData) {
    return useApi().post<InfoPost>("/admin/info/posts/", data, multipart);
  },
  update(id: number, data: FormData) {
    return useApi().patch<InfoPost>(`/admin/info/posts/${id}/`, data, multipart);
  },
  remove(id: number) {
    return useApi().delete(`/admin/info/posts/${id}/`);
  },
  approve(id: number) {
    return useApi().post<InfoPost>(`/admin/info/posts/${id}/approve/`);
  },
  reject(id: number, note: string) {
    return useApi().post<InfoPost>(`/admin/info/posts/${id}/reject/`, { note });
  },
  categories: {
    list() {
      return useApi().get<InfoCategory[]>("/admin/info/categories/");
    },
    create(payload: Pick<InfoCategory, "name" | "description" | "order">) {
      return useApi().post<InfoCategory>("/admin/info/categories/", payload);
    },
    update(id: number, payload: Partial<Pick<InfoCategory, "name" | "description" | "order" | "is_active">>) {
      return useApi().patch<InfoCategory>(`/admin/info/categories/${id}/`, payload);
    },
    remove(id: number) {
      return useApi().delete(`/admin/info/categories/${id}/`);
    },
  },
};
