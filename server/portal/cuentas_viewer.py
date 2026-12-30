"""Atender las cuentas por asignar en SOFOS Viewer (encargo 62). Solo Administradores de un proyecto activo.

Funciona con el registro libre apagado: las cuentas que ya se crearon se siguen atendiendo.
"""

from __future__ import annotations

from accounts import invitaciones, registro_libre
from accounts.acceso import SinPermiso
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from portal.acceso import SinAcceso, con_sesion
from portal.templatetags.viewer import rol_viewer

MSJ_ATENDIDA = "Esa cuenta ya fue atendida."
MSJ_PROYECTO = "Elija un proyecto."
MSJ_ROL = "Ese rol no se puede ofrecer desde aquí."
_BARRA = {"proyecto": None, "seccion": "inicio"}


def _proyectos(request) -> list:
    proyectos = registro_libre.proyectos_administrados(request.user)
    if not proyectos:
        raise SinAcceso
    return proyectos


def _atendida(request):
    messages.info(request, MSJ_ATENDIDA)
    return redirect("portal:inicio")


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@con_sesion
def asignar(request, uid: int):
    proyectos = _proyectos(request)
    cuenta = registro_libre.pendientes().filter(pk=uid).first()
    if cuenta is None:
        return _atendida(request)
    roles_ofrecidos = invitaciones.roles_ofrecidos()
    errores, error, estado = {}, "", 200
    elegido_p, elegido_r = "", roles_ofrecidos[0]
    if request.method == "POST":
        elegido_p = request.POST.get("proyecto", "")
        elegido_r = request.POST.get("rol", "")
        project = next((p for p in proyectos if str(p.pk) == elegido_p), None)
        if project is None:
            errores["proyecto"] = MSJ_PROYECTO
        if elegido_r not in roles_ofrecidos:
            errores["rol"] = MSJ_ROL
        if not errores:
            try:
                registro_libre.asignar(request.user, cuenta.pk, project, elegido_r)
            except registro_libre.YaAtendida:
                return _atendida(request)
            except SinPermiso:
                error = "No administra ese proyecto."
            except ValidationError as e:
                error = " ".join(e.messages)
            else:
                nombre = cuenta.get_full_name() or cuenta.username
                aviso = "Avísele por correo." if cuenta.email else "Avísele."
                messages.success(
                    request,
                    f"{nombre} quedó en {project.codigo} como {rol_viewer(elegido_r)}. {aviso}",
                )
                return redirect("portal:inicio")
        estado = 422
    contexto = {
        "barra": _BARRA,
        "sin_nav": True,
        "cuenta": cuenta,
        "nombre": cuenta.get_full_name() or cuenta.username,
        "proyectos": proyectos,
        "elegido_p": elegido_p,
        "roles": [(r, rol_viewer(r)) for r in roles_ofrecidos],
        "elegido_r": elegido_r,
        "errores": errores,
        "error": error,
    }
    return render(request, "viewer/cuenta_asignar.html", contexto, status=estado)


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@con_sesion
def rechazar(request, uid: int):
    _proyectos(request)
    cuenta = registro_libre.pendientes().filter(pk=uid).first()
    if cuenta is None:
        return _atendida(request)
    if request.method == "POST":
        try:
            registro_libre.rechazar(request.user, cuenta.pk)
        except registro_libre.YaAtendida:
            return _atendida(request)
        messages.success(request, f"Se rechazó la cuenta {cuenta.username}.")
        return redirect("portal:inicio")
    contexto = {
        "barra": _BARRA,
        "sin_nav": True,
        "cuenta": cuenta,
        "nombre": cuenta.get_full_name() or cuenta.username,
    }
    return render(request, "viewer/cuenta_rechazar.html", contexto)
