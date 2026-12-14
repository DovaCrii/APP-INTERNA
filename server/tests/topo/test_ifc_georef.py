"""ifc_georef (R-T2 y R-T5): lector de georreferencia IFC como sugerencia. Todo sintético."""

import math
import random
import subprocess
import sys

import pytest
from jej_kernel import vinculo
from jej_topo import ifc_georef as g


def test_giro_con_atan2_y_cuadrante():
    n = g.normalizar_map_conversion({"abscisaEjeX": -1.0, "ordenadaEjeX": -1.0})
    assert n["giro_deg"] == pytest.approx(-135.0, abs=1e-12)
    # control: dividir pierde el cuadrante (suroeste y noreste darían lo mismo)
    assert g.normalizar_map_conversion({"abscisaEjeX": 1.0, "ordenadaEjeX": 1.0})[
        "giro_deg"
    ] == pytest.approx(45.0)


def test_vector_nulo_o_ausente_no_es_cero_grados():
    assert (
        g.normalizar_map_conversion({"abscisaEjeX": 0.0, "ordenadaEjeX": 0.0})["giro_deg"] is None
    )
    assert g.normalizar_map_conversion({"abscisaEjeX": 1.0})["giro_deg"] is None
    assert g.normalizar_map_conversion({})["giro_deg"] is None


def test_sin_valores_por_defecto():
    n = g.normalizar_map_conversion({"este": 10.0})
    assert n["escala"] is None and n["norte"] is None and n["altura"] is None and n["eje_x"] is None
    assert n["sistema"] == "" and n["epsg"] is None


@pytest.mark.parametrize("mal", [float("nan"), float("inf"), -float("inf")])
def test_nan_e_infinitos_se_rechazan(mal):
    for clave in ("este", "norte", "altura", "escala", "abscisaEjeX", "ordenadaEjeX"):
        with pytest.raises(ValueError):
            g.normalizar_map_conversion({clave: mal})


def test_defecto_de_signo_de_grados_corregido_con_control_negativo():
    assert g.grados_compuestos((0, -30, 0)) == pytest.approx(-0.5)  # el original daba +0,5
    assert g.grados_compuestos((0, 0, -1800)) is None  # segundos fuera de rango
    assert g.grados_compuestos((-33, -26, -15)) == pytest.approx(-(33 + 26 / 60 + 15 / 3600))
    assert g.grados_compuestos((33, 26, 15, 500000)) == pytest.approx(33 + 26 / 60 + 15.5 / 3600)
    assert g.grados_compuestos((0, 0, 0, -500000)) == pytest.approx(-0.5 / 3600)
    assert (
        g.grados_compuestos((-33, 26, 15)) is None
    )  # signos mezclados: IFC no lo admite, no se adivina


@pytest.mark.parametrize(
    "malo", [None, (), [], "33", (1.5, 2), (True,), (1, 2, 3, 4, 5), (0, 60, 0), 7]
)
def test_grados_compuestos_invalidos_dan_none(malo):
    assert g.grados_compuestos(malo) is None


def test_situa_marcador_de_posicion():
    assert g.situa({"latitud": 0.0, "longitud": 0.0}) is False  # isla nula
    assert g.situa({"latitud": None, "longitud": 1.0}) is False
    assert g.situa({"latitud": float("nan"), "longitud": 1.0}) is False
    assert (
        g.situa({"latitud": -33.4, "longitud": 0.0}) is True
    )  # control: solo uno en cero sí sitúa


def test_epsg_solo_con_patron_exacto():
    assert g.epsg_de_nombre("EPSG:65432") == 65432
    for no in (
        "UTM 19S",
        "epsg:65432",
        "EPSG:65432 ",
        " EPSG:1",
        "EPSG:",
        "EPSG:12a",
        "EPSG:1\n",
        "",
        None,
        65432,
    ):
        assert g.epsg_de_nombre(no) is None, no


