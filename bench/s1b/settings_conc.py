"""Ajustes Django para la prueba de concurrencia de los servicios de design (spike S1b).

Reutiliza config.settings.base (el de producción local) y solo cambia la BD y el backend de tareas.
S1B_CONC = sqlite_immediate (como config.settings.base) | sqlite_deferred (control negativo,
sin transaction_mode IMMEDIATE) | pg (PostgreSQL local de pg.py).
"""

import os
from pathlib import Path

from config.settings.base import *  # noqa: F403

SECRET_KEY = "spike-s1b-no-es-secreto"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
TASKS = {"default": {"BACKEND": "django.tasks.backends.immediate.ImmediateBackend"}}

_DATOS = Path(__file__).resolve().parent / ".datos" / "conc"
_MOTOR = os.environ.get("S1B_CONC", "sqlite_immediate")
_DATOS.mkdir(parents=True, exist_ok=True)

if _MOTOR == "pg":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": "s1b_conc",
            "USER": "s1b",
            "HOST": "127.0.0.1",
            "PORT": "54329",
        }
    }
else:
    _opciones = {
        "timeout": 5,
        "init_command": "PRAGMA journal_mode=WAL;PRAGMA synchronous=NORMAL;PRAGMA busy_timeout=5000;",
    }
    if _MOTOR == "sqlite_immediate":
        _opciones["transaction_mode"] = "IMMEDIATE"
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(_DATOS / f"{_MOTOR}.sqlite3"),
            "OPTIONS": _opciones,
        }
    }
