"""Despliegues anteriores al registro automático, tomados de docs/HISTORIAL.md. Las horas (UTC) son las de los
respaldos previos a cada despliegue, así que son aproximadas; antes del 3 de noviembre no hay registro."""

import datetime

from django.db import migrations

UTC = datetime.timezone.utc

# (fecha y hora UTC, partes, commit, resumen)
HISTORY = [
    ((2026, 11, 3, 23, 10), ("backend", "frontend"), "6e8b9b4", "Portal: registro en dos pasos y beneficios registrados pasados a Beneficio Tribu"),
    ((2026, 11, 18, 2, 30), ("backend", "frontend"), "f2dd294", "Alimentación complementaria: recetarios PDF y categoría Familia / adultos"),
    ((2026, 11, 28, 4, 0), ("backend", "frontend"), "063b814", "Portal y panel: logo, contraseña por WhatsApp, gestión de beneficios y base de eventos"),
    ((2026, 12, 4, 2, 55), ("backend", "frontend"), "62635c0", "Eventos: inscripciones con formulario personalizable, banner de noticias y madrinas por evento"),
    ((2026, 12, 4, 12, 38), ("backend", "frontend"), "752ddd7", "Eventos: Recuerdos y estadísticas; ver contraseña y campos opcionales"),
    ((2026, 12, 5, 14, 7), ("backend", "frontend"), "a0225e5", "Módulo de Tesorería"),
    ((2026, 12, 5, 15, 1), ("backend", "frontend"), "3d1002d", "Módulo de Préstamos"),
    ((2026, 12, 5, 15, 14), ("frontend",), "5d78684", "Recetarios: el visor vuelve a mostrar el PDF"),
    ((2026, 12, 5, 16, 0), ("backend", "frontend"), "dff502c", "Festejos en calendario (mes y año) y fusión de cuentas repetidas"),
    ((2026, 12, 6, 12, 40), ("backend", "frontend"), "aeecdc7", "Módulo Información de interés"),
    ((2026, 12, 6, 12, 57), ("frontend",), "c8d3f0b", "Menú del panel admin agrupado por categorías"),
]


def seed(apps, schema_editor):
    Deployment = apps.get_model("core", "Deployment")
    if Deployment.objects.exists():  # ya hay registro: no se mezcla con lo cargado a mano
        return
    for moment, parts, commit, summary in HISTORY:
        for part in parts:
            Deployment.objects.create(deployed_at=datetime.datetime(*moment, tzinfo=UTC), part=part, commit=commit, summary=summary, backfilled=True)


class Migration(migrations.Migration):
    dependencies = [("core", "0015_estadisticas_por_modulo")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
