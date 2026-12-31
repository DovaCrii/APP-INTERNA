"""Registro libre de SOFOS Viewer (encargo 62, ADR 0054).

Quien se registra queda «por asignar» (`tipo` nulo, sin membresías): `servicios.asignar` le niega roles. Solo el
administrador general (ADR 0055) la aprueba, con o sin proyecto, o la rechaza (la desactiva). Crear exige los
ajustes `REGISTRO_LIBRE` y `REGISTRO_DOMINIO`; aprobar y rechazar funcionan también con el registro apagado.
El correo es declarado, no verificado (encargo 65): solo se exige su dominio y que no lo use otra cuenta activa.
La identidad no se verifica.
"""

from __future__ import annotations

import re

from core import audit
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from projects.models import Project

from accounts import acceso, bloqueo, invitaciones, roles, servicios
from accounts.models import Invitacion, Membership, User

#: fila común que ordena los registros simultáneos: en mayúsculas, ningún usuario tecleado la produce
FILA_COMUN = "REGISTRO"

MSJ_NOMBRE = "Ingrese su nombre y apellido."
MSJ_NOMBRE_LARGO = "Use a lo más 150 caracteres."
MSJ_CORREO = "Ingrese su correo de la oficina."
MSJ_CORREO_DOMINIO = "Use su correo @{dominio}."
MSJ_CORREO_OCUPADO = "Ese correo no está disponible. Avise al administrador."


class NoDisponible(Exception):
    """Apagado, sin cupo o sin poder contar: no se dice cuál."""


class Bloqueado(Exception):
    """Demasiados envíos desde el mismo origen."""

    def __init__(self, minutos: int):
        super().__init__(minutos)
        self.minutos = minutos


class YaAtendida(Exception):
    """La cuenta ya no está por asignar."""


def normalizar_correo(correo: str, dominio: str) -> str | None:
    """Correo en minúsculas, o `None` si no es una dirección simple de `dominio`."""
    correo = correo.strip()
    if (
        not correo.isascii()
    ):  # antes de pasar a minúsculas: algunas letras no ASCII se vuelven ASCII
        return None
    correo = correo.lower()
    largo = User._meta.get_field("email").max_length
    if len(correo) > largo or not re.fullmatch(rf"[a-z0-9._-]+@{re.escape(dominio)}", correo):
        return None
    return correo


def validar(nombre: str, correo: str, usuario: str, clave: str) -> dict[str, list[str]]:
    """Errores de formato por campo. No mira si el usuario o el correo existen. Sin dominio, `NoDisponible`."""
    dominio = settings.REGISTRO_DOMINIO
    if not dominio:
        raise NoDisponible
    errores: dict[str, list[str]] = {}
    nombre = nombre.strip()
    normalizado = normalizar_correo(correo, dominio)
    if not correo.strip():
        errores["correo"] = [MSJ_CORREO]
    elif normalizado is None:
        errores["correo"] = [MSJ_CORREO_DOMINIO.format(dominio=dominio)]
    if not nombre:
        errores["nombre"] = [MSJ_NOMBRE]
    elif len(nombre) > User._meta.get_field("first_name").max_length:
        errores["nombre"] = [MSJ_NOMBRE_LARGO]
    largo = User._meta.get_field("username").max_length
    if not invitaciones._USUARIO.fullmatch(usuario) or len(usuario) > largo:
        errores["usuario"] = [invitaciones.MSJ_USUARIO]
    try:
        validate_password(clave, User(username=usuario, first_name=nombre, email=normalizado or ""))
    except ValidationError as e:
        errores["password"] = list(e.messages)
    return errores


def _ocupado(usuario: str) -> bool:
    """Ya hay cuenta, o una invitación que todavía sirve lo reserva."""
    if User.objects.filter(username__iexact=usuario).exists():
        return True
    reservas = Invitacion.objects.select_related("project", "creada_por").filter(
        usuario__iexact=usuario, aceptada_en__isnull=True, anulada_en__isnull=True
    )
    return any(invitaciones._sirve(i) for i in reservas)


