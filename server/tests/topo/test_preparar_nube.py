"""E42-T3 (ADR 0048): LAS/LAZ -> paquete del visor. Datos 100 % sintéticos (FIXTURE).

Necesita PDAL (entorno `geo`). Casi todo corre con un convertidor de prueba que escribe un octree de un
solo nodo; la prueba con el real solo corre si `JEJ_POTREECONVERTER` apunta a `PotreeConverter.exe`.
"""

import json
import os
import struct
from pathlib import Path

import numpy as np
import pytest

pdal = pytest.importorskip("pdal")
from jej_kernel import contratos  # noqa: E402
from jej_paquete import carpeta  # noqa: E402
from jej_worker.preparar import nube  # noqa: E402
from visor import publicacion  # noqa: E402

UNIDAD_M = {"nombre": "metre", "factor_a_m": 1.0, "fuente": "FIXTURE"}


def _laz(ruta, enteros, paso, desp, *, color=True, intensidad=True):
    """LAZ con coordenadas = desp + enteros * paso."""
    campos = [("X", "f8"), ("Y", "f8"), ("Z", "f8"), ("Intensity", "u2")]
    campos += [("Red", "u2"), ("Green", "u2"), ("Blue", "u2")] if color else []
    g = np.random.default_rng(3)
    a = np.zeros(len(enteros), dtype=campos)
    for i, e in enumerate("XYZ"):
        a[e] = desp[i] + enteros[:, i] * paso
    if intensidad:
        a["Intensity"] = g.integers(1, 60_000, len(a))
    if color:
        for c in ("Red", "Green", "Blue"):
            a[c] = g.integers(0, 256, len(a)) * 257
    w = {"type": "writers.las", "filename": str(ruta), "minor_version": 4}
    w["dataformat_id"] = 7 if color else 6
    for i, e in enumerate("xyz"):
        w[f"scale_{e}"], w[f"offset_{e}"] = paso, desp[i]
    pdal.Pipeline(json.dumps([w]), arrays=[a]).execute()
    return ruta


def _nube(
    tmp_path, *, paso=0.001, desp=(500_000.0, 6_300_000.0, 500.0), lados=(300, 200, 20), **kw
):
    g = np.random.default_rng(7)
    tope = np.array([round(v / paso) for v in lados])
    enteros = g.integers(0, tope + 1, (5000, 3))
    enteros[0], enteros[1] = 0, tope
    return _laz(tmp_path / "patio_fx.laz", enteros, paso, desp, **kw)


def falso_convertidor(alterar=None, escala=None):
    """Octree Potree 2 de un nodo, con la misma aritmética que el convertidor con paso binario."""

    def convertir(laz, salida, atributos):
        p = pdal.Pipeline(json.dumps([{"type": "readers.las", "filename": str(laz)}]))
        p.execute()
        a = p.arrays[0]
        xyz = np.stack([a["X"], a["Y"], a["Z"]], axis=1)
        desp = xyz.min(axis=0)
        campos = [("position", "<i4", 3)]
        campos += [("rgb", "<u2", 3)] if "rgb" in atributos else []
        campos += [("intensity", "<u2", 1)] if "intensity" in atributos else []
        d = np.zeros(len(a), dtype=[(n, t, (k,)) for n, t, k in campos])
        d["position"] = np.rint((xyz - desp) / nube.PASO_M)
        if "rgb" in atributos:
            d["rgb"] = np.stack([a["Red"], a["Green"], a["Blue"]], axis=1)
        if "intensity" in atributos:
            d["intensity"] = a["Intensity"][:, None]
        d = d[::-1].copy()  # el convertidor reordena los puntos
        if alterar:
            d = alterar(d)
        salida.mkdir()
        datos = d.tobytes()
        (salida / "octree.bin").write_bytes(datos)
        (salida / "hierarchy.bin").write_bytes(struct.pack("<BBIqq", 0, 0, len(d), 0, len(datos)))
        meta = {
            "encoding": "DEFAULT",
            "scale": escala or [nube.PASO_M] * 3,
            "offset": desp.tolist(),
            "hierarchy": {"firstChunkSize": 22},
            "attributes": [{"name": n, "size": np.dtype(t).itemsize * k} for n, t, k in campos],
        }
        texto = json.dumps(meta)
        if "position" in atributos:
            # como PotreeConverter 2.1.5: repite la posición, con extremos `inf` que no son JSON
            meta["attributes"].append({"name": "position", "size": 12, "min": None})
            texto = json.dumps(meta).replace("null", "[inf, inf, inf]")
        (salida / "metadata.json").write_text(texto)
        (salida / "log.txt").write_text("no debe entrar al paquete")

    return convertir


