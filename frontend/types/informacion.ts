/** Información de interés: empleo, alquileres, colegios, programas para niños... */

export type InfoStatus = "pending" | "published" | "rejected";

export interface InfoCategory {
  id: number;
  name: string;
  slug: string;
  description: string;
  order: number;
  is_active: boolean;
  /** Publicaciones vigentes (en las categorías que ve la tribu) o todas (en el panel). */
  posts_count: number;
}

export interface InfoImage {
  id: number;
  image: string;
}

export interface InfoPost {
  id: number;
  category: number;
  category_name: string;
  category_slug: string;
  title: string;
  description: string;
  location: string;
  price_text: string;
  contact_name: string;
  contact_whatsapp: string;
  link: string;
  expires_on: string | null;
  status: InfoStatus;
  review_note: string;
  images: InfoImage[];
  author_name: string;
  is_mine: boolean;
  is_expired: boolean;
  created_at: string;
  updated_at: string;
}
