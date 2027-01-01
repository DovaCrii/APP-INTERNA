"""Cuentas y membresías (ADR 0043 D2 y D3). ÚNICO lugar, fuera de las siembras, que escribe `Membership`.

Quién actúa: `actor` (persona con sesión) o `usuario_so` (comando en el servidor, con el usuario del sistema
operativo). Siempre uno de los dos. La auditoría guarda `antes` y `despues`, nunca claves.

Para no dejar un proyecto sin ADMIN, cada cambio bloquea la fila del proyecto antes de mirar las membresías.
"""

from __future__ import annotations

import secrets
from datetime import timedelta

from core import audit
from django.apps import apps
from django.conf import settings
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from projects.models import Project

from accounts import roles
from accounts.acceso import SinPermiso
from accounts.bloqueo import borrar_cambio, clave_de
from accounts.models import IntentoLogin, Invitacion, Membership, SegundoFactor, User


class SinAutoridad(SinPermiso):
    """Otorgar o quitar ADMIN sin ser «Dirección global» (`is_superuser`)."""


class UltimoAdmin(Exception):
    """El cambio dejaría un proyecto sin ningún ADMIN activo."""


def es_administrador_general(user) -> bool:
    """Administrador general de SOFOS Viewer (ADR 0055). Se lee de la base: no vale el objeto en memoria."""
    return (
        user is not None
        and User.objects.filter(pk=user.pk, is_active=True, administra_viewer=True).exists()
    )


def cuenta_aprobada(user) -> bool:
    """Cuenta activa y ya aprobada (INTERNO): en SOFOS Viewer puede crear proyectos (ADR 0055)."""
    return (
        user is not None
        and User.objects.filter(pk=user.pk, is_active=True, tipo=User.INTERNO).exists()
    )


def puede_invitar_cuentas(user) -> bool:
    """En SOFOS Viewer solo el administrador general trae gente nueva; la plataforma no cambia."""
    return not settings.SOFOS_VIEWER or es_administrador_general(user)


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


@transaction.atomic
def anular_invitaciones(*, creador=None, project=None, actor=None, usuario_so=None) -> None:
    """Anula las pendientes de quien invitó, de un proyecto, o de ambos. Ya no vuelven a servir.

    Bloquea primero los proyectos (mismo orden que `invitaciones.aceptar`).
    """
    pendientes = Invitacion.objects.filter(aceptada_en__isnull=True, anulada_en__isnull=True)
    if creador is not None:
        pendientes = pendientes.filter(creada_por=creador)
    if project is not None:
        pendientes = pendientes.filter(project=project)
    _bloquear_proyectos(set(pendientes.values_list("project_id", flat=True)))
    for inv in pendientes.select_for_update().order_by("pk"):
        inv.anulada_en = timezone.now()
        inv.save(update_fields=["anulada_en"])
        _auditar(
            "INVITACION_ANULADA", "Invitacion", inv.pk, actor, usuario_so, proyecto=inv.project,
            despues={"usuario": inv.usuario, "rol": inv.rol},
        )  # fmt: skip


def borrar_factor_pendiente(user) -> None:
    """Un secreto sin confirmar lo pudo ver quien tenía la clave anterior."""
    SegundoFactor.objects.filter(user=user, activado_en__isnull=True).delete()


def _cerrar_sesiones(user) -> None:
    """Borra las sesiones guardadas de la cuenta: reactivarla no las revive."""
    pk = str(user.pk)
    for sesion in Session.objects.filter(expire_date__gt=timezone.now()).iterator():
        if sesion.get_decoded().get("_auth_user_id") == pk:
            sesion.delete()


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
    anular_invitaciones(creador=user, actor=actor, usuario_so=usuario_so)
    user = User.objects.select_for_update().get(pk=user.pk)
    clave = _clave_temporal(user)
    user.save(update_fields=["password", "debe_cambiar_clave", "clave_temporal_vence"])
    if quitar_segundo_factor:
        SegundoFactor.objects.filter(user=user).delete()
    borrar_factor_pendiente(user)
    borrar_cambio(user.pk)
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
    anular_invitaciones(creador=user, actor=actor, usuario_so=usuario_so)
    # los administradores generales se bloquean juntos y en orden, como en `quitar_administrador`
    generales = list(User.objects.select_for_update().filter(administra_viewer=True).order_by("pk"))
    user = User.objects.select_for_update().get(pk=user.pk)
    if user.is_active:
        if user.administra_viewer and not any(u.is_active and u.pk != user.pk for u in generales):
            raise UltimoAdmin("Es el único administrador general activo: nombre antes a otro.")
        solos = [p for p in Project.objects.filter(pk__in=admin_de) if not _hay_otro_admin(p, user)]
        if solos:
            codigos = ", ".join(sorted(p.codigo for p in solos))
            raise UltimoAdmin(f"Es el único ADMIN activo de: {codigos}.")
    _cambiar_activa(user, False, "CUENTA_DESACTIVADA", actor, usuario_so)
    _cerrar_sesiones(user)


