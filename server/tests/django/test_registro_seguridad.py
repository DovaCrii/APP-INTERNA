"""Registro de eventos de seguridad (E41 T1; hallazgos A-01 y A-02). Cuentas y claves sintéticas."""

from __future__ import annotations

import json
import logging

import pytest
from accounts.models import Membership, User
from django.test import Client
from django.urls import reverse
from projects.models import Project

from tests.django.test_seguridad_config import _ajustes_sin_psycopg, _manage

pytestmark = pytest.mark.django_db

CLAVE = "clave-de-prueba-larga-7421"
MALA = "clave-equivocada-0000"
CAMPOS = {"hora", "evento", "usuario", "ruta", "estado", "proyecto"}


@pytest.fixture(autouse=True)
def _nivel(caplog):
    caplog.set_level(logging.INFO, logger="jej.seguridad")


def _eventos(caplog) -> list[dict]:
    lineas = [r.getMessage() for r in caplog.records if r.name == "jej.seguridad"]
    assert all("\n" not in x and "\r" not in x for x in lineas)
    eventos = [json.loads(x) for x in lineas]
    assert all(set(e) == CAMPOS for e in eventos)
    return eventos


def _solo(caplog, evento: str) -> dict:
    eventos = _eventos(caplog)
    assert [e["evento"] for e in eventos] == [evento]
    return eventos[0]


@pytest.fixture
def usuario(db):
    return User.objects.create_user("fx-registro", password=CLAVE)


@pytest.fixture
def proyecto_fx(db):
    return Project.objects.create(codigo="FX-SEG", nombre="Proyecto FIXTURE")


def _miembro(proyecto, nombre, rol):
    u = User.objects.create_user(nombre, password=CLAVE)
    Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


def _portal(client, nombre="fx-registro", clave=CLAVE):
    return client.post(reverse("portal:ingresar"), {"username": nombre, "password": clave})


def _api(client, nombre="fx-registro", clave=CLAVE):
    return client.post(
        "/api/auth/login",
        {"username": nombre, "password": clave},
        content_type="application/json",
    )


@pytest.mark.parametrize("entrar", [_portal, _api])
def test_ingreso_correcto(client, usuario, caplog, entrar):
    entrar(client)
    e = _solo(caplog, "INGRESO_OK")
    assert e["usuario"] == usuario.pk and e["ruta"] and e["hora"].endswith(("+00:00", "Z"))


@pytest.mark.parametrize("entrar", [_portal, _api])
def test_ingreso_fallido_sin_nada_de_lo_tecleado(client, usuario, caplog, entrar):
    entrar(client, nombre=MALA, clave=MALA)  # la clave escrita en el campo de usuario
    e = _solo(caplog, "INGRESO_FALLIDO")
    assert e["usuario"] is None
    assert MALA not in caplog.text and CLAVE not in caplog.text


def test_un_salto_de_linea_no_crea_otra_linea(client, db, caplog):
    _portal(client, nombre='x\n{"evento":"INGRESO_OK"}', clave="y\r\nz")
    _solo(caplog, "INGRESO_FALLIDO")


def test_existente_e_inexistente_responden_igual(usuario, caplog):
    a = _api(Client(), "fx-registro", MALA)
    b = _api(Client(), "fx-nadie", MALA)
    assert (a.status_code, a.content) == (b.status_code, b.content) == (401, a.content)
    assert [e["usuario"] for e in _eventos(caplog)] == [None, None]


@pytest.mark.parametrize("entrar", [_portal, _api])
def test_bloqueado(client, usuario, caplog, entrar, settings):
    for _ in range(settings.LOGIN_MAX_FALLOS):
        entrar(client, clave=MALA)
    caplog.clear()
    r = entrar(client)
    assert r.status_code == 429
    e = _solo(caplog, "INGRESO_BLOQUEADO")
    assert e["usuario"] is None and CLAVE not in caplog.text


@pytest.mark.parametrize("salir", ["portal", "api"])
def test_cierre(client, usuario, caplog, salir):
    client.force_login(usuario)
    caplog.clear()
    client.post(reverse("portal:salir") if salir == "portal" else "/api/auth/logout")
    assert _solo(caplog, "SESION_CERRADA")["usuario"] == usuario.pk


#: (rol de quien pide o None = no miembro, ruta, estado)
DENEGADOS = [
    (None, "/api/proyectos/FX-SEG/entregables", 404),
    (None, "/api/v1/proyectos/FX-SEG/incidencias", 404),
    (None, "/proyectos/FX-SEG/", 404),
    ("CLIENTE_OBSERVADOR", "/api/v1/proyectos/FX-SEG/incidencias", 403),
    ("MODELADOR", "/api/proyectos/FX-SEG/membresias", 403),
    ("CLIENTE_OBSERVADOR", "/proyectos/FX-SEG/seguimiento/incidencias/", 404),
    ("ADMIN", "/proyectos/FX-SEG/seguimiento/avance/declarar/", 403),
]


@pytest.mark.parametrize(("rol", "ruta", "estado"), DENEGADOS)
def test_acceso_denegado(client, proyecto_fx, caplog, rol, ruta, estado):
    u = _miembro(proyecto_fx, "fx-d", rol) if rol else User.objects.create_user("fx-d")
    client.force_login(u)
    caplog.clear()
    assert client.get(ruta).status_code == estado
    e = _solo(caplog, "ACCESO_DENEGADO")
    assert (e["usuario"], e["estado"], e["proyecto"]) == (u.pk, estado, proyecto_fx.pk)
    assert e["ruta"] and "/" not in e["ruta"] and "FX-SEG" not in e["ruta"]


@pytest.mark.parametrize("ruta", ["/api/proyectos/NO/entregables", "/proyectos/NO/"])
def test_proyecto_inexistente_queda_sin_id(client, usuario, caplog, ruta):
    client.force_login(usuario)
    caplog.clear()
    assert client.get(ruta).status_code == 404
    assert _solo(caplog, "ACCESO_DENEGADO")["proyecto"] is None


def test_un_404_que_no_es_por_permiso_no_se_registra(client, proyecto_fx, caplog):
    client.force_login(_miembro(proyecto_fx, "fx-co", "COORDINADOR"))
    caplog.clear()
    assert client.get("/api/v1/proyectos/FX-SEG/incidencias/INC-999").status_code == 404
    assert client.get("/no-existe/").status_code == 404
    assert _eventos(caplog) == []


@pytest.mark.parametrize("entrar", [_portal, _api])
def test_una_falla_del_registro_no_impide_ingresar(client, usuario, monkeypatch, entrar):
    def falla(*a, **k):
        raise OSError("disco lleno")

    monkeypatch.setattr(logging.getLogger("jej.seguridad"), "info", falla)
    assert entrar(client).status_code in (200, 302)
    assert client.get(reverse("portal:inicio")).status_code == 200


def test_produccion_registra_en_info(tmp_path):
    env = _ajustes_sin_psycopg(tmp_path)
    codigo = (
        "import logging; print('NIVEL', logging.getLogger('jej.seguridad').getEffectiveLevel())"
    )
    r = _manage(env, "shell", "-c", codigo)
    assert r.returncode == 0, r.stderr
    assert f"NIVEL {logging.INFO}" in r.stdout
