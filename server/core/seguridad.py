"""Registro de eventos de seguridad (E41 T1): una línea JSON por evento en el logger `jej.seguridad`.

Nunca se registra lo tecleado (usuario, clave), cookies, cuerpos, rutas completas ni IP (la IP la aporta el
access log del despliegue). Una falla al registrar no interrumpe la solicitud.
"""

from __future__ import annotations

import json
import logging

from django.utils import timezone
from projects.models import Project

logger = logging.getLogger("jej.seguridad")

INGRESO_OK = "INGRESO_OK"
INGRESO_FALLIDO = "INGRESO_FALLIDO"
INGRESO_BLOQUEADO = "INGRESO_BLOQUEADO"
SESION_CERRADA = "SESION_CERRADA"
ACCESO_DENEGADO = "ACCESO_DENEGADO"


def _proyecto_de_la_ruta(request) -> int | None:
    ruta = getattr(request, "resolver_match", None)
    codigo = ruta.kwargs.get("codigo") if ruta else None
    if not codigo:
        return None
    return Project.objects.filter(codigo=codigo).values_list("pk", flat=True).first()


def registrar(evento: str, request=None, *, usuario=None, estado: int | None = None) -> None:
    try:
        if usuario is None:
            usuario = getattr(request, "user", None)
        ruta = getattr(request, "resolver_match", None)
        datos = {
            "hora": timezone.now().isoformat(),
            "evento": evento,
            "usuario": usuario.pk if getattr(usuario, "is_authenticated", False) else None,
            "ruta": ruta.view_name if ruta else None,
            "estado": estado,
            "proyecto": _proyecto_de_la_ruta(request),
        }
        logger.info(json.dumps(datos))
    except Exception:  # noqa: BLE001 - registrar nunca impide atender la solicitud
        logging.getLogger(__name__).warning("no se pudo registrar el evento de seguridad")
