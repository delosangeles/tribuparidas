from django.db import migrations


def create_flag(apps, schema_editor):
    FeatureFlag = apps.get_model("core", "FeatureFlag")
    FeatureFlag.objects.get_or_create(
        key="informacion_module",
        defaults={"label": "Información de interés (empleo, alquileres, colegios...)", "activate_at": None, "is_forced_active": False},
    )


def remove_flag(apps, schema_editor):
    apps.get_model("core", "FeatureFlag").objects.filter(key="informacion_module").delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0012_seed_prestamos_module_flag")]
    operations = [migrations.RunPython(create_flag, remove_flag)]
