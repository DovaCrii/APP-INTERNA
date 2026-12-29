"""Siembra FIXTURE de `prod_local.py`: los ajustes de E2E sobre la base propia de esa prueba. NUNCA se despliega."""

from config.settings.e2e import *  # noqa: F403
from config.settings.e2e import DATABASES, LOCAL_DIR

DATABASES["default"]["NAME"] = LOCAL_DIR / "e2e_prod.sqlite3"
