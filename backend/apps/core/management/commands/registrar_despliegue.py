import sys

from django.core.management.base import BaseCommand

from apps.core.models import Deployment


class Command(BaseCommand):
    """Anota un despliegue (lo llaman los scripts deploy-backend.sh y deploy-frontend.sh).

        manage.py registrar_despliegue --parte backend --commit a0225e5 --resumen "Módulo de Tesorería"
    """

    help = "Registra un despliegue para el control de los reportes mensuales."

    def add_arguments(self, parser):
        parser.add_argument("--parte", choices=[c[0] for c in Deployment.Part.choices], required=True)
        parser.add_argument("--commit", default="")
        # «-» lee el resumen de la entrada estándar: así los scripts no pelean con las comillas.
        parser.add_argument("--resumen", required=True, help="Qué cambió; «-» lo lee de la entrada estándar.")

    def handle(self, *args, parte, commit, resumen, **options):
        if resumen == "-":
            resumen = sys.stdin.read()
        item = Deployment.objects.create(part=parte, commit=commit[:40], summary=resumen.strip()[:200])
        self.stdout.write(f"Despliegue registrado: {item.get_part_display()} · {item.commit[:12]} · {item.summary}")
