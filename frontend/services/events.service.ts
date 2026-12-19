import type {
  AdminEvent,
  AdminEventMemory,
  AdminEventPhoto,
  EventMemoriesList,
  EventStats,
  EventSummary,
  TeamPersonPayload,
  FoundMember,
  EventMemoriesPage,
  AdminEventPayload,
  EventField,
  EventFieldPayload,
  EventRegistration,
  Paginated,
  PublicEventPage,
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
  stats(id: number) {
    return useApi().get<EventStats>(`/admin/events/${id}/stats/`);
  },

  summary(id: number, params: { group_by?: number; filter_field?: number; filter_values?: string[]; only_approved?: boolean }) {
    // Las opciones van repetidas (filter_values=a&filter_values=b): una opción puede llevar comas.
    const query = new URLSearchParams();
    if (params.group_by) query.set("group_by", String(params.group_by));
    if (params.filter_field) query.set("filter_field", String(params.filter_field));
    for (const value of params.filter_values ?? []) query.append("filter_values", value);
    if (params.only_approved) query.set("only_approved", "1");
    return useApi().get<EventSummary>(`/admin/events/${id}/summary/`, { params: query });
  },

  findMembers(id: number, q: string) {
    return useApi().get<FoundMember[]>(`/admin/events/${id}/find-members/`, { params: { q } });
  },
  addPerson(id: number, payload: TeamPersonPayload) {
    return useApi().post<{ id: number }>(`/admin/events/${id}/add-person/`, payload);
  },
  editPerson(registrationId: number, payload: TeamPersonPayload) {
    return useApi().post<{ id: number }>(`/admin/event-registrations/${registrationId}/edit-person/`, payload);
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
    review(id: number, action: "approve" | "reject" | "verify-payment" | "reject-payment", body?: { treasury: { account: number; amount: number } }) {
      return useApi().post<EventRegistration>(`/admin/event-registrations/${id}/${action}/`, body);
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

const multipart = { headers: { "Content-Type": "multipart/form-data" } };

/** «Recuerdos»: lectura pública y envío de usuarias con sesión. */
export const eventMemoriesService = {
  list() {
    return useApi().get<EventMemoriesList>("/events/memories/");
  },
  get(slug: string) {
    return useApi().get<EventMemoriesPage>(`/events/${slug}/memories/`);
  },
  like(slug: string, liked: boolean) {
    const url = `/events/${slug}/like/`;
    return liked ? useApi().post<{ likes_count: number; liked: boolean }>(url) : useApi().delete<{ likes_count: number; liked: boolean }>(url);
  },
  send(slug: string, data: FormData) {
    return useApi().post<{ detail: string }>(`/events/${slug}/memories/`, data, multipart);
  },
};

/** Panel: galería del equipo y moderación de recuerdos. */
export const eventGalleryService = {
  photos(eventId: number) {
    return useApi().get<AdminEventPhoto[]>("/admin/event-photos/", { params: { event: eventId } });
  },
  // Una foto por petición: el servidor limita el tamaño de cada envío.
  upload(eventId: number, image: File) {
    const data = new FormData();
    data.append("event", String(eventId));
    data.append("image", image);
    return useApi().post<AdminEventPhoto>("/admin/event-photos/", data, multipart);
  },
  caption(id: number, caption: string) {
    return useApi().patch<AdminEventPhoto>(`/admin/event-photos/${id}/`, { caption });
  },
  removePhoto(id: number) {
    return useApi().delete(`/admin/event-photos/${id}/`);
  },
  memories(eventId: number, page = 1) {
    return useApi().get<Paginated<AdminEventMemory>>("/admin/event-memories/", { params: { event: eventId, page } });
  },
  review(id: number, action: "approve" | "reject") {
    return useApi().post<AdminEventMemory>(`/admin/event-memories/${id}/${action}/`);
  },
  removeMemory(id: number) {
    return useApi().delete(`/admin/event-memories/${id}/`);
  },
};
