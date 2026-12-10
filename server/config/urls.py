from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from registro.api import api


def health(request):
    return JsonResponse({"ok": True})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health),
    path("api/", api.urls),
]
