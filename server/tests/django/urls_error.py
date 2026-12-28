"""URLs de prueba (E41 T3): una vista que falla, más las de la aplicación."""

from config.urls import handler404  # noqa: F401
from config.urls import urlpatterns as base
from django.urls import path


def falla(request):
    raise RuntimeError("SECRETO-FIXTURE de la excepcion")


urlpatterns = [path("_prueba/falla/", falla), *base]
