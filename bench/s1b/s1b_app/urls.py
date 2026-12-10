from django.urls import path

from s1b_app.s1bcore import views
from s1b_app.s1bcore.api import api

urlpatterns = [
    path("api/", api.urls),
    path("events", views.events),
]
