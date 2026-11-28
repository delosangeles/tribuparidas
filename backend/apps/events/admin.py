from django.contrib import admin

from .models import Event, EventParticipant


class EventParticipantInline(admin.TabularInline):
    model = EventParticipant
    extra = 0
    autocomplete_fields = ["business"]
    raw_id_fields = ["user"]


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["name", "kind", "short_label", "starts_on", "ends_on"]
    inlines = [EventParticipantInline]


@admin.register(EventParticipant)
class EventParticipantAdmin(admin.ModelAdmin):
    list_display = ["brand_name", "responsible_name", "phone", "event", "business", "user"]
    list_filter = ["event", "kind"]
    search_fields = ["brand_name", "responsible_name", "phone"]
    raw_id_fields = ["business", "user"]
