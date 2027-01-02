"""API de notas (ADR 0057): mismos 404, CSRF, números no finitos y consultas. Solo datos FIXTURE."""

from __future__ import annotations

import json
import uuid

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from visor import urls as urls_plataforma
from visor.models import Nota

from tests.viewer.ayudas import cliente
from tests.viewer.ayudas_notas import (
    actuar,
    armar_notas,
    crear,
    emitir,
    modelo,
    nueva_version,
    pedido,
)


@pytest.fixture
def mundo(db, tmp_path, settings):
    m = armar_notas(tmp_path, settings)
    emitir(m, None, m["revisor"], m["revisor_b"])
    return m


def _url(mundo, paquete=None, nombre="visor:notas", *extra):
    p = paquete or mundo["paquete"]
    return reverse(nombre, args=[mundo["project"].codigo, p.archivo_id, p.version, *extra])


def _post(c, url, cuerpo):
    return c.post(url, cuerpo if isinstance(cuerpo, str) else json.dumps(cuerpo),
                  content_type="application/json")  # fmt: skip


def test_lista_sin_autor_para_los_demas_y_con_no_store(mundo):
    nota = crear(mundo, mundo["revisor"])
    actuar(mundo, mundo["publicador"], nota, "compartir")
    r = cliente(mundo["revisor_b"]).get(_url(mundo))
    assert r.status_code == 200 and r["Cache-Control"] == "private, no-store"
    (fila,) = r.json()["notas"]
    assert "autor" not in fila and fila["compartida"] and not fila["propia"]
    assert mundo["revisor"].username not in r.content.decode()
    assert fila["acciones"] == []
    (mia,) = cliente(mundo["revisor"]).get(_url(mundo)).json()["notas"]
    assert mia["autor"] and mia["propia"] and mia["acciones"] == ["descartar"]
    (pub,) = cliente(mundo["publicador"]).get(_url(mundo)).json()["notas"]
    assert pub["autor"] and pub["acciones"] == ["resolver", "descartar", "dejar"]


def test_nada_de_otro_revisor_llega_ni_su_conteo(mundo):
    b = crear(mundo, mundo["revisor_b"], texto="FIXTURE de B")
    crear(mundo, mundo["revisor_b"], texto="FIXTURE borrador de B", enviar=False)
    c = cliente(mundo["revisor"])
    r = c.get(_url(mundo))
    assert r.json()["notas"] == []
    assert b.uuid.hex[:6].upper() not in r.content.decode()


@pytest.mark.parametrize("quien", ["mandante", "vecino", "sin_revision"])
def test_el_mismo_404(mundo, quien):
    nota = crear(mundo, mundo["revisor"])
    if quien == "sin_revision":
        from tests.viewer.ayudas import persona

        mundo[quien] = persona("fx-r-sin", mundo["project"], "REVISOR")
    r = cliente(mundo[quien]).get(_url(mundo))
    assert (r.status_code, r.json()) == (404, {"error": "No existe."})
    r = _post(
        cliente(mundo[quien]), _url(mundo, None, "visor:nota_accion", nota.uuid, "resolver"),
        {"rev": 1},
    )  # fmt: skip
    assert (r.status_code, r.json()) == (404, {"error": "No existe."})


def test_nota_ajena_uuid_de_otro_archivo_o_accion_inexistente_son_404(mundo):
    nota = crear(mundo, mundo["revisor"])
    otro = modelo(mundo)
    emitir(mundo, otro, mundo["revisor"])
    casos = [
        _url(mundo, None, "visor:nota_accion", uuid.uuid4(), "resolver"),
        _url(mundo, otro, "visor:nota_accion", nota.uuid, "resolver"),
        _url(mundo, None, "visor:nota_accion", nota.uuid, "publicar"),
    ]
    for url in casos:
        r = _post(cliente(mundo["publicador"]), url, {"rev": 1})
        assert (r.status_code, r.json()) == (404, {"error": "No existe."}), url


def test_sin_sesion_401_y_sin_csrf_403(mundo):
    assert Client().get(_url(mundo)).status_code == 401
    c = Client(enforce_csrf_checks=True)
    c.force_login(mundo["revisor"])
    assert _post(c, _url(mundo), pedido()).status_code == 403
    assert not Nota.objects.exists()