def _preparar(tmp_path, origen, **kw):
    exe = tmp_path / "convertidor_fx.exe"
    exe.write_bytes(b"FIXTURE")
    args = {
        "id_paquete": "FX-PAQ-LAZ-1",
        "es_fixture": True,
        "unidad_lineal": UNIDAD_M,
        "convertidor": exe,
        "version_convertidor": "FIXTURE-0",
        "convertir": falso_convertidor(),
    }
    return nube.preparar(origen, tmp_path / "salida" / "paq", **(args | kw))


def _sin_salida(tmp_path):
    salida = tmp_path / "salida"
    return not salida.exists() or list(salida.iterdir()) == []


def test_paquete_completo_valida_y_solo_trae_los_archivos_potree(tmp_path):
    origen = _nube(tmp_path)
    m = _preparar(tmp_path, origen)
    carpeta = tmp_path / "salida" / "paq"
    assert sorted(p.name for p in carpeta.iterdir()) == sorted(
        [*nube.ARCHIVOS_POTREE, "paquete.json"]
    )
    assert (
        contratos.errores("viewer-package-1", json.loads((carpeta / "paquete.json").read_text()))
        == []
    )
    n = m["nube"]
    assert n["puntos_validos_adim"] == n["puntos_publicados_adim"] == 5000
    r = n["resolucion"]
    assert r["paso_guardado_m"] == 2.0**-17 and r["original"]["paso_m"] == [0.001] * 3
    assert 0 < r["error_guardado_max_mm"] <= 0.0067
    assert m["origen_local_m"] == [500_000, 6_300_000, 500]
    assert m["caja_local_m"]["max"] == pytest.approx([300, 200, 20], abs=1e-5)
    assert n["atributos"] == ["color", "intensidad"] and m["origen"]["trae_crs"] is False


def test_desplazamiento_no_entero_coordenadas_negativas_y_sin_color(tmp_path):
    origen = _nube(tmp_path, paso=0.0001, desp=(-500_000.37, -6_300_000.37, -100.37), color=False)
    m = _preparar(tmp_path, origen)
    assert m["nube"]["atributos"] == ["intensidad"]
    assert all(isinstance(v, int) for v in m["origen_local_m"])


def _espiar(convertir, pedidos, forzar=None):
    def correr(laz, salida, atributos):
        pedidos.append(atributos)
        convertir(laz, salida, forzar or atributos)

    return correr


def test_sin_color_ni_intensidad_publica_sin_declarar_atributos(tmp_path):
    pedidos = []
    origen = _nube(tmp_path, color=False, intensidad=False)
    m = _preparar(tmp_path, origen, convertir=_espiar(falso_convertidor(), pedidos))
    assert pedidos == [["intensity"]]
    assert m["nube"]["atributos"] == [] and m["nube"]["puntos_publicados_adim"] == 5000


def test_control_pedir_la_posicion_no_publica_nada(tmp_path):
    origen = _nube(tmp_path, color=False, intensidad=False)
    convertir = _espiar(falso_convertidor(), [], forzar=["position"])
    with pytest.raises(json.JSONDecodeError):
        _preparar(tmp_path, origen, convertir=convertir)
    assert _sin_salida(tmp_path)


def test_unidad_declarada_en_pies_se_convierte_a_metros(tmp_path):
    pie = {"nombre": "foot", "factor_a_m": 0.3048, "fuente": "FIXTURE"}
    m = _preparar(tmp_path, _nube(tmp_path, desp=(1000.0, 2000.0, 0.0)), unidad_lineal=pie)
    assert m["caja_local_m"]["max"][0] == pytest.approx(300 * 0.3048, abs=1.0)
    assert m["nube"]["resolucion"]["original"]["paso_m"] == pytest.approx([0.0003048] * 3)


@pytest.mark.parametrize(
    "unidad",
    [
        {},
        {"nombre": "metre", "fuente": "FIXTURE"},
        {"nombre": "metre", "factor_a_m": 0, "fuente": "FIXTURE"},
        {"nombre": "metre", "factor_a_m": 1.0},
    ],
)
def test_la_unidad_no_se_supone(tmp_path, unidad):
    with pytest.raises(nube.EntradaInvalida, match="unidad_lineal"):
        _preparar(tmp_path, _nube(tmp_path), unidad_lineal=unidad)
    assert _sin_salida(tmp_path)


