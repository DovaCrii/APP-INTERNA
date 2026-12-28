"""Ingreso y cierre de sesión al registro de seguridad (E41 T1). Cubre portal, API y `/admin/`.

En el momento de la señal aún no hay respuesta HTTP: `estado` queda nulo. El nombre tecleado solo se usa para
saber si la cuenta está bloqueada; nunca se registra.
"""

from __future__ import annotations

from core import seguridad
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from accounts import bloqueo


@receiver(user_logged_in, dispatch_uid="jej_seguridad_ingreso")
def _ingreso(sender, request, user, **kwargs):
    seguridad.registrar(seguridad.INGRESO_OK, request, usuario=user)


@receiver(user_login_failed, dispatch_uid="jej_seguridad_fallo")
def _fallo(sender, credentials, request=None, **kwargs):
    try:
        bloqueado = bloqueo.esta_bloqueado(credentials.get("username"))
    except Exception:  # noqa: BLE001
        bloqueado = False
    evento = seguridad.INGRESO_BLOQUEADO if bloqueado else seguridad.INGRESO_FALLIDO
    seguridad.registrar(evento, request)


@receiver(user_logged_out, dispatch_uid="jej_seguridad_cierre")
def _cierre(sender, request, user, **kwargs):
    seguridad.registrar(seguridad.SESION_CERRADA, request, usuario=user)
