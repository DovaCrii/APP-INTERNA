"""Referencia opaca `R-` de una incidencia para el Mandante (ADR 0042 §1; encargo 33).

HMAC-SHA-256 con `CLAVE_SEUDONIMO` sobre «jej.ref-mandante/1 + proyecto + número», 10 hexadecimales en minúscula.
Sin clave no hay referencia (falla cerrado; nunca se usa `SECRET_KEY`). Dos incidencias del mismo proyecto con la
misma referencia quedan fuera de la vista del Mandante y el hecho se registra, sin título ni textos.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
from collections import Counter

from django.conf import settings

from seguimiento.models import Incidencia

logger = logging.getLogger(__name__)

PREFIJO = "R-"
LARGO = 10


def disponible() -> bool:
    return bool(settings.CLAVE_SEUDONIMO)


def calcular(project_pk: int, numero: int) -> str | None:
    """Referencia de la incidencia `numero` del proyecto; None sin clave. No comprueba colisiones."""
    if not disponible():
        return None
    mensaje = f"jej.ref-mandante/1\n{project_pk}\n{numero}".encode()
    marca = hmac.new(settings.CLAVE_SEUDONIMO.encode(), mensaje, hashlib.sha256).hexdigest()
    return PREFIJO + marca[:LARGO]


def mapa(project) -> dict[int, str]:
    """{número: referencia} de TODAS las incidencias del proyecto, sin las que colisionan."""
    if not disponible():
        return {}
    numeros = Incidencia.objects.filter(project=project).values_list("numero", flat=True)
    refs = {n: calcular(project.pk, n) for n in numeros}
    repetidas = {r for r, veces in Counter(refs.values()).items() if veces > 1}
    for ref in sorted(repetidas):
        logger.error(
            "Referencia del Mandante repetida en el proyecto %s: %s (se omite)", project.pk, ref
        )
    return {n: r for n, r in refs.items() if r not in repetidas}


def de(incidencia) -> str | None:
    """Referencia utilizable de `incidencia`: None sin clave o si colisiona."""
    return mapa(incidencia.project).get(incidencia.numero)
