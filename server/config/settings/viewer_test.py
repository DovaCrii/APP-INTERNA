"""Pruebas de SOFOS Viewer: `pixi run test-viewer`."""

from .test import *  # noqa: F403

from ._viewer_comun import *  # noqa: F403  # isort: skip
from .base import LOCAL_DIR

# Carga web encendida con límites FIXTURE; cada prueba usa carpetas temporales propias.
CARGA_WEB = True
CARGAS_DIR = LOCAL_DIR / "sofosviewer_test" / "cargas"
CONVERSION_DIR = LOCAL_DIR / "sofosviewer_test" / "conversion"
CARGA_MAX_GB = 1  # FIXTURE
CARGA_CUOTA_PROYECTO_GB = 2  # FIXTURE
CARGA_ABIERTAS_MAX = 2  # FIXTURE
CARGA_VENCE_H = 72  # FIXTURE
CONVERSION_NUBES = True  # FIXTURE
CONVERSION_MAX_PUNTOS = 1_000_000  # FIXTURE
IFC_TOLERANCIA_LINEAL_M = 0.001  # FIXTURE
IFC_TOLERANCIA_ANGULAR_RAD = 0.35  # FIXTURE
IFC_FUENTE_TOLERANCIAS = "FIXTURE"
IFC_ELEMENTOS_POR_BLOQUE = 100  # FIXTURE
