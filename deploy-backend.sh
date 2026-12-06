#!/bin/bash
# Despliega la última versión de main del backend en producción.
# Copia de referencia versionada en el repo; el que realmente se ejecuta
# vive en el servidor en /opt/tribuparidas/deploy-backend.sh.
#
# Uso (conectado por SSH al servidor): sudo /opt/tribuparidas/deploy-backend.sh
set -e
cd /opt/tribuparidas/repo

echo "==> Descargando últimos cambios de GitHub..."
sudo -u tribuparidas git pull origin main

echo "==> Instalando dependencias de Python..."
sudo -u tribuparidas backend/venv/bin/pip install -q -r backend/requirements.txt

echo "==> Migraciones y estáticos..."
cd backend
sudo -u tribuparidas bash -c 'set -a; source .env; set +a; venv/bin/python manage.py migrate --noinput'
sudo -u tribuparidas bash -c 'set -a; source .env; set +a; venv/bin/python manage.py collectstatic --noinput'
chmod -R o+rX staticfiles media

echo "==> Registrando el despliegue (control de los reportes mensuales)..."
COMMIT=$(sudo -u tribuparidas git -C /opt/tribuparidas/repo rev-parse --short HEAD)
# El resumen es el último cambio que no sea solo de historial; entra por la entrada estándar para no pelear con comillas.
sudo -u tribuparidas git -C /opt/tribuparidas/repo log --pretty=%s -n 20 | grep -v '^Historial' | head -1 | tr -d '\r\n'   | sudo -u tribuparidas bash -c "set -a; source .env; set +a; venv/bin/python manage.py registrar_despliegue --parte backend --commit $COMMIT --resumen -"   || echo "Aviso: no se pudo registrar el despliegue (el servicio se reinicia igual)."

echo "==> Reiniciando el servicio..."
systemctl restart tribuparidas-backend
sleep 1
systemctl is-active --quiet tribuparidas-backend && echo "OK: backend activo" || echo "ERROR: el backend no arrancó, revisa: journalctl -u tribuparidas-backend -n 50"
