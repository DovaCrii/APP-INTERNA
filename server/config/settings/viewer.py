"""SOFOS Viewer en desarrollo local (ADR 0054). Base y almacén propios: no usa los de la plataforma."""

from .local import *  # noqa: F403
from .local import DATABASES, LOCAL_DIR

from ._viewer_comun import *  # noqa: F403  # isort: skip

SIEMBRA_FX = False  # las siembras FIXTURE son de módulos que aquí no existen
_PROPIA = LOCAL_DIR / "sofosviewer"
ALMACEN_DIR = _PROPIA / "almacen"
PAQUETES_DIR = _PROPIA / "paquetes"
if DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3":
    _PROPIA.mkdir(parents=True, exist_ok=True)
    DATABASES["default"]["NAME"] = _PROPIA / "db.sqlite3"
