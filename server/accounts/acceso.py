"""Comprobación de acceso por proyecto: rol de la membresía + matriz `accounts.roles`."""

from __future__ import annotations

from accounts import roles
from accounts.models import Membership


class SinPermiso(Exception):
    """El usuario no tiene el rol que exige la acción (o no es miembro del proyecto)."""


def rol_de(user, project) -> str | None:
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    m = Membership.objects.filter(user=user, project=project).first()
    return m.rol if m else None


class NoMiembro(Exception):
    """Lo pedido no existe para este usuario: 404 (ADR 0043 D1).

    Cubre el proyecto inexistente, el usuario que no es miembro (no se distinguen) y el entregable inexistente
    de un proyecto en el que sí tiene permiso. Los tres quedan en el registro como ACCESO_DENEGADO.
    """


def proyecto_de_miembro(user, codigo: str):
    """Proyecto `codigo` si `user` es miembro; si no, NoMiembro. Una sola consulta para ambos casos."""
    m = (
        Membership.objects.select_related("project")
        .filter(user=user, project__codigo=codigo)
        .first()
    )
    if m is None:
        raise NoMiembro(codigo)
    return m.project


def exigir(user, project, accion: str) -> str:
    """Devuelve el rol si la acción está permitida; si no, lanza SinPermiso."""
    rol = rol_de(user, project)
    if not roles.puede(rol, accion):
        raise SinPermiso(f"{accion}: rol {rol or 'sin membresía'}")
    return rol
