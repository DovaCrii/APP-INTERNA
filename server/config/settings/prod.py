"""Producción. Lo que depende del despliegue se declara por entorno y FALTA = ERROR (sin valores por defecto).

Tabla única de variables (las opcionales usan el valor de `base.py`, con su fuente allí):

| Variable | Obligatoria | Qué es |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | sí | `config.settings.prod` (`asgi.py` no tiene valor por defecto) |
| `JEJ_SECRET_KEY` | sí | Clave de Django (50+ caracteres, 5+ distintos); en producción nunca se lee ni se crea un archivo |
| `JEJ_ENTORNO` | sí | `PRUEBA` o `PRODUCCION` |
| `JEJ_ALLOWED_HOSTS` | sí | Nombres de host separados por coma; no admite `*` |
| `JEJ_CSRF_TRUSTED_ORIGINS` | sí | Orígenes `https://…` separados por coma (vacía solo escribiendo `-`) |
| `JEJ_HSTS_SECONDS` | sí | Duración de HSTS; la decide quien despliega |
| `JEJ_HSTS_INCLUDE_SUBDOMAINS` | sí | `0` o `1` |
| `JEJ_HSTS_PRELOAD` | sí | `0` o `1` |
| `JEJ_STATIC_ROOT` | sí | Destino de `collectstatic`; lo sirve el proxy |
| `JEJ_ALMACEN_DIR` | sí | Archivos de documentos, fuera del código |
| `JEJ_PAQUETES_DIR` | sí | Paquetes de Archivos 3D, fuera del código; NO entra en el respaldo |
| `JEJ_PAQUETES_ACCEL` | sí | Prefijo de la ubicación `internal` del proxy hacia esa carpeta, p. ej. `/_paquetes/` |
| `JEJ_DB_ENGINE` | sí | `postgresql` (ADR 0002) |
| `JEJ_DB_NAME`, `JEJ_DB_USER`, `JEJ_DB_HOST` | sí | Base, usuario y servidor (`db.py`) |
| `JEJ_DB_PASSWORD` | sí | Contraseña; solo por entorno |
| `JEJ_DB_SSLMODE` | sí | `require`, `verify-ca` o `verify-full` |
| `JEJ_DB_POOL_MIN`, `JEJ_DB_POOL_MAX` | sí | Tamaño del pool |
| `JEJ_DB_PORT` | no | Puerto |
| `JEJ_RESPALDO_PLAZO_S` | no, pero avisa | Plazo en segundos de cada `pg_dump`/`pg_restore` (entero > 0) |
| `JEJ_CLAVE_SEUDONIMO` | no, pero avisa | 32 caracteres o más; sin ella la vista del Mandante no existe |
| `JEJ_ADMIN_DJANGO` | no | Prohibida: con `1` no inicia |
| `JEJ_LOGIN_MAX_FALLOS`, `JEJ_LOGIN_BLOQUEO_SEGUNDOS`, `JEJ_SESION_SEGUNDOS` | no | Ingreso y sesión |
| `JEJ_DATA_UPLOAD_MAX_MEMORY_SIZE`, `JEJ_REGISTRO_TAMANO_MAX_BYTES` | no | Topes de tamaño |
| `JEJ_CRONOGRAMA_MAX_VINCULOS`, `JEJ_BANDEJA_PAGINA_MAX` | no | Topes de seguimiento |

`collectstatic` necesita antes los estáticos generados (`pixi run sync-estaticos`).
Archivos 3D: el proxy debe declarar esa ubicación como `internal` (si no, los paquetes se leen sin sesión),
añadir `nosniff`, no comprimir y conservar el `ETag` de Django.
Detrás de proxy: `SECURE_PROXY_SSL_HEADER` confía en `X-Forwarded-Proto`; el proxy DEBE sobrescribir esa
cabecera (nunca reenviar la del cliente).
"""

import os
import warnings
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403


def _exigir(clave: str) -> str:
    valor = os.environ.get(clave, "").strip()
    if not valor:
        raise ImproperlyConfigured(f"{clave} es obligatoria en producción")
    return valor


def _lista(clave: str) -> list[str]:
    bruto = _exigir(clave)
    return [] if bruto == "-" else [x.strip() for x in bruto.split(",") if x.strip()]


def _bool01(clave: str) -> bool:
    v = _exigir(clave)
    if v not in ("0", "1"):
        raise ImproperlyConfigured(f"{clave} debe ser 0 o 1")
    return v == "1"


