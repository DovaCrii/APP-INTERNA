"""Desarrollo local. La clave secreta se genera y guarda en `server/.local/secret_key` (permisos 0600).

SOLO desarrollo: producción usa `config.settings.prod`, que exige `JEJ_SECRET_KEY` y nunca crea archivos.
"""

import os
import secrets

from .base import *  # noqa: F403
from .base import DATABASES, LOCAL_DIR


def _secret_key() -> str:
    if os.environ.get("JEJ_SECRET_KEY"):
        return os.environ["JEJ_SECRET_KEY"]
    LOCAL_DIR.mkdir(exist_ok=True)
    ruta = LOCAL_DIR / "secret_key"
    if not ruta.exists():
        # Se crea con 0600 desde el inicio (sin ventana con permisos abiertos); en Windows el modo se ignora.
        fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(secrets.token_urlsafe(64))
    return ruta.read_text(encoding="utf-8").strip()


SECRET_KEY = _secret_key()
# Con PostgreSQL (`JEJ_DB_ENGINE`) la base puede ser compartida: no se siembra.
SIEMBRA_FX = DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3"
