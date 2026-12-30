from django.urls import path

from visor import entrega, miniaturas, vistas

app_name = "visor"

urlpatterns = [
    path("", vistas.lista, name="visor"),
    path("<int:archivo>/", vistas.abrir, name="abrir"),
    path("miniatura/<uuid:uuid>/", miniaturas.miniatura, name="miniatura"),
    path("datos/<uuid:uuid>/<path:ruta>", entrega.datos, name="datos"),
]
