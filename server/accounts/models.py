from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    INTERNO = "INTERNO"
    EXTERNO = "EXTERNO"
    TIPOS = [(INTERNO, INTERNO), (EXTERNO, EXTERNO)]

    #: nulo = «sin clasificar»: no puede recibir roles nuevos (ADR 0043 D3)
    tipo = models.CharField(max_length=10, choices=TIPOS, null=True, blank=True)
    debe_cambiar_clave = models.BooleanField(default=False)
    clave_temporal_vence = models.DateTimeField(null=True, blank=True)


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

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="membresias"
    )
    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="membresias"
    )
    rol = models.CharField(max_length=20, choices=ROLES)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "project"], name="membresia_unica")]


class IntentoLogin(models.Model):
    """Fallos de inicio de sesión por nombre tecleado (normalizado). Ver `accounts/bloqueo.py`.

    Se cuenta por el texto tecleado y no por la cuenta, así un nombre inexistente se comporta igual
    que uno real y no se puede enumerar usuarios por el bloqueo.
    """

    clave = models.CharField(max_length=150, unique=True)
    fallos = models.PositiveIntegerField(default=0)
    ultimo_fallo = models.DateTimeField(null=True, blank=True)
    bloqueado_hasta = models.DateTimeField(null=True, blank=True)


class SegundoFactor(models.Model):
    """TOTP de una cuenta. Sin `activado_en` el secreto está pendiente de confirmar. Ver `accounts/totp.py`."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="segundo_factor"
    )
    secreto = models.CharField(max_length=64)
    activado_en = models.DateTimeField(null=True, blank=True)
    ultimo_paso = models.BigIntegerField(null=True, blank=True)
    fallos = models.PositiveIntegerField(default=0)
    bloqueado_hasta = models.DateTimeField(null=True, blank=True)
