"""Proyecto Django mínimo del spike S1b (copia adaptada de spikes/s1; desechable).

El motor se elige por entorno: S1B_DB=sqlite (WAL, IMMEDIATE), pg (PostgreSQL local, trust, con pool
de psycopg) o pgnopool (PostgreSQL con CONN_MAX_AGE: bajo ASGI y vistas async Django abre una conexión
por petición, así que se mide solo como contraste).
"""

import os
from pathlib import Path

DATOS = Path(__file__).resolve().parent.parent / ".datos"
SECRET_KEY = "spike-s1b-no-es-secreto"
DEBUG = False
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django_tasks_db",
    "s1b_app.s1bcore",
]
MIDDLEWARE = ["django.middleware.common.CommonMiddleware"]
ROOT_URLCONF = "s1b_app.urls"
ASGI_APPLICATION = "s1b_app.asgi.application"

_MOTOR = os.environ.get("S1B_DB", "sqlite")
if _MOTOR in ("pg", "pgnopool"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("S1B_PG_NAME", "s1b_run"),
            "USER": "s1b",  # usuario de prueba local; pg_hba con trust solo en 127.0.0.1
            "HOST": "127.0.0.1",
            "PORT": os.environ.get("S1B_PG_PORT", "54329"),
        }
    }
    if _MOTOR == "pg":
        DATABASES["default"]["OPTIONS"] = {"pool": {"min_size": 4, "max_size": 20, "timeout": 10}}
    else:
        DATABASES["default"]["CONN_MAX_AGE"] = 600
else:
    (DATOS / "run").mkdir(parents=True, exist_ok=True)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.environ.get("S1B_SQLITE", str(DATOS / "run" / "db.sqlite3")),
            "OPTIONS": {
                "transaction_mode": "IMMEDIATE",
                "timeout": 5,
                "init_command": (
                    "PRAGMA journal_mode=WAL;PRAGMA synchronous=NORMAL;PRAGMA busy_timeout=5000;"
                ),
            },
        }
    }
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TASKS = {"default": {"BACKEND": "django_tasks_db.DatabaseBackend"}}
