/** Tipos del módulo de Eventos (admin): eventos, formulario de inscripción e inscripciones. */

export type EventKind = "festival" | "taller" | "otro";

export type EventFieldKind =
  | "yes_no" | "choice" | "attendance" | "multi" | "number" | "text" | "textarea" | "date" | "file"
  // Opciones tomadas del sistema:
  | "my_business" | "business" | "category";

export interface SystemChoice {
  id: number;
  name: string;
}

export type WhatsappTemplateKey = "received" | "approved" | "missing_proof" | "rejected";

export type MemoriesVisibility = "public" | "private";

export interface AdminEvent {
  id: number;
  name: string;
  kind: EventKind;
  short_label: string;
  label: string;
  slug: string;
  starts_on: string;
  ends_on: string | null;
  location: string;
  description: string;
  registration_open: boolean;
  has_fee: boolean;
  fee_amount: number | null;
  payment_info: string;
  whatsapp_templates: Partial<Record<WhatsappTemplateKey, string>>;
  participants_count: number;
  linked_count: number;
  registrations_count: number;
  pending_count: number;
  /** Mostrar en «Recuerdos» (solo se publica cuando el evento ya pasó). */
  show_memories: boolean;
  recap: string;
  memories_visibility: MemoriesVisibility;
  memories_pending: number;
}

export type AdminEventPayload = Partial<
  Pick<
    AdminEvent,
    | "name" | "kind" | "short_label" | "starts_on" | "ends_on" | "location" | "description"
    | "registration_open" | "has_fee" | "fee_amount" | "payment_info" | "whatsapp_templates" | "show_memories" | "recap" | "memories_visibility"
  >
>;

export interface EventField {
  id: number;
  event: number;
  label: string;
  kind: EventFieldKind;
  options: string[];
  required: boolean;
  help_text: string;
  order: number;
  is_active: boolean;
}

export type EventFieldPayload = Omit<EventField, "id" | "order"> & { order?: number };

export type EventRegistrationStatus = "pending" | "approved" | "rejected";
export type EventPaymentStatus = "not_required" | "missing" | "uploaded" | "verified" | "rejected";

export interface EventRegistrationAnswer {
  field: number;
  label: string;
  kind: EventFieldKind;
  value: string | number | boolean | string[] | null;
}

export type EventAttendance = "yes" | "no" | "maybe";

export interface EventAttendanceSummary {
  yes: number;
  no: number;
  maybe: number;
  none: number;
  yes_people: number | null;
  people_label: string;
}

export interface EventRegistration {
  id: number;
  event: number;
  event_name: string;
  user: number | null;
  user_email: string | null;
  name: string;
  whatsapp: string;
  whatsapp_phone: string;
  status: EventRegistrationStatus;
  payment_status: EventPaymentStatus;
  /** Según la pregunta de asistencia del evento; null si no la respondió o el evento no la tiene. */
  attendance: EventAttendance | null;
  payment_proof: string | null;
  answers_display: EventRegistrationAnswer[];
  admin_notes: string;
  whatsapp_messages: Partial<Record<WhatsappTemplateKey, string>>;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

/** Formulario público de inscripción. */
export interface PublicEventPage {
  event: Pick<
    AdminEvent,
    "name" | "slug" | "starts_on" | "ends_on" | "location" | "description" | "registration_open" | "has_fee" | "fee_amount" | "payment_info"
  >;
  fields: (Pick<EventField, "id" | "label" | "kind" | "options" | "required" | "help_text"> & { choices: SystemChoice[] })[];
  registration: {
    name: string;
    whatsapp: string;
    answers: Record<string, string | number | boolean | string[] | SystemChoice>;
    files: Record<string, string>;
    status: EventRegistrationStatus;
    payment_status: EventPaymentStatus;
    payment_proof: string | null;
    edit_token: string;
  } | null;
  /** Datos de la cuenta con sesión para llenar el formulario; null para visitantes. */
  prefill: { name: string; whatsapp: string } | null;
  /** true = el módulo aún no se lanza: lo está viendo el equipo. */
  preview: boolean;
}

/** «Recuerdos»: eventos realizados con reseña y galería. */
export interface EventPhoto {
  id: number;
  url: string;
  caption: string;
}

export interface EventMemoriesList {
  events: { name: string; slug: string; starts_on: string; ends_on: string | null; location: string; photos_count: number; likes_count: number; visibility: MemoriesVisibility; cover: string | null }[];
  preview: boolean;
}

export interface EventMemoriesPage {
  event: { name: string; slug: string; starts_on: string; ends_on: string | null; location: string; recap: string; visibility: MemoriesVisibility };
  likes_count: number;
  liked: boolean;
  photos: EventPhoto[];
  memories: { id: number; author: string; text: string; created_at: string; photos: EventPhoto[] }[];
  can_submit: boolean;
  my_pending: number;
  max_photos: number;
  preview: boolean;
}

export interface AdminEventPhoto {
  id: number;
  event: number;
  image: string;
  caption: string;
}

export interface AdminEventMemory {
  id: number;
  event: number;
  author: string;
  text: string;
  status: EventRegistrationStatus;
  photos: EventPhoto[];
  created_at: string;
}

export interface EventStats {
  form: { views: number; visitors: number };
  registrations: {
    total: number;
    with_account: number;
    visitors: number;
    status: Record<EventRegistrationStatus, number>;
    payment: Record<EventPaymentStatus, number> | null;
  };
  attendance: EventAttendanceSummary | null;
  answers: { label: string; kind: EventFieldKind; total: number; options: { label: string; count: number }[] }[];
  memory: {
    views: number;
    visitors: number;
    likes: number;
    reviews: Record<EventRegistrationStatus, number>;
    team_photos: number;
    user_photos: number;
  };
  exhibitors: {
    listed: number;
    linked: number;
    visits: number;
    clicks: number;
    discounts: number;
    ranking: { id: number; name: string; visits: number; clicks: number; discounts: number }[];
  };
}

export interface EventSummaryGroup {
  name: string;
  people: { id: number; name: string; whatsapp: string; linked: boolean; answers: Record<string, unknown>; status: EventRegistrationStatus; counts: Record<string, number> }[];
  totals: Record<string, number>;
}

export interface EventSummary {
  groups: EventSummaryGroup[];
  others: { id: number; name: string; whatsapp: string; linked: boolean; answers: Record<string, unknown>; group: string; answer: string; counts: Record<string, number> }[];
  number_fields: { id: number; label: string }[];
  totals: Record<string, number>;
  people: number;
  attendance: EventAttendanceSummary | null;
}

/** Lo que el equipo escribe al agregar o corregir a alguien; `answers` va por id de campo (vacío = borrar la respuesta). */
export interface TeamPersonPayload {
  /** Cuenta de la página: el servidor toma de ahí el nombre y el WhatsApp. */
  user?: number;
  name: string;
  whatsapp: string;
  answers: Record<string, unknown>;
}

export interface FoundMember {
  id: number;
  name: string;
  whatsapp: string;
  already: boolean;
}
