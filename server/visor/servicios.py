"""Organizar y publicar en «Archivos 3D» (encargo 42). Solo una persona con `visor.publicar` escribe."""

from __future__ import annotations

from accounts import roles
from accounts.acceso import rol_de
from core import audit
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from projects.models import Project

from visor.models import ArchivoVisor, Carpeta, clave_nombre, validar_nombre


class ErrorVisor(Exception):
    """La operación no se puede hacer; el mensaje es para la persona."""


def exigir_publicador(usuario, project) -> None:
    """Publican y organizan Coordinador, Dirección y Topógrafo (acción `visor.publicar`; en SOFOS Viewer, además ADMIN)."""
    if (
        usuario is None
        or not getattr(usuario, "is_authenticated", False)
        or not getattr(usuario, "is_active", False)
    ):
        raise PermissionDenied("solo una persona con rol puede publicar")
    rol = rol_de(usuario, project)
    if not roles.puede(rol, "visor.publicar"):
        raise PermissionDenied(f"visor.publicar: rol {rol or 'sin membresía'}")


MSJ_CERRADO = "El proyecto está cerrado."


def proyecto_cerrado(project) -> bool:
    """SOFOS Viewer: un proyecto cerrado es de solo lectura (no se carga, emite, comparte ni reabre).

    Se lee de la base: el objeto recibido puede ser anterior al cierre. En la plataforma la regla no rige.
    """
    return (
        settings.VISOR_EMISIONES
        and Project.objects.filter(pk=project.pk, estado="CERRADO").exists()
    )


def exigir_abierto(project) -> None:
    if proyecto_cerrado(project):
        raise ErrorVisor(MSJ_CERRADO)


def partes_de_ruta(ruta: str) -> list[str]:
    partes = [p.strip() for p in ruta.strip().strip("/").split("/")]
    if not all(partes):
        raise ErrorVisor(f"Ruta de carpeta no válida: «{ruta}»")
    return partes


def buscar_hija(project, superior: Carpeta | None, nombre: str) -> Carpeta | None:
    return Carpeta.objects.filter(
        project=project, superior=superior, clave=clave_nombre(nombre)
    ).first()


def buscar_carpeta(project, ruta: str) -> Carpeta | None:
    carpeta = None
    for nombre in partes_de_ruta(ruta):
        carpeta = buscar_hija(project, carpeta, nombre)
        if carpeta is None:
            return None
    return carpeta


@transaction.atomic
def crear_carpeta(project, usuario, nombre: str, superior: Carpeta | None = None) -> Carpeta:
    exigir_publicador(usuario, project)
    exigir_abierto(project)
    if buscar_hija(project, superior, nombre) is not None:
        raise ErrorVisor(f"Ya existe la carpeta «{nombre}» en ese nivel.")
    try:
        with transaction.atomic():
            carpeta = Carpeta.objects.create(project=project, superior=superior, nombre=nombre)
    except ValidationError as e:
        raise ErrorVisor(" ".join(e.messages)) from e
    except IntegrityError as e:
        raise ErrorVisor(f"Ya existe la carpeta «{nombre}» en ese nivel.") from e
    audit.registrar(
        "CARPETA_CREADA", "Carpeta", carpeta.pk, actor=usuario, proyecto=project,
        despues={"nombre": carpeta.nombre, "superior": carpeta.superior_id},
    )  # fmt: skip
    return carpeta


@transaction.atomic
def crear_ruta(project, usuario, ruta: str) -> tuple[Carpeta, int]:
    """Crea las carpetas de la ruta que falten; devuelve la última y cuántas creó (todo o nada)."""
    exigir_publicador(usuario, project)
    carpeta, creadas = None, 0
    for nombre in partes_de_ruta(ruta):
        hija = buscar_hija(project, carpeta, nombre)
        if hija is None:
            hija, creadas = crear_carpeta(project, usuario, nombre, carpeta), creadas + 1
        carpeta = hija
    return carpeta, creadas


def _nombre_usable(nombre: str) -> None:
    """Antes de consultar con él: PostgreSQL no admite un NUL ni como parámetro."""
    try:
        validar_nombre(nombre)
    except ValidationError as e:
        raise ErrorVisor(" ".join(e.messages)) from e


def _bloquear_proyecto(project, usuario) -> None:
    exigir_publicador(usuario, project)
    # mismo cerrojo que publicar; `no_key` deja pasar las claves foráneas (emitir) y evita el interbloqueo
    Project.objects.select_for_update(no_key=True).get(pk=project.pk)
    exigir_abierto(project)


@transaction.atomic
def renombrar_carpeta(carpeta: Carpeta, usuario, nombre: str) -> Carpeta:
    """Solo cambia el nombre: ni versiones, emisiones, respuestas ni permisos."""
    _nombre_usable(nombre)
    project = carpeta.project
    _bloquear_proyecto(project, usuario)
    carpeta = Carpeta.objects.select_for_update().get(pk=carpeta.pk)
    antes = carpeta.nombre
    if nombre == antes:
        return carpeta
    otra = buscar_hija(project, carpeta.superior, nombre)
    if otra is not None and otra.pk != carpeta.pk:
        raise ErrorVisor(f"Ya existe la carpeta «{otra.nombre}» en ese nivel.")
    carpeta.nombre = nombre
    try:
        with transaction.atomic():
            carpeta.save()
    except ValidationError as e:
        raise ErrorVisor(" ".join(e.messages)) from e
    except IntegrityError as e:
        raise ErrorVisor(f"Ya existe la carpeta «{nombre}» en ese nivel.") from e
    audit.registrar(
        "CARPETA_RENOMBRADA", "Carpeta", carpeta.pk, actor=usuario, proyecto=project,
        antes={"nombre": antes}, despues={"nombre": nombre},
    )  # fmt: skip
    return carpeta


@transaction.atomic
def organizar_archivo(
    archivo: ArchivoVisor, usuario, nombre: str, carpeta: Carpeta
) -> ArchivoVisor:
    """Mueve y renombra. El nombre del original guardado en la oficina no cambia."""
    _nombre_usable(nombre)
    project = archivo.project
    _bloquear_proyecto(project, usuario)
    if carpeta.project_id != project.pk:
        raise ErrorVisor("La carpeta es de otro proyecto.")
    archivo = ArchivoVisor.objects.select_for_update().get(pk=archivo.pk)
    antes = {"nombre": archivo.nombre, "carpeta": archivo.carpeta_id}
    if nombre == archivo.nombre and carpeta.pk == archivo.carpeta_id:
        return archivo
    repetidos = ArchivoVisor.objects.filter(carpeta=carpeta, clave=clave_nombre(nombre))
    if repetidos.exclude(pk=archivo.pk).exists():
        raise ErrorVisor(f"Ya existe «{nombre}» en esa carpeta.")
    archivo.nombre, archivo.carpeta = nombre, carpeta
    try:
        with transaction.atomic():
            archivo.save()
    except ValidationError as e:
        raise ErrorVisor(" ".join(e.messages)) from e
    except IntegrityError as e:
        raise ErrorVisor(f"Ya existe «{nombre}» en esa carpeta.") from e
    audit.registrar(
        "ARCHIVO_ORGANIZADO", "ArchivoVisor", archivo.pk, actor=usuario, proyecto=project,
        antes=antes, despues={"nombre": archivo.nombre, "carpeta": archivo.carpeta_id},
    )  # fmt: skip
    return archivo
