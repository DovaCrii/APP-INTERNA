"""Invitaciones de un solo uso para personal interno (encargo 35-ext).

El código del enlace (32 bytes aleatorios) no se guarda: en la base queda su SHA-256. Abrirlo no lo consume; se
gasta al crear la cuenta, con la fila bloqueada. Deja de servir si se anula, vence, se crea otro, el proyecto se
cierra o quien invitó perdió el permiso. Las membresías se escriben solo con `accounts.servicios`.
"""

from __future__ import annotations

import hashlib
import re
import secrets
from datetime import timedelta

from core import audit
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts import acceso, roles, servicios
from accounts.models import Invitacion, Membership, User

PERMISO = "administracion.membresias"

#: ADMIN se otorga solo por comando y el Mandante no se invita en esta versión.
#: en el orden del selector (el primero queda elegido), según la maqueta aprobada
ROLES_OFRECIDOS = (
    "TOPOGRAFO",
    "COORDINADOR",
    "DIRECCION",
    "ESPECIALISTA",
    "MODELADOR",
    "REVISOR",
)


def roles_ofrecidos() -> tuple[str, ...]:
    """SOFOS Viewer ofrece menos roles (ajuste `INVITACION_ROLES`, ADR 0054)."""
    return settings.INVITACION_ROLES or ROLES_OFRECIDOS


_USUARIO = re.compile(r"[A-Za-z0-9.-]+")

MSJ_USUARIO = "Use solo letras, números, punto o guion."
#: un solo texto para «ya existe» y «lo está usando una invitación»: no permite enumerar
MSJ_NO_DISPONIBLE = "Ese usuario no está disponible. Use otro."
MSJ_NO_AGREGABLE = "No se puede agregar ese usuario."


class EnlaceInvalido(Exception):
    """El enlace no sirve. No se dice por qué: un solo texto para todos los casos."""


