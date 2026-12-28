"""Control de acceso común de las pantallas (encargo 31, T2; ADR 0040 §3 y ADR 0043).

Reglas: la sesión se revisa ANTES de buscar el proyecto (sin sesión no se distingue un proyecto real de uno
inexistente). Anónimo: 302 a ingresar con `next` (con `HX-Request`, 401 y `HX-Redirect`). No miembro o proyecto
inexistente: 404. Mandante sin la acción: 404. Interno sin la acción: 403. Las vistas de API no usan este módulo.
"""

from __future__ import annotations

from functools import wraps

from accounts import roles
from accounts.acceso import rol_de
from core import seguridad
from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.http import Http404, HttpResponse
from django.shortcuts import render
from projects.models import Project


class SinAcceso(Http404):
    """404 que responde a un permiso (no miembro o rol sin la acción): queda en el registro de seguridad."""


def pagina_403(request):
    return render(request, "core/403.html", status=403)


def pagina_404(request, exception=None):
    """404 propio: nunca lleva la ruta pedida ni datos de proyecto. Es también `handler404`."""
    return render(request, "core/404.html", status=404)


def _sin_sesion(request):
    redireccion = redirect_to_login(request.get_full_path())  # usa LOGIN_URL
    if request.headers.get("HX-Request"):
        respuesta = HttpResponse(status=401)
        respuesta["HX-Redirect"] = redireccion.url
        return respuesta
    return redireccion


def con_sesion(vista):
    """Exige sesión; un `Http404` de la vista se dibuja con la página propia (también con DEBUG)."""

    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return _sin_sesion(request)
        try:
            respuesta = vista(request, *args, **kwargs)
        except SinAcceso:
            seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=404)
            return pagina_404(request)
        except Http404:
            return pagina_404(request)
        if respuesta.status_code == 403:
            seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=403)
        return respuesta

    return envoltura


def proyecto_visible(user, codigo: str) -> tuple[Project, str]:
    """(proyecto, rol) si la persona es miembro; `Http404` si no lo es o el proyecto no existe."""
    project = Project.objects.filter(codigo=codigo).first()
    rol = rol_de(user, project) if project else None
    if rol is None:
        raise SinAcceso
    return project, rol


def vista_proyecto(
    accion: str | None = None, solo_internos: bool = False, solo_mandante: bool = False
):
    """Vista de un proyecto: `vista(request, project, rol, **kwargs)`. Sin `accion` basta con ser miembro.

    `solo_internos` deja fuera al Mandante (404) donde la matriz no tiene una acción que lo exprese;
    `solo_mandante`, a los roles internos (404: forma cruzada, ADR 0042).
    """

    def decorador(vista):
        @wraps(vista)
        def envoltura(request, codigo, *args, **kwargs):
            project, rol = proyecto_visible(request.user, codigo)
            if solo_internos and rol == roles.CLIENTE_OBSERVADOR:
                raise SinAcceso
            if solo_mandante and rol != roles.CLIENTE_OBSERVADOR:
                raise SinAcceso
            if accion and not roles.puede(rol, accion):
                if rol == roles.CLIENTE_OBSERVADOR:
                    raise SinAcceso
                return pagina_403(request)
            return vista(request, project, rol, *args, **kwargs)

        return con_sesion(envoltura)

    return decorador


def entorno(request) -> dict:
    """Procesador de contexto: mientras el entorno no sea PRODUCCION, las páginas lo anuncian."""
    return {"entorno_prueba": settings.ENTORNO != "PRODUCCION"}


def sin_cache_con_sesion(get_response):
    """Nada servido con sesión queda en caché (`no-store`): «Atrás» no lo muestra tras salir.

    El HTML siempre; lo demás (JSON, descargas) solo si no trae su propio `Cache-Control`.
    """

    def middleware(request):
        respuesta = get_response(request)
        usuario = getattr(request, "user", None)
        vista = getattr(request.resolver_match, "func", None)
        if getattr(vista, "sin_no_store", False):
            return respuesta
        if usuario is not None and usuario.is_authenticated:
            es_html = respuesta.get("Content-Type", "").startswith("text/html")
            if es_html or not respuesta.has_header("Cache-Control"):
                respuesta["Cache-Control"] = "no-store"
        return respuesta

    return middleware
