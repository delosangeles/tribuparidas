export * from "./events";
export * from "./tesoreria";
export * from "./prestamos";
export * from "./duplicates";
export * from "./informacion";
export * from "./directorio";
export * from "./moduleStats";
export * from "./portal";
import type { PublicBenefit } from "./portal";

export type UserRole = "user" | "admin" | "super_admin";

export interface User {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  whatsapp: string;
  document_id?: string | null;
  address?: string;
  department?: string;
  city?: string;
  photo?: string | null;
  needs_data_confirmation?: boolean;
  is_staff: boolean;
  is_superuser: boolean;
  role: UserRole;
  /** "portal" = cuenta solo para gestionar un emprendimiento en /portal. */
  account_type?: "member" | "portal";
  /** Un admin confirmó que pertenece al grupo de WhatsApp de la tribu. Sin esto solo ve el aviso de acceso. */
  is_approved?: boolean;
  /** Se registró sola: ya usa la página, pero el equipo admin aún no la revisa. */
  needs_review?: boolean;
  has_portal_access?: boolean;
  is_entrepreneur: boolean;
  is_active?: boolean;
  businesses_count?: number;
  registration_status?: RegistrationStatus;
  birth_date?: string | null;
  children?: Child[];
  pregnancy?: { due_date: string } | null;
  missing_festejos_data?: string[];
  member_profile?: MemberProfile | null;
  module_access?: Record<string, ModuleAccessInfo> | null;
  /** Tesorería: null = no entra (ser administradora no basta). */
  treasury_access?: import("./tesoreria").TreasuryPermissions | null;
  /** Administración de préstamos: null = no entra. */
  loans_access?: import("./prestamos").LoanPermissions | null;
  /** Tiene préstamos a su nombre: ve «Mis préstamos». */
  has_loans?: boolean;
  created_at: string;
}

/** Qué puede hacer una madrina en un módulo. `categories` null = todas (solo blog); `events` null = todos (solo eventos). */
export interface ModuleAccessInfo {
  add: boolean;
  approve: boolean;
  edit: boolean;
  delete: boolean;
  /** Solo blog: puede elegir/cambiar la autora. */
  change_author?: boolean;
  categories: string[] | null;
  /** Solo eventos: ids de los eventos asignados; null = todos. */
  events?: number[] | null;
}

export type AdminModule = "usuarios" | "blog" | "festejos" | "alimentacion" | "eventos" | "informacion" | "directorio";
export type AdminAction = "add" | "approve" | "edit" | "delete";

export type RegistrationStatus = "registered" | "pending_registration";

export interface Child {
  id?: number;
  name: string;
  birth_date: string;
  photo?: string | null;
}

export interface MemberProfile {
  preferred_name: string;
  location: string;
  occupation: string;
  situation: string;
  children_text: string;
  companions: string;
  how_met: string;
  invited_by: string;
  interests: string;
  has_business: string;
  business_description: string;
  business_social: string;
  offers_benefits: string;
  looking_for: string;
  desired_professional: string;
  meaning_phrase: string;
  spaces: string;
  main_need: string;
  suggestions: string;
  form_submitted_at: string | null;
}

export type FestejoKind = "monthiversary" | "child_birthday" | "mother_birthday" | "manual";

export interface Festejo {
  id: number;
  kind: FestejoKind;
  kind_label: string;
  event_date: string;
  user: number;
  child: number | null;
  number: number | null;
  title: string;
  note: string;
  status: "pending" | "approved";
  is_manual: boolean;
  mother_name: string;
  child_name: string | null;
  headline: string;
  photo: string | null;
}

export interface FestejosResponse {
  start: string;
  end: string;
  results: Festejo[];
}

export interface FeatureFlag {
  key: string;
  label: string;
  activate_at: string | null;
  is_forced_active: boolean;
  is_active: boolean;
  /** Apertura temporal: se puede leer sin sesión. */
  is_public?: boolean;
  updated_at: string;
}

export type NotificationType = "new_registration" | "password_reset_request" | "member_conversion_request" | "access_request";

export interface AppNotification {
  id: number;
  type: NotificationType;
  message: string;
  related_user: number | null;
  related_user_email: string | null;
  is_read: boolean;
  created_at: string;
}

