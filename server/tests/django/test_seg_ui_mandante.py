"""Pantallas del Mandante (encargo 33, T4): rutas, fugas en el HTML, 404 iguales y estados de la lista."""

from __future__ import annotations

import re

import pytest
from design.models import Line
from django.test import Client
from django.urls import reverse
from projects.models import Project
from seguimiento import referencia, servicios
from seguimiento.models import Incidencia

from tests.django.conftest import _usuario

#: lo que jamás puede aparecer en una página del Mandante
PROHIBIDO = re.compile(
    r"U-\d{4}|INC-\d+|\b[0-9a-f]{64}\b|route_sha|name=\"version\"|CENT|489573|6297014|\b(?:coord|autor|revisor)\b"
)


@pytest.fixture
def mundo(proyecto, linea, dv1, coordinador, autor, revisor):
    coordinador.first_name = "CENT-Nombre"
    coordinador.save()
    return {
        "p": proyecto,
        "linea": linea,
        "co": coordinador,
        "pr": autor,
        "rv": revisor,
        "ma": _usuario("cent-mandante", proyecto, "CLIENTE_OBSERVADOR"),
    }


def _crear(mundo, titulo="Visible", compartir=True, **extra):
    inc = servicios.crear_incidencia(
        mundo["p"], mundo["co"], mundo["linea"], "FX-L1-S01", "DEFECTO", titulo, "ALTA",
        mundo["pr"], **extra,
    )  # fmt: skip
    if compartir:
        inc = servicios.transicionar(inc, mundo["co"], "COMPARTIR", 1, {"confirmar": True})
    return inc


def _cliente(user, **kwargs):
    c = Client(**kwargs)
    c.force_login(user)
    return c


def _lista(codigo="FX-PROY"):
    return reverse("seg:compartidas", kwargs={"codigo": codigo})


def _detalle(ref, codigo="FX-PROY"):
    return reverse("seg:compartida", kwargs={"codigo": codigo, "ref": ref})


def _sin_token(html: str) -> str:
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]*"', "", html)


def test_lista_y_detalle_sin_datos_internos(mundo):
    punto = {"e_m": 489573.2, "n_m": 6297014.7, "el_m": 3.0, "georeference_id": "FX-GEO-1",
             "georef_validada": False}  # fmt: skip
    inc = _crear(mundo, punto=punto, descripcion="Texto <script>x()</script>")
    servicios.comentar(inc, mundo["co"], "CENT interno")
    ref = referencia.de(inc)
    c = _cliente(mundo["ma"])
    for url in (_lista(), _detalle(ref)):
        r = c.get(url)
        html = r.content.decode()
        assert r.status_code == 200 and ref in html and "Modo lectura · Mandante" in html
        assert not PROHIBIDO.search(html), PROHIBIDO.search(html)
        assert r["Cache-Control"] == "no-store"
    html = c.get(_detalle(ref)).content.decode()
    assert f"<title>{ref} · Incidencias compartidas · Levantamiento Digital</title>" in html
    assert "<script>x()" not in html and "&lt;script&gt;x()" in html
    assert "Equipo J.E.J." in html and "Aún no hay comentarios." in html
    assert "Compartida con usted" in html and "seg-cuerpo--detalle" not in html


@pytest.mark.parametrize("es_fixture", [True, False])
def test_la_marca_fixture_va_por_incidencia(mundo, es_fixture):
    inc = _crear(mundo, es_fixture=es_fixture)
    c = _cliente(mundo["ma"])
    for url in (_lista(), _detalle(referencia.de(inc))):
        assert ("estado--fixture" in c.get(url).content.decode()) is es_fixture, url


