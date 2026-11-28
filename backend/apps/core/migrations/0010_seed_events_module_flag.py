from django.db import migrations


def create_flag(apps, schema_editor):
    FeatureFlag = apps.get_model("core", "FeatureFlag")
    FeatureFlag.objects.get_or_create(
        key="events_module",
        defaults={"label": "Módulo de Eventos (talleres y festivales)", "activate_at": None, "is_forced_active": False},
    )


def remove_flag(apps, schema_editor):
    apps.get_model("core", "FeatureFlag").objects.filter(key="events_module").delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0009_seed_alimentacion_module_flag")]
    operations = [migrations.RunPython(create_flag, remove_flag)]