def test_8192_m_se_acepta(tmp_path):
    m = _preparar(tmp_path, _nube(tmp_path, lados=(8192, 100, 10)))
    assert m["caja_local_m"]["max"][0] == 8192.0


def test_mas_de_8192_m_se_rechaza_mostrando_la_extension(tmp_path):
    with pytest.raises(nube.EntradaInvalida, match="8193.000 x 100.000 x 10.000 m"):
        _preparar(tmp_path, _nube(tmp_path, lados=(8193, 100, 10)))
    assert _sin_salida(tmp_path)


def test_paso_original_de_2_elevado_menos_17_se_rechaza(tmp_path):
    origen = _nube(tmp_path, paso=2.0**-17, desp=(0.0, 0.0, 0.0), lados=(10, 10, 1))
    with pytest.raises(nube.EntradaInvalida, match="paso de coordenadas"):
        _preparar(tmp_path, origen)


def _quitar_uno(d):
    return d[1:]


def _repetir_uno(d):
    d[1] = d[0]
    return d


def _correr_2mm(d):
    d["position"][0, 0] += round(0.002 / nube.PASO_M)
    return d


def _un_paso(d):
    d["position"][0, 2] -= 1
    return d


def _intensidad(d):
    d["intensity"][0] ^= 1
    return d


@pytest.mark.parametrize("alterar", [_quitar_uno, _repetir_uno, _correr_2mm, _un_paso, _intensidad])
def test_octree_distinto_del_origen_no_publica_nada(tmp_path, alterar):
    with pytest.raises(nube.ErrorConversion):
        _preparar(tmp_path, _nube(tmp_path), convertir=falso_convertidor(alterar))
    assert _sin_salida(tmp_path)


def test_escala_publicada_distinta_se_rechaza(tmp_path):
    escala = [7.630325853824615e-06, nube.PASO_M, nube.PASO_M]  # medida a 8.193 m en el spike
    with pytest.raises(nube.ErrorConversion, match="2\\^-17"):
        _preparar(tmp_path, _nube(tmp_path), convertir=falso_convertidor(escala=escala))
    assert _sin_salida(tmp_path)


def test_destino_existente_no_se_toca(tmp_path):
    destino = tmp_path / "salida" / "paq"
    destino.mkdir(parents=True)
    with pytest.raises(nube.EntradaInvalida, match="ya existe"):
        _preparar(tmp_path, _nube(tmp_path))
    assert list(destino.iterdir()) == []


def test_varios_bloques_dan_el_mismo_resultado(tmp_path, monkeypatch):
    monkeypatch.setattr(nube, "PUNTOS_POR_BLOQUE", 700)
    assert _preparar(tmp_path, _nube(tmp_path))["nube"]["puntos_publicados_adim"] == 5000


@pytest.mark.skipif(
    not os.environ.get("JEJ_POTREECONVERTER"), reason="sin PotreeConverter (JEJ_POTREECONVERTER)"
)
@pytest.mark.parametrize("color,lados", [(True, (300, 200, 20)), (False, (8192, 100, 10))])
def test_con_el_convertidor_real(tmp_path, color, lados):
    m = _preparar(
        tmp_path,
        _nube(tmp_path, color=color, lados=lados),
        convertidor=os.environ["JEJ_POTREECONVERTER"],
        version_convertidor="2.1.5",
        convertir=None,
    )
    assert m["nube"]["puntos_publicados_adim"] == 5000


@pytest.mark.skipif(
    not os.environ.get("JEJ_POTREECONVERTER"), reason="sin PotreeConverter (JEJ_POTREECONVERTER)"
)
@pytest.mark.parametrize("forzar", [None, ["position"]], ids=["corregido", "control_position"])
def test_sin_color_ni_intensidad_con_el_convertidor_real(tmp_path, forzar):
    exe = os.environ["JEJ_POTREECONVERTER"]
    origen = _nube(tmp_path, color=False, intensidad=False)
    convertir = _espiar(nube._potreeconverter(Path(exe)), [], forzar=forzar)
    args = {"convertidor": exe, "version_convertidor": "2.1.5", "convertir": convertir}
    if forzar:
        with pytest.raises(json.JSONDecodeError):
            _preparar(tmp_path, origen, **args)
        assert _sin_salida(tmp_path)
        return
    m = _preparar(tmp_path, origen, **args)
    assert m["nube"]["atributos"] == [] and m["nube"]["puntos_publicados_adim"] == 5000
    carpeta = tmp_path / "salida" / "paq"
    meta = json.loads((carpeta / "metadata.json").read_text("utf-8"))
    assert [a["name"] for a in meta["attributes"]] == ["position", "intensity"]
    # lo que comprueba el servidor antes de registrar el paquete
    leido, _ = publicacion._leer_origen(carpeta)
    publicacion._comprobar_contenido(leido, carpeta)
    assert publicacion._diferencias(leido, carpeta) == []


