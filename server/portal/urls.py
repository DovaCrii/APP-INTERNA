from django.urls import include, path

from portal import cuenta, ingreso, invitacion, urls_proyecto, vistas

app_name = "portal"

urlpatterns = [
    path("", ingreso.ingresar, name="portada"),
    path("ingresar/", ingreso.ingresar, name="ingresar"),
    path("salir/", ingreso.salir, name="salir"),
    path("invitacion/", invitacion.aceptar, name="invitacion"),
    path("ingresar/codigo/", cuenta.codigo, name="codigo"),
    path("cuenta/contrasena/", cuenta.contrasena, name="contrasena"),
    path("cuenta/segundo-factor/", cuenta.segundo_factor, name="segundo_factor"),
    path("inicio/", vistas.inicio, name="inicio"),
    path(urls_proyecto.PREFIJO, include(urls_proyecto.urlpatterns)),
]