def huella(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _exigir_rol(rol: str) -> None:
    if rol not in roles_ofrecidos():
        raise ValidationError("Ese rol no se puede ofrecer desde aquí.")


def _exigir_abierto(project) -> None:
    if project.estado != "ACTIVO":
        raise ValidationError("El proyecto está cerrado.")


def _sirve(inv: Invitacion) -> bool:
    return (
        inv.aceptada_en is None
        and inv.anulada_en is None
        and inv.vence > timezone.now()
        and inv.project.estado == "ACTIVO"
        and inv.creada_por.is_active
        and roles.puede(acceso.rol_de(inv.creada_por, inv.project), PERMISO)
        and servicios.puede_invitar_cuentas(inv.creada_por)
    )


def _auditar(accion, inv, actor, **despues) -> None:
    audit.registrar(
        accion, "Invitacion", inv.pk, actor=actor, proyecto=inv.project,
        despues={"usuario": inv.usuario, "rol": inv.rol, **despues},
    )  # fmt: skip


def _anular(inv: Invitacion, actor) -> None:
    inv.anulada_en = timezone.now()
    inv.save(update_fields=["anulada_en"])
    _auditar("INVITACION_ANULADA", inv, actor)


@transaction.atomic
def crear(project, actor, *, nombre: str, usuario: str, rol: str) -> tuple[Invitacion, str]:
    """(invitación, código del enlace). El código solo existe en este valor de retorno."""
    servicios._bloquear_proyectos([project.pk])  # el permiso se mira con la fila tomada
    acceso.exigir(actor, project, PERMISO)
    if not servicios.puede_invitar_cuentas(actor):
        raise acceso.SinPermiso("invitar: solo el administrador general")
    _exigir_rol(rol)
    _exigir_abierto(project)
    nombre = nombre.strip()
    if not nombre:
        raise ValidationError("Ingrese el nombre.")
    if not _USUARIO.fullmatch(usuario):
        raise ValidationError(MSJ_USUARIO)
    try:
        servicios.validar_usuario_nuevo(usuario)
    except ValidationError:
        raise ValidationError(MSJ_NO_DISPONIBLE) from None
    previas = Invitacion.objects.select_for_update().filter(
        usuario__iexact=usuario, aceptada_en__isnull=True, anulada_en__isnull=True
    )
    for previa in previas:
        if previa.project_id != project.pk and _sirve(previa):
            raise ValidationError(MSJ_NO_DISPONIBLE)
        _anular(previa, actor)
    token = secrets.token_urlsafe(32)
    try:
        with transaction.atomic():
            inv = Invitacion.objects.create(
                project=project,
                nombre=nombre,
                usuario=usuario,
                rol=rol,
                huella=huella(token),
                creada_por=actor,
                vence=timezone.now() + timedelta(seconds=settings.INVITACION_SEGUNDOS),
            )
    except IntegrityError:  # otra pestaña creó la pendiente a la vez
        raise ValidationError(MSJ_NO_DISPONIBLE) from None
    _auditar("INVITACION_CREADA", inv, actor, vence=inv.vence.isoformat())
    return inv, token


def pendientes(project):
    return Invitacion.objects.filter(
        project=project, aceptada_en__isnull=True, anulada_en__isnull=True
    ).order_by("usuario")


@transaction.atomic
def rehacer(inv: Invitacion, actor) -> tuple[Invitacion, str]:
    """Otro enlace para la misma persona; el anterior deja de servir."""
    return crear(inv.project, actor, nombre=inv.nombre, usuario=inv.usuario, rol=inv.rol)


@transaction.atomic
def anular(inv: Invitacion, actor) -> None:
    acceso.exigir(actor, inv.project, PERMISO)
    inv = Invitacion.objects.select_for_update().get(pk=inv.pk)
    if inv.aceptada_en is None and inv.anulada_en is None:
        _anular(inv, actor)


def vigente(huella_: str | None) -> Invitacion | None:
    if not huella_:
        return None
    inv = Invitacion.objects.select_related("project", "creada_por").filter(huella=huella_).first()
    return inv if inv is not None and _sirve(inv) else None


def _bloquear(huella_: str) -> None:
    """Proyecto y luego invitación: mismo orden que `servicios.anular_invitaciones`."""
    pendiente = Invitacion.objects.filter(huella=huella_)
    servicios._bloquear_proyectos(list(pendiente.values_list("project_id", flat=True)))
    pendiente.select_for_update().first()


@transaction.atomic
def aceptar(huella_: str | None, clave: str) -> User:
    """Crea la cuenta INTERNO con la clave que eligió la persona y gasta la invitación."""
    _bloquear(huella_ or "")
    inv = vigente(huella_)  # se lee DESPUÉS del bloqueo
    if inv is None:
        raise EnlaceInvalido
    validate_password(clave, User(username=inv.usuario, first_name=inv.nombre))
    try:
        user = servicios.crear_con_clave(
            inv.usuario, clave, nombre=inv.nombre, actor=inv.creada_por
        )
    except ValidationError:  # el usuario se ocupó después de invitar
        raise EnlaceInvalido from None
    servicios.asignar(user, inv.project, inv.rol, actor=inv.creada_por)
    inv.aceptada_en, inv.cuenta = timezone.now(), user
    inv.save(update_fields=["aceptada_en", "cuenta"])
    _auditar("INVITACION_ACEPTADA", inv, user)
    return user


def agregar_existente(project, actor, *, usuario: str, rol: str) -> Membership:
    """Suma al proyecto una cuenta INTERNO que ya existe, sin enlace."""
    acceso.exigir(actor, project, PERMISO)
    _exigir_rol(rol)
    user = User.objects.filter(username=usuario, tipo=User.INTERNO).first()
    if user is None:
        raise ValidationError(MSJ_NO_AGREGABLE)
    if Membership.objects.filter(user=user, project=project).exists():
        raise ValidationError("Esa persona ya es parte del proyecto.")
    return servicios.asignar(user, project, rol, actor=actor)[0]


MSJ_POR_COMANDO = "Ese acceso se administra por comando."


@transaction.atomic
def aplicar_accesos(actor, user: User, cambios: list[tuple]) -> None:
    """Pantalla «Accesos» de SOFOS Viewer: `cambios` son (proyecto, rol o None = sin acceso). Todo o nada.

    En cada proyecto el actor administra, está activo y el acceso actual es uno de los que se ofrecen; ADMIN y
    los demás roles se administran por comando. El error lleva el proyecto que falló en `proyecto`.
    """
    servicios._bloquear_proyectos([p.pk for p, _ in cambios])
    for project, rol in cambios:
        try:
            acceso.exigir(actor, project, PERMISO)
            _exigir_abierto(project)
            m = Membership.objects.filter(user=user, project=project).first()
            if m is not None and m.rol not in roles_ofrecidos():
                raise ValidationError(MSJ_POR_COMANDO)
            if rol is None:
                if m is not None:
                    servicios.revocar(user, project, actor=actor)
            else:
                _exigir_rol(rol)
                if m is None or m.rol != rol:
                    servicios.asignar(user, project, rol, actor=actor)
        except acceso.SinPermiso:
            error = ValidationError(MSJ_POR_COMANDO)
            error.proyecto = project.pk
            raise error from None
        except ValidationError as error:
            error.proyecto = project.pk
            raise