def _laz_marcado(ruta, formato, version, clases, retenidos):
    a = np.zeros(
        len(clases),
        dtype=[("X", "f8"), ("Y", "f8"), ("Z", "f8"), ("Intensity", "u2")]
        + [("Classification", "u1"), ("Withheld", "u1")],
    )
    a["X"], a["Y"], a["Intensity"] = np.arange(len(a)), np.arange(len(a)) % 5, 100
    a["Classification"], a["Withheld"] = clases, retenidos
    w = {"type": "writers.las", "filename": str(ruta), "minor_version": version}
    w["dataformat_id"] = formato
    for e in "xyz":
        w[f"scale_{e}"], w[f"offset_{e}"] = 0.001, 0.0
    pdal.Pipeline(json.dumps([w]), arrays=[a]).execute()
    return ruta


@pytest.mark.parametrize("formato,version", [(1, 2), (6, 4)])
def test_ruido_y_retenidos_se_publican_y_se_avisan(tmp_path, monkeypatch, formato, version):
    monkeypatch.setattr(nube, "PUNTOS_POR_BLOQUE", 4)
    clases = [1, 7, 18, 7, 2, 2, 2, 2, 2, 18]
    retenidos = [0, 1, 0, 0, 1, 0, 0, 0, 0, 1]  # dos de ellos además son ruido
    origen = _laz_marcado(tmp_path / "marcas_fx.laz", formato, version, clases, retenidos)
    m = _preparar(tmp_path, origen)
    assert m["nube"]["puntos_publicados_adim"] == 10 and m["nube"]["puntos_invalidos_adim"] == 0
    assert m["que_no_demuestra"][-1] == (
        "No separa el ruido: incluye 4 puntos clasificados como ruido "
        "y 3 marcados como retenidos en el original."
    )


@pytest.mark.parametrize(
    "ruido,retenidos,texto",
    [
        (1, 1, "1 punto clasificado como ruido y 1 marcado como retenido"),
        (2, 2, "2 puntos clasificados como ruido y 2 marcados como retenidos"),
        (0, 1, "0 puntos clasificados como ruido y 1 marcado como retenido"),
    ],
)
def test_concordancia_de_los_avisos_de_marcas(ruido, retenidos, texto):
    assert nube._avisos_de_marcas(ruido, retenidos) == [
        f"No separa el ruido: incluye {texto} en el original."
    ]


def test_sin_marcas_no_hay_aviso(tmp_path):
    m = _preparar(tmp_path, _nube(tmp_path))
    assert m["que_no_demuestra"] == list(nube.QUE_NO_DEMUESTRA)


def test_marcas_ilegibles_nunca_se_informan_como_cero(tmp_path, monkeypatch):
    original = nube._bloques

    def sin_withheld(ruta):
        for a in original(ruta):
            yield a[[n for n in a.dtype.names if n != "Withheld"]]

    monkeypatch.setattr(nube, "_bloques", sin_withheld)
    m = _preparar(tmp_path, _nube(tmp_path))
    assert "No se pudo comprobar si hay puntos retenidos." in m["que_no_demuestra"]
    assert not any("0 marcados" in t for t in m["que_no_demuestra"])


@pytest.mark.parametrize("campo,atributo", [("Red", "color"), ("Intensity", "intensidad")])
def test_un_solo_valor_en_el_ultimo_bloque_conserva_el_atributo(
    tmp_path, monkeypatch, campo, atributo
):
    monkeypatch.setattr(nube, "PUNTOS_POR_BLOQUE", 4)
    a = np.zeros(
        10,
        dtype=[("X", "f8"), ("Y", "f8"), ("Z", "f8"), ("Intensity", "u2")]
        + [("Red", "u2"), ("Green", "u2"), ("Blue", "u2")],
    )
    a["X"] = np.arange(10)
    a[campo][-1] = 1
    ruta = tmp_path / "ultimo_fx.laz"
    w = {"type": "writers.las", "filename": str(ruta), "minor_version": 4, "dataformat_id": 7}
    for e in "xyz":
        w[f"scale_{e}"], w[f"offset_{e}"] = 0.001, 0.0
    pdal.Pipeline(json.dumps([w]), arrays=[a]).execute()
    assert _preparar(tmp_path, ruta)["nube"]["atributos"] == [atributo]


