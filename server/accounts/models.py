from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    pass


class Membership(models.Model):
    ROLES = [
        (r, r)
        for r in (
            "ADMIN",
            "DIRECCION",
            "COORDINADOR",
            "ESPECIALISTA",
            "MODELADOR",
            "TOPOGRAFO",
            "REVISOR",
            "CLIENTE_OBSERVADOR",
        )
    ]
    CLASIFICACIONES = [(c, c) for c in ("INTERNA", "CONFIDENCIAL_CLIENTE", "RESTRINGIDA")]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membresias"
    )
    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="membresias"
    )
    rol = models.CharField(max_length=20, choices=ROLES)
    clasificacion_max = models.CharField(max_length=24, choices=CLASIFICACIONES, default="INTERNA")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "project"], name="membresia_unica")]
