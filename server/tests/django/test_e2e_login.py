"""El inicio de sesión de prueba del E2E no puede quedar activo fuera del servidor de pruebas (T7, ADR 0035)."""

from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path

import pytest
from accounts.models import User
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

AJUSTES = Path(settings.BASE_DIR) / "config" / "settings"


def test_solo_e2e_py_activa_el_flag_y_los_demas_ajustes_no_lo_tocan():
    activan = [
        p.name
        for p in AJUSTES.glob("*.py")
        if re.search(r"^E2E_LOGIN\s*=\s*True", p.read_text(encoding="utf-8"), re.M)
    ]
    assert activan == ["e2e.py"]
    assert re.search(
        r"^E2E_LOGIN\s*=\s*False", (AJUSTES / "base.py").read_text(encoding="utf-8"), re.M
    )


def test_en_pruebas_el_flag_esta_apagado_y_la_ruta_no_existe(client, db):
    assert settings.E2E_LOGIN is False
    User.objects.create_user("fx-topografo", password="x")
    assert client.get("/_e2e/login/fx-topografo/").status_code == 404


def test_produccion_no_lee_el_flag_ni_con_la_variable_de_entorno(monkeypatch):
    monkeypatch.setenv("JEJ_E2E_LOGIN", "1")
    fuente = (AJUSTES / "prod.py").read_text(encoding="utf-8")
    assert "E2E_LOGIN" not in fuente and "JEJ_E2E_LOGIN" not in fuente


_MODULOS_AJUSTES = ("config.settings.base", "config.settings.local", "config.settings.e2e")


def _cargar_e2e():
    # `e2e` hace `from .local import *` y `local` hereda de `base`, que construye DATABASES desde el entorno:
    # se recargan los tres para que lean el motor del entorno actual de la prueba.
    for nombre in _MODULOS_AJUSTES:
        sys.modules.pop(nombre, None)
    return importlib.import_module("config.settings.e2e")


@pytest.fixture
def limpiar_modulos_e2e():
    """Restaura los módulos de ajustes originales al terminar, para no arrastrar el motor fijado por la prueba."""
    previos = {n: sys.modules.get(n) for n in _MODULOS_AJUSTES}
    yield
    for nombre, modulo in previos.items():
        if modulo is None:
            sys.modules.pop(nombre, None)
        else:
            sys.modules[nombre] = modulo


def test_e2e_py_exige_la_variable_y_fuerza_debug_y_base_propia(monkeypatch, limpiar_modulos_e2e):
    monkeypatch.setenv(
        "JEJ_DB_ENGINE", "sqlite"
    )  # independiente del motor del entorno (p. ej. job linux-pg)
    monkeypatch.delenv("JEJ_E2E_LOGIN", raising=False)
    with pytest.raises(ImproperlyConfigured):
        _cargar_e2e()
    monkeypatch.setenv("JEJ_E2E_LOGIN", "1")
    m = _cargar_e2e()
    try:
        assert m.E2E_LOGIN is True and m.DEBUG is True  # el flag nunca va sin DEBUG
        assert str(m.DATABASES["default"]["NAME"]).endswith("e2e.sqlite3")
    finally:
        sys.modules.pop("config.settings.e2e", None)


def test_e2e_py_se_niega_con_postgresql_aunque_la_variable_este_activa(
    monkeypatch, limpiar_modulos_e2e
):
    """Control negativo del candado: el servidor E2E nunca corre sobre una base compartida."""
    monkeypatch.setenv("JEJ_E2E_LOGIN", "1")
    monkeypatch.setenv("JEJ_DB_ENGINE", "postgresql")
    # Configuración PostgreSQL completa (valores de prueba): el rechazo debe venir del candado de e2e.py, no de db.py.
    for k, v in {
        "JEJ_DB_NAME": "x",
        "JEJ_DB_USER": "x",
        "JEJ_DB_HOST": "127.0.0.1",
        "JEJ_DB_PASSWORD": "x-solo-prueba",
        "JEJ_DB_SSLMODE": "require",
        "JEJ_DB_POOL_MIN": "1",
        "JEJ_DB_POOL_MAX": "2",
    }.items():
        monkeypatch.setenv(k, v)
    with pytest.raises(ImproperlyConfigured, match="solo usa SQLite propio"):
        _cargar_e2e()


@pytest.fixture
def con_ruta(settings):
    settings.ROOT_URLCONF = "tests.django.urls_e2e"
    settings.E2E_LOGIN = True
    settings.DEBUG = True


def test_login_e2e_solo_usuarios_fx_no_staff_y_redirige_dentro_del_sitio(client, db, con_ruta):
    User.objects.create_user("fx-topografo", password="x")
    User.objects.create_user("real", password="x")
    User.objects.create_user("fx-admin", password="x", is_staff=True)
    r = client.get("/_e2e/login/fx-topografo/?next=/proyectos/FX-P1/topografia/2/")
    assert r.status_code == 302 and r["Location"] == "/proyectos/FX-P1/topografia/2/"
    assert "_auth_user_id" in client.session
    for nombre in ("real", "fx-admin", "no-existe"):
        client.logout()
        assert client.get(f"/_e2e/login/{nombre}/").status_code == 404
        assert "_auth_user_id" not in client.session
    r = client.get("/_e2e/login/fx-topografo/?next=https://externo.example/")
    assert r["Location"] == "/"


def test_login_e2e_se_niega_sin_debug_aunque_el_flag_quede_activo(client, db, con_ruta, settings):
    User.objects.create_user("fx-topografo", password="x")
    settings.DEBUG = False
    assert client.get("/_e2e/login/fx-topografo/").status_code == 404
    with override_settings(E2E_LOGIN=False, DEBUG=True):
        assert client.get("/_e2e/login/fx-topografo/").status_code == 404
