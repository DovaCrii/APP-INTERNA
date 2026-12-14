"""T9 (ADR 0034): QA de control vertical en el kernel y contrato qa-control-1 (todo FIXTURE, sin PDAL/GDAL)."""

import math

import numpy as np
import pytest
from jej_kernel import contratos, topo_qa

T = contratos.DIR_FIXTURES / "topo"
NEG = contratos.cargar_json(T / "negativos_qa.json")
OBLIGATORIOS = {"punto_de_ajuste_como_comprobacion", "parametro_sin_fuente", "marco_puntos_ausente"}

# Grilla FIXTURE plana a cota 10,000 m, celdas de 1 m, esquina superior izquierda (E=100, N=110).
ORIGEN = (100.0, 110.0)
NODATA = -9999.0
TOL_FX = 20.0  # FIXTURE de prueba (mm): no es un valor de ingeniería


def _grilla(dz_m=0.0):
    return np.full((10, 10), 10.0 + dz_m)


def _puntos(n=5):
    return [
        {
            "id": f"FX-C{i}",
            "rol": "COMPROBACION",
            "e_m": 100.5 + i,
            "n_m": 109.5 - i,
            "cota_control_m": 10.0,
        }
        for i in range(n)
    ]


def _qa(puntos=None, celdas=None, **kw):
    base = dict(
        celdas=_grilla() if celdas is None else celdas,
        origen=ORIGEN,
        ancho_celda_m=1.0,
        alto_celda_m=1.0,
        nodata=NODATA,
        marco_mdt="FX-MARCO-1",
        marco_puntos="FX-MARCO-1",
        ids_ajuste=["FX-A1"],
        tolerancia_rmse_mm=TOL_FX,
        puntos_minimos=3,
    )
    base.update(kw)
    return topo_qa.qa_control(_puntos() if puntos is None else puntos, **base)


def test_mdt_igual_al_control_da_rmse_cero_y_dentro_de_tolerancia():
    r = _qa()
    assert r["estado"] == "CALCULADO" and r["resultado"]["puntos_evaluados_adim"] == 5
    assert r["resultado"]["rmse_z_mm"] == pytest.approx(0.0, abs=1e-9)
    assert r["resultado"]["comparacion_tolerancia"] == topo_qa.DENTRO


def test_50_mm_inyectados_se_detectan_y_quedan_fuera_de_la_tolerancia_fixture():
    r = _qa(celdas=_grilla(0.05))
    res = r["resultado"]
    assert res["rmse_z_mm"] == pytest.approx(50.0, abs=1e-6)
    assert res["sesgo_z_mm"] == pytest.approx(50.0, abs=1e-6)
    assert res["max_abs_dz_mm"] == pytest.approx(50.0, abs=1e-6)
    assert res["comparacion_tolerancia"] == topo_qa.FUERA
    # Control: el mismo desplazamiento dentro de una tolerancia mayor se informa como dentro (la cifra no cambia).
    assert (
        _qa(celdas=_grilla(0.05), tolerancia_rmse_mm=60.0)["resultado"]["comparacion_tolerancia"]
        == topo_qa.DENTRO
    )


def test_rmse_y_sesgo_con_errores_de_signo_distinto():
    g = _grilla()
    g[0, 0], g[1, 1] = 10.03, 9.97  # +30 mm y −30 mm bajo los puntos C0 y C1
    res = _qa(celdas=g)["resultado"]
    assert res["rmse_z_mm"] == pytest.approx(math.sqrt(2 * 900 / 5), abs=1e-6)
    assert res["sesgo_z_mm"] == pytest.approx(0.0, abs=1e-6)
    assert res["max_abs_dz_mm"] == pytest.approx(30.0, abs=1e-6)


def test_punto_de_ajuste_como_comprobacion_se_rechaza():
    pts = _puntos()
    pts[0]["rol"] = "AJUSTE"
    with pytest.raises(topo_qa.ErrorQA, match="solo se admiten puntos de COMPROBACION"):
        _qa(pts)
    # Mismo id declarado como de ajuste: también se rechaza aunque el rol diga COMPROBACION.
    with pytest.raises(topo_qa.ErrorQA, match="ajuste usado como comprobación"):
        _qa(_puntos(), ids_ajuste=["FX-C2"])
    # Control: sin esa contradicción, el mismo conjunto se evalúa.
    assert _qa()["estado"] == "CALCULADO"


def test_el_rechazo_por_ajuste_precede_al_no_evaluado_por_marcos():
    with pytest.raises(topo_qa.ErrorQA):
        _qa(_puntos(), ids_ajuste=["FX-C0"], marco_puntos="FX-MARCO-2")


