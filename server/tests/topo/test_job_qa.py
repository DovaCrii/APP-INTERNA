"""T9 (ADR 0034): job topo_qa sobre un MDT generado por topo_mdt. Necesita PDAL y GDAL (entorno `geo`)."""

import json

import pytest

pytest.importorskip("pdal")
pytest.importorskip("osgeo.gdal")
from jej_kernel import contratos  # noqa: E402
from jej_worker import topo_comun, topo_mdt, topo_qa  # noqa: E402

from .constructor import (  # noqa: E402
    cargar_terreno_fx,
    cota_plano,
    las_bytes,
    las_terreno_bytes,
    puntos_terreno,
)

MARCO = "FX-MARCO-1"
# FIXTURE de prueba (no de ingeniería): el IDW sobre el plano da RMSE medido 12,5 mm (máx. 21,8 mm) con estos 6 puntos.
TOL_RMSE_FX_MM = 20.0


def _p_mdt():
    return [
        {"nombre": "resolucion", "valor": 1.0, "unidad": "m", "fuente": "FIXTURE"},
        {"nombre": "metodo_interpolacion", "valor": "idw", "unidad": "adim", "fuente": "FIXTURE"},
        {"nombre": "radio_busqueda", "valor": 2.0, "unidad": "m", "fuente": "FIXTURE"},
    ]


def _p_qa(tol=TOL_RMSE_FX_MM, minimo=4, fuente="FIXTURE"):
    return [
        {"nombre": "tolerancia_rmse_mm", "valor": tol, "unidad": "mm", "fuente": fuente},
        {
            "nombre": "puntos_comprobacion_min",
            "valor": minimo,
            "unidad": "puntos",
            "fuente": fuente,
        },
    ]


@pytest.fixture(scope="module")
def fx():
    return cargar_terreno_fx()


def _mdt(tmp_path, nombre, datos):
    las = tmp_path / f"{nombre}.las"
    las.write_bytes(datos)
    r = topo_mdt.ejecutar(
        las, tmp_path / nombre, marco_id=MARCO, es_fixture=True, parametros=_p_mdt()
    )
    return r["salida"], r["derivado"]


def _control(fx, n=6):
    """Puntos de COMPROBACION sobre la superficie exacta, en el interior de la malla (esquinas excluidas)."""
    e0, n0 = fx["origen_e"]["valor"], fx["origen_n"]["valor"]
    pasos = [(4.3, 5.2), (8.7, 11.1), (12.4, 6.6), (15.1, 15.9), (6.0, 14.4), (10.2, 9.3)][:n]
    return [
        {
            "id": f"FX-C{i}",
            "rol": "COMPROBACION",
            "e_m": e0 + de,
            "n_m": n0 + dn,
            "cota_control_m": cota_plano(fx, e0 + de, n0 + dn),
        }
        for i, (de, dn) in enumerate(pasos)
    ]


def _qa(mdt, der, pts, **kw):
    base = dict(marco_puntos=MARCO, ids_ajuste=["FX-A1"], es_fixture=True, parametros=_p_qa())
    base.update(kw)
    return topo_qa.ejecutar(mdt, der, pts, **base)


def test_mdt_sin_alteracion_queda_dentro_de_la_tolerancia_fixture(tmp_path, fx):
    mdt, der = _mdt(tmp_path, "a", las_terreno_bytes(fx, "plano", epsg=32719))
    r = _qa(mdt, der, _control(fx), destino=tmp_path / "qa.json")
    assert r["estado"] == "CALCULADO" and r["resultado"]["puntos_evaluados_adim"] == 6
    assert r["resultado"]["comparacion_tolerancia"] == "DENTRO_DE_LA_TOLERANCIA_DECLARADA"
    assert (
        contratos.errores("qa-control-1", json.loads((tmp_path / "qa.json").read_text("utf-8")))
        == []
    )
    assert r["origen"]["mdt_sha256"] == der["salida"]["sha256"]


def test_50_mm_inyectados_en_la_nube_se_detectan_en_el_rmse(tmp_path, fx):
    base, der0 = _mdt(tmp_path, "a", las_terreno_bytes(fx, "plano", epsg=32719))
    r0 = _qa(base, der0, _control(fx))["resultado"]
    pts = [(e, n, z + 0.05) for e, n, z in puntos_terreno(fx, "plano")]
    datos = las_bytes(
        puntos=pts,
        desplazamiento=(fx["origen_e"]["valor"], fx["origen_n"]["valor"], 0.0),
        epsg=32719,
    )
    mdt, der = _mdt(tmp_path, "b", datos)
    r = _qa(mdt, der, _control(fx))["resultado"]
    # El sesgo crece ~50 mm respecto del MDT sin alterar (la diferencia aísla el desplazamiento del IDW).
    assert r["sesgo_z_mm"] - r0["sesgo_z_mm"] == pytest.approx(50.0, abs=1e-3)
    assert r["comparacion_tolerancia"] == "FUERA_DE_LA_TOLERANCIA_DECLARADA"
    assert r0["comparacion_tolerancia"] == "DENTRO_DE_LA_TOLERANCIA_DECLARADA"  # control


def test_marcos_distintos_no_se_evaluan(tmp_path, fx):
    mdt, der = _mdt(tmp_path, "a", las_terreno_bytes(fx, "plano", epsg=32719))
    r = _qa(mdt, der, _control(fx), marco_puntos="FX-MARCO-2")
    assert (
        r["estado"] == "NO_EVALUADO"
        and r["motivo"] == "MARCOS_DISTINTOS"
        and r["resultado"] is None
    )


def test_punto_de_ajuste_como_comprobacion_se_rechaza(tmp_path, fx):
    mdt, der = _mdt(tmp_path, "a", las_terreno_bytes(fx, "plano", epsg=32719))
    pts = _control(fx)
    pts[0]["rol"] = "AJUSTE"
    with pytest.raises(Exception, match="solo se admiten puntos de COMPROBACION"):
        _qa(mdt, der, pts)
    with pytest.raises(Exception, match="ajuste usado como comprobación"):
        _qa(mdt, der, _control(fx), ids_ajuste=["FX-C1"])


def test_parametros_sin_fuente_o_con_rotulo_incoherente_se_rechazan(tmp_path, fx):
    mdt, der = _mdt(tmp_path, "a", las_terreno_bytes(fx, "plano", epsg=32719))
    sin_fuente = _p_qa()
    sin_fuente[0].pop("fuente")
    with pytest.raises(topo_comun.ParametroInvalido, match="sin fuente"):
        _qa(mdt, der, _control(fx), parametros=sin_fuente)
    with pytest.raises(topo_comun.ParametroInvalido, match="faltan"):
        _qa(mdt, der, _control(fx), parametros=_p_qa()[:1])
    with pytest.raises(topo_comun.ParametroInvalido, match="difiere"):
        _qa(mdt, der, _control(fx), es_fixture=False, parametros=_p_qa(fuente="Fuente citada X"))


def test_el_derivado_debe_ser_el_del_mdt(tmp_path, fx):
    mdt_a, der_a = _mdt(tmp_path, "a", las_terreno_bytes(fx, "plano", epsg=32719))
    _, der_b = _mdt(tmp_path, "b", las_terreno_bytes(fx, "paraboloide", epsg=32719))
    with pytest.raises(topo_comun.ParametroInvalido, match="no corresponde"):
        _qa(mdt_a, der_b, _control(fx))
    assert _qa(mdt_a, der_a, _control(fx))["estado"] == "CALCULADO"  # control
