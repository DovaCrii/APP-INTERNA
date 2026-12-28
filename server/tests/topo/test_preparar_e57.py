"""E42-T3 (ADR 0048): E57 -> paquete del visor. Datos 100 % sintéticos (FIXTURE).

Necesita PDAL y pye57 (entorno `geo`).
"""

import json
import os

import numpy as np
import pytest

pytest.importorskip("pdal")
pye57 = pytest.importorskip("pye57")
from jej_worker.preparar import e57, nube  # noqa: E402
from pyquaternion import Quaternion  # noqa: E402

from tests.topo.test_preparar_nube import UNIDAD_M, _preparar, _sin_salida, falso_convertidor  # noqa: E402

COMUN = np.array([500_040.123, 6_300_050.456, 503.789])  # FIXTURE: visto por las dos estaciones
# FIXTURE: (traslación, eje, grados) de cada estación
POSES = [
    (np.array([500_020.0, 6_300_030.0, 502.0]), (0.02, -0.01, 1.0), 30.0),
    (np.array([500_070.0, 6_300_065.0, 501.5]), (-0.015, 0.02, 1.0), 110.0),
]
VALIDOS, INVALIDOS = 2000, 50


def _e57(ruta, *, color=(True, True), intensidad=(True, True)):
    """Dos estaciones; el punto 0 de cada una es `COMUN`, con color (255, 0, 0) e intensidad 1."""
    g = np.random.default_rng(57)
    with pye57.E57(str(ruta), mode="w") as archivo:
        for i, (t, eje, grados) in enumerate(POSES):
            q = Quaternion(axis=eje, degrees=grados)
            mundo = t + (g.random((VALIDOS + INVALIDOS, 3)) - 0.5) * (80, 80, 8)
            mundo[0] = COMUN
            local = (mundo - t) @ q.rotation_matrix  # R^T (mundo - t)
            estado = np.zeros(len(local), dtype=np.int8)
            estado[-INVALIDOS:] = 2
            datos = dict(
                zip(("cartesianX", "cartesianY", "cartesianZ"), local.T.copy(), strict=True)
            )
            datos["cartesianInvalidState"] = estado
            if intensidad[i]:
                v = (g.random(len(local)) * 0.9).astype(np.float32)
                v[0], v[1] = 1.0, 0.0
                datos["intensity"] = v
            if color[i]:
                rgb = g.integers(1, 255, (len(local), 3)).astype(np.uint8)
                rgb[0] = (255, 0, 0)
                datos |= dict(
                    zip(("colorRed", "colorGreen", "colorBlue"), rgb.T.copy(), strict=True)
                )
            archivo.write_scan_raw(datos, name=f"estacion {i}", rotation=q.elements, translation=t)
    return ruta