def _entero_positivo(clave: str) -> int:
    try:
        v = int(_exigir(clave))
    except ValueError:
        raise ImproperlyConfigured(f"{clave} debe ser un entero") from None
    if v < 1:
        raise ImproperlyConfigured(f"{clave} debe ser >= 1")
    return v


def _clave_secreta() -> str:
    """Umbrales de la comprobación `security.W009` de Django. El error nunca muestra la clave."""
    valor = _exigir("JEJ_SECRET_KEY")
    if len(valor) < 50 or len(set(valor)) < 5 or valor.startswith("django-insecure-"):
        raise ImproperlyConfigured(
            "JEJ_SECRET_KEY es débil: exige 50 caracteres o más, 5 distintos o más y sin el "
            "prefijo django-insecure-"
        )
    return valor


SECRET_KEY = _clave_secreta()
STATIC_ROOT = _exigir("JEJ_STATIC_ROOT")
# Archivos 3D: el proxy entrega los datos desde su ubicación `internal` hacia PAQUETES_DIR (encargo 36).
# Obligatorio en producción: sin proxy, Django tendría que cargar archivos completos en memoria.
PAQUETES_DIR = Path(_exigir("JEJ_PAQUETES_DIR"))
PAQUETES_ACCEL = _exigir("JEJ_PAQUETES_ACCEL")
if not (PAQUETES_ACCEL.startswith("/") and PAQUETES_ACCEL.endswith("/")):
    raise ImproperlyConfigured("JEJ_PAQUETES_ACCEL debe empezar y terminar con «/»")
ALMACEN_DIR = Path(_exigir("JEJ_ALMACEN_DIR"))
if CLAVE_SEUDONIMO is None:  # noqa: F405
    warnings.warn(
        "JEJ_CLAVE_SEUDONIMO no está definida: la vista del Mandante no existe (404)", stacklevel=1
    )
ENTORNO = _exigir("JEJ_ENTORNO")
if ENTORNO not in ("PRUEBA", "PRODUCCION"):
    raise ImproperlyConfigured("JEJ_ENTORNO debe ser PRUEBA o PRODUCCION")
DEBUG = False
ALLOWED_HOSTS = _lista("JEJ_ALLOWED_HOSTS")
if "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("JEJ_ALLOWED_HOSTS no admite «*»")
CSRF_TRUSTED_ORIGINS = _lista("JEJ_CSRF_TRUSTED_ORIGINS")
if os.environ.get("JEJ_DB_ENGINE", "").strip().lower() != "postgresql":
    raise ImproperlyConfigured("producción exige JEJ_DB_ENGINE=postgresql (ADR 0002)")

# El superusuario solo opera por comandos (decisión U2): ni ingreso web ni `/admin/`.
INGRESO_SUPERUSUARIO = False
REGISTRO_DOCUMENTOS_ABIERTO = False  # rutas de entregables cerradas hasta el encargo 37
if ADMIN_DJANGO:  # noqa: F405
    raise ImproperlyConfigured("producción no publica /admin/: quite JEJ_ADMIN_DJANGO")

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
# Nombres propios: el nombre de host puede compartirse con otra aplicación Django. `__Host-` exige `Secure`, `Path=/`
# y sin `Domain`; no impide que otra aplicación del mismo host RECIBA la cookie (RFC 6265 §8.5).
SESSION_COOKIE_NAME = "__Host-plataforma_sesion"
CSRF_COOKIE_NAME = "__Host-plataforma_csrf"
# los avisos viajan en la sesión: ninguna cookie aparte
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = _entero_positivo("JEJ_HSTS_SECONDS")
SECURE_HSTS_INCLUDE_SUBDOMAINS = _bool01("JEJ_HSTS_INCLUDE_SUBDOMAINS")
SECURE_HSTS_PRELOAD = _bool01("JEJ_HSTS_PRELOAD")

# Con DEBUG apagado Django solo manda los 500 por correo a `ADMINS` (sin definir): van a la consola, con la traza.
# El formato no incluye el pedido, así que no salen cuerpos, cookies ni cabeceras.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["consola"], "level": "WARNING"},
    "loggers": {
        "django": {"handlers": ["consola"], "level": "WARNING", "propagate": False},
        "django.request": {"level": "ERROR"},  # los 4xx llevan la ruta y no son fallas del servidor
        # eventos de ingreso y denegación (E41 T1): una línea JSON cada uno, sin lo tecleado ni IP
        "jej.seguridad": {"handlers": ["consola"], "level": "INFO", "propagate": False},
    },
}
