"""T5 (ADR 0034): job topo_copc. Necesita PDAL: se omite limpiamente fuera del entorno `geo`."""

import json

import numpy as np
import pytest

pdal = pytest.importorskip("pdal")
from jej_kernel import contratos  # noqa: E402
from jej_worker import topo_comun, topo_copc  # noqa: E402

from .constructor import cargar_terreno_fx, copc_bytes, las_terreno_bytes  # noqa: E402

MARCO = "FX-MARCO-1"


@pytest.fixture(scope="module")
def fx():
    return cargar_terreno_fx()


def _las(tmp_path, fx, forma="paraboloide", nombre="t.las", **kw):
    ruta = tmp_path / nombre
    ruta.write_bytes(las_terreno_bytes(fx, forma, epsg=32719, **kw))
    return ruta


def _puntos(ruta, lector):
    p = pdal.Pipeline(json.dumps([{"type": lector, "filename": str(ruta)}]))
    p.execute()
    a = p.arrays[0]
    return np.sort(np.column_stack([a["X"], a["Y"], a["Z"]]), axis=0)


def test_las_a_copc_conserva_escala_desplazamiento_puntos_y_crs(tmp_path, fx):
    origen = _las(tmp_path, fx)
    r = topo_copc.ejecutar(origen, tmp_path / "out", marco_id=MARCO, es_fixture=True)
    v = r["verificacion"]
    assert v["formato"] == "COPC"
    assert v["puntos_salida"] == v["puntos_origen"] == 441
    assert v["escala_salida"] == v["escala_origen"] == [0.01, 0.01, 0.01]
    assert v["desplazamiento_salida"] == v["desplazamiento_origen"]
    assert v["crs_salida"]["epsg"] == v["crs_origen"]["epsg"] == 32719
    # Los puntos no cambian: misma nube a la resolución de la escala (0.01 m, medio paso de cuantización).
    a, b = _puntos(origen, "readers.las"), _puntos(r["salida"], "readers.copc")
    assert a.shape == b.shape and float(np.abs(a - b).max()) <= 0.005 + 1e-9


def test_derivado_valido_derivado_con_sha_de_origen_y_marco(tmp_path, fx):
    origen = _las(tmp_path, fx)
    r = topo_copc.ejecutar(origen, tmp_path / "out", marco_id=MARCO, es_fixture=True)
    d = r["derivado"]
    assert contratos.errores("topo-derivative-1", d) == []
    assert d["estado"] == "DERIVADO" and d["marco_id"] == MARCO and d["tipo"] == "COPC"
    assert d["origen"]["sha256"] == topo_comun.sha256_archivo(origen)
    assert d["salida"]["sha256"] == topo_comun.sha256_archivo(r["salida"])
    assert d["salida"]["formato"] == "COPC" and d["herramienta"]["version"] == pdal.info.version


def test_escala_de_origen_distinta_se_conserva_no_se_fuerza_la_de_pdal(tmp_path, fx):
    """Control: con escala 0.001 en el origen, la salida es 0.001 (si el job forzara 0.01 fallaría)."""
    origen = _las(tmp_path, fx, escala=(0.001, 0.001, 0.001))
    r = topo_copc.ejecutar(origen, tmp_path / "out", marco_id=MARCO, es_fixture=True)
    assert r["verificacion"]["escala_origen"] == [0.001, 0.001, 0.001]
    assert r["verificacion"]["escala_salida"] == [0.001, 0.001, 0.001]


def test_origen_ya_copc_se_rechaza(tmp_path):
    ruta = tmp_path / "ya.las"
    ruta.write_bytes(copc_bytes())
    with pytest.raises(topo_copc.EntradaInvalida):
        topo_copc.ejecutar(ruta, tmp_path / "out", marco_id=MARCO, es_fixture=True)


@pytest.mark.parametrize("nombre", ["t.txt", "t.tif"])
def test_extension_no_admitida_se_rechaza(tmp_path, fx, nombre):
    ruta = tmp_path / nombre
    ruta.write_bytes(las_terreno_bytes(fx, "plano"))
    with pytest.raises(topo_copc.EntradaInvalida):
        topo_copc.ejecutar(ruta, tmp_path / "out", marco_id=MARCO, es_fixture=True)


def test_archivo_las_corrupto_se_rechaza_y_no_deja_salida(tmp_path):
    ruta = tmp_path / "malo.las"
    ruta.write_bytes(b"NOLASxxxx" * 30)
    with pytest.raises(topo_copc.EntradaInvalida):
        topo_copc.ejecutar(ruta, tmp_path / "out", marco_id=MARCO, es_fixture=True)
    assert not list((tmp_path / "out").glob("*.copc.laz"))


def test_parametro_no_esperado_se_rechaza_el_job_no_tiene_parametros_por_omision(tmp_path, fx):
    origen = _las(tmp_path, fx)
    with pytest.raises(topo_comun.ParametroInvalido):
        topo_copc.ejecutar(
            origen,
            tmp_path / "out",
            marco_id=MARCO,
            es_fixture=True,
            parametros=[{"nombre": "x", "valor": 1.0, "unidad": "m", "fuente": ""}],
        )
