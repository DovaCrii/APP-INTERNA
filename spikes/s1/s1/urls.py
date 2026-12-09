from django.urls import path

from core.api import api
from core import views

urlpatterns = [
    path("api/", api.urls),
    path("events", views.events),
    path("auth-check", views.auth_check),
    path("", views.shell),
    path("panel/<str:name>", views.panel),
]
