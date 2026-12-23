from django.urls import include, path

from portal import urls_proyecto, vistas

app_name = "portal"

urlpatterns = [
    path("", vistas.ingresar, name="portada"),
    path("ingresar/", vistas.ingresar, name="ingresar"),
    path("salir/", vistas.salir, name="salir"),
    path("inicio/", vistas.inicio, name="inicio"),
    path(urls_proyecto.PREFIJO, include(urls_proyecto.urlpatterns)),
]
