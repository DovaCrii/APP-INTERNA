"""Pantallas de entrada (encargo 31; ADR 0040 §2 con la precisión del 2026-12-22)."""

from __future__ import annotations

from urllib.parse import urlsplit

from accounts import bloqueo, roles, totp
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
from django.views.decorators.http import require_http_methods, require_POST, require_safe
from seguimiento import mandante
from topografia import presentacion

from portal import consultas, cuenta
from portal.acceso import con_sesion, vista_proyecto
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


@require_safe
@con_sesion
def inicio(request):
    proyectos = consultas.proyectos_de(request.user)
    ids = consultas.con_topografia(proyectos)
    recientes = consultas.levantamientos_recientes(ids)
    ids_visor = consultas.con_visor(proyectos)
    contexto = {
        "barra": barra_de_plataforma("inicio"),
        "proyectos": proyectos,
        "ve_topografia": bool(ids),
        "recientes": recientes,
        "ultimo": consultas.ultimo(recientes),
        "ve_visor": bool(ids_visor),
        "archivos": consultas.archivos_recientes(ids_visor),
        "fixture": presentacion.en_linea("fixture", "FIXTURE"),
    }
    return render(request, "portal/inicio.html", contexto)


@require_safe
@vista_proyecto()
def resumen(request, project, rol):
    visibles = modulos.modulos_visibles(rol, project.codigo)
    secciones = [m for m in visibles if m["zona"] == modulos.SECCIONES]
    interno = roles.puede(rol, "topo.ver")
    compartidas, ocultas = 0, False
    if rol == roles.CLIENTE_OBSERVADOR:
        filas, ocultas = mandante.lista(project)
        compartidas = len(filas)
    contexto = {
        "compartidas": compartidas,
        "ocultas": ocultas,
        "project": project,
        "estado": consultas.ETIQUETA_ESTADO_PROYECTO.get(project.estado, project.estado),
        "rol_etiqueta": modulos.ETIQUETA_ROL.get(rol, rol),
        "mandante": rol == roles.CLIENTE_OBSERVADOR,
        "secciones": [m for m in secciones if m["clave"] != "resumen"],
        "recientes": consultas.levantamientos_recientes([project.pk]) if interno else [],
        "fixture": presentacion.en_linea("fixture", "FIXTURE"),
        "barra": {
            "proyecto": project,
            "rol": rol,
            "rol_etiqueta": modulos.ETIQUETA_ROL.get(rol, rol),
            "modulos": visibles,
            "secciones": secciones,
            "seccion": "resumen",
            "seccion_es_pagina": True,  # la sección es la página misma: `aria-current`, no solo «ramo»
            "levantamientos": presentacion.levantamientos_por_georreferencia(project)
            if interno
            else None,
        },
    }
    return render(request, "portal/resumen.html", contexto)
