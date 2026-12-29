"""Organizar y publicar en «Archivos 3D» (encargo 42). Solo una persona con `topo.subir` escribe."""

from __future__ import annotations

from accounts import roles
from accounts.acceso import rol_de
from core import audit
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction

from visor.models import Carpeta, clave_nombre


class ErrorVisor(Exception):
    """La operación no se puede hacer; el mensaje es para la persona."""


def exigir_publicador(usuario, project) -> None:
    """Publican y organizan Coordinador, Dirección y Topógrafo (acción `topo.subir`)."""
    if (
        usuario is None
        or not getattr(usuario, "is_authenticated", False)
        or not getattr(usuario, "is_active", False)
    ):
        raise PermissionDenied("solo una persona con rol puede publicar")
    rol = rol_de(usuario, project)
    if not roles.puede(rol, "topo.subir"):
        raise PermissionDenied(f"topo.subir: rol {rol or 'sin membresía'}")


def partes_de_ruta(ruta: str) -> list[str]:
    partes = [p.strip() for p in ruta.strip().strip("/").split("/")]
    if not all(partes):
        raise ErrorVisor(f"Ruta de carpeta no válida: {ruta!r}")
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
    if buscar_hija(project, superior, nombre) is not None:
        raise ErrorVisor(f"Ya existe la carpeta {nombre!r} en ese nivel.")
    try:
        with transaction.atomic():
            carpeta = Carpeta.objects.create(project=project, superior=superior, nombre=nombre)
    except ValidationError as e:
        raise ErrorVisor(" ".join(e.messages)) from e
    except IntegrityError as e:
        raise ErrorVisor(f"Ya existe la carpeta {nombre!r} en ese nivel.") from e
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
