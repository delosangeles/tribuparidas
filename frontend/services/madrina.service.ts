import type { AdminModule } from "~/types";

export interface MadrinaAccess {
  module: AdminModule;
  can_add: boolean;
  can_approve: boolean;
  can_edit: boolean;
  can_delete: boolean;
  can_change_author: boolean;
  categories: { id: number; name: string; slug: string }[];
  events: { id: number; name: string }[];
}

export interface Madrina {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
  access: MadrinaAccess[];
}

/** Lo que se envía al guardar: categorías por id (solo blog; vacío = todas) y eventos por id (solo eventos; vacío = todos). */
export interface MadrinaAccessPayload {
  module: AdminModule;
  can_add: boolean;
  can_approve: boolean;
  can_edit: boolean;
  can_delete: boolean;
  can_change_author?: boolean;
  categories: number[];
  /** Solo eventos; vacío = todos. */
  events?: number[];
}

export const madrinaService = {
  list() {
    return useApi().get<Madrina[]>("/admin/madrinas/");
  },
  save(userId: number, access: MadrinaAccessPayload[]) {
    return useApi().put<Madrina>(`/admin/madrinas/${userId}/`, { access });
  },
  remove(userId: number) {
    return useApi().delete(`/admin/madrinas/${userId}/`);
  },
};
