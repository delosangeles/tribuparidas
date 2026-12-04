"""Borra de la analítica los enlaces privados de inscripción que se hayan guardado."""

from django.db import migrations


def scrub(apps, schema_editor):
    from apps.core.serializers import strip_private_params

    PageView = apps.get_model("core", "PageView")
    for view in PageView.objects.filter(path__startswith="/eventos/", path__contains="token="):
        view.path = strip_private_params(view.path)
        view.save(update_fields=["path"])


class Migration(migrations.Migration):
    dependencies = [("events", "0005_me_gusta_y_visibilidad"), ("core", "0010_seed_events_module_flag")]
    operations = [migrations.RunPython(scrub, migrations.RunPython.noop)]