export interface ActivityLogEntry {
  id: number;
  actor_email: string | null;
  actor_name: string | null;
  action: string;
  description: string;
  target_type: string | null;
  object_id: number | null;
  created_at: string;
}

export interface Category {
  id: number;
  name: string;
  slug: string;
  description: string;
  image: string | null;
  is_active: boolean;
  parent: number | null;
  parent_name?: string | null;
  subcategories?: Category[];
  businesses_count?: number;
  created_at: string;
}

export type BusinessStatus = "pending" | "approved" | "rejected";

export type BenefitType =
  | "descuento"
  | "envio_gratis"
  | "promocion"
  | "precio_especial"
  | "beneficio_exclusivo"
  | "otro"
  | "";

export interface BusinessImage {
  id: number;
  business: number;
  image: string;
  caption: string;
  order: number;
  created_at: string;
}

export interface Business {
  id: number;
  owner?: number;
  name: string;
  slug: string;
  logo: string | null;
  cover_image: string | null;
  description: string;
  category: Category;
  city: string;
  department: string;
  address: string;
  whatsapp: string;
  instagram: string;
  facebook: string;
  website: string;
  opening_hours: string;
  status: BusinessStatus;
  average_rating: string;
  home_delivery: boolean;
  tribe_benefit: boolean;
  benefit_type: BenefitType;
  benefit_detail: string;
  /** % del Beneficio Tribu del portal, aprobado y vigente (solo viene en el listado). */
  portal_benefit_percentage?: number | null;
  is_mama_tribu: boolean;
  responsible_name: string;
  tribe_recommended: boolean;
  images?: BusinessImage[];
  /** Beneficio Tribu aprobado y vigente del portal (null si no hay). */
  portal_benefit?: PublicBenefit | null;
  faqs?: { id: number; question: string; answer: string }[];
  created_at: string;
  updated_at?: string;
  /** Solo en el listado admin: tiene al menos una dueña en el portal. */
  has_owner?: boolean;
  /** Solo en el listado admin: eventos recientes en los que participa. */
  events?: { id: number; label: string; name: string }[];
}

/** Evento (festival, taller...). Base del futuro módulo de eventos. */
export interface AdminEvent {
  id: number;
  name: string;
  kind: "festival" | "taller" | "otro";
  short_label: string;
  label: string;
  starts_on: string;
  ends_on: string | null;
  location: string;
  participants_count: number;
  linked_count: number;
}

export interface BusinessFormPayload {
  name: string;
  description: string;
  category: number;
  city: string;
  department: string;
  address: string;
  whatsapp: string;
  instagram: string;
  facebook: string;
  website: string;
  opening_hours: string;
  home_delivery: boolean;
  tribe_benefit: boolean;
  benefit_type: BenefitType;
  benefit_detail: string;
  is_mama_tribu: boolean;
  responsible_name: string;
  tribe_recommended: boolean;
  logo?: File | null;
  cover_image?: File | null;
}

export interface Answer {
  id: number;
  question: number;
  user: number;
  user_name: string;
  answer: string;
  is_active: boolean;
  created_at: string;
}

export interface Question {
  id: number;
  business: number;
  business_name: string;
  user: number;
  user_name: string;
  question: string;
  answer: Answer | null;
  is_active: boolean;
  created_at: string;
}

export interface Review {
  id: number;
  business: number;
  user: number;
  user_name: string;
  rating: number;
  comment: string;
  is_active: boolean;
  /** Respuesta pública de la dueña del emprendimiento. */
  reply?: { text: string; created_at: string; updated_at: string } | null;
  created_at: string;
  updated_at: string;
}

