"""Configuración de seguridad: cabeceras anti-marco, hosts, validadores y `check --deploy` en prod."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings

SERVER = Path(__file__).resolve().parents[2]
# Valores de PRUEBA (FIXTURE): ni claves ni hosts reales. La clave es larga y variada para cumplir W009.
ENV_PROD = {
    "DJANGO_SETTINGS_MODULE": "config.settings.prod",
    "JEJ_SECRET_KEY": "fx-" + "".join(chr(65 + (i * 7) % 58) for i in range(60)) + "-prueba",
    "JEJ_ALLOWED_HOSTS": "jej.fixture.invalid",
    "JEJ_CSRF_TRUSTED_ORIGINS": "https://jej.fixture.invalid",
    "JEJ_HSTS_SECONDS": "3600",  # FIXTURE; el valor real lo decide quien despliega
    "JEJ_HSTS_INCLUDE_SUBDOMAINS": "1",
    "JEJ_HSTS_PRELOAD": "1",
    "JEJ_ENTORNO": "PRODUCCION",
    "JEJ_DB_ENGINE": "postgresql",
    "JEJ_DB_NAME": "fx",
    "JEJ_DB_USER": "fx",
    "JEJ_DB_HOST": "db.fixture.invalid",
    "JEJ_DB_PASSWORD": "x-de-prueba",
    "JEJ_DB_SSLMODE": "verify-full",
    "JEJ_DB_POOL_MIN": "2",
    "JEJ_DB_POOL_MAX": "7",
}


def _manage(env_extra: dict, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JEJ_", "DJANGO_"))}
    env.update(env_extra)
    return subprocess.run(
        [sys.executable, "manage.py", *args], cwd=SERVER, env=env, capture_output=True, text=True,
        timeout=120,
    )  # fmt: skip


def _deploy(tmp_path, extra=None):
    # En este entorno no está instalado psycopg (ver pixi.toml): el módulo envoltorio importa prod.py TAL CUAL
    # y solo cambia el motor a SQLite en memoria para que `check` pueda cargar. Las opciones de la base
    # (pool, sslmode, contraseña) se prueban aparte en `test_roles_y_config.py`.
    (tmp_path / "prod_sin_psycopg.py").write_text(
        "from config.settings.prod import *  # noqa\n"
        "DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}\n",
        encoding="utf-8",
    )
    env = {
        **ENV_PROD,
        "DJANGO_SETTINGS_MODULE": "prod_sin_psycopg",
        "PYTHONPATH": f"{tmp_path}{os.pathsep}{SERVER}",
    }
    r = _manage(env, "check", "--deploy", "--fail-level", "WARNING")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "no issues" in (r.stdout + r.stderr).lower()


@pytest.mark.parametrize(
    "clave",
    [
        "JEJ_SECRET_KEY", "JEJ_ALLOWED_HOSTS", "JEJ_CSRF_TRUSTED_ORIGINS", "JEJ_HSTS_SECONDS",
        "JEJ_HSTS_INCLUDE_SUBDOMAINS", "JEJ_HSTS_PRELOAD", "JEJ_DB_PASSWORD", "JEJ_DB_SSLMODE",
        "JEJ_ENTORNO",
    ],
)  # fmt: skip
def test_prod_sin_una_variable_obligatoria_falla_en_voz_alta(clave):
    env = {k: v for k, v in ENV_PROD.items() if k != clave}
    r = _manage(env, "check")
    assert r.returncode != 0 and "ImproperlyConfigured" in r.stderr and clave in r.stderr


@pytest.mark.parametrize(
    "cambio",
    [
        {"JEJ_ALLOWED_HOSTS": "*"}, {"JEJ_DB_ENGINE": "sqlite"}, {"JEJ_HSTS_PRELOAD": "si"},
        {"JEJ_DB_SSLMODE": "prefer"}, {"JEJ_ENTORNO": "DEMO"},
    ],
)  # fmt: skip
def test_prod_con_valores_inseguros_falla(cambio):
    r = _manage({**ENV_PROD, **cambio}, "check")
    assert r.returncode != 0 and "ImproperlyConfigured" in r.stderr


def test_prod_nunca_crea_archivo_de_clave():
    fuente = (SERVER / "config" / "settings" / "prod.py").read_text(encoding="utf-8")
    assert "secret_key" not in fuente and "write_text" not in fuente and "open(" not in fuente


def test_testserver_solo_en_test_y_no_en_base():
    from config.settings import base

    assert "testserver" not in base.ALLOWED_HOSTS and "testserver" in settings.ALLOWED_HOSTS


def test_cabeceras_anti_marco(client):
    r = client.get("/api/v1/notificaciones")  # 401 también lleva las cabeceras
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]


def test_validadores_de_contrasena_estandar():
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError

    assert len(settings.AUTH_PASSWORD_VALIDATORS) == 4
    for mala in ("12345678", "password", "corta1"):
        with pytest.raises(ValidationError):
            validate_password(mala)
    validate_password("una-frase-larga-y-poco-comun-7421")


def test_secret_key_dev_se_crea_con_0600(tmp_path, monkeypatch):
    from config.settings import local

    monkeypatch.delenv("JEJ_SECRET_KEY", raising=False)
    monkeypatch.setattr(local, "LOCAL_DIR", tmp_path / ".local")
    k = local._secret_key()
    ruta = tmp_path / ".local" / "secret_key"
    assert len(k) >= 50 and ruta.read_text(encoding="utf-8").strip() == k
    if os.name != "nt":
        assert oct(ruta.stat().st_mode & 0o777) == "0o600"
