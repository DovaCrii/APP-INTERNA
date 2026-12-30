"""E59 B2: patio sintético de la demostración. La nube se calcula con NumPy; escribir necesita el entorno `geo`."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parents[3]
sys.path.append(str(RAIZ / "scripts"))  # gen_patio_fx importa a su vecino gen_nubes_fx
_spec = importlib.util.spec_from_file_location("gen_patio_fx", RAIZ / "scripts" / "gen_patio_fx.py")
gen = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = gen  # las dataclasses buscan su módulo
_spec.loader.exec_module(gen)


def test_misma_semilla_mismos_puntos():
    a = gen.nube(20_000)
    assert len(a) == 20_000
    assert np.array_equal(a, gen.nube(20_000))
    assert not np.array_equal(a, gen.nube(20_000, semilla=1))


def test_l203_va_en_rojo_y_hay_estanques_bombas_rack_y_escalera():
    lista = gen.elementos()
    codigos = {e.codigo for e in lista}
    assert {"TK-101", "P-101", "L-101", "L-203", "ST-01", "PL-05"} <= codigos
    rojo = [p for e in lista for p in e.partes if p.color == "#D44959"]
    assert rojo and {e.codigo for e in lista for p in e.partes if p.color == "#D44959"} == {"L-203"}
    assert {e.modelo for e in lista} == set(gen.MODELOS)
    a = gen.nube(100_000)
    rojos = (a["Red"] > 40_000) & (a["Green"] < 22_000) & (a["Blue"] < 24_000)
    assert rojos.sum() > 100  # la línea se ve en la nube
    assert (
        np.abs(a["Y"][rojos] + 2.83).max() < 0.4
    )  # y está donde va en el rack (z de maqueta 2,83)


@pytest.mark.parametrize("ruta", [RAIZ, RAIZ / "scripts" / "salida"])
def test_no_genera_dentro_del_repo(ruta, capsys):
    assert gen.main(["--salida", str(ruta)]) == 1
    assert "repositorio" in capsys.readouterr().err
    assert not list(RAIZ.rglob("fx_patio_*.laz")) and not list(RAIZ.rglob("fx_rack.ifc"))
