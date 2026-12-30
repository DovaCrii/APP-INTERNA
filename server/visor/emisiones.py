"""Emitir versiones a revisores (ADR 0054): Por emitir → En revisión ⇄ Cerrada. Retirar está en `publicacion`.

Quien revisa responde con `responder`.

Hay a lo más una versión en revisión por archivo: con una posterior ya emitida y no retirada, la anterior no
se emite ni se reabre. El paquete no cambia. Lo demás lo hace quien tiene `visor.publicar` y todo cambio queda en auditoría.
"""

from __future__ import annotations

from accounts import roles
from accounts.models import Membership, User
from core import audit
from core.entradas import tiene_caracter_no_permitido
from django.db import transaction
from django.utils import timezone

from visor.models import (
    MENSAJE_MAX,
    ArchivoVisor,
    Destinatario,
    Emision,
    PaqueteVisor,
    Respuesta,
)
from visor.servicios import ErrorVisor, exigir_abierto, exigir_publicador

MSJ_SIN_REVISOR = "Elija al menos un revisor."
MSJ_NO_REVISOR = "Solo se puede emitir a revisores de este proyecto."
MSJ_REEMPLAZADA = "Reemplazada por la versión {version}"
MSJ_POSTERIOR = "La versión {version} es posterior y ya fue emitida. Retírela para usar esta."
MSJ_NO_RESPONDE = "No puede responder esta revisión."
MSJ_ELEGIR_RESPUESTA = "Elija una respuesta."
MSJ_SIN_OBSERVACIONES = "Escriba sus observaciones."
MSJ_COMENTARIO_LARGO = f"El comentario admite hasta {MENSAJE_MAX} caracteres de texto."


def revisores(project):
    """Membresías a las que se puede emitir: internas, activas, que ven y no publican."""
    admitidos = [
        r for r in roles.ROLES
        if roles.puede(r, "visor.ver") and not roles.puede(r, "visor.publicar")
    ]  # fmt: skip
    return (
        Membership.objects.select_related("user")
        .filter(project=project, rol__in=admitidos, user__is_active=True, user__tipo=User.INTERNO)
        .order_by("user__username")
    )


def normalizar_texto(texto: str) -> str:
    """El navegador envía los saltos como CR LF y su contador cuenta uno: se iguala antes de medir."""
    return texto.replace("\r\n", "\n").replace("\r", "\n").strip()


def _texto_admitido(texto: str) -> bool:
    return len(texto) <= MENSAJE_MAX and not tiene_caracter_no_permitido(texto.replace("\n", " "))


def _elegidos(project, membresias) -> list[Membership]:
    ids = {m.pk for m in membresias}
    if not ids:
        raise ErrorVisor(MSJ_SIN_REVISOR)
    elegidos = list(revisores(project).filter(pk__in=ids))
    if len(elegidos) != len(ids):
        raise ErrorVisor(MSJ_NO_REVISOR)
    return elegidos


def _tomar(paquete: PaqueteVisor, usuario) -> PaqueteVisor:
    """Permiso y bloqueo del archivo: dos cambios de sus versiones no se cruzan."""
    archivo = ArchivoVisor.objects.select_related("project").get(pk=paquete.archivo_id)
    exigir_publicador(usuario, archivo.project)
    ArchivoVisor.objects.select_for_update().get(pk=archivo.pk)
    actual = PaqueteVisor.objects.get(pk=paquete.pk)
    actual.archivo = archivo
    return actual


def _exigir_publicado(paquete: PaqueteVisor) -> None:
    if paquete.estado != PaqueteVisor.PUBLICADO:
        raise ErrorVisor("Solo una versión disponible admite revisión.")


def _exigir_sin_posterior(paquete: PaqueteVisor) -> None:
    """Se llama con el archivo bloqueado (`_tomar`). Cerrada o dañada, la posterior también cuenta."""
    posterior = (
        Emision.objects.filter(
            paquete__archivo_id=paquete.archivo_id, paquete__version__gt=paquete.version
        )
        .exclude(paquete__estado=PaqueteVisor.RETIRADO)
        .order_by("-paquete__version")
        .values_list("paquete__version", flat=True)
        .first()
    )
    if posterior is not None:
        raise ErrorVisor(MSJ_POSTERIOR.format(version=posterior))


def _auditar(accion, emision, usuario, project, **despues) -> None:
    audit.registrar(
        accion, "Emision", emision.pk, actor=usuario, proyecto=project,
        despues={"archivo": emision.paquete.archivo_id, "version": emision.paquete.version, **despues},
    )  # fmt: skip


def _nombres(membresias) -> list[str]:
    return sorted(m.user.username for m in membresias)


@transaction.atomic
def emitir(paquete: PaqueteVisor, usuario, membresias, mensaje: str = "") -> Emision:
    """Pone la versión en revisión y cierra las versiones anteriores que seguían abiertas."""
    paquete = _tomar(paquete, usuario)
    project = paquete.archivo.project
    exigir_abierto(project)
    _exigir_publicado(paquete)
    elegidos = _elegidos(project, membresias)
    mensaje = normalizar_texto(mensaje)
    if not _texto_admitido(mensaje):
        raise ErrorVisor(f"El mensaje admite hasta {MENSAJE_MAX} caracteres de texto.")
    if Emision.objects.filter(paquete=paquete).exists():
        raise ErrorVisor("Esa versión ya fue emitida.")
    _exigir_sin_posterior(paquete)
    emision = Emision.objects.create(paquete=paquete, autor=usuario, mensaje=mensaje)
    Destinatario.objects.bulk_create([Destinatario(emision=emision, membresia=m) for m in elegidos])
    _auditar("EMISION_CREADA", emision, usuario, project, destinatarios=_nombres(elegidos))
    anteriores = Emision.objects.select_related("paquete").filter(
        paquete__archivo_id=paquete.archivo_id,
        paquete__version__lt=paquete.version,
        cerrada_en__isnull=True,
    )
    for anterior in anteriores:
        _cerrar(anterior, usuario, project, MSJ_REEMPLAZADA.format(version=paquete.version))
    return emision


