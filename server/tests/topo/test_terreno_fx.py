"""T3 (ADR 0034): terreno sintético FIXTURE de forma cerrada y generador LAS determinista."""

import copy
import hashlib
import json
import struct

import pytest
from jej_topo import cabecera

from .constructor import (
    RUTA_TERRENO_FX,
    cargar_terreno_fx,
    cota_paraboloide,
    cota_plano,
    las_terreno_bytes,
    puntos_terreno,
)

FORMAS = ("plano", "paraboloide")


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _decodificar(datos: bytes):
    """Lector independiente de registros formato 2 (x, y, z int32) con escala y desplazamiento de cabecera."""
    offset = struct.unpack_from("<I", datos, 96)[0]
    n = struct.unpack_from("<I", datos, 107)[0]
    escala = struct.unpack_from("<3d", datos, 131)
    desp = struct.unpack_from("<3d", datos, 155)
    largo = struct.unpack_from("<H", datos, 105)[0]
    for k in range(n):
        xi, yi, zi = struct.unpack_from("<3i", datos, offset + k * largo)
        yield (xi * escala[0] + desp[0], yi * escala[1] + desp[1], zi * escala[2] + desp[2]), escala


def test_fixture_con_rotulo_en_todo_parametro():
    fx = cargar_terreno_fx()
    assert fx["es_fixture"] is True

    def hojas(nodo):
        if isinstance(nodo, dict):
            if "valor" in nodo:
                yield nodo
            else:
                for v in nodo.values():
                    yield from hojas(v)

    todas = list(
        hojas(
            {k: fx[k] for k in ("semilla", "origen_e", "origen_n", "malla", "plano", "paraboloide")}
        )
    )
    assert len(todas) >= 10 and all(h["fuente"] == "FIXTURE" for h in todas)


@pytest.mark.parametrize("forma", FORMAS)
def test_misma_semilla_mismo_sha_dos_veces(forma):
    fx = cargar_terreno_fx()
    a, b = las_terreno_bytes(fx, forma), las_terreno_bytes(copy.deepcopy(fx), forma)
    assert _sha(a) == _sha(b)


def test_semilla_distinta_cambia_el_sha_y_formas_distintas_difieren():
    fx = cargar_terreno_fx()
    otra = copy.deepcopy(fx)
    otra["semilla"]["valor"] += 1
    assert _sha(las_terreno_bytes(fx, "plano")) != _sha(las_terreno_bytes(otra, "plano"))
    assert _sha(las_terreno_bytes(fx, "plano")) != _sha(las_terreno_bytes(fx, "paraboloide"))


@pytest.mark.parametrize("forma", FORMAS)
def test_las_valido_y_cota_igual_a_la_forma_cerrada(forma, tmp_path):
    fx = cargar_terreno_fx()
    datos = las_terreno_bytes(fx, forma)
    ruta = tmp_path / f"{forma}.las"
    ruta.write_bytes(datos)
    cab = cabecera.leer_cabecera(ruta)
    m = fx["malla"]
    assert cab["puntos"] == m["nx"]["valor"] * m["ny"]["valor"] and cab["formato"] == "LAS"
    cota = cota_plano if forma == "plano" else cota_paraboloide
    pts = list(_decodificar(datos))
    assert len(pts) == cab["puntos"]
    for (e, n, z), escala in pts:
        # Cuantización de la escala del LAS (derivada de la propia cabecera): media escala por eje, gradiente ≤ 1.
        assert abs(z - cota(fx, e, n)) <= escala[2] * (0.5 + 0.5 * 1.0)


@pytest.mark.parametrize("forma", FORMAS)
def test_puntos_en_memoria_son_exactos_y_deterministas(forma):
    fx = cargar_terreno_fx()
    cota = cota_plano if forma == "plano" else cota_paraboloide
    pts = puntos_terreno(fx, forma)
    assert pts == puntos_terreno(fx, forma)
    assert all(z == cota(fx, e, n) for e, n, z in pts)


def test_negativo_parametro_sin_rotulo_fixture_falla(tmp_path):
    base = json.loads(RUTA_TERRENO_FX.read_text(encoding="utf-8"))
    for ruta_param in (("plano", "pendiente_e"), ("malla", "paso"), ("semilla",)):
        malo = copy.deepcopy(base)
        nodo = malo
        for k in ruta_param:
            nodo = nodo[k]
        nodo["fuente"] = "norma X (sin rótulo FIXTURE)"
        f = tmp_path / "malo.json"
        f.write_text(json.dumps(malo), encoding="utf-8")
        with pytest.raises(ValueError, match="FIXTURE"):
            cargar_terreno_fx(f)
    sin_fuente = copy.deepcopy(base)
    del sin_fuente["paraboloide"]["curvatura"]["fuente"]
    f = tmp_path / "sinfuente.json"
    f.write_text(json.dumps(sin_fuente), encoding="utf-8")
    with pytest.raises(ValueError, match="FIXTURE"):
        cargar_terreno_fx(f)


def test_negativo_forma_desconocida_y_no_fixture(tmp_path):
    fx = cargar_terreno_fx()
    with pytest.raises(ValueError):
        puntos_terreno(fx, "esfera")
    base = json.loads(RUTA_TERRENO_FX.read_text(encoding="utf-8"))
    base["es_fixture"] = False
    f = tmp_path / "nofx.json"
    f.write_text(json.dumps(base), encoding="utf-8")
    with pytest.raises(ValueError, match="es_fixture"):
        cargar_terreno_fx(f)