export interface Favorite {
  id: number;
  business: Business;
  created_at: string;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface ApiError {
  detail?: string;
  [field: string]: unknown;
}

export interface AnalyticsSummary {
  total_pageviews: number;
  unique_sessions: number;
  unique_users: number;
  by_day: { day: string; count: number }[];
  by_hour: { hour: number; count: number }[];
  top_pages: { path: string; count: number }[];
  last_pages: { path: string; count: number }[];
}

export type NewsVisibility = "public" | "private";
export type BlogVisibility = NewsVisibility;

export interface News {
  id: number;
  title: string;
  description: string;
  image_desktop: string;
  image_mobile: string;
  link: string;
  /** Evento cuyo formulario abre el banner (id). */
  event: number | null;
  /** Solo viene si el formulario se puede abrir (módulo lanzado, o equipo). */
  event_slug: string | null;
  published_at: string;
  expires_at: string;
  order: number;
  is_active: boolean;
  visibility: NewsVisibility;
  created_by: number;
  created_by_name: string;
  created_at: string;
  updated_at: string;
}

export interface NewsFormPayload {
  title: string;
  description: string;
  link: string;
  /** "" = sin evento. */
  event: number | "";
  published_at: string;
  expires_at: string;
  order: number;
  is_active: boolean;
  visibility: NewsVisibility;
  image_desktop?: File | null;
  image_mobile?: File | null;
}

export interface BlogCategory {
  id: number;
  name: string;
  slug: string;
  description: string;
  is_active: boolean;
  order: number;
}

export interface BlogStage {
  id: number;
  name: string;
  slug: string;
  is_active: boolean;
  order: number;
}

export type BlogContentType =
  | "ARTICLE"
  | "GUIDE"
  | "CHECKLIST"
  | "RESOURCE"
  | "RECOMMENDATION"
  | "TRIBU_STORY";

export type BlogPostStatus = "DRAFT" | "IN_REVIEW" | "PUBLISHED";

export interface BlogPost {
  id: number;
  title: string;
  slug: string;
  summary: string;
  main_image: string | null;
  category: number;
  category_name: string;
  category_slug: string;
  stage_names: string[];
  author_name: string;
  content_type: BlogContentType;
  status: BlogPostStatus;
  visibility: BlogVisibility;
  publication_date: string | null;
  featured: boolean;
  reading_time: number;
  comments_count: number;
  likes_count: number;
  /** Personas que pasaron al menos 1 minuto en el artículo. */
  reads_count: number;
}

export interface BlogPostDetail extends BlogPost {
  liked_by_me: boolean;
  content: string;
  category_slug: string;
  stages_detail: BlogStage[];
  author: number;
  updated_at: string;
  sources: string;
  seo_title: string;
  seo_description: string;
}

export interface BlogComment {
  id: number;
  post: number;
  author: number;
  author_name: string;
  author_photo?: string | null;
  parent?: number | null;
  content: string;
  image?: string | null;
  like_count: number;
  liked_by_me: boolean;
  can_delete?: boolean;
  replies?: BlogComment[];
  edited_at?: string | null;
  created_at: string;
}

export interface BlogFormPayload {
  title: string;
  slug: string;
  summary: string;
  content: string;
  main_image: File | null;
  category: number;
  stages: number[];
  author?: number;
  content_type: BlogContentType;
  publication_date: string | null;
  status: BlogPostStatus;
  visibility: BlogVisibility;
  featured: boolean;
  reading_time: number;
  sources: string;
  seo_title: string;
  seo_description: string;
}
export interface MonthlyTotals {
  users: number;
  users_active: number;
  users_pending: number;
  businesses: number;
  businesses_approved: number;
  businesses_pending: number;
  pageviews: number;
  sessions: number;
}

export interface MonthlyReportData {
  year: number;
  month: number;
  totals: MonthlyTotals;
  previous: MonthlyTotals;
  best_day: { date: string; pageviews: number; sessions: number; users: number; businesses: number; top_path: string } | null;
  best_hour: { hour: number; count: number } | null;
  days: { date: string; pageviews: number; users: number; businesses: number }[];
  by_hour: { hour: number; count: number }[];
  top_pages: { path: string; count: number }[];
  sections: { title: string; text: string }[];
  /** Desde diciembre de 2026; los reportes anteriores no lo traen. */
  modules?: import("./moduleStats").ModuleBlock[];
  deployments?: import("./moduleStats").DeploymentItem[];
}

/** Reporte mensual ya generado (uno por mes, no se recalcula). */
export interface MonthlyReport {
  id: number;
  year: number;
  month: number;
  generated_at: string;
  data: MonthlyReportData;
}
