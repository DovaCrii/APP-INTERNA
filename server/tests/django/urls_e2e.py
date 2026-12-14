"""URLconf de prueba: monta la ruta de inicio de sesión E2E sin depender de los ajustes con que arrancó pytest."""

from core import e2e
from django.urls import path

urlpatterns = [path("_e2e/login/<str:username>/", e2e.login_e2e)]
