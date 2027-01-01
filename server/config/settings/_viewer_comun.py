"""Ajustes de SOFOS Viewer comunes a desarrollo, pruebas y producción (ADR 0054).

Se importan DESPUÉS de los de la plataforma y solo cambian lo que distingue a la aplicación.
No instala Topografía, Seguimiento, Registro, Diseño, el worker ni `/admin/`.
"""

import math
import mimetypes
import os
import re
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .base import AUTH_PASSWORD_VALIDATORS as _VALIDADORES
from .base import TEMPLATES as _PLANTILLAS

_SERVIDOR = Path(__file__).resolve().parents[2]

# Windows no siempre lo trae registrado y el fondo de Inicio usa WebP
mimetypes.add_type("image/webp", ".webp")

SOFOS_VIEWER = True
TOTP_EMISOR = "SOFOS Viewer"
#: Mínimo de la contraseña en el viewer: 10 (decisión del dueño, 2027-01-01). La plataforma sigue en 15.
AUTH_PASSWORD_VALIDATORS = [
    {**v, "OPTIONS": {"min_length": 10}} if v["NAME"].endswith(".MinimumLengthValidator") else v
    for v in _VALIDADORES
]
#: Pantallas propias (ADR 0054): las plantillas del viewer tapan a las de la plataforma del mismo nombre.
TEMPLATES = [{**_PLANTILLAS[0], "DIRS": [_SERVIDOR / "viewer_ui" / "templates"]}]
STATICFILES_DIRS = [
    _SERVIDOR / "static_gen",
    _SERVIDOR / "viewer_ui" / "static",
    # Inter (OFL-1.1), la misma letra que usa el visor
    ("viewer-fuentes", _SERVIDOR.parent / "web-viewer" / "src" / "visor-datos" / "fuentes"),
]
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "core",
    "accounts",
    "projects",
    "visor",
    "portal",
]
ROOT_URLCONF = "config.urls_viewer"
ADMIN_DJANGO = False
TASKS = {"default": {"BACKEND": "django.tasks.backends.immediate.ImmediateBackend"}}

# Las cookies no se separan por puerto: nombres propios (la clave secreta también es propia, por entorno).
SESSION_COOKIE_NAME = "sofosviewer_sesion"
CSRF_COOKIE_NAME = "sofosviewer_csrf"

VISOR_ADMIN_PUBLICA = True
#: Publicador y Revisor; ADMIN se otorga por comando (ADR 0043). El primero queda elegido: el de menos permisos.
INVITACION_ROLES = ("REVISOR", "COORDINADOR")
#: Cargar no es emitir: el revisor ve solo lo que le emitieron (ADR 0054).
VISOR_EMISIONES = True
#: Ver sin bajar: `octree.bin` solo por rango y desde el visor, y datos sin copia en el navegador (ADR 0054).
VISOR_SIN_BAJAR = True

# --- Registro libre (encargo 62, ADR 0054): apagado salvo `JEJ_REGISTRO_LIBRE=1`.
_libre = os.environ.get("JEJ_REGISTRO_LIBRE", "")
if _libre not in ("", "0", "1"):
    raise ImproperlyConfigured("JEJ_REGISTRO_LIBRE debe ser 0 o 1.")
REGISTRO_LIBRE = _libre == "1"
#: con el registro encendido, el correo declarado debe ser de este dominio (encargo 65); apagado se ignora. El
#: dominio real vive solo en el archivo de entorno del servidor, nunca en el repositorio.
REGISTRO_DOMINIO = ""
if REGISTRO_LIBRE:
    _dominio = os.environ.get("JEJ_REGISTRO_DOMINIO", "")
    _etiqueta = r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?"
    if not re.fullmatch(rf"{_etiqueta}(?:\.{_etiqueta})+", _dominio, re.ASCII | re.IGNORECASE):
        raise ImproperlyConfigured(
            "JEJ_REGISTRO_DOMINIO es obligatoria con el registro libre: un solo dominio, sin @ ni espacios."
        )
    REGISTRO_DOMINIO = _dominio.lower()
