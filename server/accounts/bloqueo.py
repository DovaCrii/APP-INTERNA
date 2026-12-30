"""Bloqueo de inicio de sesión tras N fallos (sin dependencias nuevas).

Concepto tomado de AeroBim (django-axes: 5 fallos, enfriamiento de 15 min, contador por nombre
tecleado, reinicio al entrar bien); implementación propia pequeña. Parámetros en settings
(`LOGIN_MAX_FALLOS`, `LOGIN_BLOQUEO_SEGUNDOS`), con su fuente allí declarada.

- Mientras dure el bloqueo se rechaza TAMBIÉN la contraseña correcta.
- Pasado el enfriamiento, el contador parte de cero.
- Un nombre inexistente cuenta igual que uno real: el bloqueo no revela qué cuentas existen.
- El intento se CUENTA antes de verificar la contraseña (`reservar_intento`, con `select_for_update`).

Riesgos conocidos (aceptados, a revisar con el humano):
- Bloqueo de cuenta como denegación de servicio: quien conozca un nombre de usuario puede bloquearlo
  durante `LOGIN_BLOQUEO_SEGUNDOS` tecleando contraseñas malas. Es el costo de este mecanismo (igual que
  django-axes por usuario); mitigar con límite por IP en el proxy si el piloto lo exige.
- Cada nombre tecleado crea una fila `IntentoLogin` (hasta 150 caracteres): un atacante puede inflar la
  tabla. Limpiar filas viejas es una tarea de mantenimiento pendiente; no hay valor de retención decidido.
- Solo se audita la transición a «bloqueado» (un evento por bloqueo), no cada intento rechazado.
"""

from __future__ import annotations

import math
from datetime import timedelta

from core import audit
from core.models import AuditEvent
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac

from accounts.models import IntentoLogin


def _ahora():
    return timezone.now()


def clave_de(username: str | None) -> str:
    return (username or "").strip().casefold()[:150]


#: prefijo en mayúsculas: `clave_de` pasa todo a minúsculas, así ningún usuario tecleado lo produce
PREFIJO_CAMBIO = "CAMBIO:"


def clave_de_cambio(user_id: int) -> str:
    """Contador de la contraseña actual en «Cambiar contraseña», aparte del de ingreso."""
    return f"{PREFIJO_CAMBIO}{user_id}"


#: registro libre (encargo 62): un contador por origen
PREFIJO_REGISTRO = "REGISTRO:"


def clave_de_registro(ip: str) -> str:
    """Huella de la IP con la clave secreta: la IP no se guarda."""
    return PREFIJO_REGISTRO + salted_hmac("jej.registro", ip, algorithm="sha256").hexdigest()[:32]


@transaction.atomic
def reservar_registro(ip: str) -> bool:
    """Cuenta un envío de registro: `LOGIN_MAX_FALLOS` por origen en `LOGIN_BLOQUEO_SEGUNDOS`.

    No hay «ingreso correcto» que borre el contador: parte de cero si el último envío es anterior a la ventana.
    """
    k = clave_de_registro(ip)
    desde = _ahora() - timedelta(seconds=settings.LOGIN_BLOQUEO_SEGUNDOS)
    IntentoLogin.objects.filter(
        clave=k, bloqueado_hasta__isnull=True, ultimo_fallo__lte=desde
    ).update(fallos=0)
    return _reservar(k)


def minutos_de_registro(ip: str) -> int:
    return _minutos(clave_de_registro(ip))


def esta_bloqueado(username: str | None) -> bool:
    k = clave_de(username)
    if not k:
        return False
    hasta = IntentoLogin.objects.filter(clave=k).values_list("bloqueado_hasta", flat=True).first()
    return hasta is not None and hasta > _ahora()


def minutos_restantes(username: str | None) -> int:
    """Minutos (hacia arriba) que faltan para que termine el bloqueo; 0 si no está bloqueado."""
    return _minutos(clave_de(username))


def minutos_de_cambio(user_id: int) -> int:
    return _minutos(clave_de_cambio(user_id))


def _minutos(k: str) -> int:
    hasta = IntentoLogin.objects.filter(clave=k).values_list("bloqueado_hasta", flat=True).first()
    falta = (hasta - _ahora()).total_seconds() if hasta else 0
    return math.ceil(falta / 60) if falta > 0 else 0