def _renombrar_con_fallos(monkeypatch, errores):
    """`Path.rename` lanza los errores dados, en orden, y después funciona."""
    original, pendientes, llamadas, esperas = Path.rename, list(errores), [], []

    def rename(self, destino):
        llamadas.append(self)
        if pendientes:
            raise pendientes.pop(0)
        return original(self, destino)

    monkeypatch.setattr(Path, "rename", rename)
    monkeypatch.setattr(carpeta.time, "sleep", esperas.append)
    return llamadas, esperas


def _bloqueo(codigo, clase=PermissionError):
    e = clase("bloqueo FIXTURE")
    e.winerror = codigo
    return e


def _carpeta(tmp_path):
    paquete = tmp_path / "paquete"
    paquete.mkdir()
    (paquete / "a.bin").write_bytes(b"x")
    return paquete, tmp_path / "destino"


def test_publicar_reintenta_dos_bloqueos_y_termina(tmp_path, monkeypatch, caplog):
    paquete, destino = _carpeta(tmp_path)
    llamadas, esperas = _renombrar_con_fallos(monkeypatch, [_bloqueo(5), _bloqueo(32)])
    nube.publicar(paquete, destino)
    assert (destino / "a.bin").read_bytes() == b"x" and not paquete.exists()
    assert len(llamadas) == 3 and esperas == [0.2, 0.4]
    assert [r.getMessage().split(" (")[0] for r in caplog.records] == [
        "reintento de publicación 1",
        "reintento de publicación 2",
    ]


def test_publicar_bloqueo_permanente_no_deja_destino(tmp_path, monkeypatch):
    paquete, destino = _carpeta(tmp_path)
    llamadas, esperas = _renombrar_con_fallos(monkeypatch, [_bloqueo(5) for _ in range(9)])
    with pytest.raises(PermissionError):
        nube.publicar(paquete, destino)
    assert len(llamadas) == 5 and esperas == [0.2, 0.4, 0.8, 1.6]
    assert not destino.exists() and (paquete / "a.bin").exists()


@pytest.mark.parametrize(
    "error", [_bloqueo(19), _bloqueo(None), _bloqueo(5, FileExistsError), OSError("FIXTURE")]
)
def test_publicar_otro_error_no_reintenta(tmp_path, monkeypatch, error):
    paquete, destino = _carpeta(tmp_path)
    llamadas, esperas = _renombrar_con_fallos(monkeypatch, [error])
    with pytest.raises(type(error)):
        nube.publicar(paquete, destino)
    assert len(llamadas) == 1 and esperas == [] and not destino.exists()


def test_publicar_no_pisa_un_destino_que_aparece_entre_intentos(tmp_path, monkeypatch):
    paquete, destino = _carpeta(tmp_path)
    llamadas, _ = _renombrar_con_fallos(monkeypatch, [_bloqueo(5)])
    monkeypatch.setattr(carpeta.time, "sleep", lambda _: destino.mkdir())
    with pytest.raises(nube.EntradaInvalida, match="ya existe"):
        nube.publicar(paquete, destino)
    assert len(llamadas) == 1 and list(destino.iterdir()) == []


def test_al_vencer_el_plazo_no_queda_salida(tmp_path, monkeypatch):
    pedidos = []

    def vence(args, **kwargs):
        pedidos.append(kwargs["timeout"])
        raise nube.subprocess.TimeoutExpired(args, kwargs["timeout"])

    origen = _nube(tmp_path)
    exe = tmp_path / "convertidor_fx.exe"
    exe.write_bytes(b"FIXTURE")
    monkeypatch.setattr(nube.subprocess, "run", vence)
    with pytest.raises(nube.ErrorConversion, match="plazo de 7 s"):
        _preparar(tmp_path, origen, convertidor=exe, convertir=None, plazo_s=7)
    assert pedidos == [7] and _sin_salida(tmp_path)
