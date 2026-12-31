"""Sistema de coordenadas del proyecto y lo que cada versión declara sobre él (ADR 0056).

La declaración es de una persona: ni aquí ni en el visor se comprueba que dos archivos calcen de verdad.
"""

from __future__ import annotations

from core import audit
from django.db import transaction
from projects.models import Project

from visor.models import MENSAJE_MAX, DeclaracionSistema, PaqueteVisor
from visor.servicios import ErrorVisor, exigir_abierto, exigir_publicador

MSJ_SIN_SISTEMA = "El proyecto no tiene sistema de coordenadas fijado."
MSJ_ELIJA = "Responda si el archivo está en el sistema del proyecto."
MSJ_MOTIVO = f"Escriba el motivo (hasta {MENSAJE_MAX} caracteres)."


def anotar(paquete: PaqueteVisor, en_sistema: bool, usuario, motivo: str = "") -> None:
    """Deja la respuesta de esta versión, con su auditoría. Quien llama ya comprobó permiso y reglas."""
    antes = DeclaracionSistema.objects.filter(paquete=paquete).values_list("en_sistema", flat=True)
    antes = antes.first()
    DeclaracionSistema.objects.update_or_create(
        paquete=paquete, defaults={"en_sistema": en_sistema, "autor": usuario, "motivo": motivo}
    )
    audit.registrar(
        "SISTEMA_DECLARADO", "PaqueteVisor", paquete.pk, actor=usuario,
        proyecto=paquete.archivo.project,
        antes={"en_sistema": antes},
        despues={"en_sistema": en_sistema, "version": paquete.version, "motivo": motivo},
    )  # fmt: skip


@transaction.atomic
def corregir(paquete: PaqueteVisor, usuario, en_sistema: bool | None, motivo: str) -> None:
    """Declarar o corregir desde Detalle: quien publica, en proyecto abierto y con motivo."""
    project = paquete.archivo.project
    exigir_publicador(usuario, project)
    exigir_abierto(project)
    # mismo bloqueo que ordena publicar y cambiar el sistema
    project = Project.objects.select_for_update(no_key=True).get(pk=project.pk)
    paquete = PaqueteVisor.objects.select_related("archivo__project").get(pk=paquete.pk)
    if paquete.estado == PaqueteVisor.RETIRADO:
        raise ErrorVisor("Esa versión está retirada.")
    if not project.sistema_nombre:
        raise ErrorVisor(MSJ_SIN_SISTEMA)
    if en_sistema is None:
        raise ErrorVisor(MSJ_ELIJA)
    motivo = motivo.strip()
    if not motivo or len(motivo) > MENSAJE_MAX or "\x00" in motivo:
        raise ErrorVisor(MSJ_MOTIVO)
    anotar(paquete, en_sistema, usuario, motivo)
