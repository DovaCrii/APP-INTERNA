"""SOFOS Viewer local con datos FIXTURE (`scripts/viewer_fx.py`).

Son los ajustes de desarrollo del viewer con base, almacén y paquetes propios, que el script borra en cada
arranque: nunca toca los de `config.settings.viewer`. El segundo factor es obligatorio; solo para esta
demostración se puede apagar con `JEJ_FX_SIN_FACTOR=1` (pedido del usuario el 2026-12-30, a retomar).
"""

import os

from django.core.exceptions import ImproperlyConfigured

from .viewer import *  # noqa: F403
from .viewer import DATABASES, LOCAL_DIR

if DATABASES["default"]["ENGINE"] != "django.db.backends.sqlite3":
    raise ImproperlyConfigured("viewer_fx solo usa SQLite propio, nunca una base compartida")

FX_DIR = LOCAL_DIR / "sofosviewer_fx"
ALMACEN_DIR = FX_DIR / "almacen"
PAQUETES_DIR = FX_DIR / "paquetes"
FX_DIR.mkdir(parents=True, exist_ok=True)
DATABASES["default"]["NAME"] = FX_DIR / "db.sqlite3"

# Carga web de demostración (ADR 0055): carpetas propias y límites FIXTURE.
CARGA_WEB = True
CARGAS_DIR = FX_DIR / "cargas"
CONVERSION_DIR = FX_DIR / "conversion"
CARGA_MAX_GB = 1  # FIXTURE
CARGA_CUOTA_PROYECTO_GB = 2  # FIXTURE
CARGA_ABIERTAS_MAX = 2  # FIXTURE
CARGA_VENCE_H = 72  # FIXTURE
CONVERSION_NUBES = os.environ.get("JEJ_FX_SIN_NUBES") != "1"  # FIXTURE
CONVERSION_MAX_PUNTOS = 20_000_000  # FIXTURE
IFC_TOLERANCIA_LINEAL_M = 0.001  # FIXTURE
IFC_TOLERANCIA_ANGULAR_RAD = 0.35  # FIXTURE
IFC_FUENTE_TOLERANCIAS = "FIXTURE"
IFC_ELEMENTOS_POR_BLOQUE = 100  # FIXTURE
SEGUNDO_FACTOR_OBLIGATORIO = os.environ.get("JEJ_FX_SIN_FACTOR") != "1"
