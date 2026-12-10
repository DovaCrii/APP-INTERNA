"""Servicios del registro de documentos (sin HTTP). Cada uno comprueba el rol, audita y usa atomic()."""

from __future__ import annotations

from accounts import acceso
from core import audit
from core.models import SourceFile
from django.db import IntegrityError, transaction

from registro import almacen
from registro.models import Entregable, Revision


class ErrorRegistro(Exception):
    pass


class Duplicado(ErrorRegistro):
    pass


class IntegridadRota(ErrorRegistro):
    """El archivo en disco ya no tiene el SHA-256 guardado."""


@transaction.atomic
def crear_entregable(project, usuario, codigo: str, titulo: str) -> Entregable:
    acceso.exigir(usuario, project, "registro.crear_entregable")
    e = Entregable(project=project, codigo=codigo, titulo=titulo, creado_por=usuario)
    e.full_clean(exclude=["creado_por", "project"])
    try:
        with transaction.atomic():
            e.save()
    except IntegrityError:
        raise Duplicado(f"ya existe el entregable {codigo}") from None
    audit.registrar("ENTREGABLE_CREADO", "Entregable", e.pk, actor=usuario, proyecto=project)
    return e


def subir_revision(entregable: Entregable, usuario, correlativo: str, archivo) -> Revision:
    """Valida el archivo, lo guarda con clave derivada del SHA y emite la revisión."""
    project = entregable.project
    acceso.exigir(usuario, project, "registro.subir_revision")  # antes de leer el archivo
    extension, sha, tamano = almacen.validar_subida(archivo)
    clave = almacen.clave_para(sha, extension)
    rev = Revision(entregable=entregable, correlativo=correlativo, subida_por=usuario)
    rev.nombre_original = (archivo.name or "")[:255]
    rev.full_clean(exclude=["fuente", "subida_por", "entregable"])  # antes de escribir a disco
    almacen.guardar_subida(clave, archivo, tamano, sha)
    with transaction.atomic():
        fuente = SourceFile.objects.filter(pk=sha).first()
        if fuente is None:
            try:
                with transaction.atomic():
                    fuente = SourceFile.objects.create(
                        sha256=sha,
                        tamano_bytes=tamano,
                        tipo_verificado=extension,
                        nombre_original=rev.nombre_original,
                        ruta_relativa=clave,
                        subido_por=usuario,
                    )
            except IntegrityError:
                fuente = SourceFile.objects.get(pk=sha)
        rev.fuente = fuente
        try:
            with transaction.atomic():
                rev.save()
        except IntegrityError:
            raise Duplicado(f"ya existe la revisión {correlativo}") from None
        audit.registrar(
            "REVISION_SUBIDA",
            "Revision",
            rev.pk,
            actor=usuario,
            proyecto=project,
            despues={"entregable": entregable.codigo, "correlativo": correlativo, "sha256": sha},
        )
    return rev


def abrir_para_descarga(revision: Revision, usuario):
    """Comprueba rol e integridad y devuelve (archivo, extension).

    El SHA-256 se calcula sobre el MISMO descriptor que luego se sirve: no hay ventana entre «verificar»
    y «abrir» en la que se pueda cambiar el archivo (en POSIX el descriptor sigue apuntando al contenido
    verificado aunque se reemplace el nombre).
    """
    project = revision.entregable.project
    acceso.exigir(usuario, project, "registro.descargar")
    fuente = revision.fuente
    ruta = almacen.ruta_de(fuente.ruta_relativa)
    f = None
    try:
        f = ruta.open("rb")
        if almacen.sha256_de_descriptor(f) != fuente.sha256:
            raise OSError("sha distinto")
    except OSError:
        if f is not None:
            f.close()
        audit.registrar("INTEGRIDAD_ROTA", "Revision", revision.pk, actor=usuario, proyecto=project)
        raise IntegridadRota(f"el archivo de {revision} no coincide con su SHA-256") from None
    audit.registrar("REVISION_DESCARGADA", "Revision", revision.pk, actor=usuario, proyecto=project)
    return f, fuente.tipo_verificado
