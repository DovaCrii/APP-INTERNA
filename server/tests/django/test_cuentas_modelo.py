"""Modelo de cuentas (encargo 35, T1 y T8) y sus siembras."""

from __future__ import annotations

from pathlib import Path

import pytest
from accounts.models import Membership, User
from django.core.management import call_command

SERVER = Path(__file__).resolve().parents[2]


def test_una_cuenta_nueva_queda_sin_clasificar_y_sin_clave_pendiente(db):
    u = User.objects.create_user("fx-modelo")
    assert u.tipo is None and u.debe_cambiar_clave is False and u.clave_temporal_vence is None


def test_no_hay_cambios_de_modelo_sin_migracion(db):
    call_command("makemigrations", "accounts", check=True, dry_run=True, verbosity=0)


def test_clasificacion_max_no_queda_fuera_de_las_migraciones():
    usos = [
        p.relative_to(SERVER).as_posix()
        for p in SERVER.rglob("*.py")
        if "migrations" not in p.parts
        and p.name != Path(__file__).name
        and "clasificacion_max" in p.read_text(encoding="utf-8")
    ]
    assert usos == []
    assert "clasificacion_max" not in {f.name for f in Membership._meta.get_fields()}


@pytest.mark.parametrize("comando", ["sembrar_topo_fx", "sembrar_seguimiento_fx"])
def test_las_siembras_clasifican_sus_cuentas(db, settings, tmp_path, comando):
    settings.ALMACEN_DIR = tmp_path
    call_command(comando, verbosity=0)
    assert User.objects.exists()
    assert not User.objects.filter(tipo__isnull=True).exists()
    externos = Membership.objects.filter(user__tipo="EXTERNO")
    assert set(externos.values_list("rol", flat=True)) <= {"CLIENTE_OBSERVADOR"}


def test_la_siembra_de_acceso_clasifica_sus_cuentas(db, settings, monkeypatch):
    settings.E2E_LOGIN = True
    monkeypatch.setenv("JEJ_FX_CLAVE", "clave-de-prueba-larga-7421")
    call_command("sembrar_acceso_fx", verbosity=0)
    assert not User.objects.filter(tipo__isnull=True).exists()
    assert User.objects.get(username="fx-mandante-vacio").tipo == "EXTERNO"
