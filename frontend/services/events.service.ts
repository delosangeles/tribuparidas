import type {
  AdminEvent,
  AdminEventPayload,
  EventField,
  EventFieldPayload,
  EventRegistration,
  Paginated,
} from "~/types";

/** Panel admin de Eventos. El servidor vuelve a validar que sea equipo admin. */
export const eventsService = {
  list() {
    return useApi().get<AdminEvent[]>("/admin/events/");
  },
  create(payload: AdminEventPayload) {
    return useApi().post<AdminEvent>("/admin/events/", payload);
  },
  update(id: number, payload: AdminEventPayload) {
    return useApi().patch<AdminEvent>(`/admin/events/${id}/`, payload);
  },
  remove(id: number) {
    return useApi().delete(`/admin/events/${id}/`);
  },

  fields: {
    list(eventId: number) {
      return useApi().get<EventField[]>("/admin/event-fields/", { params: { event: eventId } });
    },
    create(payload: EventFieldPayload) {
      return useApi().post<EventField>("/admin/event-fields/", payload);
    },
    update(id: number, payload: Partial<EventFieldPayload>) {
      return useApi().patch<EventField>(`/admin/event-fields/${id}/`, payload);
    },
    remove(id: number) {
      return useApi().delete(`/admin/event-fields/${id}/`);
    },
    reorder(eventId: number, ids: number[]) {
      return useApi().post<EventField[]>(`/admin/events/${eventId}/fields/reorder/`, { ids });
    },
  },

  registrations: {
    list(params: Record<string, unknown> = {}) {
      return useApi().get<Paginated<EventRegistration>>("/admin/event-registrations/", { params });
    },
    update(id: number, payload: { admin_notes: string }) {
      return useApi().patch<EventRegistration>(`/admin/event-registrations/${id}/`, payload);
    },
    remove(id: number) {
      return useApi().delete(`/admin/event-registrations/${id}/`);
    },
    review(id: number, action: "approve" | "reject" | "verify-payment" | "reject-payment") {
      return useApi().post<EventRegistration>(`/admin/event-registrations/${id}/${action}/`);
    },
  },
};

/** Formulario público: usuarias y visitantes. */
export const eventRegistrationService = {
  form(slug: string) {
    return useApi().get<PublicEventPage>(`/events/${slug}/registration/`);
  },
  byToken(token: string) {
    return useApi().get<PublicEventPage>(`/events/registrations/${encodeURIComponent(token)}/`);
  },
  create(slug: string, data: FormData) {
    return useApi().post<PublicEventPage>(`/events/${slug}/registration/`, data, { headers: { "Content-Type": "multipart/form-data" } });
  },
  update(token: string, data: FormData) {
    return useApi().patch<PublicEventPage>(`/events/registrations/${encodeURIComponent(token)}/`, data, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  },
};
