from core import e2e
from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from portal.urls_proyecto import PREFIJO
from registro.api import api
from seguimiento.api import api as api_seguimiento


def health(request):
    return JsonResponse({"ok": True})


health.sin_no_store = True  # sonda sin datos: queda fuera de `no-store` (portal.acceso)


handler404 = "portal.acceso.pagina_404"

urlpatterns = [
    path("health/", health),
    path("api/v1/", api_seguimiento.urls),
    path("api/", api.urls),
    path("", include("portal.urls")),
    path(f"{PREFIJO}topografia/", include("topografia.urls")),
    path(f"{PREFIJO}seguimiento/", include("seguimiento.urls")),
    path(f"{PREFIJO}visor/", include("visor.urls")),
]

if settings.DEBUG or settings.ADMIN_DJANGO:  # ADR 0040 §3: apagado responde 404
    urlpatterns.append(path("admin/", admin.site.urls))

if (
    settings.E2E_LOGIN
):  # solo con config.settings.e2e (DEBUG y JEJ_E2E_LOGIN=1); nunca en producción
    urlpatterns.append(path("_e2e/login/<str:username>/", e2e.login_e2e))
