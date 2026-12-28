import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

SECRET_KEY = "solo-para-pruebas"
SIEMBRA_FX = True  # base de pruebas desechable (también con PostgreSQL en la CI)
# Apagado para que las pruebas de otras pantallas entren con `force_login`; `test_segundo_factor.py` lo enciende y
# comprueba que `base` lo trae encendido.
SEGUNDO_FACTOR_OBLIGATORIO = False
CLAVE_SEUDONIMO = "FIXTURE-clave-seudonimo-solo-para-pruebas"  # solo pruebas
ALLOWED_HOSTS = [*ALLOWED_HOSTS, "testserver"]  # noqa: F405
if os.environ.get("JEJ_DB_ENGINE", "").strip().lower() == "postgresql":
    # Paridad con producción (ADR 0002): `base` ya construyó DATABASES con PostgreSQL y pool desde
    # JEJ_DB_* (sin valores por defecto: los fija la CI). `construir_databases` exige un sslmode
    # cifrado; el servicio de CI es un contenedor en loopback sin TLS, así que SOLO en pruebas el
    # sslmode efectivo sale de JEJ_DB_SSLMODE_TEST (obligatorio).
    _ssl_test = os.environ.get("JEJ_DB_SSLMODE_TEST", "").strip()
    if not _ssl_test:
        raise ImproperlyConfigured(
            "pruebas con PostgreSQL: defina JEJ_DB_SSLMODE_TEST (p. ej. disable en la CI)"
        )
    DATABASES["default"]["OPTIONS"]["sslmode"] = _ssl_test  # noqa: F405
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
TASKS = {"default": {"BACKEND": "django.tasks.backends.immediate.ImmediateBackend"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