@transaction.atomic
def reactivar(user, *, actor=None, usuario_so=None) -> None:
    user = User.objects.select_for_update().get(pk=user.pk)
    _cambiar_activa(user, True, "CUENTA_REACTIVADA", actor, usuario_so)


@transaction.atomic
def clasificar(user, tipo, *, actor=None, usuario_so=None) -> None:
    """Tipo de una cuenta anterior al encargo 35. Solo las que no tienen; no reclasifica."""
    _validar_tipo(tipo)
    user = User.objects.select_for_update().get(pk=user.pk)
    if user.tipo is not None:
        raise ValidationError(f"La cuenta ya está clasificada como {user.tipo}.")
    otros = Membership.objects.filter(user=user).exclude(rol=roles.CLIENTE_OBSERVADOR)
    if tipo == User.EXTERNO and otros.exists():
        raise ValidationError(
            "Una cuenta externa solo puede ser CLIENTE_OBSERVADOR: revoque antes sus otros roles."
        )
    user.tipo = tipo
    user.save(update_fields=["tipo"])
    _auditar(
        "CUENTA_CLASIFICADA", "User", user.pk, actor, usuario_so,
        antes={"tipo": None}, despues={"usuario": user.username, "tipo": tipo},
    )  # fmt: skip


@transaction.atomic
def desbloquear(username: str, *, actor=None, usuario_so=None) -> None:
    """Borra los contadores de fallos de contraseña y de segundo factor."""
    IntentoLogin.objects.filter(clave=clave_de(username)).delete()
    user = User.objects.filter(username=username).first()
    if user is not None:
        borrar_cambio(user.pk)
        SegundoFactor.objects.filter(user=user).update(fallos=0, bloqueado_hasta=None)
    _auditar(
        "CUENTA_DESBLOQUEADA", "User", user.pk if user else "-", actor, usuario_so,
        despues={"usuario": username[:150]},
    )  # fmt: skip


def _exigir_autoridad_admin(actor) -> None:
    if actor is not None and not (actor.is_superuser and actor.is_active):
        raise SinAutoridad("administracion.admin: solo Dirección global")


def _quitar_lo_compartido(m: Membership) -> None:
    """SOFOS Viewer (ADR 0054): quien deja de ser Revisor pierde lo emitido; volver a serlo no lo devuelve.

    Sus respuestas se conservan. La plataforma no usa emisiones: ahí no hace nada.
    """
    if settings.VISOR_EMISIONES:
        m.emisiones_recibidas.all().delete()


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
    if not roles.puede(rol, "administracion.membresias"):
        anular_invitaciones(creador=user, project=project, actor=actor, usuario_so=usuario_so)
    creada = m is None
    if creada:
        m = Membership.objects.create(user=user, project=project, rol=rol)
    else:
        m.rol = rol
        m.save(update_fields=["rol"])
        if antes == roles.REVISOR and rol != roles.REVISOR:
            _quitar_lo_compartido(m)
    _auditar(
        "MEMBRESIA_ASIGNADA", "Membership", m.pk, actor, usuario_so, proyecto=project,
        antes=None if creada else {"usuario": user.username, "rol": antes},
        despues={"usuario": user.username, "rol": rol},
    )  # fmt: skip
    return m, creada


@transaction.atomic
def nombrar_administrador(user, *, usuario_so) -> bool:
    """Otorga «administrador general» y le da ADMIN en todos los proyectos. False si ya lo era."""
    _bloquear_proyectos(Project.objects.values("pk"))  # proyectos y luego cuenta, como `asignar`
    user = User.objects.select_for_update().get(pk=user.pk)
    if not user.is_active:
        raise ValidationError("La cuenta está desactivada.")
    if user.tipo != User.INTERNO:
        raise ValidationError("Solo una cuenta INTERNO puede ser administrador general.")
    nueva = not user.administra_viewer
    if nueva:
        user.administra_viewer = True
        user.save(update_fields=["administra_viewer"])
        _auditar(
            "ADMINISTRADOR_GENERAL_OTORGADO", "User", user.pk, None, usuario_so,
            antes={"administra_viewer": False},
            despues={"usuario": user.username, "administra_viewer": True},
        )  # fmt: skip
    # se repite aunque ya lo fuera: completa los proyectos que le falten
    suyos = Membership.objects.filter(user=user, rol=roles.ADMIN).values("project_id")
    for project in Project.objects.exclude(pk__in=suyos).order_by("pk"):
        asignar(user, project, roles.ADMIN, usuario_so=usuario_so)
    return nueva


