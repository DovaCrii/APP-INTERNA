"""E48, ficha R1 T5: nubes LAZ sintéticas. La escritura necesita PDAL (entorno `geo`)."""

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("gen_nubes_fx", RAIZ / "scripts" / "gen_nubes_fx.py")
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)


def test_misma_semilla_mismos_puntos():
    assert np.array_equal(gen.bloque(3, 1000), gen.bloque(3, 1000))
    assert not np.array_equal(gen.bloque(3, 1000), gen.bloque(4, 1000))
    assert not np.array_equal(gen.bloque(3, 1000), gen.bloque(3, 1000, semilla=1))


@pytest.mark.parametrize("ruta", [RAIZ, RAIZ / "scripts" / "salida"])
def test_no_escribe_dentro_del_repo(ruta, capsys):
    assert gen.main(["--salida", str(ruta), "--millones", "1"]) == 1
    assert "repositorio" in capsys.readouterr().err
    assert not list(RAIZ.rglob("fx_nube_*.laz"))


def test_no_escribe_dentro_de_otro_repo(tmp_path):
    (tmp_path / ".git").mkdir()
    with pytest.raises(ValueError):
        gen.carpeta_de_salida(tmp_path / "nubes")


def _leer(ruta):
    import pdal

    p = pdal.Pipeline(json.dumps([{"type": "readers.las", "filename": str(ruta)}]))
    p.execute()
    return p.arrays[0]


def test_escribe_por_tramos_lo_mismo_cada_vez_y_no_sobrescribe(tmp_path, monkeypatch):
    pytest.importorskip("pdal")
    monkeypatch.setattr(gen, "BLOQUE", 400)  # fuerza tres tramos, el último incompleto
    a = _leer(gen.escribir(tmp_path / "a", 1000))
    b = _leer(gen.escribir(tmp_path / "b", 1000))
    assert len(a) == 1000
    for campo, _ in gen.CAMPOS:
        assert np.array_equal(a[campo], b[campo]), campo
    esperado = np.concatenate([gen.bloque(0, 400), gen.bloque(1, 400), gen.bloque(2, 200)])
    assert np.array_equal(a["Intensity"], esperado["Intensity"])
    assert np.abs(a["X"] - esperado["X"]).max() <= gen.PASO_M / 2 + 1e-9
    with pytest.raises(FileExistsError):
        gen.escribir(tmp_path / "a", 1000)
