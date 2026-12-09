import re

import ezdxf
import pytest
from jej_kernel import plano_rapido as pr
from jej_kernel import ruta

from . import helpers as h

ESP = h.contratos.cargar_json(h.DFX / "textos_esperados_fx.json")
PLANTA = h.contratos.cargar_json(h.DFX / "vista_planta_fx.json")
CORTE = h.contratos.cargar_json(h.DFX / "vista_corte_fx.json")


@pytest.fixture
def planta(tmp_path):
    p = tmp_path / "planta.dxf"
    pr.generar(h.route_v1(), PLANTA, p)
    return p


@pytest.fixture
def corte(tmp_path):
    p = tmp_path / "corte.dxf"
    pr.generar(h.route_v1(), CORTE, p)
    return p


def _por_campo(textos, campo):
    return {t["ref"]: t["texto"] for t in textos if t["campo"] == campo}


def test_planta_textos_esperados(planta):
    textos = pr.leer_textos(planta)
    for campo in ("EL", "PEND", "TAG", "SOP"):
        assert _por_campo(textos, campo) == ESP["PLANTA"][campo]
    l3d = _por_campo(textos, "L3D")
    assert len(l3d) == 11
    assert set(l3d.values()) == {ESP["PLANTA"]["L3D"]["*"]}
    rotulo = [t["texto"] for t in textos if t["campo"] == "ROTULO"]
    for esperado in ESP["PLANTA"]["ROTULO_contiene"]:
        assert esperado in rotulo
    assert len(rotulo) == 9
    assert rotulo[0] == "BORRADOR – NO OFICIAL"


def test_planta_valores_numericos_recalculados_desde_el_modelo(planta):
    r = h.route_v1()
    idx = ruta.indices(r)
    textos = pr.leer_textos(planta)
    for ref, txt in _por_campo(textos, "EL").items():
        valor = float(re.search(r"-?\d+\.\d+", txt).group())
        assert abs(valor - idx["nodos"][ref]["el_m"]) * 1000 <= 1.0  # ±1 mm
    for ref, txt in _por_campo(textos, "PEND").items():
        valor = float(re.search(r"[-+]?\d+\.\d+", txt).group())
        calc = ruta.geometria_tramo(r, idx["tramos"][ref], idx)["pend_pct"]
        assert abs(valor - calc) <= 0.01  # ±0,01 %


def test_corte_textos_y_circulo(corte):
    textos = pr.leer_textos(corte)
    assert _por_campo(textos, "EST") == {"FX-L1-S04": ESP["CORTE"]["EST"]}
    assert _por_campo(textos, "EL") == ESP["CORTE"]["EL"]
    assert _por_campo(textos, "OD") == {"FX-L1-S04": "OD 100.0 SDR 10"}
    circ = list(ezdxf.readfile(str(corte)).modelspace().query("CIRCLE"))
    assert len(circ) == 1
    c = circ[0]
    assert c.dxf.center.y == pytest.approx(ESP["CORTE"]["EL_valor_m"], abs=0.001)
    assert c.dxf.center.x == 0.0
    assert c.dxf.radius == pytest.approx(0.05, abs=1e-9)
    rotulo = [t["texto"] for t in textos if t["campo"] == "ROTULO"]
    for esperado in ESP["CORTE"]["ROTULO_contiene"]:
        assert esperado in rotulo


def test_unidades_y_capas(planta):
    doc = ezdxf.readfile(str(planta))
    assert doc.header["$INSUNITS"] == 6
    assert set(pr.CAPAS) <= {la.dxf.name for la in doc.layers}


def test_mismo_sha_normalizado_en_dos_corridas(tmp_path):
    a, b = tmp_path / "a.dxf", tmp_path / "b.dxf"
    pr.generar(h.route_v1(), PLANTA, a)
    pr.generar(h.route_v1(), PLANTA, b)
    assert pr.sha_normalizado(a) == pr.sha_normalizado(b)
    pr.generar(h.route_v1(), CORTE, a)
    pr.generar(h.route_v1(), CORTE, b)
    assert pr.sha_normalizado(a) == pr.sha_normalizado(b)


def test_control_negativo_cambio_de_1mm_cambia_sha_y_texto(tmp_path, planta):
    r = h.aplicar_mods(
        h.route_v1(),
        [{"op": "set", "coleccion": "nodos", "id": "FX-L1-N05", "campo": "el_m", "valor": 99.651}],
    )
    p2 = tmp_path / "planta2.dxf"
    pr.generar(r, PLANTA, p2)
    assert pr.sha_normalizado(p2) != pr.sha_normalizado(planta)
    assert "EL 99.651" in {t["texto"] for t in pr.leer_textos(p2)}


def test_no_cabe_en_hoja_sugiere_denominador(tmp_path):
    v = {**PLANTA, "escala_denominador": 100}
    with pytest.raises(pr.NoCabeEnHoja) as ei:
        pr.generar(h.route_v1(), v, tmp_path / "x.dxf")
    assert ei.value.denominador_sugerido == 250
    assert ei.value.codigo == "NO_CABE_EN_HOJA"


def test_estacion_fuera_de_rango(tmp_path):
    for s in (-1.0, 200.0):
        v = {**CORTE, "estacion_m": s}
        if s < 0:
            with pytest.raises(h.contratos.ContratoInvalido):
                pr.generar(h.route_v1(), v, tmp_path / "x.dxf")
        else:
            with pytest.raises(pr.EstacionFueraDeRango):
                pr.generar(h.route_v1(), v, tmp_path / "x.dxf")


def test_vista_invalida_se_rechaza(tmp_path):
    v = {**PLANTA}
    del v["rotulo"]
    with pytest.raises(h.contratos.ContratoInvalido):
        pr.generar(h.route_v1(), v, tmp_path / "x.dxf")
