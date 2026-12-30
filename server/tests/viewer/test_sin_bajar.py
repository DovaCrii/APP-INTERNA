"""Ver sin bajar (ADR 0054, tanda S4). Cada medida con su control: el ajuste apagado. Solo datos FIXTURE."""

from __future__ import annotations

import json
import logging

import pytest
from django.urls import reverse
from visor import miniaturas, publicacion

from tests.django.test_visor_miniaturas import _png
from tests.django.test_visor_publicar import _armar
from tests.viewer.ayudas import TRAMO, armar_mundo, cliente, urls


@pytest.fixture
def mundo(db, tmp_path, settings):
    m = armar_mundo(tmp_path, settings)
    miniaturas.fijar(m["paquete"], m["publicador"], _png())
    m["c"] = cliente(m["publicador"])
    return m


def _ruta(mundo, ruta) -> str:
    p = mundo["paquete"]
    return reverse("visor:datos", args=[mundo["project"].codigo, p.uuid, ruta])


@pytest.mark.parametrize("rango", [None, "bytes=0-", "bytes=-4", "bytes=0-1,3-4", "lineas=0-1"])
def test_los_puntos_exigen_un_rango_cerrado(mundo, settings, rango):
    cabeceras = {} if rango is None else {"HTTP_RANGE": rango}
    r = mundo["c"].get(urls(mundo)["datos"], **cabeceras)
    assert r.status_code == 403 and not r.streaming
    settings.VISOR_SIN_BAJAR = False  # control: sin la medida, la respuesta es la de la plataforma
    assert mundo["c"].get(urls(mundo)["datos"], **cabeceras).status_code in (200, 416)


@pytest.mark.parametrize("destino", ["document", "iframe", "object", ""])
def test_abrir_la_direccion_no_entrega_los_puntos(mundo, settings, destino):
    u = urls(mundo)["datos"]
    assert mundo["c"].get(u, HTTP_SEC_FETCH_DEST=destino, **TRAMO).status_code == 403
    assert mundo["c"].get(u, HTTP_SEC_FETCH_DEST="empty", **TRAMO).status_code == 206  # el visor
    assert mundo["c"].get(u, **TRAMO).status_code == 206  # navegador que no manda la cabecera
    settings.VISOR_SIN_BAJAR = False  # control
    assert mundo["c"].get(u, HTTP_SEC_FETCH_DEST=destino, **TRAMO).status_code == 206


def _todas_las_rutas(mundo) -> list[tuple[str, dict]]:
    """Manifiesto y archivos de una nube (JSON y `.bin`) y de un IFC (GLB y JSON)."""
    ifc = publicacion.publicar(
        mundo["project"], mundo["publicador"], _armar(mundo["tmp"] / "ifc", tipo="IFC"),
        mundo["carpeta"], "Nave",
    )  # fmt: skip
    pedidos = []
    for p in (mundo["paquete"], ifc):
        for ruta in ["paquete.json", *(a["ruta"] for a in p.manifiesto["archivos"])]:
            url = reverse("visor:datos", args=[mundo["project"].codigo, p.uuid, ruta])
            pedidos.append((url, TRAMO if ruta == "octree.bin" else {}))
    assert {u.rsplit(".", 1)[1] for u, _ in pedidos} == {"json", "bin", "glb"}
    return pedidos


@pytest.mark.parametrize("destino", ["document", "iframe"])
def test_abrir_la_direccion_no_entrega_ningun_dato(mundo, settings, destino):
    pedidos = _todas_las_rutas(mundo)

    def estados(cliente_, dest) -> list[int]:
        return [cliente_.get(u, HTTP_SEC_FETCH_DEST=dest, **k).status_code for u, k in pedidos]

    como_visor = [206 if k else 200 for _, k in pedidos]
    assert estados(mundo["c"], destino) == [403] * len(pedidos)
    assert estados(mundo["c"], "empty") == como_visor
    # primero los permisos: al ajeno no se le dice que el archivo existe
    assert estados(cliente(mundo["vecino"]), destino) == [404] * len(pedidos)
    settings.VISOR_SIN_BAJAR = False  # control: como en la plataforma
    assert estados(mundo["c"], destino) == como_visor


def test_una_reanudacion_con_if_range_es_una_bajada_suelta(mundo, settings):
    u = urls(mundo)["datos"]
    pedido = {"HTTP_IF_RANGE": '"fixture"', **TRAMO}
    r = mundo["c"].get(u, **pedido)
    assert r.status_code == 403 and not r.streaming
    assert mundo["c"].get(u, **TRAMO).status_code == 206  # el visor, sin If-Range
    for url, extra in _todas_las_rutas(mundo):
        assert mundo["c"].get(url, HTTP_IF_RANGE='"x"', **extra).status_code == 403
    settings.VISOR_SIN_BAJAR = False  # control: como en la plataforma
    assert mundo["c"].get(u, **pedido).status_code == 206


def test_la_miniatura_se_sigue_mostrando_como_imagen(mundo):
    assert mundo["c"].get(urls(mundo)["miniatura"], HTTP_SEC_FETCH_DEST="image").status_code == 200


def test_con_entrega_por_nginx_tampoco_sale_sin_rango(mundo, settings):
    settings.PAQUETES_ACCEL = "/_paquetes/"
    r = mundo["c"].get(urls(mundo)["datos"])
    assert r.status_code == 403 and "X-Accel-Redirect" not in r
    r = mundo["c"].get(urls(mundo)["datos"], **TRAMO)
    assert r["X-Accel-Redirect"] and r["Cache-Control"] == "private, no-store"


@pytest.mark.parametrize("pedido", [{}, {"HTTP_SEC_FETCH_DEST": "document", **TRAMO}])
def test_el_rechazo_queda_en_el_registro_de_seguridad(mundo, settings, caplog, pedido):
    """`{}`: sin rango. El otro: apertura directa."""
    caplog.set_level(logging.INFO, logger="jej.seguridad")

    def eventos(**cabeceras) -> list[tuple]:
        caplog.clear()
        mundo["c"].get(urls(mundo)["datos"], **cabeceras)
        lineas = [json.loads(r.getMessage()) for r in caplog.records if r.name == "jej.seguridad"]
        return [(e["evento"], e["estado"], e["ruta"], e["proyecto"]) for e in lineas]

    denegado = ("ACCESO_DENEGADO", 403, "visor:datos", mundo["project"].pk)
    assert eventos(**pedido) == [denegado]
    assert eventos(**TRAMO) == []  # control: el pedido del visor no se anota
    settings.VISOR_SIN_BAJAR = False  # control: sin la medida no hay rechazo que anotar
    assert eventos(**pedido) == []


def test_ningun_dato_queda_guardado_en_el_navegador(mundo, settings):
    pedidos = [
        (_ruta(mundo, "paquete.json"), {}),
        *((_ruta(mundo, a["ruta"]), {}) for a in mundo["paquete"].manifiesto["archivos"]),
        (urls(mundo)["miniatura"], {}),
    ]
    pedidos = [(u, TRAMO if u.endswith("/octree.bin") else k) for u, k in pedidos]

    def politicas() -> set[str]:
        respuestas = [mundo["c"].get(u, **k) for u, k in pedidos]
        assert {r.status_code for r in respuestas} == {200, 206}
        return {r["Cache-Control"] for r in respuestas}

    assert politicas() == {"private, no-store"}
    settings.VISOR_SIN_BAJAR = False  # control: la plataforma revalida
    assert politicas() == {"private, no-cache"}
