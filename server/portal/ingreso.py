"""Ingreso, salida y error CSRF (encargo 31; ADR 0040 §2 con la precisión del 2026-12-22).

No importa módulos de la plataforma: también los usa SOFOS Viewer (ADR 0054).
"""

from __future__ import annotations

from urllib.parse import urlsplit

from accounts import bloqueo, totp
from core import modulos
from core.entradas import tiene_caracter_no_permitido
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods, require_POST

from portal import cuenta
from portal.formularios import LARGO_USUARIO_MAX, FormularioIngreso

MSJ_CREDENCIALES = "Usuario o contraseña incorrectos."
MSJ_BLOQUEO = (
    "Demasiados intentos fallidos con este usuario. Espere {n} {unidad} o pida ayuda al "
    "administrador."
)
MSJ_CSRF = "El formulario venció o se abrió en otra pestaña. Vuelva a abrir la página e inténtelo de nuevo."
MSJ_CONTINUAR = "Ingrese para continuar."
MSJ_CERRADA = "Sesión cerrada."


def destino_valido(request, destino: str) -> str | None:
    """`next` del mismo host, que empieza con «/» y no es la portada ni las rutas de entrada y salida."""
    if tiene_caracter_no_permitido(destino):
        return None
    if not destino.startswith("/") or not url_has_allowed_host_and_scheme(
        destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return None
    propias = {
        reverse(f"portal:{n}") for n in ("portada", "ingresar", "salir", "codigo", "invitacion")
    }
    return None if urlsplit(destino).path in propias else destino


@sensitive_post_parameters("password")
@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
def ingresar(request):
    es_envio = request.method == "POST"
    destino = destino_valido(request, (request.POST if es_envio else request.GET).get("next", ""))
    if request.user.is_authenticated:
        return redirect(destino or "portal:inicio")
    request.session.pop(cuenta.PENDIENTE, None)  # volver a Ingresar abandona el código pendiente

    contexto = {"destino": destino or "", "usuario": "", "errores": {}, "error": ""}
    estado = 200
    if es_envio:
        formulario = FormularioIngreso(request.POST)
        valido = formulario.is_valid()
        nombre = formulario.cleaned_data.get("username", "")
        if len(nombre) <= LARGO_USUARIO_MAX:
            contexto["usuario"] = nombre
        faltan = {
            campo: formulario.errors[campo][0]
            for campo in formulario.fields
            if formulario.has_error(campo, code="required")
        }
        if faltan:
            contexto["errores"] = faltan
        elif not valido or len(nombre) > LARGO_USUARIO_MAX:
            contexto["error"] = (
                MSJ_CREDENCIALES  # carácter nulo o demasiado largo: no es una cuenta
            )
        else:
            clave = formulario.cleaned_data["password"]
            usuario = authenticate(request, username=nombre, password=clave)
            if usuario is not None:
                if totp.factor_activo(usuario) is not None:  # aún sin sesión: falta el código
                    cuenta.dejar_pendiente(request, usuario, destino)
                    return redirect("portal:codigo")
                login(request, usuario)
                return redirect(destino or "portal:inicio")
            if bloqueo.esta_bloqueado(nombre):
                # el plazo puede vencer entre las dos consultas: nunca «0 minutos»
                n = max(1, bloqueo.minutos_restantes(nombre))
                contexto["error"] = MSJ_BLOQUEO.format(
                    n=n, unidad="minuto" if n == 1 else "minutos"
                )
                estado = 429
            else:
                contexto["error"] = MSJ_CREDENCIALES

    contexto["avisos"] = [str(m) for m in messages.get_messages(request)]
    if destino and not es_envio:
        contexto["avisos"].append(MSJ_CONTINUAR)
    hay_error = bool(contexto["errores"] or contexto["error"])
    contexto.update(
        # la escena se anima solo al llegar por GET; tras un error aparece completa y quieta
        animar=not es_envio,
        enfocar=hay_error,
        max_fallos=settings.LOGIN_MAX_FALLOS,
        minutos_bloqueo=settings.LOGIN_BLOQUEO_SEGUNDOS // 60,
        registro=settings.REGISTRO_LIBRE,
    )
    return render(request, "portal/ingreso.html", contexto, status=estado)


@require_POST
@never_cache
def salir(request):
    logout(request)
    messages.info(request, MSJ_CERRADA)
    return redirect("portal:ingresar")


def fallo_csrf(request, reason=""):
    """`CSRF_FAILURE_VIEW`: texto propio, sin el motivo técnico."""
    contexto = {
        "titulo": MSJ_CSRF,
        "detalle": "",
        "salida": reverse("portal:ingresar"),
        "salida_texto": "Ir a Ingresar",
    }
    return render(request, "core/error.html", contexto, status=403)


def barra_de_plataforma(seccion: str) -> dict:
    """Barra lateral fuera de un proyecto: solo las entradas de plataforma."""
    return {"proyecto": None, "modulos": modulos.modulos_visibles(None, None), "seccion": seccion}
