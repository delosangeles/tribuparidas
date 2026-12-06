from django.db import migrations

CATEGORIES = [
    ("Domicilios y mensajería", "domicilios-y-mensajeria"),
    ("Transporte y motocarros", "transporte-y-motocarros"),
    ("Alquiler de sillas y mesas", "alquiler-de-sillas-y-mesas"),
    ("Fiestas y decoración", "fiestas-y-decoracion"),
    ("Comida y repostería", "comida-y-reposteria"),
    ("Fotografía y video", "fotografia-y-video"),
    ("Cuidado de niños", "cuidado-de-ninos"),
    ("Salud y bienestar", "salud-y-bienestar"),
    ("Hogar y reparaciones", "hogar-y-reparaciones"),
    ("Otros", "otros"),
]


def seed(apps, schema_editor):
    ContactCategory = apps.get_model("directorio", "ContactCategory")
    for order, (name, slug) in enumerate(CATEGORIES):
        ContactCategory.objects.get_or_create(slug=slug, defaults={"name": name, "order": order})


class Migration(migrations.Migration):
    dependencies = [("directorio", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
