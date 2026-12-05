from django.db import migrations


def create_flag(apps, schema_editor):
    FeatureFlag = apps.get_model("core", "FeatureFlag")
    FeatureFlag.objects.get_or_create(
        key="prestamos_module",
        defaults={"label": "Préstamos (autorizados y quien recibe el préstamo)", "activate_at": None, "is_forced_active": False},
    )


def remove_flag(apps, schema_editor):
    apps.get_model("core", "FeatureFlag").objects.filter(key="prestamos_module").delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0011_seed_tesoreria_module_flag")]
    operations = [migrations.RunPython(create_flag, remove_flag)]
