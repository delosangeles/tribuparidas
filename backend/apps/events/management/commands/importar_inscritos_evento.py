"""Carga la lista de inscritos de un evento desde un archivo de texto.

Formato: una fila por inscrito con MARCA, RESPONSABLE y CONTACTO separados
por tabulador (tal como se copia de Excel/Sheets) o por ';'. La fila de
encabezado se ignora. Es idempotente: volver a correrlo no duplica, y
reintenta el cruce de los que no se habían encontrado.

    manage.py importar_inscritos_evento lista.tsv --evento "Festival de emprendimientos" \
        --fecha 2026-11-28 --etiqueta Fest [--dry-run]
"""

import datetime

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.events.models import Event, EventParticipant
from apps.events.services import match_participant, phone_tail


class Command(BaseCommand):
    help = "Carga/actualiza los inscritos de un evento y los cruza con emprendimientos y cuentas."

    def add_arguments(self, parser):
        parser.add_argument("archivo")
        parser.add_argument("--evento", required=True, help="Nombre del evento (se crea si no existe).")
        parser.add_argument("--fecha", required=True, help="Fecha de inicio AAAA-MM-DD.")
        parser.add_argument("--fecha-fin", default=None)
        parser.add_argument("--etiqueta", default="", help="Etiqueta corta para la lista de emprendimientos.")
        parser.add_argument("--tipo", default=Event.Kind.FESTIVAL, choices=Event.Kind.values)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **opts):
        try:
            starts = datetime.date.fromisoformat(opts["fecha"])
            ends = datetime.date.fromisoformat(opts["fecha_fin"]) if opts["fecha_fin"] else None
        except ValueError as exc:
            raise CommandError(f"Fecha inválida: {exc}")
        with open(opts["archivo"], encoding="utf-8-sig") as fh:
            rows = [self._split(line) for line in fh if line.strip()]
        rows = [r for r in rows if r and normalize_header(r[0]) != "marca"]

        with transaction.atomic():
            event, created = Event.objects.get_or_create(
                name=opts["evento"], starts_on=starts,
                defaults={"ends_on": ends, "short_label": opts["etiqueta"], "kind": opts["tipo"]},
            )
            if opts["etiqueta"] and event.short_label != opts["etiqueta"]:
                event.short_label = opts["etiqueta"]
                event.save(update_fields=["short_label", "updated_at"])
            self.stdout.write(f"Evento: {event} ({'nuevo' if created else 'existente'})")

            seen, found, missing = set(), 0, []
            for brand, responsible, phone in rows:
                key = (brand.lower(), phone_tail(phone))
                if key in seen:
                    continue  # fila repetida en la lista
                seen.add(key)
                participant, _ = EventParticipant.objects.get_or_create(
                    event=event, brand_name=brand, phone=phone,
                    defaults={"responsible_name": responsible},
                )
                if participant.business_id is None or participant.user_id is None:
                    business, user = match_participant(brand, phone)
                    participant.business = participant.business or business
                    participant.user = participant.user or user
                    participant.save()
                if participant.business_id:
                    found += 1
                else:
                    missing.append(f"{brand} — {responsible} ({phone})")
                self.stdout.write(
                    f"  {'✓' if participant.business_id else '✗'} {brand} → "
                    f"{participant.business.name if participant.business else 'SIN EMPRENDIMIENTO'}"
                    f"{' · cuenta: ' + participant.user.email if participant.user else ' · sin cuenta'}"
                )
            self.stdout.write(self.style.SUCCESS(f"{len(seen)} inscritos, {found} enlazados a un emprendimiento."))
            if missing:
                self.stdout.write("Sin emprendimiento en la página:\n  " + "\n  ".join(missing))
            if opts["dry_run"]:
                transaction.set_rollback(True)
                self.stdout.write(self.style.WARNING("--dry-run: no se guardó nada."))

    @staticmethod
    def _split(line):
        parts = line.rstrip("\r\n").split("\t") if "\t" in line else line.split(";")
        parts = [p.strip() for p in parts]
        if len(parts) < 3:
            return None
        return parts[0], parts[1], parts[2]


def normalize_header(value):
    return value.strip().lower()