def test_importar_el_modulo_no_carga_ifcopenshell():
    codigo = "import sys; sys.path.insert(0, 'server'); import jej_topo.ifc_georef; print('ifcopenshell' in sys.modules)"
    r = subprocess.run([sys.executable, "-c", codigo], capture_output=True, text=True, check=True)
    assert r.stdout.strip() == "False"


# --- T5: parámetros del vínculo ---

MC = {"este": 1000.0, "norte": 2000.0, "altura": 5.0, "escala": 1.0, "abscisaEjeX": math.cos(math.radians(30)),
      "ordenadaEjeX": math.sin(math.radians(30)), "sistema": "EPSG:65432"}  # fmt: skip


@pytest.mark.parametrize("ul,um", [(1.0, 1.0), (0.001, 1.0), (0.3048, 0.3048)])
def test_golden_contra_la_formula_ifc_en_1000_puntos(ul, um):
    mc = dict(MC, escala=ul / um)  # escala que convierte unidades locales a unidades del mapa
    par = g.parametros_desde_map_conversion(mc, ul, um)
    rng = random.Random(3)
    for _ in range(1000):
        p = (rng.uniform(-500, 500), rng.uniform(-500, 500), rng.uniform(-50, 50))  # metros locales
        a = vinculo.aplicar(par, p)
        # la fórmula IFC trabaja en unidades locales: p/ul
        x, y, z = (c / ul for c in p)
        e = (mc["este"] + mc["escala"] * (mc["abscisaEjeX"] * x - mc["ordenadaEjeX"] * y)) * um
        n = (mc["norte"] + mc["escala"] * (mc["ordenadaEjeX"] * x + mc["abscisaEjeX"] * y)) * um
        h = mc["altura"] * um + p[2]
        assert max(abs(a[0] - e), abs(a[1] - n), abs(a[2] - h)) * 1000.0 <= 0.01


def test_unidades_obligatorias_y_positivas():
    for ul, um in ((None, 1.0), (1.0, None), (0, 1.0), (1.0, -1.0), (float("nan"), 1.0)):
        with pytest.raises(ValueError, match="obligatoria"):
            g.parametros_desde_map_conversion(MC, ul, um)


def test_escala_ausente_es_error_y_tambien_giro_o_traslacion():
    for quitar in ("escala", "abscisaEjeX", "este", "norte", "altura"):
        mc = {k: v for k, v in MC.items() if k != quitar}
        with pytest.raises(ValueError):
            g.parametros_desde_map_conversion(mc, 1.0, 1.0)
    with pytest.raises(ValueError, match="Scale"):
        g.parametros_desde_map_conversion(dict(MC, escala=None), 1.0, 1.0)


def test_unidades_mal_declaradas_caen_en_el_rango_de_escala():
    # local en mm, mapa en m y Scale = 1: k = s·Um/Ul = 1000 -> fuera de (0,9; 1,1), el vínculo lo rechazaría
    par = g.parametros_desde_map_conversion(MC, 0.001, 1.0)
    assert par["factor_escala"] == pytest.approx(1000.0)
    assert not (vinculo.ESCALA_MIN < par["factor_escala"] < vinculo.ESCALA_MAX)


def test_residuos_contra_puntos_de_comprobacion_delatan_50_mm():
    par = g.parametros_desde_map_conversion(MC, 1.0, 1.0)
    pts = []
    for i, p in enumerate([(0.0, 0.0, 0.0), (100.0, 20.0, 1.0), (40.0, 90.0, 2.0)], 1):
        pts.append({"id": f"C{i}", "uso": "COMPROBACION", "origen_m": list(p), "destino_m": list(vinculo.aplicar(par, p)), "fuente": "FIXTURE"})  # fmt: skip
    limpio = vinculo.residuos(par, pts)
    assert max(r["d2d_mm"] for r in limpio) <= 0.01  # control: sin error no se marca nada
    pts[1]["destino_m"][0] += 0.050
    res = vinculo.residuos(par, pts)
    peor = max(res, key=lambda r: r["d2d_mm"])
    assert peor["id"] == "C2" and peor["d2d_mm"] == pytest.approx(50.0, abs=0.01)
