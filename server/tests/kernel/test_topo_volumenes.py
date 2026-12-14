"""T7 (ADR 0034): volúmenes por prismas en el kernel. Sin PDAL/GDAL: matrices sintéticas de forma cerrada."""

import re
from pathlib import Path

import numpy as np
import pytest
from jej_kernel import topo_volumenes as tv

M = "FX-MARCO-1"
O = (1000.0, 2000.0)  # noqa: E741 - origen FIXTURE de la grilla (E, N)
# FIXTURE de prueba: dimensiones de la grilla sintética (no son valores de ingeniería).
NX, NY, H = 20, 30, 1.0


def _vol(a, b, **kw):
    base = dict(
        ancho_celda_m=H,
        alto_celda_m=H,
        nodata=-9999.0,
        marco_a=M,
        marco_b=M,
        origen_a=O,
        origen_b=O,
    )
    base.update(kw)
    return tv.volumen_prismas(a, b, **base)


def _centros():
    x = (np.arange(NX) + 0.5) * H
    y = (np.arange(NY) + 0.5) * H
    return np.meshgrid(x, y)  # forma (NY, NX)


def test_desplazamiento_vertical_constante_da_altura_por_area():
    z = np.full((NY, NX), 10.0)
    r = _vol(z + 0.05, z)
    assert r["estado"] == "CALCULADO" and r["marco_id"] == M
    assert r["volumen_sobre_m3"] == pytest.approx(0.05 * NX * NY * H * H, abs=1e-9)
    assert r["volumen_bajo_m3"] == 0.0 and r["neto_m3"] == pytest.approx(30.0, abs=1e-9)
    assert r["area_evaluada_m2"] == NX * NY and r["celdas_excluidas"] == 0


def test_50_mm_inyectados_se_detectan_y_sin_inyeccion_la_diferencia_es_nula():
    ex, ey = _centros()
    z = 10.0 + 0.02 * ex - 0.01 * ey
    base = _vol(z, z)
    assert base["neto_m3"] == 0.0 and base["volumen_sobre_m3"] == 0.0
    inyectado = _vol(z + 0.05, z)
    assert inyectado["neto_m3"] - base["neto_m3"] == pytest.approx(0.05 * NX * NY, abs=1e-9)


def test_planos_que_se_cruzan_sobre_y_bajo_iguales_forma_cerrada():
    """A − B = s·(x − x_medio): por celdas, sobre = bajo = filas · s · Σ(k+½) (mitad de las columnas)."""
    ex, _ = _centros()
    s = 0.1
    a = 5.0 + s * (ex - NX * H / 2)
    r = _vol(a, np.full_like(a, 5.0))
    esperado = NY * s * sum((k + 0.5) * H for k in range(NX // 2)) * H * H
    assert r["volumen_sobre_m3"] == pytest.approx(esperado, abs=1e-9)
    assert r["volumen_bajo_m3"] == pytest.approx(esperado, abs=1e-9)
    assert r["neto_m3"] == pytest.approx(0.0, abs=1e-9)


def test_paraboloide_contra_plano_cero_formula_discreta_exacta_y_integral_continua():
    ex, ey = _centros()
    c = 0.01  # FIXTURE: curvatura de prueba
    r = _vol(c * (ex**2 + ey**2), np.zeros_like(ex))
    lx, ly = NX * H, NY * H
    # Regla del punto medio, forma cerrada por eje: Σ(k+½)²h³ = h³(n³/3 − n/12).
    sx = H**3 * (NX**3 / 3 - NX / 12)
    sy = H**3 * (NY**3 / 3 - NY / 12)
    discreta = c * (sx * NY * H + sy * NX * H)
    assert r["neto_m3"] == pytest.approx(discreta, rel=1e-12)
    continua = c * (lx**3 / 3 * ly + ly**3 / 3 * lx)
    assert (
        abs(r["neto_m3"] - continua) / continua <= 1e-2
    )  # tolerancia FIXTURE de la discretización


def test_intercambiar_a_y_b_invierte_sobre_bajo_y_signo():
    ex, ey = _centros()
    a, b = 0.03 * ex, 0.02 * ey
    r1, r2 = _vol(a, b), _vol(b, a)
    assert r1["volumen_sobre_m3"] == pytest.approx(r2["volumen_bajo_m3"], abs=1e-9)
    assert r1["volumen_bajo_m3"] == pytest.approx(r2["volumen_sobre_m3"], abs=1e-9)
    assert r1["neto_m3"] == pytest.approx(-r2["neto_m3"], abs=1e-9)


def test_celdas_nodata_o_nan_en_una_superficie_se_excluyen_y_se_cuentan():
    z = np.full((NY, NX), 10.0)
    a = z + 1.0
    a[0, 0] = -9999.0
    b = z.copy()
    b[1, 1] = np.nan
    r = _vol(a, b)
    assert r["celdas_excluidas"] == 2 and r["celdas_evaluadas"] == NX * NY - 2
    assert r["neto_m3"] == pytest.approx(1.0 * (NX * NY - 2), abs=1e-9)
    assert r["area_evaluada_m2"] == NX * NY - 2


def test_marcos_distintos_no_se_evaluan_y_no_traen_ningun_volumen():
    z = np.full((NY, NX), 10.0)
    r = _vol(z + 1.0, z, marco_b="FX-MARCO-2")
    assert r["estado"] == "NO_EVALUADO" and r["motivo"] == "MARCOS_DISTINTOS"
    assert not {"neto_m3", "volumen_sobre_m3", "volumen_bajo_m3", "area_evaluada_m2"} & set(r)
    # Control del control: con el mismo marco, la misma pareja sí se evalúa.
    assert _vol(z + 1.0, z)["estado"] == "CALCULADO"


@pytest.mark.parametrize(
    ("kw", "forma_b"),
    [({}, (NY, NX - 1)), ({"origen_b": (1000.5, 2000.0)}, (NY, NX))],
    ids=["forma_distinta", "origen_distinto"],
)
def test_grillas_distintas_no_se_evaluan(kw, forma_b):
    r = _vol(np.zeros((NY, NX)), np.zeros(forma_b), **kw)
    assert r["estado"] == "NO_EVALUADO" and r["motivo"] == "GRILLAS_DISTINTAS"


def test_sin_celdas_comunes_no_se_evalua():
    a = np.full((NY, NX), -9999.0)
    r = _vol(a, np.zeros((NY, NX)))
    assert r["estado"] == "NO_EVALUADO" and r["motivo"] == "SIN_CELDAS_COMUNES"


@pytest.mark.parametrize(
    "malo",
    [
        {"ancho_celda_m": 0.0},
        {"alto_celda_m": -1.0},
        {"ancho_celda_m": float("nan")},
        {"marco_a": ""},
    ],
)
def test_entradas_invalidas_levantan(malo):
    with pytest.raises(ValueError):
        _vol(np.zeros((3, 3)), np.zeros((3, 3)), **malo)


@pytest.mark.parametrize("m", [np.zeros(5), np.zeros((0, 3)), np.zeros((2, 2, 2))])
def test_matriz_no_2d_levanta(m):
    with pytest.raises(ValueError):
        _vol(m, m)


def test_nodata_none_solo_excluye_no_finitos():
    a = np.full((2, 2), -9999.0)
    r = _vol(a, np.zeros((2, 2)), nodata=None)
    assert r["estado"] == "CALCULADO" and r["neto_m3"] == pytest.approx(-9999.0 * 4)


def test_el_kernel_no_importa_django_pdal_ni_gdal():
    fuente = Path(tv.__file__).read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+(django|pdal|osgeo|rasterio)\b", fuente, re.M)
