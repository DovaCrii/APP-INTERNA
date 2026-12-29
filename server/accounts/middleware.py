"""Sesión limitada (encargo 35): falta cambiar la clave temporal o pasar el segundo factor.

Vale para toda vista, también las que se agreguen: se niega por omisión y se abre solo lo listado. HTML: 302 a
la pantalla que falta (con `HX-Request`, 401 y `HX-Redirect`). API: 403. Una vista de datos fuera de `/api/`
declara `codigo_restringido` (p. ej. 401) para responder sin redirección.
"""

from __future__ import annotations

from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import logout
from django.http import HttpResponse, JsonResponse
from django.urls import reverse

from accounts import totp
from accounts.models import User

#: rutas de API que sirven para salir o volver a ingresar
_API_ABIERTAS = ("/api/auth/csrf", "/api/auth/login", "/api/auth/logout")

_VISTAS_ABIERTAS = ("portal:salir", "portal:invitacion")

FALTA_CLAVE = "Debe cambiar su contraseña antes de continuar."
FALTA_FACTOR = "Debe activar el segundo factor antes de continuar."
SIN_VERIFICAR = "Vuelva a ingresar."


class RestriccionDeCuenta:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        user = request.user
        if not user.is_authenticated or request.path.startswith((settings.STATIC_URL, "/health/")):
            return None
        nombre = request.resolver_match.view_name
        es_api = request.path_info.startswith("/api/")
        # `invitacion`: su código viaja en la query y no debe copiarse a `next`
        if nombre in _VISTAS_ABIERTAS or request.path_info in _API_ABIERTAS:
            return None

        factor = totp.factor_activo(user)
        if factor is not None and not totp.sesion_verificada(request, factor):
            logout(request)  # sesión anterior a la activación o abierta sin pasar el código
            return _negar(request, view_func, es_api, SIN_VERIFICAR, "portal:ingresar", 401)
        if user.debe_cambiar_clave:
            if nombre == "portal:contrasena":
                request.cuenta_limitada = True  # la cabecera no ofrece lo que solo devolvería aquí
                return None
            return _negar(request, view_func, es_api, FALTA_CLAVE, "portal:contrasena", 403)
        if factor is None and _exige_factor(user):
            if nombre == "portal:segundo_factor":
                request.cuenta_limitada = True
                return None
            return _negar(request, view_func, es_api, FALTA_FACTOR, "portal:segundo_factor", 403)
        return None


def _exige_factor(user) -> bool:
    # solo EXTERNO queda fuera (ADR 0049): una cuenta sin clasificar no entra con la clave sola
    return settings.SEGUNDO_FACTOR_OBLIGATORIO and user.tipo != User.EXTERNO


def _negar(request, view_func, es_api, detalle, destino, estado_api):
    propio = getattr(view_func, "codigo_restringido", None)
    if es_api or propio:
        return JsonResponse({"detalle": detalle}, status=propio or estado_api)
    url = reverse(destino)
    if request.method == "GET":
        url += "?" + urlencode({"next": request.get_full_path()}, safe="/")
    if request.headers.get("HX-Request"):
        respuesta = HttpResponse(status=401)
        respuesta["HX-Redirect"] = url
        return respuesta
    respuesta = HttpResponse(status=302)
    respuesta["Location"] = url
    return respuesta
