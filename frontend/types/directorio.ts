/** Directorio de contactos: domiciliarios, alquiler de sillas y mesas, motocarros... */

export type ContactStatus = "pending" | "published" | "rejected";

export interface ContactCategory {
  id: number;
  name: string;
  slug: string;
  order: number;
  is_active: boolean;
  contacts_count: number;
}

export interface DirectoryContact {
  id: number;
  name: string;
  phone: string;
  category: number;
  category_name: string;
  category_slug: string;
  service: string;
  city: string;
  notes: string;
  status: ContactStatus;
  review_note: string;
  recommendations_count: number;
  recommended_by_me: boolean;
  added_by_name: string;
  is_mine: boolean;
  created_at: string;
}

export interface DirectoryFacets {
  categories: Pick<ContactCategory, "id" | "name" | "slug" | "contacts_count">[];
  cities: string[];
  total: number;
}

export interface ContactPayload {
  name: string;
  phone: string;
  category: number | "";
  service: string;
  city: string;
  notes: string;
}

export interface DirectorySearch {
  q?: string;
  category?: string;
  city?: string;
  orden?: "recomendados" | "nombre" | "reciente";
  page?: number;
  page_size?: number;
}

export interface BulkResult {
  created: number;
  skipped: { name: string; reason: string }[];
}
