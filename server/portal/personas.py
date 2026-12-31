"""Sección «Personas» de un proyecto (encargo 35-ext, maqueta aprobada). Solo quien tiene `administracion.membresias`."""

from __future__ import annotations

from accounts import invitaciones, roles, servicios
from accounts.models import Invitacion, Membership, User
from core import modulos
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from portal.acceso import pagina_403, vista_proyecto
from portal.formularios import FormularioInvitar, FormularioPersona, FormularioRol

_con_permiso = vista_proyecto(invitaciones.PERMISO)


def _contexto(user, project, rol: str, es_lista: bool = False, **extra) -> dict:
    visibles = modulos.modulos_visibles(rol, project.codigo)
    return {
        "project": project,
        "puede_invitar": servicios.puede_invitar_cuentas(user),
        "roles": [(r, modulos.ETIQUETA_ROL[r]) for r in invitaciones.roles_ofrecidos()],
        "barra": {
            "proyecto": project,
            "rol": rol,
            "rol_etiqueta": modulos.ETIQUETA_ROL.get(rol, rol),
            "modulos": visibles,
            "secciones": [m for m in visibles if m["zona"] == modulos.SECCIONES],
            "seccion": "personas",
            "seccion_es_pagina": es_lista,
            "levantamientos": None,
        },
        **extra,
    }


def _estado(user: User) -> tuple[str, str]:
    """(nivel de `core.estados`, palabra)."""
    if not user.is_active:
        return "sin-dato", "Desactivada"
    factor = getattr(user, "segundo_factor", None)
    sin_factor = factor is None or factor.activado_en is None
    if settings.SEGUNDO_FACTOR_OBLIGATORIO and user.tipo == User.INTERNO and sin_factor:
        return "advertencia", "Falta segundo factor"
    return "correcto", "Activa"


def _filas(project) -> list[dict]:
    membresias = (
        Membership.objects.filter(project=project)
        .select_related("user", "user__segundo_factor")
        .order_by("user__username")
    )
    filas = []
    for m in membresias:
        nivel, palabra = _estado(m.user)
        es_admin = m.rol == roles.ADMIN
        filas.append(
            {
                "id": m.pk,
                "nombre": m.user.get_full_name() or m.user.username,
                "usuario": m.user.username,
                "rol": modulos.ETIQUETA_ROL.get(m.rol, m.rol),
                "rol_codigo": m.rol,
                "nivel": nivel,
                "estado": palabra,
                "admin": es_admin,
                "cambia_rol": not es_admin and m.user.tipo == User.INTERNO,
            }
        )
    return filas


@_con_permiso
def lista(request, project, rol):
    ahora = timezone.now()
    pendientes = [
        {
            "id": i.pk,
            "nombre": i.nombre,
            "usuario": i.usuario,
            "rol": modulos.ETIQUETA_ROL.get(i.rol, i.rol),
            "rol_codigo": i.rol,
            "vence": i.vence,
            "vencida": i.vence <= ahora,
        }
        for i in invitaciones.pendientes(project)
    ]
    contexto = _contexto(
        request.user, project, rol, es_lista=True, filas=_filas(project), pendientes=pendientes
    )
    return render(request, "portal/personas/lista.html", contexto)


def _volver(project):
    return redirect("portal:personas", codigo=project.codigo)


def _errores_de(formulario) -> str:
    return " ".join(e for errores in formulario.errors.values() for e in errores)


def _enlace(request, project, rol, inv, token):
    """El enlace se muestra una vez, en la respuesta misma: no se guarda en la sesión."""
    url = request.build_absolute_uri(reverse("portal:invitacion")) + "?t=" + token
    contexto = _contexto(request.user, project, rol, inv=inv, enlace=url)
    return render(request, "portal/personas/enlace.html", contexto)


def _formulario(request, project, rol, plantilla, clase, accion):
    """Invitar y agregar: GET muestra, POST ejecuta `accion(datos)`; un rechazo vuelve con 422."""
    error, datos, estado, campos = "", {}, 200, {}
    if request.method == "POST":
        formulario = clase(request.POST)
        datos = request.POST
        try:
            if "tipo" in request.POST:  # el tipo lo fija el servidor
                raise ValidationError("El tipo de cuenta no se elige.")
            if not formulario.is_valid():
                campos = {c: " ".join(e) for c, e in formulario.errors.items()}
                raise ValidationError(_errores_de(formulario))
            return accion(formulario.cleaned_data)
        except ValidationError as e:
            error, estado = " ".join(e.messages), 422
    # un rechazo del servicio es del usuario pedido: la pantalla de SOFOS Viewer lo muestra junto a ese campo
    campos = campos or ({"usuario": error} if error else {})
    contexto = _contexto(request.user, project, rol, error=error, datos=datos, campos=campos)
    return render(request, plantilla, contexto, status=estado)


