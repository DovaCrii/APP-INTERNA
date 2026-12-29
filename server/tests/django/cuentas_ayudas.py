"""Ayudas de las pruebas de cuentas (encargo 35). Claves sintéticas."""

from __future__ import annotations

import time

from accounts import totp
from accounts.models import Membership, SegundoFactor, User
from django.utils import timezone

CLAVE = "clave-de-prueba-larga-7421"  # FIXTURE


def cuenta(nombre, tipo="INTERNO", proyecto=None, rol=None, **extra) -> User:
    u = User.objects.create_user(nombre, password=CLAVE, tipo=tipo, **extra)
    if rol:
        Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


def con_factor(user) -> SegundoFactor:
    return SegundoFactor.objects.create(
        user=user, secreto=totp.nuevo_secreto(), activado_en=timezone.now()
    )


def codigo_vigente(factor) -> str:
    return totp.codigo_de(factor.secreto, totp.paso_de(time.time()))


def codigo_malo(factor) -> str:
    """Seis dígitos que no coinciden con ningún paso de la ventana."""
    paso = totp.paso_de(time.time())
    validos = {totp.codigo_de(factor.secreto, paso + d) for d in range(-2, 3)}
    return next(c for c in (f"{n:06d}" for n in range(100)) if c not in validos)
