"""Ajustes base (encargo 1). SQLite con WAL como en el spike S1."""

import os
from pathlib import Path

from .db import construir_databases

BASE_DIR = Path(__file__).resolve().parents[2]
LOCAL_DIR = BASE_DIR / ".local"


def _secret_key() -> str:
    if os.environ.get("JEJ_SECRET_KEY"):
        return os.environ["JEJ_SECRET_KEY"]
    LOCAL_DIR.mkdir(exist_ok=True)
    ruta = LOCAL_DIR / "secret_key"
    if not ruta.exists():
        import secrets

        ruta.write_text(secrets.token_urlsafe(64), encoding="utf-8")
    return ruta.read_text(encoding="utf-8").strip()


DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "testserver"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_tasks_db",
    "core",
    "accounts",
    "projects",
    "design",
    "registro",
    "seguimiento",
    "jej_worker",
]
AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"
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
            ]
        },
    }
]

# SQLite por defecto; PostgreSQL con pool por entorno (config/settings/db.py).
DATABASES = construir_databases(os.environ, LOCAL_DIR)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_TZ = True
STATIC_URL = "static/"

TASKS = {"default": {"BACKEND": "django_tasks_db.DatabaseBackend"}}

# --- Autenticación y bloqueo (portado en concepto de AeroBim: AXES_FAILURE_LIMIT=5, COOLOFF 15 min).
AUTHENTICATION_BACKENDS = ["accounts.backends.BackendConBloqueo"]
LOGIN_MAX_FALLOS = int(
    os.environ.get("JEJ_LOGIN_MAX_FALLOS", "5")
)  # decisión del usuario 2026-12-10
LOGIN_BLOQUEO_SEGUNDOS = int(os.environ.get("JEJ_LOGIN_BLOQUEO_SEGUNDOS", "900"))  # AeroBim: 15 min

# --- Registro de documentos (Entregable -> Revision). Archivos fuera del repositorio.
ALMACEN_DIR = Path(os.environ.get("JEJ_ALMACEN_DIR") or (LOCAL_DIR / "almacen"))
# Tope por archivo: el de AeroBim (storage.TAMANO_MAXIMO_BYTES, 200 MiB). Política de tamaño, no valor de ingeniería.
REGISTRO_TAMANO_MAX_BYTES = int(
    os.environ.get("JEJ_REGISTRO_TAMANO_MAX_BYTES", str(200 * 1024 * 1024))
)
