from django.db import migrations


def create_flag(apps, schema_editor):
    FeatureFlag = apps.get_model("core", "FeatureFlag")
    FeatureFlag.objects.get_or_create(
        key="tesoreria_module",
        defaults={"label": "Tesorería de la tribu (solo personas autorizadas)", "activate_at": None, "is_forced_active": False},
    )


def remove_flag(apps, schema_editor):
    apps.get_model("core", "FeatureFlag").objects.filter(key="tesoreria_module").delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0010_seed_events_module_flag")]
    operations = [migrations.RunPython(create_flag, remove_flag)]
