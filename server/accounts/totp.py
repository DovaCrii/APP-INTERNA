"""Segundo factor TOTP (RFC 6238 sobre HOTP, RFC 4226) solo con la biblioteca estándar.

Arriba, las funciones puras (se prueban con los vectores del RFC). Abajo, el estado en la base: un código sirve una
sola vez y el contador de fallos es propio (no el de `IntentoLogin`, que se reinicia al acertar la contraseña).

El secreto se guarda en la base tal cual (no hay cifrado sin agregar dependencias): quien lea la base lo lee.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
from datetime import timedelta
from urllib.parse import quote

from core import audit
from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import SegundoFactor

PASO = 30  # RFC 6238 §5.2: paso por defecto
DIGITOS = 6
VENTANA = 1  # RFC 6238 §5.2: a lo más un paso de desfase hacia cada lado
BYTES_SECRETO = 20  # RFC 4226 §4: 160 bits
EMISOR = "Levantamiento Digital"

#: clave de sesión que acredita que ESTA sesión pasó el segundo factor
SESION_VERIFICADA = "jej_segundo_factor"

OK = "OK"
INCORRECTO = "INCORRECTO"
BLOQUEADO = "BLOQUEADO"


# --- funciones puras ------------------------------------------------------------------------------
def nuevo_secreto() -> str:
    return base64.b32encode(secrets.token_bytes(BYTES_SECRETO)).decode().rstrip("=")


def codigo_de(secreto: str, paso: int, digitos: int = DIGITOS, algoritmo=hashlib.sha1) -> str:
    clave = base64.b32decode(secreto + "=" * (-len(secreto) % 8))
    mac = hmac.new(clave, struct.pack(">Q", paso), algoritmo).digest()
    inicio = mac[-1] & 0x0F  # truncamiento dinámico (RFC 4226 §5.3)
    numero = struct.unpack(">I", mac[inicio : inicio + 4])[0] & 0x7FFFFFFF
    return str(numero % 10**digitos).zfill(digitos)


def paso_de(instante: float) -> int:
    return int(instante // PASO)


def paso_que_coincide(secreto: str, codigo: str, instante: float, usado: int | None) -> int | None:
    """Paso cuyo código es `codigo`, dentro de la ventana y posterior al último usado."""
    codigo = "".join(codigo.split())
    if len(codigo) != DIGITOS or not codigo.isascii() or not codigo.isdigit():
        return None
    actual = paso_de(instante)
    for paso in range(actual - VENTANA, actual + VENTANA + 1):
        if hmac.compare_digest(codigo_de(secreto, paso), codigo):
            return paso if usado is None or paso > usado else None
    return None


def uri(secreto: str, usuario: str) -> str:
    emisor = quote(EMISOR)
    return f"otpauth://totp/{emisor}:{quote(usuario)}?secret={secreto}&issuer={emisor}"


def en_grupos(secreto: str) -> str:
    return " ".join(secreto[i : i + 4] for i in range(0, len(secreto), 4))


# --- estado en la base ----------------------------------------------------------------------------
def _ahora():
    return timezone.now()


def factor_activo(user) -> SegundoFactor | None:
    return SegundoFactor.objects.filter(user=user, activado_en__isnull=False).first()


def preparar(user) -> SegundoFactor:
    """Secreto pendiente de confirmar. Recargar la pantalla no lo cambia."""
    try:
        with transaction.atomic():
            return SegundoFactor.objects.get_or_create(
                user=user, defaults={"secreto": nuevo_secreto()}
            )[0]
    except IntegrityError:  # dos pestañas a la vez
        return SegundoFactor.objects.get(user=user)


@transaction.atomic
def comprobar(user, codigo: str, *, activar: bool = False) -> str:
    """OK, INCORRECTO o BLOQUEADO. Un acierto consume el paso; `activar` confirma el secreto pendiente.

    La fila queda bloqueada mientras se verifica: una ráfaga en paralelo se atiende de a una.
    """
    fila = SegundoFactor.objects.select_for_update().filter(user=user).first()
    if fila is None or (fila.activado_en is None) is not activar:
        return INCORRECTO
    ahora = _ahora()
    if fila.bloqueado_hasta is not None:
        if fila.bloqueado_hasta > ahora:
            return BLOQUEADO
        fila.fallos, fila.bloqueado_hasta = 0, None  # venció el enfriamiento
    paso = paso_que_coincide(fila.secreto, codigo, ahora.timestamp(), fila.ultimo_paso)
    if paso is None:
        fila.fallos += 1
        if fila.fallos >= settings.LOGIN_MAX_FALLOS:
            fila.bloqueado_hasta = ahora + timedelta(seconds=settings.LOGIN_BLOQUEO_SEGUNDOS)
            audit.registrar("SEGUNDO_FACTOR_BLOQUEADO", "User", user.pk, origen="SISTEMA")
        fila.save()
        return BLOQUEADO if fila.bloqueado_hasta else INCORRECTO
    fila.ultimo_paso, fila.fallos = paso, 0
    if activar:
        fila.activado_en = ahora
        audit.registrar("SEGUNDO_FACTOR_ACTIVADO", "User", user.pk, actor=user)
    fila.save()
    return OK


def minutos_bloqueado(user) -> int:
    hasta = (
        SegundoFactor.objects.filter(user=user).values_list("bloqueado_hasta", flat=True).first()
    )
    falta = (hasta - _ahora()).total_seconds() if hasta else 0
    return int(-(-falta // 60)) if falta > 0 else 0


def _sello(factor: SegundoFactor) -> str:
    """Ata la sesión a ESTA activación: si el factor se quita y se vuelve a crear, deja de valer."""
    return f"{factor.user_id}:{factor.activado_en.isoformat()}"


def marcar_sesion(request, user) -> None:
    factor = factor_activo(user)
    if factor is not None:
        request.session[SESION_VERIFICADA] = _sello(factor)


def sesion_verificada(request, factor: SegundoFactor) -> bool:
    return request.session.get(SESION_VERIFICADA) == _sello(factor)