def _bloquear(fila: IntentoLogin, ahora) -> None:
    """Marca el bloqueo y lo audita UNA sola vez (la transición), no por cada intento rechazado."""
    IntentoLogin.objects.filter(pk=fila.pk).update(
        bloqueado_hasta=ahora + timedelta(seconds=settings.LOGIN_BLOQUEO_SEGUNDOS)
    )
    # el nombre tecleado llega a 150 y `objeto_id` admite menos: si no cabe, se referencia la fila
    cabe = len(fila.clave) <= AuditEvent._meta.get_field("objeto_id").max_length
    if fila.clave.startswith(PREFIJO_REGISTRO):
        accion = "REGISTRO_BLOQUEADO"
    elif fila.clave.startswith(PREFIJO_CAMBIO):
        accion = "CLAVE_ACTUAL_BLOQUEADA"
    else:
        accion = "LOGIN_BLOQUEADO"
    audit.registrar(
        accion,
        "User",
        fila.clave if cabe else f"IntentoLogin:{fila.pk}",
        origen="SISTEMA",
        despues=None if cabe else {"clave": fila.clave},
    )


#: veces que se intenta tomar la fila si un ingreso correcto la borra entremedio
_INTENTOS_DE_FILA = 3


def _fila_bloqueada(clave: str) -> IntentoLogin | None:
    """Fila del contador, creada si falta y bloqueada. Un ingreso correcto simultáneo la puede borrar."""
    for _ in range(_INTENTOS_DE_FILA):
        IntentoLogin.objects.get_or_create(clave=clave)
        fila = IntentoLogin.objects.select_for_update().filter(clave=clave).first()
        if fila is not None:
            return fila
    return None


def reservar_intento(username: str | None) -> bool:
    """Cuenta el intento ANTES de verificar la contraseña. Devuelve True si se puede verificar.

    La fila se bloquea (`select_for_update`) mientras se incrementa: con N intentos simultáneos solo los
    primeros `LOGIN_MAX_FALLOS` llegan a verificar la contraseña; el resto se rechaza sin verificarla.
    (Contar después de verificar permitía que una ráfaga en paralelo probara muchas claves.)
    """
    return _reservar(clave_de(username))


def reservar_cambio(user_id: int) -> bool:
    return _reservar(clave_de_cambio(user_id))


@transaction.atomic
def _reservar(k: str) -> bool:
    if not k:
        return True  # sin nombre no hay nada que contar; el backend lo rechaza igual
    ahora = _ahora()
    fila = _fila_bloqueada(k)
    if fila is None:
        return False  # falla cerrado: sin contador no se verifica la contraseña
    if fila.bloqueado_hasta is not None:
        if fila.bloqueado_hasta > ahora:
            return False
        fila.fallos, fila.bloqueado_hasta = 0, None  # venció el enfriamiento
    fila.fallos += 1
    fila.ultimo_fallo = ahora
    IntentoLogin.objects.filter(pk=fila.pk).update(
        fallos=fila.fallos, ultimo_fallo=ahora, bloqueado_hasta=None
    )
    if fila.fallos > settings.LOGIN_MAX_FALLOS:  # llegaron intentos en paralelo antes del bloqueo
        _bloquear(fila, ahora)
        return False
    return True


def registrar_fallo(username: str | None) -> bool:
    """Tras una contraseña mala: si ya se agotaron los intentos, bloquea. True si bloquea ahora."""
    return _fallo(clave_de(username))


def fallo_de_cambio(user_id: int) -> bool:
    return _fallo(clave_de_cambio(user_id))


@transaction.atomic
def _fallo(k: str) -> bool:
    fila = IntentoLogin.objects.select_for_update().filter(clave=k).first() if k else None
    if fila is None or fila.bloqueado_hasta is not None:
        return False
    if fila.fallos >= settings.LOGIN_MAX_FALLOS:
        _bloquear(fila, _ahora())
        return True
    return False


def registrar_exito(username: str | None) -> None:
    IntentoLogin.objects.filter(clave=clave_de(username)).delete()


def borrar_cambio(user_id: int) -> None:
    IntentoLogin.objects.filter(clave=clave_de_cambio(user_id)).delete()
