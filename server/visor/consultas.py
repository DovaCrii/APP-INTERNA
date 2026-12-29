"""Lecturas de Archivos 3D para Inicio (encargo 42b). Solo lee; dos consultas, sin importar cuántas filas haya."""

from __future__ import annotations

from core import formato
from django.db.models import OuterRef, Subquery
from django.urls import reverse

from visor.models import ArchivoVisor, PaqueteVisor

#: El mismo rótulo que muestra la cabecera del visor.
TIPOS = {"NUBE": "Nube", "IFC": "Modelo"}


def publicados_recientemente(ids_proyecto: list[int], limite: int) -> list[dict]:
    """Archivos con una versión sin retirar, del publicado más nuevo al más antiguo.

    Quien llama entrega solo los proyectos cuyo rol tiene `visor.ver`.
    """
    if not ids_proyecto:
        return []
    vigente = (
        PaqueteVisor.objects.filter(archivo=OuterRef("pk"))
        .exclude(estado=PaqueteVisor.RETIRADO)
        .order_by("-version")
    )
    archivos = list(
        ArchivoVisor.objects.filter(project_id__in=ids_proyecto)
        .annotate(
            paquete_id=Subquery(vigente.values("pk")[:1]),
            publicado=Subquery(vigente.values("fecha")[:1]),
        )
        .filter(paquete_id__isnull=False)
        .select_related("project")
        .order_by("-publicado", "-pk")[:limite]
    )
    paquetes = PaqueteVisor.objects.in_bulk([a.paquete_id for a in archivos])
    filas = []
    for a in archivos:
        p = paquetes[a.paquete_id]
        filas.append(
            {
                "nombre": a.nombre,
                "proyecto": a.project.codigo,
                "tipo": f"{TIPOS[a.tipo]} {p.manifiesto['origen']['formato']}",
                "version": p.version,
                "publicado": formato.fecha_hora_cl(p.fecha),
                "fixture": p.manifiesto["es_fixture"],
                "danado": p.estado == PaqueteVisor.DANADO,
                "url": reverse("visor:abrir", args=[a.project.codigo, a.pk]),
            }
        )
    return filas
