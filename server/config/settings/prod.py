"""Producción. Todo lo que depende del despliegue se declara por entorno y FALTA = ERROR (sin valores por defecto).

Variables obligatorias:
- `JEJ_SECRET_KEY`: nunca se lee ni se crea un archivo en producción.
- `JEJ_ALLOWED_HOSTS`: nombres de host separados por coma.
- `JEJ_CSRF_TRUSTED_ORIGINS`: orígenes `https://…` separados por coma (puede ir vacía solo escribiendo `-`).
- `JEJ_HSTS_SECONDS`, `JEJ_HSTS_INCLUDE_SUBDOMAINS` (0/1), `JEJ_HSTS_PRELOAD` (0/1): la duración de HSTS y el
  compromiso de subdominios/precarga son decisión de quien despliega (no se imponen aquí).
- `JEJ_ENTORNO`: `PRUEBA` o `PRODUCCION`.
- `JEJ_DB_ENGINE=postgresql` con `JEJ_DB_PASSWORD` y `JEJ_DB_SSLMODE` (ver `db.py`).
- Detrás de proxy: `SECURE_PROXY_SSL_HEADER` confía en `X-Forwarded-Proto`; el proxy DEBE sobrescribir esa
  cabecera (nunca reenviar la del cliente).
"""

import os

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


SECRET_KEY = _exigir("JEJ_SECRET_KEY")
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

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_SECONDS = _entero_positivo("JEJ_HSTS_SECONDS")
SECURE_HSTS_INCLUDE_SUBDOMAINS = _bool01("JEJ_HSTS_INCLUDE_SUBDOMAINS")
SECURE_HSTS_PRELOAD = _bool01("JEJ_HSTS_PRELOAD")