def test_marcos_distintos_no_evaluado_y_sin_cifras():
    r = _qa(marco_puntos="FX-MARCO-2")
    assert (
        r["estado"] == "NO_EVALUADO"
        and r["motivo"] == "MARCOS_DISTINTOS"
        and r["resultado"] is None
    )
    assert all(p["dz_mm"] is None and p["estado"] == "NO_EVALUADO" for p in r["puntos"])


def test_sin_puntos_y_puntos_insuficientes():
    assert _qa([])["motivo"] == "SIN_PUNTOS_COMPROBACION"
    r = _qa(_puntos(2))
    assert r["estado"] == "NO_EVALUADO" and r["motivo"] == "PUNTOS_INSUFICIENTES"
    assert _qa(_puntos(3))["estado"] == "CALCULADO"  # frontera: justo el mínimo


def test_puntos_fuera_de_grilla_o_sobre_nodata_no_cuentan():
    pts = _puntos(4)
    pts[0]["e_m"] = 500.0
    g = _grilla()
    g[2, 2] = NODATA  # bajo el punto C2
    r = _qa(pts, celdas=g, puntos_minimos=2)
    estados = {p["id"]: p["estado"] for p in r["puntos"]}
    assert estados == {
        "FX-C0": "FUERA_DE_GRILLA",
        "FX-C1": "EVALUADO",
        "FX-C2": "SIN_DATO",
        "FX-C3": "EVALUADO",
    }
    assert r["resultado"]["puntos_evaluados_adim"] == 2
    assert _qa(pts, celdas=g, puntos_minimos=3)["motivo"] == "PUNTOS_INSUFICIENTES"


def test_el_muestreo_es_la_celda_contenedora():
    g = _grilla()
    g[0, 0] = 10.01
    # Punto en el borde izquierdo exacto de la celda (0,0): pertenece a esa celda.
    p = [
        {"id": "FX-C0", "rol": "COMPROBACION", "e_m": 100.0, "n_m": 109.999, "cota_control_m": 10.0}
    ]
    assert _qa(p, celdas=g, puntos_minimos=1)["puntos"][0]["dz_mm"] == pytest.approx(10.0, abs=1e-6)


@pytest.mark.parametrize(
    "cambio",
    [
        {"tolerancia_rmse_mm": 0},
        {"tolerancia_rmse_mm": float("nan")},
        {"puntos_minimos": 0},
        {"puntos_minimos": True},
        {"ancho_celda_m": 0},
        {"marco_mdt": ""},
    ],
)
def test_parametros_invalidos_se_rechazan(cambio):
    with pytest.raises(topo_qa.ErrorQA):
        _qa(**cambio)


def test_ids_repetidos_y_valores_no_finitos_se_rechazan():
    pts = _puntos(3)
    pts[1]["id"] = pts[0]["id"]
    with pytest.raises(topo_qa.ErrorQA, match="repetido"):
        _qa(pts)
    pts = _puntos(3)
    pts[0]["cota_control_m"] = float("inf")
    with pytest.raises(topo_qa.ErrorQA, match="finito"):
        _qa(pts)


def test_no_hay_valores_por_omision():
    with pytest.raises(TypeError):
        topo_qa.qa_control(_puntos(), celdas=_grilla(), origen=ORIGEN)  # type: ignore[call-arg]


# --- contrato qa-control-1 ---


@pytest.mark.parametrize("nombre", ["qa_control_fx.json", "qa_control_no_evaluado_fx.json"])
def test_positivos_validos(nombre):
    assert contratos.errores("qa-control-1", contratos.cargar_json(T / nombre)) == []


def test_positivos_dicen_lo_esperado():
    a = contratos.cargar_json(T / "qa_control_fx.json")
    assert a["estado"] == "CALCULADO" and a["resultado"]["comparacion_tolerancia"] == topo_qa.DENTRO
    b = contratos.cargar_json(T / "qa_control_no_evaluado_fx.json")
    assert (
        b["estado"] == "NO_EVALUADO"
        and b["motivo"] == "MARCOS_DISTINTOS"
        and b["resultado"] is None
    )


def test_hay_al_menos_10_negativos_y_cubren_los_obligatorios():
    assert len(NEG) >= 10 and OBLIGATORIOS <= {n["nombre"] for n in NEG}


@pytest.mark.parametrize("caso", NEG, ids=[n["nombre"] for n in NEG])
def test_cada_negativo_se_rechaza(caso):
    assert contratos.errores("qa-control-1", caso["instancia"]), caso["nombre"]


def test_la_base_de_los_negativos_valida_y_un_campo_extra_no():
    base = contratos.cargar_json(T / "qa_control_fx.json")
    assert contratos.errores("qa-control-1", base) == []
    assert contratos.errores("qa-control-1", dict(base, campo_extra=1))
