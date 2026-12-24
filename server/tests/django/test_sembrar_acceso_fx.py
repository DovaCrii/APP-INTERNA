"""Cuentas FIXTURE del E2E del ingreso (encargo 31, T8). La clave se genera en la prueba."""

from __future__ import annotations

import secrets
from io import StringIO

import pytest
from accounts import roles
from accounts.models import Membership, User
from django.core.management import CommandError, call_command
from portal.management.commands.sembrar_acceso_fx import CUENTAS


@pytest.fixture
def clave(monkeypatch) -> str:
    valor = secrets.token_urlsafe(18)
    monkeypatch.setenv("JEJ_FX_CLAVE", valor)
    return valor


def test_sin_e2e_login_no_asigna_clave(db, settings, clave):
    settings.E2E_LOGIN = False
    with pytest.raises(CommandError):
        call_command("sembrar_acceso_fx", stdout=StringIO())
    assert not User.objects.exists()


def test_sin_clave_no_siembra(db, settings, monkeypatch):
    settings.E2E_LOGIN = True
    monkeypatch.delenv("JEJ_FX_CLAVE", raising=False)
    with pytest.raises(CommandError):
        call_command("sembrar_acceso_fx", stdout=StringIO())
    assert not User.objects.exists()


def test_cubre_los_roles_que_faltan_sin_tocar_los_de_topografia_ni_mostrar_la_clave(
    db, settings, clave
):
    settings.E2E_LOGIN = True
    call_command("sembrar_topo_fx", verbosity=0)
    antes = dict(User.objects.values_list("username", "password"))
    salida = StringIO()
    call_command("sembrar_acceso_fx", stdout=salida)
    call_command("sembrar_acceso_fx", stdout=salida)  # idempotente
    assert clave not in salida.getvalue()
    despues = dict(User.objects.values_list("username", "password"))
    assert {k: despues[k] for k in antes} == antes
    assert set(Membership.objects.values_list("rol", flat=True)) == set(roles.ROLES)
    assert all(User.objects.get(username=n).check_password(clave) for n, _ in CUENTAS)
    assert not Membership.objects.filter(user__username="fx-sin-proyectos").exists()
    assert Membership.objects.filter(user__username="fx-dos-proyectos").count() == 2
