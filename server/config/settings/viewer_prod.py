"""SOFOS Viewer en producción (ADR 0054). Mismas variables que `prod.py`, en un archivo de entorno propio.

Además exige `JEJ_DISCO_RESERVA_GB`: publicar no puede dejar el disco bajo la reserva.
`JEJ_SEGUNDO_FACTOR` (opcional, `0` o `1`; ausente = `1`): con `0` no se obliga a activar el segundo factor; quien
ya lo activó lo sigue usando.
`JEJ_REGISTRO_LIBRE=1` (registro libre, apagado si falta) exige `JEJ_REGISTRO_DOMINIO`: el dominio de correo admitido.
"""

import os

from django.core.exceptions import ImproperlyConfigured

from .prod import *  # noqa: F403
from .prod import _exigir

_exigir("JEJ_DISCO_RESERVA_GB")  # `base.py` ya la leyó y validó

from ._viewer_comun import *  # noqa: E402, F403  # isort: skip

SESSION_COOKIE_NAME = "__Host-sofosviewer_sesion"
CSRF_COOKIE_NAME = "__Host-sofosviewer_csrf"

_factor = os.environ.get("JEJ_SEGUNDO_FACTOR", "1")
if _factor not in ("0", "1"):
    raise ImproperlyConfigured("JEJ_SEGUNDO_FACTOR debe ser 0 o 1.")
SEGUNDO_FACTOR_OBLIGATORIO = _factor == "1"

# en el servidor, las carpetas de la carga se declaran con ruta completa (ADR 0055)
if CARGA_WEB and not (CARGAS_DIR.is_absolute() and CONVERSION_DIR.is_absolute()):  # noqa: F405
    raise ImproperlyConfigured("JEJ_CARGAS_DIR y JEJ_CONVERSION_DIR deben ser rutas absolutas.")
