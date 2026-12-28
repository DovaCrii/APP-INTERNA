"""Cuentas y membresías (ADR 0043 D2 y D3). ÚNICO lugar, fuera de las siembras, que escribe `Membership`.

Quién actúa: `actor` (persona con sesión) o `usuario_so` (comando en el servidor, con el usuario del sistema
operativo). Siempre uno de los dos. La auditoría guarda `antes` y `despues`, nunca claves.

Para no dejar un proyecto sin ADMIN, cada cambio bloquea la fila del proyecto antes de mirar las membresías.
"""

from __future__ import annotations

import secrets
from datetime import timedelta

from core import audit
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from projects.models import Project

from accounts import roles
from accounts.acceso import SinPermiso
from accounts.bloqueo import clave_de
from accounts.models import IntentoLogin, Membership, SegundoFactor, User


class SinAutoridad(SinPermiso):
    """Otorgar o quitar ADMIN sin ser «Dirección global» (`is_superuser`)."""


class UltimoAdmin(Exception):
    """El cambio dejaría un proyecto sin ningún ADMIN activo."""


def _auditar(accion, objeto_tipo, objeto_id, actor, usuario_so, **kwargs):
    if (actor is None) == (usuario_so is None):
        raise TypeError("se exige `actor` o `usuario_so`, y solo uno")
    if usuario_so is not None:
        kwargs["despues"] = {**(kwargs.get("despues") or {}), "usuario_so": usuario_so}
    origen = "SISTEMA" if actor is None else "USUARIO"
    audit.registrar(accion, objeto_tipo, objeto_id, actor=actor, origen=origen, **kwargs)


def _clave_temporal(user: User) -> str:
    clave = secrets.token_urlsafe(18)
    user.set_password(clave)
    user.debe_cambiar_clave = True
    user.clave_temporal_vence = timezone.now() + timedelta(seconds=settings.CLAVE_TEMPORAL_SEGUNDOS)
    return clave


def validar_usuario_nuevo(username: str) -> None:
    """Nombre válido y libre, sin distinguir mayúsculas (el bloqueo por fallos tampoco las distingue)."""
    campo = User._meta.get_field("username")
    campo.clean(username, None)
    if User.objects.filter(username__iexact=username).exists():
        raise ValidationError("Ya existe una cuenta con ese usuario.")


def _validar_tipo(tipo: str) -> None:
    if tipo not in (User.INTERNO, User.EXTERNO):
        raise ValidationError("El tipo debe ser INTERNO o EXTERNO.")


@transaction.atomic
def crear(username, tipo, *, nombre="", apellido="", actor=None, usuario_so=None):
    """(cuenta, clave temporal). La clave no se guarda ni se audita: quien llama la muestra una vez."""
    _validar_tipo(tipo)
    validar_usuario_nuevo(username)
    user = User(username=username, tipo=tipo, first_name=nombre, last_name=apellido)
    clave = _clave_temporal(user)
    user.save()
    _auditar(
        "CUENTA_CREADA", "User", user.pk, actor, usuario_so,
        despues={"usuario": user.username, "tipo": tipo},
    )  # fmt: skip
    return user, clave


@transaction.atomic
def crear_con_clave(username, clave, *, nombre="", actor=None, usuario_so=None) -> User:
    """Cuenta INTERNO con la clave que eligió su dueño (invitación): sin clave temporal."""
    validar_usuario_nuevo(username)
    user = User(username=username, tipo=User.INTERNO, first_name=nombre)
    user.set_password(clave)
    user.save()
    _auditar(
        "CUENTA_CREADA", "User", user.pk, actor, usuario_so,
        despues={"usuario": user.username, "tipo": user.tipo},
    )  # fmt: skip
    return user


@transaction.atomic
def restablecer(user, *, quitar_segundo_factor=False, actor=None, usuario_so=None) -> str:
    """Nueva clave temporal. Cambiar la clave cierra las sesiones abiertas (hash de sesión de Django)."""
    user = User.objects.select_for_update().get(pk=user.pk)
    clave = _clave_temporal(user)
    user.save(update_fields=["password", "debe_cambiar_clave", "clave_temporal_vence"])
    if quitar_segundo_factor:
        SegundoFactor.objects.filter(user=user).delete()
    _auditar(
        "CUENTA_RESTABLECIDA", "User", user.pk, actor, usuario_so,
        despues={"usuario": user.username, "segundo_factor_quitado": quitar_segundo_factor},
    )  # fmt: skip
    return clave


def _bloquear_proyectos(ids) -> None:
    list(Project.objects.select_for_update().filter(pk__in=ids).order_by("pk"))


def _hay_otro_admin(project, user) -> bool:
    return (
        Membership.objects.filter(project=project, rol=roles.ADMIN, user__is_active=True)
        .exclude(user=user)
        .exists()
    )


