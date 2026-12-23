"""Plano de control en SVG (encargo 31, T6): orientación, márgenes y casos degenerados. Puntos FIXTURE."""

from __future__ import annotations

import re

import pytest
from core import formato
from topografia import plano_svg as p


def _fila(id_, e, n, uso="Ajuste", de=None, dn=None, d2d=None) -> dict:
    return {"id": id_, "uso": uso, "e": e, "n": n, "de": de, "dn": dn, "d2d": d2d}


def _puntos(*filas) -> dict:
    return {"tipo": "vinculo", "filas": list(filas)}


FX = _puntos(
    _fila("PC-1", 1099.0, -1899.0),
    _fila("PC-2", 1199.0, -1848.0),
    _fila("PC-3", 1147.0, -1699.0),
    _fila("CK-1", 1178.0, -1778.0, "Comprobación", de=0.5, dn=0.0, d2d=0.5),
)


def _xy(plano) -> dict:
    return {
        q["id"]: (float(q["x"]), float(q["y"])) for q in plano["ajuste"] + plano["comprobacion"]
    }


def _orientado(plano) -> bool:
    """Mayor E queda más a la derecha y mayor N más arriba (contra las coordenadas originales de FX)."""
    xy = _xy(plano)
    filas = FX["filas"]
    por_e = [xy[f["id"]][0] for f in sorted(filas, key=lambda f: f["e"])]
    por_n = [xy[f["id"]][1] for f in sorted(filas, key=lambda f: f["n"])]
    return por_e == sorted(por_e) and por_n == sorted(por_n, reverse=True)


def test_e_a_la_derecha_y_n_hacia_arriba():
    assert _orientado(p.plano("LEV-2", FX))


def test_control_negativo_intercambiar_e_y_n_se_detecta():
    cambiados = _puntos(*[{**f, "e": f["n"], "n": f["e"]} for f in FX["filas"]])
    assert not _orientado(p.plano("LEV-2", cambiados))


def test_simbolos_a_24_px_o_mas_del_borde_y_misma_escala_en_ambos_ejes():
    xy = _xy(p.plano("LEV-2", FX))
    for x, y in xy.values():
        assert p.IZQ + 24 <= x <= p.DERECHA - 24 and p.ARRIBA + 24 <= y <= p.BASE - 24
    zx = (xy["PC-2"][0] - xy["PC-1"][0]) / 100.0
    zy = (xy["PC-1"][1] - xy["PC-2"][1]) / 51.0
    assert zx == pytest.approx(zy, abs=0.01)


@pytest.mark.parametrize(
    "filas",
    [
        [_fila("PC-1", 10.0, 20.0)],
        [_fila("PC-1", 10.0, 20.0), _fila("PC-2", 10.0, 20.0)],
        [_fila("PC-1", 10.0, 20.0), _fila("PC-2", 30.0, 20.0)],
    ],
)
def test_un_punto_o_coincidentes_no_dividen_por_cero(filas):
    plano = p.plano("LEV-1", _puntos(*filas))
    assert plano and all(re.fullmatch(r"-?\d+\.\d", q["x"]) for q in plano["ajuste"])


def test_descripcion_y_flecha_con_la_direccion_real_del_residuo():
    plano = p.plano("LEV-2", FX)
    assert plano["descripcion"] == (
        "Plano de LEV-2: tres puntos de ajuste, PC-1 a PC-3, y uno de comprobación, CK-1, con residuo "
        "de 0,5 mm hacia el este. Coordenadas en metros."
    )
    assert plano["comprobacion"][0]["flecha"]
    assert p.rumbo(0.0, 1.0) == "norte" and p.rumbo(-1.0, -1.0) == "suroeste"
    sin = p.plano("LEV-2", _puntos(_fila("CK-1", 1, 1, "Comprobación", de=0.0, dn=0.0, d2d=0.0)))
    assert sin["comprobacion"][0]["flecha"] == ""


def test_la_cuadricula_usa_menos_tipografico_en_negativos():
    rotulos = [h["rotulo"] for h in p.plano("LEV-2", FX)["horizontales"] if h["rotulo"]]
    assert rotulos and all(r.startswith(formato.MENOS) for r in rotulos)


@pytest.mark.parametrize(
    "puntos",
    [None, {"tipo": "comprobacion", "filas": [{"id": "CK-A", "residuo": 1.0}]}, _puntos()],
)
def test_sin_coordenadas_no_hay_plano(puntos):
    assert p.plano("LEV-1", puntos) is None


@pytest.mark.parametrize(
    ("ids", "esperado"),
    [
        (["PC-1", "PC-2", "PC-3"], "PC-1 a PC-3"),
        (["A", "Q", "B"], "A, Q y B"),
        (["PC-1", "PC-7", "PC-3"], "PC-1, PC-7 y PC-3"),
        (["PC-1", "PC-2"], "PC-1 y PC-2"),
        (["PC-1"], "PC-1"),
    ],
)
def test_la_descripcion_no_omite_puntos(ids, esperado):
    plano = p.plano("LEV-1", _puntos(*[_fila(i, n, n) for n, i in enumerate(ids)]))
    assert f"de ajuste, {esperado}. Coordenadas" in plano["descripcion"]
