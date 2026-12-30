"""Datos pedidos sin abrir la página (encargo 60): queda registro, no se bloquea. Solo datos FIXTURE."""

from __future__ import annotations

import json

import pytest
from core.models import AuditEvent
from django.urls import reverse
from visor import lecturas_viewer, publicacion

from tests.viewer.ayudas import TRAMO, armar_mundo, cliente, urls


@pytest.fixture
def mundo(db, tmp_path, settings):
    m = armar_mundo(tmp_path, settings)
    settings.VISOR_DIR.mkdir()
    (settings.VISOR_DIR / "v.js").write_text("// FIXTURE", encoding="utf-8")
    (settings.VISOR_DIR / "manifiesto-vite.json").write_text(
        json.dumps({"visor.html": {"file": "v.js"}}), encoding="utf-8"
    )
    return m


def _eventos() -> list[tuple]:
    filas = AuditEvent.objects.filter(accion="DATOS_3D_SIN_ABRIR").order_by("pk")
    return [(e.actor.username, e.objeto_id, e.despues) for e in filas]


def _esperado(mundo, usuario="fx-publicador") -> tuple:
    return (usuario, str(mundo["archivo"].pk), {"version": 1})


def test_pedir_datos_sin_abrir_queda_registrado_una_vez(mundo):
    c = cliente(mundo["publicador"])
    datos = urls(mundo)["datos"]
    assert c.get(datos, **TRAMO).status_code == 206
    assert c.get(datos, **TRAMO).status_code == 206
    assert _eventos() == [_esperado(mundo)]
    # otra sesión de la misma persona es otro registro
    assert cliente(mundo["publicador"]).get(datos, **TRAMO).status_code == 206
    assert _eventos() == [_esperado(mundo)] * 2


def test_un_304_tambien_queda_registrado(mundo):
    datos = urls(mundo)["datos"]
    c = cliente(mundo["publicador"])
    etag = c.get(datos, **TRAMO)["ETag"]
    otra = cliente(mundo["publicador"])  # sesión nueva: su primer pedido es el 304
    assert otra.get(datos, HTTP_IF_NONE_MATCH=etag, **TRAMO).status_code == 304
    assert _eventos() == [_esperado(mundo)] * 2


def test_con_x_accel_queda_registrado(mundo, settings):
    settings.PAQUETES_ACCEL = "/_paquetes/"
    r = cliente(mundo["publicador"]).get(urls(mundo)["datos"], **TRAMO)
    assert r.status_code == 200 and "X-Accel-Redirect" in r
    assert _eventos() == [_esperado(mundo)]


def test_control_negativo_head_no_se_registra(mundo):
    assert cliente(mundo["publicador"]).head(urls(mundo)["datos"], **TRAMO).status_code in (
        200,
        206,
    )
    assert _eventos() == []


def test_no_cuenta_como_apertura_ni_escribe_en_la_sesion(mundo):
    c = cliente(mundo["publicador"])
    antes = dict(c.session.load())
    c.get(urls(mundo)["datos"], **TRAMO)
    assert _eventos() and dict(c.session.load()) == antes
    assert lecturas_viewer.aperturas([mundo["archivo"].pk]) == {}


def test_control_negativo_abrir_y_pedir_no_lo_genera(mundo):
    c = cliente(mundo["publicador"])
    assert c.get(urls(mundo)["pagina"]).status_code == 200
    assert c.get(urls(mundo)["datos"], **TRAMO).status_code == 206
    assert _eventos() == []


def test_control_negativo_lo_que_no_se_entrega_no_se_registra(mundo):
    paquete, datos = mundo["paquete"], urls(mundo)["datos"]
    c = cliente(mundo["publicador"])
    assert c.get(datos).status_code == 403  # los puntos sin rango
    assert cliente(mundo["vecino"]).get(datos, **TRAMO).status_code == 404
    ajeno = reverse("visor:datos", args=["FX-VIS", paquete.uuid, "no-esta.bin"])
    assert c.get(ajeno).status_code == 404
    (publicacion.carpeta_de(paquete) / "octree.bin").write_bytes(b"corto")
    assert c.get(datos, **TRAMO).status_code == 409
    assert _eventos() == []


def test_control_negativo_en_la_plataforma_no_se_registra(mundo, settings):
    settings.SOFOS_VIEWER = False
    assert cliente(mundo["publicador"]).get(urls(mundo)["datos"], **TRAMO).status_code == 206
    assert _eventos() == []
