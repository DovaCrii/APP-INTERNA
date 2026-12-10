"""Construcción de `DATABASES` por entorno. Sin secretos en el repositorio.

- Por defecto SQLite (WAL, IMMEDIATE) para desarrollo local y pruebas, igual que antes.
- `JEJ_DB_ENGINE=postgresql`: PostgreSQL con pool de psycopg (`OPTIONS.pool`). Decisión del usuario
  (2026-12-10): PostgreSQL con pool; ADR 0002 aceptado por el usuario el 2026-12-10 (spike S1b). Fuente de la exigencia de pool: `docs/INFORME_SPIKE_S1B.md` (S1b midió pool de 4 a 20
  conexiones; sin pool NO PASA en ninguna celda).
- El tamaño del pool NO tiene valor por defecto: `JEJ_DB_POOL_MIN` y `JEJ_DB_POOL_MAX` son obligatorios
  y los fija quien despliega (el rango medido en S1b es una referencia, no un valor impuesto).
- Credenciales solo por entorno (`JEJ_DB_NAME`, `JEJ_DB_USER`, `JEJ_DB_PASSWORD` (obligatoria), `JEJ_DB_SSLMODE`
  (obligatorio), `JEJ_DB_HOST`, `JEJ_DB_PORT`); nada de esto se guarda en archivos.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

# Modos de libpq que cifran el canal. «disable», «allow» y «prefer» admiten tráfico en claro: no se aceptan.
SSLMODES_ADMITIDOS = frozenset({"require", "verify-ca", "verify-full"})

SQLITE_OPCIONES = {
    "transaction_mode": "IMMEDIATE",
    "timeout": 5,
    "init_command": "PRAGMA journal_mode=WAL;PRAGMA synchronous=NORMAL;PRAGMA busy_timeout=5000;",
}


def _entero_positivo(env: Mapping[str, str], clave: str) -> int:
    bruto = env.get(clave, "").strip()
    try:
        valor = int(bruto)
    except ValueError:
        raise ImproperlyConfigured(f"{clave} es obligatorio y debe ser un entero") from None
    if valor < 1:
        raise ImproperlyConfigured(f"{clave} debe ser >= 1")
    return valor


def construir_databases(env: Mapping[str, str], local_dir: Path) -> dict:
    motor = env.get("JEJ_DB_ENGINE", "sqlite").strip().lower()
    if motor == "sqlite":
        return {
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": local_dir / "db.sqlite3",
                "OPTIONS": dict(SQLITE_OPCIONES),
            }
        }
    if motor != "postgresql":
        raise ImproperlyConfigured(f"JEJ_DB_ENGINE desconocido: {motor!r}")
    faltan = [
        k
        for k in ("JEJ_DB_NAME", "JEJ_DB_USER", "JEJ_DB_HOST", "JEJ_DB_PASSWORD")
        if not env.get(k)
    ]
    if faltan:
        raise ImproperlyConfigured("faltan variables de entorno: " + ", ".join(faltan))
    sslmode = env.get("JEJ_DB_SSLMODE", "").strip()
    if sslmode not in SSLMODES_ADMITIDOS:
        raise ImproperlyConfigured(
            "JEJ_DB_SSLMODE es obligatorio y debe ser uno de: "
            + ", ".join(sorted(SSLMODES_ADMITIDOS))
        )
    pmin = _entero_positivo(env, "JEJ_DB_POOL_MIN")
    pmax = _entero_positivo(env, "JEJ_DB_POOL_MAX")
    if pmax < pmin:
        raise ImproperlyConfigured("JEJ_DB_POOL_MAX debe ser >= JEJ_DB_POOL_MIN")
    return {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env["JEJ_DB_NAME"],
            "USER": env["JEJ_DB_USER"],
            "PASSWORD": env["JEJ_DB_PASSWORD"],
            "HOST": env["JEJ_DB_HOST"],
            "PORT": env.get("JEJ_DB_PORT", ""),
            "OPTIONS": {"pool": {"min_size": pmin, "max_size": pmax}, "sslmode": sslmode},
        }
    }
