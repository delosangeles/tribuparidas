from django.db import migrations

CATEGORIES = [
    ("Ofertas de trabajo", "ofertas-de-trabajo", "Vacantes y trabajos para mamás de la tribu."),
    ("Inmuebles en alquiler", "inmuebles-en-alquiler", "Apartamentos, casas y locales para arrendar."),
    ("Colegios y jardines", "colegios-y-jardines", "Escuelas, jardines y programas educativos."),
    ("TV y contenido para niños", "tv-y-contenido-para-ninos", "Programas y canales recomendados para los peques."),
    ("Otros", "otros", "Lo demás que le puede servir a la tribu."),
]


def seed(apps, schema_editor):
    InfoCategory = apps.get_model("informacion", "InfoCategory")
    for order, (name, slug, description) in enumerate(CATEGORIES):
        InfoCategory.objects.get_or_create(slug=slug, defaults={"name": name, "description": description, "order": order})


class Migration(migrations.Migration):
    dependencies = [("informacion", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
