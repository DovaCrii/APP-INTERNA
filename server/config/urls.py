from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from registro.api import api
from seguimiento.api import api as api_seguimiento


def health(request):
    return JsonResponse({"ok": True})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health),
    path("api/v1/", api_seguimiento.urls),
    path("api/", api.urls),
    path("proyectos/<str:codigo>/topografia/", include("topografia.urls")),
]
