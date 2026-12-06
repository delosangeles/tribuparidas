from django.db import migrations


def create_flag(apps, schema_editor):
    FeatureFlag = apps.get_model("core", "FeatureFlag")
    FeatureFlag.objects.get_or_create(
        key="directorio_module",
        defaults={"label": "Directorio de contactos (domiciliarios, alquiler de sillas...)", "activate_at": None, "is_forced_active": False},
    )


def remove_flag(apps, schema_editor):
    apps.get_model("core", "FeatureFlag").objects.filter(key="directorio_module").delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0013_seed_informacion_module_flag")]
    operations = [migrations.RunPython(create_flag, remove_flag)]