def _cambiar_activa(user, activa: bool, accion: str, actor, usuario_so) -> None:
    antes = user.is_active
    user.is_active = activa
    user.save(update_fields=["is_active"])
    _auditar(
        accion, "User", user.pk, actor, usuario_so,
        antes={"activa": antes}, despues={"usuario": user.username, "activa": activa},
    )  # fmt: skip


@transaction.atomic
def desactivar(user, *, actor=None, usuario_so=None) -> None:
    """Sin acceso desde la petición siguiente. No se borra ni se le quitan membresías."""
    admin_de = list(
        Membership.objects.filter(user=user, rol=roles.ADMIN).values_list("project_id", flat=True)
    )
    _bloquear_proyectos(admin_de)
    user = User.objects.select_for_update().get(pk=user.pk)
    if user.is_active:
        solos = [p for p in Project.objects.filter(pk__in=admin_de) if not _hay_otro_admin(p, user)]
        if solos:
            codigos = ", ".join(sorted(p.codigo for p in solos))
            raise UltimoAdmin(f"Es el único ADMIN activo de: {codigos}.")
    _cambiar_activa(user, False, "CUENTA_DESACTIVADA", actor, usuario_so)


@transaction.atomic
def reactivar(user, *, actor=None, usuario_so=None) -> None:
    user = User.objects.select_for_update().get(pk=user.pk)
    _cambiar_activa(user, True, "CUENTA_REACTIVADA", actor, usuario_so)


@transaction.atomic
def desbloquear(username: str, *, actor=None, usuario_so=None) -> None:
    """Borra los contadores de fallos de contraseña y de segundo factor."""
    IntentoLogin.objects.filter(clave=clave_de(username)).delete()
    user = User.objects.filter(username=username).first()
    if user is not None:
        SegundoFactor.objects.filter(user=user).update(fallos=0, bloqueado_hasta=None)
    _auditar(
        "CUENTA_DESBLOQUEADA", "User", user.pk if user else "-", actor, usuario_so,
        despues={"usuario": username[:150]},
    )  # fmt: skip


def _exigir_autoridad_admin(actor) -> None:
    if actor is not None and not (actor.is_superuser and actor.is_active):
        raise SinAutoridad("administracion.admin: solo Dirección global")


@transaction.atomic
def asignar(user, project, rol, *, actor=None, usuario_so=None) -> tuple[Membership, bool]:
    """(membresía, creada). Cambia el rol si ya era miembro."""
    if rol not in roles.ROLES:
        raise ValidationError("Rol desconocido.")
    _bloquear_proyectos([project.pk])
    user = User.objects.select_for_update().get(pk=user.pk)
    if user.tipo is None:
        raise ValidationError("La cuenta está sin clasificar: no puede recibir roles.")
    if user.tipo == User.EXTERNO and rol != roles.CLIENTE_OBSERVADOR:
        raise ValidationError("Una cuenta externa solo puede ser CLIENTE_OBSERVADOR.")
    m = Membership.objects.filter(user=user, project=project).first()
    antes = m.rol if m else None
    if roles.ADMIN in (rol, antes):
        _exigir_autoridad_admin(actor)
    if antes == roles.ADMIN and rol != roles.ADMIN and not _hay_otro_admin(project, user):
        raise UltimoAdmin(f"Es el único ADMIN activo de {project.codigo}.")
    creada = m is None
    if creada:
        m = Membership.objects.create(user=user, project=project, rol=rol)
    else:
        m.rol = rol
        m.save(update_fields=["rol"])
    _auditar(
        "MEMBRESIA_ASIGNADA", "Membership", m.pk, actor, usuario_so, proyecto=project,
        antes=None if creada else {"usuario": user.username, "rol": antes},
        despues={"usuario": user.username, "rol": rol},
    )  # fmt: skip
    return m, creada


def incidencias_abiertas(user, project) -> int:
    from seguimiento.models import Incidencia  # `seguimiento` importa `accounts`: aquí sin ciclo

    return (
        Incidencia.objects.filter(project=project, responsable=user)
        .exclude(estado__in=("CERRADA", "DESCARTADA"))
        .count()
    )


@transaction.atomic
def revocar(user, project, *, actor=None, usuario_so=None) -> int:
    """Quita la membresía. No reasigna: devuelve cuántas incidencias abiertas quedan a su nombre.

    Lanza `Membership.DoesNotExist` si no era miembro.
    """
    _bloquear_proyectos([project.pk])
    m = Membership.objects.get(user=user, project=project)
    if m.rol == roles.ADMIN:
        _exigir_autoridad_admin(actor)
        if not _hay_otro_admin(project, user):
            raise UltimoAdmin(f"Es el único ADMIN activo de {project.codigo}.")
    abiertas = incidencias_abiertas(user, project)
    pk, rol = m.pk, m.rol
    m.delete()
    _auditar(
        "MEMBRESIA_REVOCADA", "Membership", pk, actor, usuario_so, proyecto=project,
        antes={"usuario": user.username, "rol": rol},
        despues={"usuario": user.username, "rol": None, "incidencias_abiertas": abiertas},
    )  # fmt: skip
    return abiertas
