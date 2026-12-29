"""Rutas del servidor FIXTURE `prod_local.py`: las de la aplicación más una que falla a propósito (500).

Solo la carga `prod_local_ajustes`; en producción no existe.
"""

from config.urls import handler404
from config.urls import urlpatterns as rutas
from django.urls import path


def fallo(request):
    raise RuntimeError("fallo FIXTURE para probar la página 500")


urlpatterns = [*rutas, path("_fx/500/", fallo)]

__all__ = ["handler404", "urlpatterns"]
