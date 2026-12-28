"""Servidor de PRUEBAS del E2E de gestión (ADR 0035, T7). NUNCA se usa para otra cosa.

Activa una ruta de inicio de sesión sin contraseña (`core.e2e`) para los usuarios FIXTURE `fx-*`. Se protege con
tres candados: este módulo solo carga con `JEJ_E2E_LOGIN=1`; fuerza DEBUG y SQLite propio (`.local/e2e.sqlite3`),
y ningún otro módulo de ajustes pone `E2E_LOGIN = True` (lo comprueba `tests/django/test_e2e_login.py`).
"""

import os

from django.core.exceptions import ImproperlyConfigured

from .local import *  # noqa: F403
from .local import DATABASES, LOCAL_DIR

if os.environ.get("JEJ_E2E_LOGIN") != "1":
    raise ImproperlyConfigured(
        "config.settings.e2e exige JEJ_E2E_LOGIN=1 (solo servidor de pruebas)"
    )
if DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3":
    raise ImproperlyConfigured("el servidor E2E solo usa SQLite propio, nunca una base compartida")

DEBUG = True
E2E_LOGIN = True
# `_e2e/login` entra sin contraseña ni código: los `fx-*` INTERNO no pueden quedar en la activación.
SEGUNDO_FACTOR_OBLIGATORIO = False
SIEMBRA_FX = True  # SQLite propio, comprobado arriba
DATABASES["default"]["NAME"] = LOCAL_DIR / "e2e.sqlite3"
