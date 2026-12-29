"""Alta, parámetros y cierre de proyectos (encargo 35, T5). Sin HTTP; cada cambio queda auditado.

Quién actúa: `actor` (persona) o `usuario_so` (comando en el servidor), como en `accounts.servicios`.
"""

from __future__ import annotations

from accounts import servicios as cuentas
from django.core.exceptions import ValidationError
from django.db import transaction

from projects.models import Project, ProjectParameters


@transaction.atomic
def crear(codigo: str, nombre: str, *, actor=None, usuario_so=None) -> Project:
    project = Project(codigo=codigo, nombre=nombre.strip())
    project.full_clean()
    project.save()
    cuentas._auditar(
        "PROYECTO_CREADO", "Project", project.pk, actor, usuario_so, proyecto=project,
        despues={"codigo": project.codigo, "nombre": project.nombre},
    )  # fmt: skip
    return project


def _abierto(project) -> Project:
    project = Project.objects.select_for_update().get(pk=project.pk)
    if project.estado != "ACTIVO":
        raise ValidationError("El proyecto está cerrado.")
    return project


@transaction.atomic
def cerrar(project, *, actor=None, usuario_so=None) -> None:
    """Cierra el proyecto y anula sus invitaciones pendientes."""
    project = _abierto(project)
    cuentas.anular_invitaciones(project=project, actor=actor, usuario_so=usuario_so)
    project.estado = "CERRADO"
    project.save(update_fields=["estado"])
    cuentas._auditar(
        "PROYECTO_CERRADO", "Project", project.pk, actor, usuario_so, proyecto=project,
        antes={"estado": "ACTIVO"}, despues={"estado": "CERRADO"},
    )  # fmt: skip


@transaction.atomic
def cargar_parametros(project, datos, *, actor=None, usuario_so=None) -> ProjectParameters:
    """`datos` cumple `project-parameters-1`. No reemplaza un VIGENTE: esa regla no está definida."""
    project = _abierto(project)
    if not isinstance(datos, dict) or datos.get("proyecto") != project.codigo:
        otro = datos.get("proyecto") if isinstance(datos, dict) else None
        raise ValidationError(f"El archivo es de «{otro}», no de «{project.codigo}».")
    version, estado = datos.get("version"), datos.get("estado")
    if not isinstance(version, int) or estado not in ("BORRADOR", "VIGENTE"):
        raise ValidationError("datos: faltan `version` o `estado` válidos.")
    previos = ProjectParameters.objects.filter(project=project)
    if previos.filter(version=version).exists():
        raise ValidationError(f"La versión {version} ya existe.")
    if estado == "VIGENTE" and previos.filter(estado="VIGENTE").exists():
        raise ValidationError("Ya hay parámetros VIGENTE: no se reemplazan por este comando.")
    p = ProjectParameters.objects.create(
        project=project, version=version, estado=estado, datos=datos
    )
    cuentas._auditar(
        "PROYECTO_PARAMETROS_CARGADOS", "ProjectParameters", p.pk, actor, usuario_so,
        proyecto=project, despues={"version": version, "estado": estado},
    )  # fmt: skip
    return p
