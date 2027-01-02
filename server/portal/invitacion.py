"""Aceptar una invitación (encargo 35-ext). Pública; todas sus respuestas van con `no-store`."""

from __future__ import annotations

from accounts import invitaciones
from core import modulos
from django.conf import settings
from django.contrib.auth import login
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from django.views.decorators.http import require_http_methods

from portal.formularios import FormularioAceptar

#: en la sesión queda la huella del código, nunca el código
SESION = "jej_invitacion"


def _no_sirve(request):
    request.session.pop(SESION, None)
    return render(request, "portal/invitacion.html", {"modo": "invalido"}, status=404)


def _errores(datos) -> dict:
    if datos["password"] != datos["repetir"]:
        return {"repetir": ["Las contraseñas no coinciden."]}
    return {}


@sensitive_post_parameters("password", "repetir")
@sensitive_variables()
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def aceptar(request):
    if "t" in request.GET:  # fuera de la barra de direcciones antes de mostrar nada
        request.session[SESION] = invitaciones.huella(request.GET["t"])
        return redirect("portal:invitacion")
    if request.user.is_authenticated:
        return render(request, "portal/invitacion.html", {"modo": "con_sesion"})
    huella = request.session.get(SESION)
    inv = invitaciones.vigente(huella)
    if inv is None:
        return _no_sirve(request)
    errores, estado = {}, 200
    if request.method == "POST":
        formulario = FormularioAceptar(request.POST)
        if formulario.is_valid():
            errores = _errores(formulario.cleaned_data)
        else:
            errores = {c: list(e) for c, e in formulario.errors.items()}
        if not errores:
            try:
                user = invitaciones.aceptar(huella, formulario.cleaned_data["password"])
            except invitaciones.EnlaceInvalido:
                return _no_sirve(request)
            except ValidationError as e:
                errores = {"password": e.messages}
            else:
                login(request, user, backend="accounts.backends.BackendConBloqueo")
                request.session.pop(SESION, None)
                return redirect("portal:inicio")  # sigue a activar el segundo factor
        estado = 422
    contexto = {
        "modo": "crear",
        "inv": inv,
        "rol": modulos.ETIQUETA_ROL.get(inv.rol, inv.rol),
        "errores": errores,
        "factor_obligatorio": settings.SEGUNDO_FACTOR_OBLIGATORIO,
        "foco": "password" if "password" in errores else "repetir" if errores else "",
    }
    return render(request, "portal/invitacion.html", contexto, status=estado)