def _cerrar(emision: Emision, usuario, project, motivo: str) -> None:
    emision.cerrada_en, emision.motivo_cierre = timezone.now(), motivo
    emision.save(update_fields=["cerrada_en", "motivo_cierre"])
    _auditar("EMISION_CERRADA", emision, usuario, project, motivo=motivo)


def _emision(emision: Emision, usuario) -> Emision:
    """La emisión releída con el archivo bloqueado y el permiso comprobado."""
    paquete = _tomar(emision.paquete, usuario)
    actual = Emision.objects.get(pk=emision.pk)
    actual.paquete = paquete
    return actual


def _exigir_abierta(emision: Emision) -> None:
    if emision.cerrada_en is not None:
        raise ErrorVisor("La revisión está cerrada.")


@transaction.atomic
def compartir(emision: Emision, usuario, membresias) -> None:
    """Suma revisores a una versión en revisión."""
    emision = _emision(emision, usuario)
    project = emision.paquete.archivo.project
    exigir_abierto(project)
    _exigir_abierta(emision)
    _exigir_publicado(emision.paquete)
    ya = set(emision.destinatarios.values_list("membresia_id", flat=True))
    nuevos = [m for m in _elegidos(project, membresias) if m.pk not in ya]
    Destinatario.objects.bulk_create([Destinatario(emision=emision, membresia=m) for m in nuevos])
    if nuevos:
        _auditar(
            "DESTINATARIOS_AGREGADOS", emision, usuario, project, destinatarios=_nombres(nuevos)
        )


@transaction.atomic
def quitar_acceso(emision: Emision, usuario, membresia: Membership) -> None:
    emision = _emision(emision, usuario)
    borradas, _ = emision.destinatarios.filter(membresia=membresia).delete()
    if borradas:
        _auditar(
            "DESTINATARIO_QUITADO", emision, usuario, emision.paquete.archivo.project,
            destinatarios=[membresia.user.username],
        )  # fmt: skip


@transaction.atomic
def cerrar(emision: Emision, usuario) -> None:
    emision = _emision(emision, usuario)
    _exigir_abierta(emision)
    _cerrar(emision, usuario, emision.paquete.archivo.project, "")


@transaction.atomic
def reabrir(emision: Emision, usuario) -> None:
    emision = _emision(emision, usuario)
    exigir_abierto(emision.paquete.archivo.project)
    if emision.cerrada_en is None:
        raise ErrorVisor("La revisión ya está abierta.")
    _exigir_publicado(emision.paquete)
    _exigir_sin_posterior(emision.paquete)
    emision.cerrada_en, emision.motivo_cierre = None, ""
    emision.save(update_fields=["cerrada_en", "motivo_cierre"])
    _auditar("EMISION_REABIERTA", emision, usuario, emision.paquete.archivo.project)


@transaction.atomic
def responder(paquete: PaqueteVisor, usuario, resultado: str, texto: str = "") -> Respuesta:
    """Respuesta de un destinatario que sigue siendo revisor. Cada cambio es una fila nueva; vale la última.

    Un reenvío idéntico devuelve la vigente, sin fila ni auditoría.
    """
    archivo = ArchivoVisor.objects.select_related("project").get(pk=paquete.archivo_id)
    ArchivoVisor.objects.select_for_update().get(pk=archivo.pk)
    project = archivo.project
    exigir_abierto(project)
    # retirar y verificar bloquean el paquete, no el archivo
    PaqueteVisor.objects.select_for_update().get(pk=paquete.pk)
    emision = Emision.objects.select_related("paquete").filter(paquete_id=paquete.pk).first()
    if (
        emision is None
        or not emision.destinatarios.filter(
            membresia__in=revisores(project).filter(user=usuario)
        ).exists()
    ):
        raise ErrorVisor(MSJ_NO_RESPONDE)
    _exigir_abierta(emision)
    _exigir_publicado(emision.paquete)
    if resultado not in dict(Respuesta.RESULTADOS):
        raise ErrorVisor(MSJ_ELEGIR_RESPUESTA)
    texto = normalizar_texto(texto)
    if resultado == Respuesta.OBSERVACIONES and not texto:
        raise ErrorVisor(MSJ_SIN_OBSERVACIONES)
    if not _texto_admitido(texto):
        raise ErrorVisor(MSJ_COMENTARIO_LARGO)
    vigente = Respuesta.objects.filter(emision=emision, autor=usuario).order_by("-pk").first()
    if vigente is not None and (vigente.resultado, vigente.texto) == (resultado, texto):
        return vigente
    respuesta = Respuesta.objects.create(
        emision=emision, autor=usuario, resultado=resultado, texto=texto
    )
    audit.registrar(
        "RESPUESTA_REGISTRADA", "Respuesta", respuesta.pk, actor=usuario, proyecto=project,
        despues={
            "archivo": archivo.pk, "version": emision.paquete.version,
            "resultado": resultado, "id": respuesta.pk,
        },
    )  # fmt: skip
    return respuesta