@_con_permiso
@require_http_methods(["GET", "HEAD", "POST"])
def invitar(request, project, rol):
    if not servicios.puede_invitar_cuentas(request.user):
        return pagina_403(request)

    def crear(d):
        inv, token = invitaciones.crear(project, request.user, **d)
        return _enlace(request, project, rol, inv, token)

    plantilla = "portal/personas/invitar.html"
    return _formulario(request, project, rol, plantilla, FormularioInvitar, crear)


@_con_permiso
@require_http_methods(["GET", "HEAD", "POST"])
def agregar(request, project, rol):
    def sumar(d):
        invitaciones.agregar_existente(project, request.user, **d)
        messages.success(request, f"Se agregó a {d['usuario']}.")
        if settings.SOFOS_VIEWER and d["rol"] == "REVISOR":
            messages.info(
                request, "Ya tiene acceso al proyecto. Verá un archivo cuando se lo emita."
            )
        return _volver(project)

    plantilla = "portal/personas/agregar.html"
    return _formulario(request, project, rol, plantilla, FormularioPersona, sumar)


def _membresia(project, mid: int) -> Membership:
    """Membresía de ESTE proyecto y no ADMIN; ADMIN se administra por comando (404 en ambos casos)."""
    m = (
        Membership.objects.select_related("user")
        .filter(project=project, pk=mid)
        .exclude(rol=roles.ADMIN)
        .first()
    )
    if m is None:
        raise Http404
    return m


@_con_permiso
@require_http_methods(["GET", "HEAD", "POST"])
def cambiar_rol(request, project, rol, mid: int):
    m = _membresia(project, mid)
    if m.user.tipo != User.INTERNO:
        raise Http404
    error, estado = "", 200
    if request.method == "POST":
        formulario = FormularioRol(request.POST)
        nuevo = formulario.cleaned_data.get("rol") if formulario.is_valid() else None
        if nuevo not in invitaciones.roles_ofrecidos():
            error, estado = "Ese rol no se puede ofrecer desde aquí.", 422
        elif nuevo == m.rol:
            messages.info(request, "El rol no cambió.")
            return _volver(project)
        else:
            servicios.asignar(m.user, project, nuevo, actor=request.user)
            messages.success(request, f"Rol de {m.user.username} actualizado.")
            return _volver(project)
    actual = modulos.ETIQUETA_ROL.get(m.rol, m.rol)
    contexto = _contexto(request.user, project, rol, m=m, error=error, actual=actual)
    return render(request, "portal/personas/rol.html", contexto, status=estado)


def _aviso_incidencias(n: int) -> str:
    if not n:
        return ""
    if n == 1:
        return "Tiene 1 incidencia abierta a su nombre. No se reasigna sola."
    return f"Tiene {n} incidencias abiertas a su nombre. No se reasignan solas."


@_con_permiso
@require_http_methods(["GET", "HEAD", "POST"])
def quitar(request, project, rol, mid: int):
    m = _membresia(project, mid)
    if request.method == "POST":
        servicios.revocar(m.user, project, actor=request.user)
        messages.success(request, f"{m.user.username} ya no tiene acceso al proyecto.")
        return _volver(project)
    abiertas = servicios.incidencias_abiertas(m.user, project)
    contexto = _contexto(request.user, project, rol, m=m, aviso=_aviso_incidencias(abiertas))
    return render(request, "portal/personas/quitar.html", contexto)


def _invitacion(project, iid: int) -> Invitacion:
    inv = invitaciones.pendientes(project).filter(pk=iid).first()
    if inv is None:
        raise Http404
    return inv


@_con_permiso
@require_POST
def otro_enlace(request, project, rol, iid: int):
    if not servicios.puede_invitar_cuentas(request.user):
        return pagina_403(request)
    inv = _invitacion(project, iid)
    try:
        nueva, token = invitaciones.rehacer(inv, request.user)
    except ValidationError as e:
        messages.error(request, " ".join(e.messages))
        return _volver(project)
    return _enlace(request, project, rol, nueva, token)


@_con_permiso
@require_POST
def anular(request, project, rol, iid: int):
    inv = _invitacion(project, iid)
    invitaciones.anular(inv, request.user)
    messages.success(request, f"Invitación de {inv.usuario} anulada.")
    return _volver(project)
