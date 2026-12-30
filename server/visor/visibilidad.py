"""Quién ve cada versión de Archivos 3D: la única regla (ADR 0054).

La usan la lista, la página, los datos, la miniatura e Inicio. En la plataforma (`VISOR_EMISIONES` apagado) se ve
todo lo no retirado. En SOFOS Viewer, quien tiene `visor.publicar` ve todo lo de su proyecto; los demás, solo las
versiones emitidas a su membresía y en revisión. Quien llama ya comprobó `visor.ver`.
"""

from __future__ import annotations

from accounts import roles
from django.conf import settings
from django.db.models import Q, QuerySet

from visor.models import Destinatario, PaqueteVisor


def restringe(rol: str) -> bool:
    """¿Este rol solo ve lo que le emitieron?"""
    return settings.VISOR_EMISIONES and not roles.puede(rol, "visor.publicar")


def visibles(paquetes: QuerySet, membresias) -> QuerySet:
    """De `paquetes`, los que ven esas membresías (de una misma persona). Solo las lee si hay emisiones."""
    paquetes = paquetes.exclude(estado=PaqueteVisor.RETIRADO)
    if not settings.VISOR_EMISIONES:
        return paquetes
    membresias = list(membresias)
    publica = [m.project_id for m in membresias if not restringe(m.rol)]
    emitidos = Destinatario.objects.filter(
        membresia__in=[m.pk for m in membresias], emision__cerrada_en__isnull=True
    ).values("emision__paquete_id")
    return paquetes.filter(Q(archivo__project_id__in=publica) | Q(pk__in=emitidos))


def ve(membresia, paquete: PaqueteVisor) -> bool:
    if not restringe(membresia.rol):
        return paquete.estado != PaqueteVisor.RETIRADO
    return visibles(PaqueteVisor.objects.filter(pk=paquete.pk), [membresia]).exists()
