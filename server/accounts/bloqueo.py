"""Bloqueo de inicio de sesión tras N fallos (sin dependencias nuevas).

Concepto tomado de AeroBim (django-axes: 5 fallos, enfriamiento de 15 min, contador por nombre
tecleado, reinicio al entrar bien); implementación propia pequeña. Parámetros en settings
(`LOGIN_MAX_FALLOS`, `LOGIN_BLOQUEO_SEGUNDOS`), con su fuente allí declarada.

- Mientras dure el bloqueo se rechaza TAMBIÉN la contraseña correcta.
- Pasado el enfriamiento, el contador parte de cero.
- Un nombre inexistente cuenta igual que uno real: el bloqueo no revela qué cuentas existen.
"""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import IntentoLogin


def _ahora():
    return timezone.now()


def clave_de(username: str | None) -> str:
    return (username or "").strip().casefold()[:150]


def esta_bloqueado(username: str | None) -> bool:
    k = clave_de(username)
    if not k:
        return False
    hasta = IntentoLogin.objects.filter(clave=k).values_list("bloqueado_hasta", flat=True).first()
    return hasta is not None and hasta > _ahora()


@transaction.atomic
def registrar_fallo(username: str | None) -> bool:
    """Suma un fallo. Devuelve True si con este fallo la cuenta queda bloqueada."""
    k = clave_de(username)
    if not k:
        return False
    ahora = _ahora()
    fila, _ = IntentoLogin.objects.get_or_create(clave=k)
    if fila.bloqueado_hasta is not None and fila.bloqueado_hasta <= ahora:
        IntentoLogin.objects.filter(pk=fila.pk).update(fallos=0, bloqueado_hasta=None)
    IntentoLogin.objects.filter(pk=fila.pk).update(fallos=F("fallos") + 1, ultimo_fallo=ahora)
    fila.refresh_from_db()
    if fila.fallos >= settings.LOGIN_MAX_FALLOS and fila.bloqueado_hasta is None:
        IntentoLogin.objects.filter(pk=fila.pk).update(
            bloqueado_hasta=ahora + timedelta(seconds=settings.LOGIN_BLOQUEO_SEGUNDOS)
        )
        return True
    return False


def registrar_exito(username: str | None) -> None:
    IntentoLogin.objects.filter(clave=clave_de(username)).delete()