@transaction.atomic
def quitar_administrador(user, *, conservar=(), usuario_so) -> tuple[list[str], list[str]] | None:
    """Quita «administrador general» y todas sus membresías ADMIN, salvo las de los códigos en `conservar`.

    Devuelve (códigos revocados, códigos conservados), o None si no lo era. Todo o nada: un código que no existe
    o donde no es ADMIN, ser el único administrador general o el único ADMIN activo de un proyecto que se iba a
    revocar (`UltimoAdmin`) no cambia nada.
    """
    if not User.objects.filter(pk=user.pk, administra_viewer=True).exists():
        return None
    _bloquear_proyectos(
        Membership.objects.filter(user=user, rol=roles.ADMIN).values("project_id")
    )  # proyectos y luego cuenta, como `asignar`
    anular_invitaciones(creador=user, usuario_so=usuario_so)  # si no se puede quitar, se deshace
    generales = list(User.objects.select_for_update().filter(administra_viewer=True).order_by("pk"))
    propio = next((u for u in generales if u.pk == user.pk), None)
    if propio is None:
        return None
    if not any(u.is_active and u.pk != propio.pk for u in generales):
        raise UltimoAdmin("Es el único administrador general: nombre antes a otro.")
    suyas = {
        m.project.codigo: m.project
        for m in Membership.objects.filter(user=propio, rol=roles.ADMIN).select_related("project")
    }
    if ajenos := sorted(set(conservar) - set(suyas)):
        raise ValidationError(
            f"No existe o no es ADMIN ahí: {', '.join(ajenos)}. No se cambió nada."
        )
    propio.administra_viewer = False
    propio.save(update_fields=["administra_viewer"])
    _auditar(
        "ADMINISTRADOR_GENERAL_QUITADO", "User", propio.pk, None, usuario_so,
        antes={"administra_viewer": True},
        despues={"usuario": propio.username, "administra_viewer": False},
    )  # fmt: skip
    revocadas = sorted(set(suyas) - set(conservar))
    for codigo in revocadas:
        revocar(propio, suyas[codigo], usuario_so=usuario_so)
    return revocadas, sorted(set(conservar))


@transaction.atomic
def asignar_admins_de_proyecto_nuevo(project, *, creador=None, actor=None, usuario_so=None) -> None:
    """ADMIN de un proyecto recién creado: quien lo crea y los administradores generales (ADR 0055).

    Es la única vía para ser ADMIN sin comando, y solo sirve en un proyecto sin ninguna membresía.
    """
    _bloquear_proyectos([project.pk])
    if Membership.objects.filter(project=project).exists():
        raise ValidationError("El proyecto ya tiene personas.")
    personas = list(User.objects.filter(administra_viewer=True).order_by("pk"))
    if creador is not None and creador.pk not in {u.pk for u in personas}:
        personas.append(User.objects.get(pk=creador.pk))
    for user in personas:
        if user.tipo != User.INTERNO:
            raise ValidationError("Solo una cuenta INTERNO puede administrar un proyecto.")
        m = Membership.objects.create(user=user, project=project, rol=roles.ADMIN)
        _auditar(
            "MEMBRESIA_ASIGNADA", "Membership", m.pk, actor, usuario_so, proyecto=project,
            despues={"usuario": user.username, "rol": roles.ADMIN},
        )  # fmt: skip


def incidencias_abiertas(user, project) -> int:
    if not apps.is_installed("seguimiento"):  # SOFOS Viewer no lo instala (ADR 0054)
        return 0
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
    anular_invitaciones(creador=user, project=project, actor=actor, usuario_so=usuario_so)
    abiertas = incidencias_abiertas(user, project)
    pk, rol = m.pk, m.rol
    m.delete()
    _auditar(
        "MEMBRESIA_REVOCADA", "Membership", pk, actor, usuario_so, proyecto=project,
        antes={"usuario": user.username, "rol": rol},
        despues={"usuario": user.username, "rol": None, "incidencias_abiertas": abiertas},
    )  # fmt: skip
    return abiertas