def _puntos(tmp_path, manifiesto):
    """(xyz en metros, rgb, intensidad) del octree publicado (un nodo, convertidor de prueba)."""
    carpeta = tmp_path / "salida" / "paq"
    meta = json.loads((carpeta / "metadata.json").read_text())
    campos = [("position", "<i4", (3,))]
    campos += [(a["name"], "<u2", (a["size"] // 2,)) for a in meta["attributes"][1:]]
    d = np.fromfile(carpeta / "octree.bin", dtype=np.dtype(campos))
    xyz = d["position"] * nube.PASO_M + np.array(meta["offset"])
    nombres = d.dtype.names
    return (
        xyz,
        d["rgb"] if "rgb" in nombres else None,
        d["intensity"][:, 0] if "intensity" in nombres else None,
    )


def test_dos_estaciones_con_pose_invalidos_color_e_intensidad(tmp_path, monkeypatch):
    monkeypatch.setattr(nube, "PUNTOS_POR_BLOQUE", 700)
    m = _preparar(tmp_path, _e57(tmp_path / "patio_fx.e57"))
    n = m["nube"]
    assert n["puntos_validos_adim"] == n["puntos_publicados_adim"] == 2 * VALIDOS
    assert n["puntos_invalidos_adim"] == 2 * INVALIDOS and n["escaneos_adim"] == 2
    assert n["resolucion"]["original"] is None
    assert 0 < n["resolucion"]["error_guardado_max_mm"] <= 0.0067
    assert m["origen"]["formato"] == "E57" and m["origen"]["trae_crs"] is False
    assert "pye57" in [h["nombre"] for h in m["herramientas"]]
    assert n["atributos"] == ["color", "intensidad"]
    assert m["que_no_demuestra"] == list(nube.QUE_NO_DEMUESTRA)
    xyz, rgb, intensidad = _puntos(tmp_path, m)
    comunes = np.linalg.norm(xyz - COMUN, axis=1) < 1e-4
    assert comunes.sum() == 2  # el punto común de ambas estaciones coincide tras las poses
    assert rgb[comunes].tolist() == [[65535, 0, 0]] * 2
    assert intensidad[comunes].tolist() == [65535] * 2
    assert (rgb % 257 == 0).all()  # 0..255 declarado -> 0..65535 exacto


def test_estacion_sin_color_se_avisa(tmp_path):
    m = _preparar(tmp_path, _e57(tmp_path / "patio_fx.e57", color=(True, False)))
    assert m["nube"]["atributos"] == ["color", "intensidad"]
    assert m["que_no_demuestra"][-1] == (
        "1 escaneo no trae color legible: sus puntos se muestran en negro."
    )


@pytest.mark.parametrize(
    "n,texto",
    [
        (1, "1 escaneo no trae color legible: sus puntos se muestran en negro."),
        (2, "2 escaneos no traen color legible: sus puntos se muestran en negro."),
    ],
)
def test_concordancia_del_aviso_de_escaneos(n, texto):
    sin = {"limites": {"color": False, "intensidad": True}, "trae": {"color": False}}
    con = {"limites": {"color": True, "intensidad": True}, "trae": {"color": True}}
    for e in (sin, con):
        e["trae"]["intensidad"] = True
    info = {"escaneos": [sin] * n + [con]}
    assert e57.avisos(info, {"color": True, "intensidad": True}) == [texto]


def test_sin_color_ni_intensidad(tmp_path):
    origen = _e57(tmp_path / "patio_fx.e57", color=(False, False), intensidad=(False, False))
    m = _preparar(tmp_path, origen)
    assert m["nube"]["atributos"] == []
    assert m["que_no_demuestra"] == list(nube.QUE_NO_DEMUESTRA)


def test_limites_que_no_cubren_los_valores_no_publican_el_atributo(tmp_path, monkeypatch):
    from jej_worker.preparar import e57

    original = e57._limites

    def estrechos(nodo, caja, prefijo):
        return (0.0, 0.5) if caja == "intensityLimits" else original(nodo, caja, prefijo)

    monkeypatch.setattr(e57, "_limites", estrechos)
    m = _preparar(tmp_path, _e57(tmp_path / "patio_fx.e57"))
    assert m["nube"]["atributos"] == ["color"]
    assert m["que_no_demuestra"][-1] == (
        "El archivo trae intensidad que no se publica: no se puede leer con límites declarados."
    )


def test_escaneo_esferico_se_rechaza(tmp_path, monkeypatch):
    from jej_worker.preparar import e57

    monkeypatch.setattr(e57, "_XYZ", ("sphericalRange", "sphericalAzimuth", "sphericalElevation"))
    with pytest.raises(nube.EntradaInvalida, match="esféricas"):
        _preparar(tmp_path, _e57(tmp_path / "patio_fx.e57"))
    assert _sin_salida(tmp_path)


def test_e57_ilegible_se_rechaza(tmp_path):
    roto = tmp_path / "roto_fx.e57"
    roto.write_bytes(b"ASTM-E57" + b"\0" * 100)
    with pytest.raises(nube.EntradaInvalida, match="E57"):
        _preparar(tmp_path, roto)
    assert _sin_salida(tmp_path)


def test_si_falta_un_punto_en_lo_publicado_no_se_publica(tmp_path):
    origen = _e57(tmp_path / "patio_fx.e57")
    with pytest.raises(nube.ErrorConversion):
        _preparar(tmp_path, origen, convertir=falso_convertidor(lambda d: d[1:]))
    assert _sin_salida(tmp_path)


def test_unidad_declarada_se_aplica(tmp_path):
    origen = _e57(tmp_path / "patio_fx.e57")
    with pytest.raises(nube.EntradaInvalida, match="unidad_lineal"):
        _preparar(tmp_path, origen, unidad_lineal=UNIDAD_M | {"factor_a_m": 0})


@pytest.mark.skipif(
    not os.environ.get("JEJ_POTREECONVERTER"), reason="sin PotreeConverter (JEJ_POTREECONVERTER)"
)
def test_con_el_convertidor_real(tmp_path):
    m = _preparar(
        tmp_path,
        _e57(tmp_path / "patio_fx.e57"),
        convertidor=os.environ["JEJ_POTREECONVERTER"],
        version_convertidor="2.1.5",
        convertir=None,
    )
    assert m["nube"]["puntos_publicados_adim"] == 2 * VALIDOS
    assert m["nube"]["atributos"] == ["color", "intensidad"]
