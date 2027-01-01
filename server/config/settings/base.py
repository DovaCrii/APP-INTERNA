"""Ajustes base (encargo 1). SQLite con WAL como en el spike S1."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP

from .db import construir_databases

BASE_DIR = Path(__file__).resolve().parents[2]
LOCAL_DIR = BASE_DIR / ".local"


DEBUG = False
# Solo bucle local; en producción los declara quien despliega (prod.py). "testserver" vive en test.py.
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_tasks_db",
    "core",
    "accounts",
    "projects",
    "design",
    "registro",
    "seguimiento",
    "topografia",
    "visor",
    "portal",
    "jej_worker",
]
AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "portal.acceso.sin_cache_con_sesion",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "accounts.middleware.RestriccionDeCuenta",  # clave temporal y segundo factor (encargo 35)
]
# Anti-clickjacking: la API y el admin no se incrustan en marcos (cabecera X-Frame-Options y CSP).
X_FRAME_OPTIONS = "DENY"
# CSP (ficha E36, «Endurecimiento»): todo del mismo origen; sin scripts ni estilos en línea.
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "object-src": [CSP.NONE],
    "base-uri": [CSP.NONE],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
}
# Contraseñas: validadores estándar de Django (comunes, numéricas, similitud) y largo mínimo 15, el de NIST SP
# 800-63B-4 cuando es el único factor (decisión U4 del usuario, 2026-12-24).
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 15},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
# Cuerpos: Django limita en memoria el cuerpo NO-archivo (JSON de la API, campos de formulario) con
# DATA_UPLOAD_MAX_MEMORY_SIZE; superarlo da 400. Los archivos subidos (multipart) NO cuentan en ese límite: se
# copian por tramos a disco y su tope es REGISTRO_TAMANO_MAX_BYTES (se comprueba al leer, no antes). El tope
# del cuerpo completo de la petición debe fijarse también en el proxy del despliegue (client_max_body_size o
# equivalente) para no llenar disco temporal con un cuerpo enorme. 4 MiB: política de tamaño, no valor de
# ingeniería. Clasificación H8: política operativa, decisión pendiente (FIXTURE). Cabe un CSV de cronograma
# (va dentro de JSON) y se ajusta por entorno si la fuente lo exige.
DATA_UPLOAD_MAX_MEMORY_SIZE = int(
    os.environ.get("JEJ_DATA_UPLOAD_MAX_MEMORY_SIZE", str(4 * 1024 * 1024))
)

# Inicio de sesión SOLO para el E2E de gestión (ADR 0035, T7). Solo `config.settings.e2e` lo activa; ver `core/e2e.py`.
E2E_LOGIN = False

# Siembra de datos FIXTURE (`sembrar_topo_fx`, `sembrar_seguimiento_fx`): lo sembrado es inmutable, así que está
# apagada salvo en desarrollo con SQLite (`local`), pruebas y el E2E.
SIEMBRA_FX = False

ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "portal.acceso.entorno",
            ]
        },
    }
]

# SQLite por defecto; PostgreSQL con pool por entorno (config/settings/db.py).
DATABASES = construir_databases(os.environ, LOCAL_DIR)
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_TZ = True
STATIC_URL = "static/"
# Estáticos compartidos con el visor (tokens, fuentes, sprite): los genera `pixi run sync-estaticos` (ADR 0035); no se versionan.
STATICFILES_DIRS = [BASE_DIR / "static_gen"]

TASKS = {"default": {"BACKEND": "django_tasks_db.DatabaseBackend"}}

# --- Autenticación y bloqueo (portado en concepto de AeroBim: AXES_FAILURE_LIMIT=5, COOLOFF 15 min).
AUTHENTICATION_BACKENDS = ["accounts.backends.BackendConBloqueo"]
LOGIN_MAX_FALLOS = int(
    os.environ.get("JEJ_LOGIN_MAX_FALLOS", "5")
)  # decisión del usuario 2026-12-10
LOGIN_BLOQUEO_SEGUNDOS = int(os.environ.get("JEJ_LOGIN_BLOQUEO_SEGUNDOS", "900"))  # AeroBim: 15 min

# --- Cuentas (encargo 35).
# Vigencia de una clave temporal: 72 h (decisión U10; propuesta operativa, sin norma).
CLAVE_TEMPORAL_SEGUNDOS = 72 * 3600
# Vigencia del enlace de invitación: el mismo plazo aprobado en U10.
INVITACION_SEGUNDOS = 72 * 3600
# Plazo entre la contraseña correcta y el código: 5 min. Política operativa (FIXTURE), sin fuente.
SEGUNDO_FACTOR_ESPERA_SEGUNDOS = 300
# Segundo factor obligatorio para cuentas INTERNO; opcional para el resto (decisión U3).
SEGUNDO_FACTOR_OBLIGATORIO = True
# Crear la propia cuenta desde la web: solo SOFOS Viewer lo puede activar (ADR 0054). La plataforma no lee variable.
REGISTRO_LIBRE = False
# Dominio de correo que admite ese registro (sin @). Solo el viewer lo lee, con el registro encendido.
REGISTRO_DOMINIO = ""
# El superusuario puede usar la web en desarrollo; `prod` lo apaga (decisión U2).
INGRESO_SUPERUSUARIO = True

# --- SOFOS Viewer (ADR 0054). En la plataforma quedan apagados; los prende `config.settings._viewer_comun`.
SOFOS_VIEWER = False
VISOR_ADMIN_PUBLICA = False  # ADMIN también carga y organiza Archivos 3D
INVITACION_ROLES: tuple[str, ...] | None = None  # None: los de `accounts.invitaciones`
VISOR_EMISIONES = False  # apagado: lo publicado lo ve todo miembro con `visor.ver`
VISOR_SIN_BAJAR = False  # apagado: los datos se revalidan y `octree.bin` se entrega entero

# --- Carga desde la web (ADR 0055). Apagada salvo que SOFOS Viewer la encienda (`JEJ_CARGA_WEB=1`). Ningún límite
# tiene valor por defecto: con la carga encendida y uno ausente, la aplicación no inicia.
CARGA_WEB = False
CARGAS_DIR = CONVERSION_DIR = None
CARGA_MAX_GB = CARGA_CUOTA_PROYECTO_GB = CARGA_ABIERTAS_MAX = CARGA_VENCE_H = None
CONVERSION_NUBES = False
CONVERSION_MAX_PUNTOS = None
IFC_TOLERANCIA_LINEAL_M = IFC_TOLERANCIA_ANGULAR_RAD = None
IFC_FUENTE_TOLERANCIAS = IFC_ELEMENTOS_POR_BLOQUE = None

# --- Sesión (encargo 31, T1). 12 h y cierre al cerrar el navegador: decisión D-E7 de
# `docs/ux/FICHA_ENTRADA_NAVEGACION_V2.md` (ADR 0040 §8), «política aprobada (FIXTURE operativo)»; K1 = A la extiende
# al Mandante. El vencimiento se fija al ingresar: abrir páginas no lo extiende (SESSION_SAVE_EVERY_REQUEST apagado).
SESSION_COOKIE_AGE = int(os.environ.get("JEJ_SESION_SEGUNDOS", "43200"))
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
LOGIN_URL = "portal:ingresar"
CSRF_FAILURE_VIEW = "portal.ingreso.fallo_csrf"
#: nombre con que la cuenta queda en la aplicación de autenticación
TOTP_EMISOR = "Levantamiento Digital"

# Entorno declarado: mientras sea PRUEBA las páginas lo anuncian. Obligatorio en producción (ver `prod.py`).
ENTORNO = os.environ.get("JEJ_ENTORNO", "PRUEBA")
# `admin/` solo se publica con DEBUG o si se pide explícitamente (ADR 0040 §3).
ADMIN_DJANGO = os.environ.get("JEJ_ADMIN_DJANGO") == "1"

# --- Vista del Mandante (encargo 33, ADR 0042 §1): clave dedicada de la referencia `R-`. Sin valor por defecto y sin
# reemplazo por `SECRET_KEY`: sin clave, la vista del Mandante no existe (404). Una clave corta impide iniciar.
CLAVE_SEUDONIMO = os.environ.get("JEJ_CLAVE_SEUDONIMO") or None
if CLAVE_SEUDONIMO is not None and len(CLAVE_SEUDONIMO) < 32:
    raise ImproperlyConfigured("JEJ_CLAVE_SEUDONIMO debe tener al menos 32 caracteres")

# --- Registro de documentos (Entregable -> Revision). Archivos fuera del repositorio.
# `prod` lo cierra (404) hasta el encargo 37.
REGISTRO_DOCUMENTOS_ABIERTO = True
ALMACEN_DIR = Path(os.environ.get("JEJ_ALMACEN_DIR") or (LOCAL_DIR / "almacen"))
# Tope por archivo: el de AeroBim (storage.TAMANO_MAXIMO_BYTES, 200 MiB). Política de tamaño, no valor de ingeniería.
# Clasificación H8: política operativa, decisión pendiente (FIXTURE); la fuente citada es AeroBim, no una norma.
REGISTRO_TAMANO_MAX_BYTES = int(
    os.environ.get("JEJ_REGISTRO_TAMANO_MAX_BYTES", str(200 * 1024 * 1024))
)

# --- Archivos 3D (encargo 42): paquetes publicados del visor. Fuera del repositorio.
PAQUETES_DIR = Path(os.environ.get("JEJ_PAQUETES_DIR") or (LOCAL_DIR / "paquetes"))
# Con un valor (ubicación `internal` del proxy), los datos se entregan con `X-Accel-Redirect`; sin él, los sirve Django.
PAQUETES_ACCEL = os.environ.get("JEJ_PAQUETES_ACCEL") or None
# GB (1 GB = 1024^3, como `deploy/sofosviewer/comprobar-disco`) que deben quedar libres tras publicar un paquete.
# Sin valor por defecto: sin ella solo se exige que el paquete quepa. SOFOS Viewer en producción la exige.
_RESERVA_GB = os.environ.get("JEJ_DISCO_RESERVA_GB", "").strip()
if _RESERVA_GB and not (_RESERVA_GB.isascii() and _RESERVA_GB.isdigit()):
    raise ImproperlyConfigured("JEJ_DISCO_RESERVA_GB debe ser un número entero de GB")
DISCO_RESERVA_GB = int(_RESERVA_GB) if _RESERVA_GB else None
# Segundos que puede tardar cada `pg_dump`/`pg_restore`. Sin valor por defecto: sin ella no hay plazo y se avisa.
_PLAZO_S = os.environ.get("JEJ_RESPALDO_PLAZO_S", "").strip()
if _PLAZO_S and not (_PLAZO_S.isascii() and _PLAZO_S.isdigit() and int(_PLAZO_S) > 0):
    raise ImproperlyConfigured(
        "JEJ_RESPALDO_PLAZO_S debe ser un número entero de segundos mayor que 0"
    )
RESPALDO_PLAZO_S = int(_PLAZO_S) if _PLAZO_S else None
# Visor compilado que copia `scripts/sync_estaticos.py`; se sirve como estático bajo `visor/`.
VISOR_DIR = BASE_DIR / "static_gen" / "visor"

# --- Seguimiento: tope TOTAL de vínculos tarea-elemento por cronograma (además del tope por rango del kernel).
# Clasificación H8: política operativa, decisión pendiente (FIXTURE). Valor: DECISIÓN PENDIENTE, sin fuente
# (FIXTURE para pruebas y desarrollo). Evita que un CSV pequeño en texto
# (p. ej. varias tareas con rangos enormes) genere millones de filas. Quien despliega lo fija con
# JEJ_CRONOGRAMA_MAX_VINCULOS; este valor por defecto solo existe para no dejar la ruta sin tope.
CRONOGRAMA_MAX_VINCULOS = int(os.environ.get("JEJ_CRONOGRAMA_MAX_VINCULOS", "200000"))

# --- Seguimiento: paginación de la bandeja (política de interfaz, no valor de ingeniería).
BANDEJA_PAGINA_MAX = int(os.environ.get("JEJ_BANDEJA_PAGINA_MAX", "200"))