def test_estados_de_la_lista(mundo, monkeypatch):
    c = _cliente(mundo["ma"])
    html = c.get(_lista()).content.decode()
    assert "Aún no hay incidencias compartidas con usted en este proyecto." in html
    assert '<form class="filtros' not in html
    _crear(mundo, "Interna CENT", compartir=False)
    primera = _crear(mundo, "Primera")
    segunda = _crear(mundo, "Segunda")
    html = c.get(_lista()).content.decode()
    assert html.index("Segunda") < html.index("Primera") and "CENT" not in html
    assert "2 de 2" in html and "Sin fecha" in html and "Hay contenido que no se puede" not in html
    html = c.get(_lista(), {"estado": "CERRADA"}).content.decode()
    assert "Ninguna incidencia compartida tiene ese estado." in html and "Quitar filtro" in html
    html = c.get(_lista(), {"estado": "X"}).content.decode()
    assert "El filtro no es válido. Se muestran todas las incidencias compartidas." in html
    assert "2 de 2" in html
    reales = referencia.calcular
    monkeypatch.setattr(
        referencia,
        "calcular",
        lambda pk, n: "R-0000000000" if n in (primera.numero, segunda.numero) else reales(pk, n),
    )
    html = c.get(_lista()).content.decode()
    assert "Primera" not in html and "Hay contenido que no se puede mostrar" in html
    assert "Aún no hay incidencias compartidas" not in html and "0 de 0" not in html
    assert c.get(_detalle("R-0000000000")).status_code == 404


def test_la_misma_pagina_404_para_toda_referencia_que_no_se_puede_ver(mundo):
    interna = _crear(mundo, compartir=False)
    compartida = _crear(mundo)
    otro = Project.objects.create(codigo="FX-OTRO", nombre="Otro")
    ajena = referencia.calcular(otro.pk, compartida.numero)
    Line.objects.create(project=otro, codigo="FX-L1", dueno="PLATAFORMA")
    c = _cliente(mundo["ma"])
    cuerpos = set()
    for url in (
        _detalle(ajena),
        _detalle(referencia.de(interna)),
        _detalle("R-ffffffffff"),
        _detalle(referencia.de(compartida), "FX-OTRO"),
        "/proyectos/FX-PROY/seguimiento/compartidas/INC-000001/",
        "/proyectos/FX-PROY/seguimiento/compartidas/1/",
    ):
        r = c.get(url)
        assert r.status_code == 404, url
        cuerpos.add(_sin_token(r.content.decode()))
    assert len(cuerpos) == 1 and "Página no encontrada." in cuerpos.pop()


def test_los_roles_internos_reciben_404(mundo):
    inc = _crear(mundo)
    for rol in ("ADMIN", "DIRECCION", "COORDINADOR", "REVISOR", "TOPOGRAFO"):
        c = _cliente(_usuario(f"fx-{rol.lower()}", mundo["p"], rol))
        assert c.get(_lista()).status_code == 404
        assert c.get(_detalle(referencia.de(inc))).status_code == 404


def test_dejar_de_compartir_da_404_en_la_solicitud_siguiente(mundo):
    inc = _crear(mundo)
    url = _detalle(referencia.de(inc))
    c = _cliente(mundo["ma"])
    assert c.get(url).status_code == 200
    servicios.transicionar(inc, mundo["co"], "DEJAR_DE_COMPARTIR", 2, {"motivo": "CENT"})
    assert c.get(url).status_code == 404
    assert "Aún no hay incidencias compartidas" in c.get(_lista()).content.decode()


def test_sin_clave_no_hay_vista(mundo, settings):
    inc = _crear(mundo)
    url = _detalle(referencia.de(inc))
    settings.CLAVE_SEUDONIMO = None
    c = _cliente(mundo["ma"])
    assert c.get(_lista()).status_code == 404 and c.get(url).status_code == 404


def test_paginas_de_50(mundo):
    base = _crear(mundo)
    for n in range(50):
        _crear(mundo, f"Caso {n}")
    c = _cliente(mundo["ma"])
    html = c.get(_lista()).content.decode()
    assert "Página 1 de 2" in html and referencia.de(base) not in html
    assert referencia.de(base) in c.get(_lista(), {"pagina": 2}).content.decode()
    assert Incidencia.objects.count() == 51
