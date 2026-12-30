"""E61 T1 y T3: templo sintético (FIXTURE). La geometría y el fondo web usan NumPy; LAZ e IFC, el entorno `geo`."""

import hashlib
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parents[3]
sys.path.append(str(RAIZ / "scripts"))  # los generadores importan a sus vecinos

import gen_patio_fx as patio  # noqa: E402
import gen_templo_fx as gen  # noqa: E402

ESTATICOS = RAIZ / "server/viewer_ui/static/viewer"
# huella del patio (20.000 puntos, al micrómetro) fijada antes de generalizar su generador
HUELLA_PATIO = "aed28d3c81f060c662e65e40351f5e002d572f10a15d8fb8f14bec3862cd9605"


def _z(parte) -> tuple[float, float]:
    if isinstance(parte, patio.Caja):
        return parte.centro[2] - parte.tam[2] / 2, parte.centro[2] + parte.tam[2] / 2
    if isinstance(parte, patio.Cilindro):
        return min(parte.a[2], parte.b[2]), max(parte.a[2], parte.b[2])
    z = [p[2] for p in parte.poligono]
    return min(z), max(z) + parte.eje[2] * parte.largo


def test_el_patio_no_cambia():
    a = patio.nube(20_000)
    q = np.stack(
        [
            np.round(a[c] * 1e6).astype("<i8") if a[c].dtype.kind == "f" else a[c].astype("<i8")
            for c in a.dtype.names
        ]
    )
    assert hashlib.sha256(q.tobytes()).hexdigest() == HUELLA_PATIO


def test_columnas_triglifos_cumbre_y_rojo_solo_en_la_tenia():
    lista = gen.elementos()
    assert len({e.codigo for e in lista}) == len(lista)
    assert sum(e.clase == "IfcColumn" for e in lista) == len(gen.posiciones()) == 30
    assert sum(e.codigo.startswith("TG-") for e in lista) == 64
    # la cumbre se mide sin las acroteras ni las antefijas, que van por encima
    sin_remates = [e for e in lista if not e.codigo.startswith(("AT-", "AF-"))]
    assert max(_z(p)[1] for e in sin_remates for p in e.partes) == pytest.approx(15.62, abs=0.01)
    assert 17.0 < max(_z(p)[1] for e in lista for p in e.partes) <= gen.CAJA_WEB[1][2]
    assert sum(e.codigo.startswith("AT-") for e in lista) == 3
    assert sum(e.codigo.startswith("AF-") for e in lista) == 42
    rojas = [(e, p) for e in lista for p in e.partes if p.color == gen.ROJO]
    assert rojas and {e.nombre for e, _ in rojas} == {"Arquitrabe"}
    for _, p in rojas:
        assert _z(p) == pytest.approx((11.25, 11.35))


def test_misma_semilla_mismos_puntos():
    a = gen.nube_templo(30_000)
    assert len(a) == 30_000
    assert np.array_equal(a, gen.nube_templo(30_000))
    assert not np.array_equal(a, gen.nube_templo(30_000, semilla=1))
    assert np.abs(a["X"]).max() < 30.1 and np.abs(a["Y"]).max() < 20.1  # suelo de 60 x 40
    assert 16.7 < a["Z"].max() < 17.1  # hasta la acrótera central


def _partes_web(datos: bytes):
    magia, puntos, resto, columna, columnas = struct.unpack("<4sIIII", datos[:20])
    registro = np.dtype([("p", "<u2", 3), ("t", "u1"), ("c", "u1")])
    n = puntos + resto + columna
    a = np.frombuffer(datos, registro, n, 48)
    lugares = np.frombuffer(datos, "<f4", columnas * 3, 48 + n * 8)
    assert len(datos) == 48 + n * 8 + columnas * 12
    return (magia, puntos, resto, columna, columnas), a, lugares


def test_fondo_web_versionado_coincide_con_el_generador():
    guardado = (ESTATICOS / "templo.bin").read_bytes()
    cabecera, a, lugares = _partes_web(guardado)
    nueva, b, lugares_b = _partes_web(gen.web())
    assert cabecera == nueva and cabecera[0] == b"STF1"
    assert (cabecera[1], cabecera[4]) == (0, 30)  # sin puntos: la nube se muestrea en el navegador
    assert len(guardado) <= 140_000
    for campo in ("p", "t", "c"):
        assert np.abs(a[campo].astype(int) - b[campo].astype(int)).max() <= 1
    assert np.array_equal(lugares, lugares_b)


def test_pesos_y_procedencia_de_los_estaticos():
    origen = (ESTATICOS.parent / "ORIGEN.md").read_text(encoding="utf-8")
    topes = {"templo.js": 20_000, "templo_1600.webp": 160_000, "templo_800.webp": 54_000}
    for nombre, tope in topes.items():
        assert (ESTATICOS / nombre).stat().st_size <= tope, nombre
    for nombre in ("templo.bin", "templo_1600.webp", "templo_800.webp"):
        assert hashlib.sha256((ESTATICOS / nombre).read_bytes()).hexdigest() in origen, nombre


@pytest.mark.parametrize("ruta", [RAIZ, RAIZ / "scripts" / "salida"])
def test_no_genera_dentro_del_repo(ruta, capsys):
    assert gen.main(["--salida", str(ruta)]) == 1
    assert "repositorio" in capsys.readouterr().err
    assert not list(RAIZ.rglob("fx_templo*.laz")) and not list(RAIZ.rglob("fx_templo.ifc"))
