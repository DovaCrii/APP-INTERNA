"""`manage.py cuenta` y `membresia` (encargo 35, T4)."""

from __future__ import annotations

import io
import json
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest
from accounts import bloqueo
from accounts.management.commands import cuenta as comando
from accounts.models import IntentoLogin, Membership, User
from core.models import AuditEvent
from django.core.management import CommandError, call_command

from tests.django.cuentas_ayudas import con_factor, cuenta

SERVER = Path(__file__).resolve().parents[2]


@pytest.fixture
def terminal(monkeypatch):
    monkeypatch.setattr(comando, "terminal_interactiva", lambda: True)
    monkeypatch.setattr(comando, "usuario_so", lambda: "fx-operador")


def _correr(*args) -> str:
    salida = io.StringIO()
    call_command(*args, stdout=salida)
    return salida.getvalue()


def _clave_de(salida: str) -> str:
    return salida.strip().rsplit(": ", 1)[1]


def _todo_lo_auditado() -> str:
    return json.dumps(list(AuditEvent.objects.values_list("antes", "despues", "objeto_id")))


def test_crear_muestra_la_clave_una_vez_y_no_la_registra(db, terminal, caplog):
    caplog.set_level(logging.DEBUG)
    salida = _correr("cuenta", "crear", "fx-c", "--tipo", "INTERNO")
    clave = _clave_de(salida)
    u = User.objects.get(username="fx-c")
    assert u.check_password(clave) and u.debe_cambiar_clave
    assert salida.count(clave) == 1
    assert clave not in _todo_lo_auditado() and clave not in caplog.text
    assert "usuario_so" in _todo_lo_auditado()


def test_la_clave_no_se_puede_pasar_como_argumento(db, terminal):
    with pytest.raises(CommandError):
        _correr("cuenta", "crear", "fx-c", "--tipo", "INTERNO", "--clave", "x" * 20)


@pytest.mark.parametrize("accion", ["crear", "restablecer"])
def test_sin_terminal_interactiva_no_genera_clave_y_falla(db, accion):
    if accion == "restablecer":
        cuenta("fx-c")
    antes = list(User.objects.values_list("username", "password"))
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings.test"}
    args = ["cuenta", accion, "fx-c", *(["--tipo", "INTERNO"] if accion == "crear" else [])]
    r = subprocess.run(
        [sys.executable, "manage.py", *args], cwd=SERVER, env=env, capture_output=True, text=True,
        stdin=subprocess.DEVNULL, timeout=120,
    )  # fmt: skip
    assert r.returncode != 0 and "terminal interactivo" in r.stderr
    assert "Clave temporal (" not in r.stdout
    assert list(User.objects.values_list("username", "password")) == antes


def test_restablecer_cambia_la_clave_y_quita_el_factor_solo_si_se_pide(db, terminal):
    u = cuenta("fx-c")
    con_factor(u)
    _correr("cuenta", "restablecer", "fx-c")
    u.refresh_from_db()
    assert u.debe_cambiar_clave and hasattr(User.objects.get(pk=u.pk), "segundo_factor")
    _correr("cuenta", "restablecer", "fx-c", "--quitar-segundo-factor")
    assert not hasattr(User.objects.get(pk=u.pk), "segundo_factor")


def test_listar_desactivar_reactivar_y_desbloquear(db, terminal):
    cuenta("fx-c")
    assert "fx-c  INTERNO  activa" in _correr("cuenta", "listar")
    _correr("cuenta", "desactivar", "fx-c")
    assert not User.objects.get(username="fx-c").is_active
    _correr("cuenta", "reactivar", "fx-c")
    assert User.objects.get(username="fx-c").is_active
    for _ in range(5):
        bloqueo.reservar_intento("fx-c")
        bloqueo.registrar_fallo("fx-c")
    assert bloqueo.esta_bloqueado("fx-c")
    _correr("cuenta", "desbloquear", "fx-c")
    assert not IntentoLogin.objects.exists()


def test_membresia_asignar_y_revocar(proyecto, terminal):
    cuenta("fx-c")
    _correr("membresia", "asignar", "fx-c", proyecto.codigo, "ADMIN")
    assert Membership.objects.get().rol == "ADMIN"
    with pytest.raises(CommandError, match="único ADMIN"):
        _correr("membresia", "revocar", "fx-c", proyecto.codigo)
    _correr("membresia", "asignar", cuenta("fx-d").username, proyecto.codigo, "ADMIN")
    salida = _correr("membresia", "revocar", "fx-c", proyecto.codigo)
    assert "no se reasignan): 0" in salida
    with pytest.raises(CommandError, match="no es miembro"):
        _correr("membresia", "revocar", "fx-c", proyecto.codigo)


@pytest.mark.parametrize(
    "args",
    [
        ("membresia", "asignar", "nadie", "FX-PROY", "REVISOR"),
        ("membresia", "asignar", "fx-e", "NO-EXISTE", "REVISOR"),
        ("membresia", "asignar", "fx-e", "FX-PROY", "REVISOR"),  # externo con rol interno
        ("cuenta", "desactivar", "nadie"),
    ],
)
def test_los_errores_salen_como_error_del_comando(proyecto, terminal, args):
    cuenta("fx-e", tipo="EXTERNO")
    with pytest.raises(CommandError):
        _correr(*args)
    assert not Membership.objects.exists()
