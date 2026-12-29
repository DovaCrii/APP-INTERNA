"""Ajustes de `prod` para probar en ESTA máquina (encargo 36, T9 del E42). NUNCA se despliega.

Es `config.settings.prod` tal cual, con la base cambiada a la SQLite FIXTURE (no hay PostgreSQL ni psycopg aquí).
Vive fuera de `server/` para que ningún servidor lo cargue por error.
"""

import os

from config.settings.db import SQLITE_OPCIONES
from config.settings.prod import *  # noqa: F403
from config.settings.prod import LOCAL_DIR
from django.core.exceptions import ImproperlyConfigured

if os.environ.get("JEJ_PROD_LOCAL") != "1":
    raise ImproperlyConfigured("prod_local_ajustes exige JEJ_PROD_LOCAL=1 (solo pruebas)")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": LOCAL_DIR / "e2e_prod.sqlite3",  # aparte de la de e2e-gestion
        "OPTIONS": dict(SQLITE_OPCIONES),
    }
}

# rutas de la aplicación más la de 500 (solo prueba)
ROOT_URLCONF = "prod_local_urls"
