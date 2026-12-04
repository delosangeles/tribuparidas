/** Tipos del módulo de Eventos (admin): eventos, formulario de inscripción e inscripciones. */

export type EventKind = "festival" | "taller" | "otro";

export type EventFieldKind =
  | "yes_no" | "choice" | "multi" | "number" | "text" | "textarea" | "date" | "file"
  // Opciones tomadas del sistema:
  | "my_business" | "business" | "category";

export interface SystemChoice {
  id: number;
  name: string;
}

export type WhatsappTemplateKey = "received" | "approved" | "missing_proof" | "rejected";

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
}

export type AdminEventPayload = Partial<
  Pick<
    AdminEvent,
    | "name" | "kind" | "short_label" | "starts_on" | "ends_on" | "location" | "description"
    | "registration_open" | "has_fee" | "fee_amount" | "payment_info" | "whatsapp_templates"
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