def _no_disponible() -> ValidationError:
    return ValidationError({"usuario": [invitaciones.MSJ_NO_DISPONIBLE]})


def registrar(nombre: str, correo: str, usuario: str, clave: str, ip: str) -> User:
    """Crea la cuenta por asignar. Lanza `NoDisponible`, `Bloqueado` o `ValidationError` por campo.

    No es atómica entera a propósito: el intento se cuenta aunque después se rechace.
    """
    if not settings.REGISTRO_LIBRE:
        raise NoDisponible
    errores = validar(nombre, correo, usuario, clave)
    if errores:
        raise ValidationError(errores)
    correo = normalizar_correo(correo, settings.REGISTRO_DOMINIO)
    if not bloqueo.reservar_registro(ip):
        raise Bloqueado(max(1, bloqueo.minutos_de_registro(ip)))
    with transaction.atomic():
        if bloqueo._fila_bloqueada(FILA_COMUN) is None:
            raise NoDisponible
        if pendientes().count() >= settings.REGISTRO_MAX_PENDIENTES:
            raise NoDisponible
        ocupados = {}
        if _ocupado(usuario):
            ocupados["usuario"] = [invitaciones.MSJ_NO_DISPONIBLE]
        # único entre cuentas activas: el de una cuenta rechazada se puede volver a usar
        if User.objects.filter(is_active=True, email__iexact=correo).exists():
            ocupados["correo"] = [MSJ_CORREO_OCUPADO]
        if ocupados:
            raise ValidationError(ocupados)
        user = User(username=usuario, first_name=nombre.strip(), email=correo, tipo=None)
        user.set_password(clave)
        try:
            with transaction.atomic():
                user.save()
        except IntegrityError:
            raise _no_disponible() from None
        audit.registrar(
            "CUENTA_REGISTRADA", "User", user.pk, actor=user, despues={"usuario": user.username}
        )
    return user


def pendientes():
    """Cuentas activas sin tipo ni membresías. El superusuario y el personal no son «por asignar»."""
    return (
        User.objects.filter(is_active=True, tipo__isnull=True, is_superuser=False, is_staff=False)
        .exclude(pk__in=Membership.objects.values("user_id"))
        .order_by("date_joined", "pk")
    )


def proyectos_administrados(actor) -> list[Project]:
    """Proyectos activos que `actor` administra: a esos puede asignar una cuenta."""
    membresias = (
        Membership.objects.filter(user=actor, project__estado="ACTIVO")
        .select_related("project")
        .order_by("project__codigo")
    )
    return [m.project for m in membresias if roles.puede(m.rol, invitaciones.PERMISO)]


def _exigir_general(actor) -> None:
    if not servicios.es_administrador_general(actor):
        raise acceso.SinPermiso("cuentas: solo el administrador general")


def _tomar(user_id: int) -> User:
    user = pendientes().select_for_update().filter(pk=user_id).first()
    if user is None:
        raise YaAtendida
    return user


@transaction.atomic
def asignar(actor, user_id: int, project: Project, rol: str) -> User:
    """Deja la cuenta como INTERNO y con `rol` en `project`. ADMIN no se ofrece."""
    _exigir_general(actor)
    servicios._bloquear_proyectos([project.pk])
    project = Project.objects.get(pk=project.pk)  # el estado se lee con la fila tomada
    acceso.exigir(actor, project, invitaciones.PERMISO)
    invitaciones._exigir_abierto(project)
    invitaciones._exigir_rol(rol)
    user = _tomar(user_id)
    servicios.clasificar(user, User.INTERNO, actor=actor)
    servicios.asignar(user, project, rol, actor=actor)
    return user


@transaction.atomic
def aprobar(actor, user_id: int) -> User:
    """Deja la cuenta como INTERNO, sin proyecto."""
    _exigir_general(actor)
    user = _tomar(user_id)
    servicios.clasificar(user, User.INTERNO, actor=actor)
    return user


@transaction.atomic
def rechazar(actor, user_id: int) -> None:
    """Desactiva la cuenta: el usuario queda ocupado y solo se reactiva por comando."""
    _exigir_general(actor)
    servicios.desactivar(_tomar(user_id), actor=actor)
