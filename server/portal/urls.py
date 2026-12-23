from django.urls import include, path

from portal import urls_proyecto, vistas

app_name = "portal"

urlpatterns = [
    path("ingresar/", vistas.ingresar, name="ingresar"),
    path(urls_proyecto.PREFIJO, include(urls_proyecto.urlpatterns)),
]
