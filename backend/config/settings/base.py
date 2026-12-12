"""Configuración base de Django compartida por dev y prod.

Ningún secreto vive en este archivo: todo llega por variables de entorno
(ver .env.example en la raíz del proyecto y en backend/).
"""
from datetime import timedelta
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def env(name, default=None):
    return os.environ.get(name, default)


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "insecure-dev-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Terceros
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    # Apps propias
    "apps.core",
    "apps.users",
    "apps.categories",
    "apps.businesses",
    "apps.questions",
    "apps.reviews",
    "apps.news",
    "apps.blog",
    "apps.festejos",
    "apps.access",
    "apps.portal",
    "apps.alimentacion",
    "apps.events",
    "apps.tesoreria",
    "apps.prestamos",
    "apps.informacion",
    "apps.directorio",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "tribuparidas"),
        "USER": env("POSTGRES_USER", "tribuparidas"),
        "PASSWORD": env("POSTGRES_PASSWORD", ""),
        "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "5432"),
    }
}

AUTH_USER_MODEL = "users.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "es-co"
TIME_ZONE = "America/Bogota"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Hasta esta fecha, Información de interés y el Directorio de contactos se pueden LEER sin sesión
# (apps/core/public_window.py). Después vuelven a ser solo para usuarias aprobadas. Vacío = siempre privados.
MODULES_PUBLIC_UNTIL = env("MODULES_PUBLIC_UNTIL", "2026-12-14T00:00:00-05:00")

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Archivos que nunca se sirven por /media (comprobantes de tesorería): solo salen
# por la API con permiso. Hay que incluir esta carpeta en los respaldos.
PRIVATE_MEDIA_ROOT = Path(env("PRIVATE_MEDIA_ROOT", BASE_DIR / "private"))

# Preparado para migrar a almacenamiento externo (S3/Cloudinary) sin tocar el
# resto del código: bastaría con instalar django-storages y descomentar/ajustar
# DEFAULT_FILE_STORAGE (o STORAGES["default"] en Django 5) aquí.
# STORAGES = {"default": {"BACKEND": "storages.backends.s3boto3.S3Boto3Storage"}}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- CORS ----
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:3000")
CORS_ALLOW_CREDENTIALS = False

# ---- Django REST Framework ----
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "apps.portal.authentication.PortalAwareJWTAuthentication",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "portal_redeem": "30/min",
        "card_issue": "30/min",
        "card_visit": "60/min",
        "portal_register": "10/hour",
        "event_register": "20/hour",
        "event_edit": "60/hour",
        "event_memory": "20/hour",
        "loan_payment": "20/hour",
        "info_post": "10/hour",
        "directory_post": "15/hour",
        "usage_event": "200/hour",
    },
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardResultsPagination",
    "PAGE_SIZE": 12,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Tribu Paridas API",
    "DESCRIPTION": "API REST del directorio de emprendimientos Tribu Paridas.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# ---- Límites de subida de imágenes (usados por apps.core.validators) ----
MAX_IMAGE_UPLOAD_SIZE_MB = 5
MAX_PDF_UPLOAD_SIZE_MB = 10  # nginx: client_max_body_size 10M
ALLOWED_IMAGE_CONTENT_TYPES = ["image/jpeg", "image/png", "image/webp"]

FRONTEND_URL = env("FRONTEND_URL", "http://localhost:3000")