@pytest.mark.parametrize("numero", ["NaN", "Infinity", "-Infinity", "1e999", "1" + "0" * 400])
def test_numeros_no_finitos_son_422(mundo, numero):
    cuerpo = json.dumps(pedido()).replace("1.25", numero)
    assert numero in cuerpo
    r = _post(cliente(mundo["revisor"]), _url(mundo), cuerpo)
    assert r.status_code == 422 and not Nota.objects.exists()


def test_crear_repetir_y_conflicto_de_rev(mundo):
    c = cliente(mundo["revisor"])
    uno = pedido(enviar=False)
    assert _post(c, _url(mundo), uno).status_code == 201
    assert _post(c, _url(mundo), uno).status_code == 200
    assert Nota.objects.count() == 1
    url = _url(mundo, None, "visor:nota_accion", uuid.UUID(uno["id"]), "editar")
    assert _post(c, url, {"rev": 1, "texto": "FIXTURE dos"}).status_code == 200
    r = _post(c, url, {"rev": 1, "texto": "FIXTURE tres"})
    assert r.status_code == 409 and r.json()["error"].startswith("La nota cambió")


def test_las_consultas_no_crecen_con_las_notas(mundo):
    c = cliente(mundo["publicador"])

    def contar():
        with CaptureQueriesContext(connection) as q:
            assert c.get(_url(mundo)).status_code == 200
        return len(q)

    crear(mundo, mundo["revisor"])
    una = contar()
    for _ in range(4):
        crear(mundo, mundo["revisor_b"])
    assert contar() == una


def test_mismo_sistema_exige_las_dos_declaraciones(mundo):
    from visor.models import DeclaracionSistema

    crear(mundo, mundo["revisor"])
    v2 = nueva_version(mundo)
    project = mundo["project"]
    project.sistema_nombre, project.sistema_fuente = "FIXTURE SC", "FIXTURE"
    project.save()

    def mismo():
        r = cliente(mundo["publicador"]).get(_url(mundo, v2))
        return r.json()["notas"][0]["mismo_sistema"]

    assert mismo() is False
    autor = mundo["publicador"]
    DeclaracionSistema.objects.create(paquete=mundo["paquete"], en_sistema=True, autor=autor)
    assert mismo() is False
    DeclaracionSistema.objects.create(paquete=v2, en_sistema=True, autor=autor)
    assert mismo() is True


def test_la_pagina_lleva_data_notas(mundo, monkeypatch):
    from visor import vistas

    monkeypatch.setattr(vistas, "_recursos", lambda: {"codigo_js": "x.js", "estilos": []})
    r = cliente(mundo["revisor"]).get(
        reverse("visor:abrir", args=[mundo["project"].codigo, mundo["archivo"].pk])
    )
    assert f'data-notas="{_url(mundo)}"' in r.content.decode()


def test_la_plataforma_no_tiene_estas_rutas():
    assert not any("notas" in str(p.pattern) for p in urls_plataforma.urlpatterns)


def test_la_compartida_llega_con_historial_sin_nombres_y_otro_revisor_no_la_cierra(mundo):
    nota = crear(mundo, mundo["revisor"], texto="Compartida FIXTURE")
    actuar(mundo, mundo["publicador"], nota, "resolver", texto="Comentario de cierre FIXTURE")
    nota.refresh_from_db()
    actuar(mundo, mundo["publicador"], nota, "reabrir")
    nota.refresh_from_db()
    actuar(mundo, mundo["publicador"], nota, "compartir")
    c = cliente(mundo["revisor_b"])
    r = c.get(_url(mundo))
    (fila,) = r.json()["notas"]
    assert "Comentario de cierre FIXTURE" in [h["texto"] for h in fila["historial"]]
    assert all(set(h) == {"accion", "texto", "fecha"} for h in fila["historial"])
    for usuario in ("revisor", "publicador"):
        assert mundo[usuario].username not in r.content.decode()
    antes = nota.eventos.count()
    for accion in ("resolver", "descartar"):
        url = _url(mundo, None, "visor:nota_accion", nota.uuid, accion)
        assert _post(c, url, {"rev": fila["rev"], "texto": "FIXTURE"}).status_code == 422, accion
    assert nota.eventos.count() == antes
