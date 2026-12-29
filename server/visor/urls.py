from django.urls import path

from visor import entrega, vistas

app_name = "visor"

urlpatterns = [
    path("", vistas.lista, name="visor"),
    path("<int:archivo>/", vistas.abrir, name="abrir"),
    path("datos/<uuid:uuid>/<path:ruta>", entrega.datos, name="datos"),
]