#: tope de cuentas creadas y aún sin asignar (FIXTURE: 20, sin norma)
_tope = os.environ.get("JEJ_REGISTRO_MAX_PENDIENTES", "") or "20"
if not (_tope.isascii() and _tope.isdigit() and int(_tope) > 0):
    raise ImproperlyConfigured("JEJ_REGISTRO_MAX_PENDIENTES debe ser un entero mayor que 0.")
REGISTRO_MAX_PENDIENTES = int(_tope)

# --- Carga desde la web (ADR 0055): apagada salvo `JEJ_CARGA_WEB=1`. Encendida, todo lo de abajo es obligatorio.


def _carga(nombre: str) -> str:
    valor = os.environ.get(nombre, "").strip()
    if not valor:
        raise ImproperlyConfigured(f"{nombre} es obligatoria con JEJ_CARGA_WEB=1.")
    return valor


def _carga_entero(nombre: str) -> int:
    valor = _carga(nombre)
    if not (valor.isascii() and valor.isdigit() and int(valor) > 0):
        raise ImproperlyConfigured(f"{nombre} debe ser un entero mayor que 0.")
    return int(valor)


def _carga_real(nombre: str) -> float:
    try:
        valor = float(_carga(nombre))
    except ValueError:
        valor = 0.0
    if not (math.isfinite(valor) and valor > 0):
        raise ImproperlyConfigured(f"{nombre} debe ser un número mayor que 0.")
    return valor


_web = os.environ.get("JEJ_CARGA_WEB", "")
if _web not in ("", "0", "1"):
    raise ImproperlyConfigured("JEJ_CARGA_WEB debe ser 0 o 1.")
CARGA_WEB = _web == "1"
if CARGA_WEB:
    CARGAS_DIR = Path(_carga("JEJ_CARGAS_DIR"))
    CONVERSION_DIR = Path(_carga("JEJ_CONVERSION_DIR"))
    _carga_entero("JEJ_DISCO_RESERVA_GB")  # `base.py` la lee; aquí solo se exige
    CARGA_MAX_GB = _carga_entero("JEJ_CARGA_MAX_GB")
    CARGA_CUOTA_PROYECTO_GB = _carga_entero("JEJ_CARGA_CUOTA_PROYECTO_GB")
    CARGA_ABIERTAS_MAX = _carga_entero("JEJ_CARGA_ABIERTAS_MAX")
    CARGA_VENCE_H = _carga_entero("JEJ_CARGA_VENCE_H")
    _nubes = _carga("JEJ_CONVERSION_NUBES")  # 0: no se convierten nubes en este servidor
    if _nubes not in ("0", "1"):
        raise ImproperlyConfigured("JEJ_CONVERSION_NUBES debe ser 0 o 1.")
    CONVERSION_NUBES = _nubes == "1"
    CONVERSION_MAX_PUNTOS = _carga_entero("JEJ_CONVERSION_MAX_PUNTOS")
    IFC_TOLERANCIA_LINEAL_M = _carga_real("JEJ_IFC_TOLERANCIA_LINEAL_M")
    IFC_TOLERANCIA_ANGULAR_RAD = _carga_real("JEJ_IFC_TOLERANCIA_ANGULAR_RAD")
    IFC_FUENTE_TOLERANCIAS = _carga("JEJ_IFC_FUENTE_TOLERANCIAS")
    IFC_ELEMENTOS_POR_BLOQUE = _carga_entero("JEJ_IFC_ELEMENTOS_POR_BLOQUE")
    # el conversor exige el rótulo FIXTURE en datos de prueba, y solo en ellos: mejor no iniciar
    if (IFC_FUENTE_TOLERANCIAS == "FIXTURE") == (os.environ.get("JEJ_ENTORNO") == "PRODUCCION"):
        raise ImproperlyConfigured(
            "JEJ_IFC_FUENTE_TOLERANCIAS es FIXTURE en PRUEBA y una fuente citada en PRODUCCION."
        )
