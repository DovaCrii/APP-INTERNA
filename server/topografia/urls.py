from django.urls import path

from topografia import vistas

app_name = "topografia"

urlpatterns = [
    path("<int:pk>/", vistas.detalle_levantamiento, name="levantamiento"),
]
