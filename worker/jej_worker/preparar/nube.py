"""LAS/LAZ/E57 -> paquete `viewer-package-1` en formato Potree 2 (ADR 0048, «Guardado de la nube»).

Necesita PDAL y numpy (entorno `geo`, importados de forma diferida) y `PotreeConverter.exe` 2.1.5,
que no está en el repositorio: su ruta y su versión se entregan siempre, sin valor por defecto.

Reglas: paso de guardado fijo 2^-17 m con desplazamiento entero; extensión máxima 8.192 m por lado
(se rechaza, nunca se cambia el paso ni se borran puntos); paso original mayor que 2^-17 m; escala
publicada exacta; comparación por conteo y suma de huellas por punto, por bloques; y el paquete solo
lleva los tres archivos Potree. La unidad del original se declara: no se supone ni se infiere. El CRS
del archivo solo se anota como presente o ausente.
"""

from __future__ import annotations

import importlib.metadata
import json
import logging
import math
import shutil
import struct
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from jej_kernel import contratos
from jej_paquete.carpeta import EntradaInvalida, publicar
from jej_topo import cabecera

from jej_worker.preparar import e57, unidad_declarada

log = logging.getLogger(__name__)

PASO_M = 2.0**-17
EXTENSION_MAX_M = 8192.0  # el convertidor usa max(paso, lado / 2^30): sobre esto cambia el paso
ERROR_MAX_MM = 0.01
ARCHIVOS_POTREE = ("metadata.json", "hierarchy.bin", "octree.bin")
MANIFIESTO = "paquete.json"
MSJ_DANADO = "El archivo está dañado o incompleto. Vuelva a exportarlo y súbalo de nuevo."
MSJ_PASO = "El paso de coordenadas del archivo no es compatible."
CLASES_RUIDO = (7, 18)  # ruido bajo y ruido alto (tabla de clases de la especificación LAS)
PUNTOS_POR_BLOQUE = 1_000_000  # solo acota la memoria; no afecta el resultado
QUE_NO_DEMUESTRA = (
    "No demuestra exactitud absoluta del levantamiento ni georreferencia.",
    "No reemplaza al archivo original.",
)


class ErrorConversion(RuntimeError):
    """El resultado del convertidor no coincide con el origen: no se publica nada."""


class ErrorConvertidor(ErrorConversion):
    """El convertidor no terminó su trabajo: `codigo` es CONVERTIDOR, PLAZO o MEMORIA (lo mató el sistema)."""

    def __init__(self, mensaje: str, codigo: str = "CONVERTIDOR"):
        super().__init__(mensaje)
        self.codigo = codigo


SIGKILL = -9  # código de salida de un proceso matado por el sistema (en Linux, el tope de memoria)

Convertir = Callable[[Path, Path, list[str]], None]


def _potreeconverter(exe: Path, plazo_s: int | None = None) -> Convertir:
    def correr(laz: Path, salida: Path, atributos: list[str]) -> None:
        if plazo_s is None:
            log.warning("PotreeConverter sin plazo declarado (--plazo-s)")
        try:
            r = subprocess.run(
                [str(exe), str(laz), "-o", str(salida), "--attributes", *atributos],
                capture_output=True,
                check=False,
                timeout=plazo_s,
            )
        except subprocess.TimeoutExpired as e:
            raise ErrorConvertidor(
                f"PotreeConverter superó el plazo de {plazo_s} s", "PLAZO"
            ) from e
        if r.returncode != 0:
            raise ErrorConvertidor(
                f"PotreeConverter terminó con código {r.returncode}",
                "MEMORIA" if r.returncode == SIGKILL else "CONVERTIDOR",
            )

    return correr


def _bloques(ruta: Path):
    import pdal

    p = pdal.Pipeline(json.dumps([{"type": "readers.las", "filename": str(ruta)}]))
    yield from p.iterator(chunk_size=PUNTOS_POR_BLOQUE)


def _xyz(a, factor: float):
    import numpy as np

    return np.stack([a["X"], a["Y"], a["Z"]], axis=1) * factor


def _huella(grilla, intensidad, rgb) -> int:
    """Suma (módulo 2^64) de una huella de 64 bits por punto: no depende del orden."""
    import numpy as np

    h = np.zeros(len(grilla), dtype=np.uint64)
    for columna in (*grilla.T, intensidad, *rgb.T):
        h += columna.astype(np.uint64) + np.uint64(0x9E3779B97F4A7C15)
        h ^= h >> np.uint64(30)
        h *= np.uint64(0xBF58476D1CE4E5B9)
        h ^= h >> np.uint64(27)
        h *= np.uint64(0x94D049BB133111EB)
        h ^= h >> np.uint64(31)
    return int(h.sum(dtype=np.uint64))


def _sumar(total: int | None, bloque, dimension: str, condicion) -> int | None:
    if total is None or dimension not in bloque.dtype.names:
        return None
    return total + int(condicion(bloque[dimension]).sum())


def _s(n: int) -> str:
    return "" if n == 1 else "s"


def _avisos_de_marcas(ruido: int | None, retenidos: int | None) -> list[str]:
    """Los puntos de ruido y retenidos se publican (no se borra nada), pero se avisa cuántos son."""
    avisos = []
    if ruido is None:
        avisos.append("No se pudo comprobar si hay puntos clasificados como ruido.")
    if retenidos is None:
        avisos.append("No se pudo comprobar si hay puntos retenidos.")
    partes = []
    if ruido is not None and (ruido or retenidos):
        partes.append(f"{ruido} punto{_s(ruido)} clasificado{_s(ruido)} como ruido")
    if retenidos is not None and (ruido or retenidos):
        partes.append(f"{retenidos} marcado{_s(retenidos)} como retenido{_s(retenidos)}")
    if partes:
        avisos.append(f"No separa el ruido: incluye {' y '.join(partes)} en el original.")
    return avisos


def _medir(origen: Path, factor: float) -> dict:
    import numpy as np

    minimo, maximo = np.full(3, np.inf), np.full(3, -np.inf)
    n, color, intensidad = 0, False, False
    # None = la marca no se pudo leer: nunca se informa como cero
    ruido: int | None = 0
    retenidos: int | None = 0
    for a in _bloques(origen):
        if not len(a):
            continue
        xyz = _xyz(a, factor)
        minimo, maximo = np.minimum(minimo, xyz.min(axis=0)), np.maximum(maximo, xyz.max(axis=0))
        n += len(a)
        ruido = _sumar(ruido, a, "Classification", lambda v: np.isin(v, CLASES_RUIDO))
        retenidos = _sumar(retenidos, a, "Withheld", lambda v: v != 0)
        intensidad = intensidad or bool(a["Intensity"].any())
        if "Red" in a.dtype.names:
            color = color or bool(a["Red"].any() or a["Green"].any() or a["Blue"].any())
    return {
        "n": n,
        "min": minimo,
        "max": maximo,
        "color": color,
        "intensidad": intensidad,
        "ruido": ruido,
        "retenidos": retenidos,
    }


def _a_grilla(origen: Path, destino: Path, factor: float, desplazamiento, color: bool) -> None:
    import pdal

    etapas: list[dict] = [{"type": "readers.las", "filename": str(origen)}]
    if factor != 1.0:
        etapas.append(
            {"type": "filters.assign", "value": [f"{e} = {e} * {factor!r}" for e in "XYZ"]}
        )
    escritor = {
        "type": "writers.las",
        "filename": str(destino),
        "compression": "laszip",
        "minor_version": 4,
        "dataformat_id": 7 if color else 6,
    }
    for eje, d in zip("xyz", desplazamiento, strict=True):
        escritor[f"scale_{eje}"] = PASO_M
        escritor[f"offset_{eje}"] = float(d)
    pdal.Pipeline(json.dumps([*etapas, escritor])).execute_streaming(PUNTOS_POR_BLOQUE)


def _comparar_con_original(origen, grilla_laz, factor, entero, desp_orig, escala_orig, color):
    """Recorre original e intermedio a la par: error de guardado, enteros originales y huella."""
    import numpy as np

    error, huella, n = 0.0, 0, 0
    desp_m, paso_m = desp_orig * factor, escala_orig * factor
    minimo, maximo = np.full(3, np.iinfo(np.int64).max), np.full(3, np.iinfo(np.int64).min)
    for a, b in zip(_bloques(origen), _bloques(grilla_laz), strict=True):
        if len(a) != len(b):
            raise ErrorConversion("el LAZ intermedio no tiene los mismos puntos que el original")
        if not len(a):
            continue
        grilla = np.rint((_xyz(b, 1.0) - entero) / PASO_M).astype(np.int64)
        mundo = entero + grilla * PASO_M
        error = max(error, float(np.linalg.norm(mundo - _xyz(a, factor), axis=1).max()) * 1000)
        enteros = np.rint((_xyz(a, 1.0) - desp_orig) / escala_orig).astype(np.int64)
        if not np.array_equal(np.rint((mundo - desp_m) / paso_m).astype(np.int64), enteros):
            raise ErrorConversion("los enteros originales no se recuperan desde la grilla")
        rgb = (
            np.stack([b["Red"], b["Green"], b["Blue"]], axis=1)
            if color
            else np.zeros((len(b), 3), np.uint16)
        )
        huella = (huella + _huella(grilla, b["Intensity"], rgb)) % 2**64
        minimo, maximo = (
            np.minimum(minimo, grilla.min(axis=0)),
            np.maximum(maximo, grilla.max(axis=0)),
        )
        n += len(a)
    return {"n": n, "huella": huella, "error_mm": error, "min": minimo, "max": maximo}


def _fuente_las(origen: Path, factor: float) -> dict:
    """Medidas y datos de manifiesto de un LAS/LAZ, y cómo llevarlo a la grilla."""
    import numpy as np

    try:
        h = cabecera.leer_cabecera(origen)
    except cabecera.ErrorCabecera as e:
        if origen.suffix.lower() != ".laz":
            raise EntradaInvalida(str(e)) from e
        log.warning("LAZ ilegible: %s", e)
        raise EntradaInvalida(MSJ_DANADO) from e
    if h["formato"] not in ("LAS", "LAZ"):
        raise EntradaInvalida(f"formato no admitido: {h['formato']} (solo LAS, LAZ o E57)")
    escala_orig, desp_orig = np.array(h["escala"]), np.array(h["desplazamiento"])
    trae_crs = bool(h["crs_declarado"]["epsg"] or h["crs_declarado"]["wkt"])
    if not (escala_orig * factor > PASO_M).all():
        log.warning(
            "paso original %s m: debe ser mayor que 2^-17 m", (escala_orig * factor).tolist()
        )
        en_grados = trae_crs and unidad_declarada.declara_grados(origen)
        raise EntradaInvalida(unidad_declarada.MSJ_GRADOS if en_grados else MSJ_PASO)
    try:
        m = _medir(origen, factor)
    except RuntimeError as e:  # PDAL no pudo leer los puntos
        if h["formato"] != "LAZ":
            raise
        log.warning("LAZ ilegible: %s", e)
        raise EntradaInvalida(MSJ_DANADO) from e

    def a_grilla(trabajo: Path, entero) -> tuple[Path, dict]:
        grilla_laz = trabajo / "grilla.laz"
        _a_grilla(origen, grilla_laz, factor, entero, m["color"])
        c = _comparar_con_original(
            origen, grilla_laz, factor, entero, desp_orig, escala_orig, m["color"]
        )
        return grilla_laz, c

    return {
        "medidas": m,
        "a_grilla": a_grilla,
        "formato": h["formato"],
        "sha256": h["sha256"],
        "tamano_bytes": h["tamano_bytes"],
        "trae_crs": trae_crs,
        "original": {
            "paso_m": (escala_orig * factor).tolist(),
            "desplazamiento_m": (desp_orig * factor).tolist(),
        },
        "herramientas": [],
        "invalidos": 0,
        "escaneos": None,
        "imagenes": 0,
        "avisos": lambda: _avisos_de_marcas(m["ruido"], m["retenidos"]),
    }


def _fuente_e57(origen: Path, factor: float) -> dict:
    """Como `_fuente_las`, recorriendo los escaneos del E57 con su pose aplicada."""
    import numpy as np

    info = e57.abrir(origen)
    total = len(info["escaneos"])
    minimo, maximo = np.full(3, np.inf), np.full(3, -np.inf)
    n, hay = 0, [{"color": False, "intensidad": False} for _ in range(total)]
    for i, a in e57.bloques(origen, info, factor, PUNTOS_POR_BLOQUE):
        if not len(a):
            continue
        xyz = _xyz(a, 1.0)  # ya vienen en metros
        minimo, maximo = np.minimum(minimo, xyz.min(axis=0)), np.maximum(maximo, xyz.max(axis=0))
        n += len(a)
        hay[i]["color"] |= bool(a["Red"].any() or a["Green"].any() or a["Blue"].any())
        hay[i]["intensidad"] |= bool(a["Intensity"].any())
    publicados = {
        k: any(v[k] and e["limites"][k] for v, e in zip(hay, info["escaneos"], strict=True))
        for k in ("color", "intensidad")
    }
    m = {"n": n, "min": minimo, "max": maximo, **publicados}

    def a_grilla(trabajo: Path, entero) -> tuple[Path, dict]:
        partes, error, huella, escritos = [], 0.0, 0, 0
        bajo = np.full(3, np.iinfo(np.int64).max)
        alto = np.full(3, np.iinfo(np.int64).min)
        for _, a in e57.bloques(origen, info, factor, PUNTOS_POR_BLOQUE):
            if not len(a):
                continue
            xyz = _xyz(a, 1.0)
            grilla = np.rint((xyz - entero) / PASO_M).astype(np.int64)
            error = max(
                error, float(np.linalg.norm(entero + grilla * PASO_M - xyz, axis=1).max()) * 1000
            )
            rgb = (
                np.stack([a["Red"], a["Green"], a["Blue"]], axis=1)
                if m["color"]
                else np.zeros((len(a), 3), np.uint16)
            )
            huella = (huella + _huella(grilla, a["Intensity"], rgb)) % 2**64
            bajo, alto = np.minimum(bajo, grilla.min(axis=0)), np.maximum(alto, grilla.max(axis=0))
            escritos += len(a)
            partes.append(trabajo / f"parte_{len(partes)}.laz")
            e57.escribir_parte(partes[-1], grilla, entero, a, PASO_M, m["color"])
        grilla_laz = trabajo / "grilla.laz"
        e57.unir(partes, grilla_laz, entero, PASO_M, m["color"], PUNTOS_POR_BLOQUE)
        return grilla_laz, {
            "n": escritos,
            "huella": huella,
            "error_mm": error,
            "min": bajo,
            "max": alto,
        }

    return {
        "medidas": m,
        "a_grilla": a_grilla,
        "formato": "E57",
        "sha256": cabecera.sha256_archivo(origen),
        "tamano_bytes": origen.stat().st_size,
        "trae_crs": info["trae_crs"],
        "original": None,
        "herramientas": [{"nombre": "pye57", "version": importlib.metadata.version("pye57")}],
        "invalidos": sum(e["registrados"] for e in info["escaneos"]) - n,
        "escaneos": total,
        "imagenes": info["imagenes"],
        "avisos": lambda: e57.avisos(info, publicados),
    }


def _nodos(jerarquia: bytes, inicio: int, largo: int):
    """(desde, tamaño) de cada nodo con datos de `hierarchy.bin` (Potree 2)."""
    posiciones = range(inicio, inicio + largo - 21, 22)
    for i, pos in enumerate(posiciones):
        tipo, _, _, desde, tam = struct.unpack_from("<BBIqq", jerarquia, pos)
        if tipo == 2 and i != 0:  # referencia a otro tramo de la jerarquía
            yield from _nodos(jerarquia, desde, tam)
        elif tam:
            yield desde, tam


def _leer_octree(carpeta: Path, entero, color: bool) -> dict:
    """Conteo y huella del octree, nodo por nodo. Exige escala exacta y datos sin comprimir."""
    import numpy as np

    faltan = [f for f in ARCHIVOS_POTREE if not (carpeta / f).is_file()]
    if faltan:
        raise ErrorConversion(f"el convertidor no produjo: {', '.join(faltan)}")
    meta = json.loads((carpeta / "metadata.json").read_text(encoding="utf-8"))
    if meta.get("scale") != [PASO_M] * 3:
        raise ErrorConversion(
            f"escala publicada {meta.get('scale')}: se exige 2^-17 en los tres ejes"
        )
    if meta.get("encoding") != "DEFAULT":
        raise ErrorConversion(f"codificación {meta.get('encoding')} no admitida")
    desde_atributo, paso = {}, 0
    for a in meta["attributes"]:
        desde_atributo[a["name"]] = paso
        paso += a["size"]
    if color and "rgb" not in desde_atributo:
        raise ErrorConversion("el octree perdió el color")
    n, huella = 0, 0
    jerarquia = (carpeta / "hierarchy.bin").read_bytes()
    with open(carpeta / "octree.bin", "rb") as f:
        for desde, tam in _nodos(jerarquia, 0, meta["hierarchy"]["firstChunkSize"]):
            f.seek(desde)
            datos = f.read(tam)
            if len(datos) != tam or tam % paso:
                raise ErrorConversion("octree.bin truncado o incoherente con la jerarquía")
            bloque = np.frombuffer(datos, np.uint8).reshape(-1, paso)

            def campo(nombre, tipo, cuantos, bloque=bloque):
                if nombre not in desde_atributo:
                    return np.zeros((len(bloque), cuantos), np.uint16)
                i = desde_atributo[nombre]
                ancho = np.dtype(tipo).itemsize * cuantos
                return (
                    np.ascontiguousarray(bloque[:, i : i + ancho]).view(tipo).reshape(-1, cuantos)
                )

            mundo = campo("position", "<i4", 3) * PASO_M + np.array(meta["offset"])
            grilla = np.rint((mundo - entero) / PASO_M).astype(np.int64)
            rgb = campo("rgb", "<u2", 3) if color else np.zeros((len(bloque), 3), np.uint16)
            huella = (huella + _huella(grilla, campo("intensity", "<u2", 1)[:, 0], rgb)) % 2**64
            n += len(bloque)
    return {"n": n, "huella": huella}


def preparar(
    origen: Path | str,
    destino: Path | str,
    *,
    id_paquete: str,
    es_fixture: bool,
    unidad_lineal: dict,
    convertidor: Path | str,
    version_convertidor: str,
    convertir: Convertir | None = None,
    plazo_s: int | None = None,
    nombre_origen: str | None = None,
    al_avanzar: Callable[[str], None] | None = None,
    max_puntos: int | None = None,
) -> dict:
    """Crea la carpeta `destino` (no debe existir) con el paquete completo, o nada. Devuelve el manifiesto.

    `unidad_lineal` = {nombre, factor_a_m, fuente}: unidad de las coordenadas del archivo original.
    `plazo_s`: segundos que puede tardar el convertidor; sin él no hay plazo y se avisa.
    `nombre_origen`: nombre del original para el manifiesto, si el archivo leído se llama distinto.
    `max_puntos`: si se da, una nube con más puntos se rechaza tras medirla (límite del servidor).
    `al_avanzar`: recibe la etapa que empieza (MIDIENDO, AJUSTANDO, CREANDO_OCTREE, COMPROBANDO).
    """
    import numpy as np
    import pdal

    origen, destino, convertidor = Path(origen), Path(destino), Path(convertidor)
    if destino.exists():
        raise EntradaInvalida(f"el destino ya existe: {destino}")
    factor = unidad_lineal.get("factor_a_m")
    if not isinstance(factor, int | float) or isinstance(factor, bool):
        raise EntradaInvalida("unidad_lineal: falta factor_a_m")
    if not (math.isfinite(factor) and factor > 0):
        raise EntradaInvalida("unidad_lineal: factor_a_m debe ser mayor que cero")
    if not all(str(unidad_lineal.get(k) or "").strip() for k in ("nombre", "fuente")):
        raise EntradaInvalida("unidad_lineal: faltan nombre o fuente")
    factor = float(factor)
    if not version_convertidor.strip():
        raise EntradaInvalida("falta la versión del convertidor")
    if not convertidor.is_file():
        raise EntradaInvalida(f"no existe el convertidor: {convertidor}")
    if plazo_s is not None and not (isinstance(plazo_s, int) and plazo_s > 0):
        raise EntradaInvalida("plazo_s debe ser un entero de segundos mayor que cero")

    avanzar = al_avanzar or (lambda etapa: None)
    avanzar("MIDIENDO")
    try:
        fuente = (_fuente_e57 if e57.es_e57(origen) else _fuente_las)(origen, factor)
    except e57.EntradaE57 as e:
        raise EntradaInvalida(str(e)) from e
    avisos_unidad = unidad_declarada.comprobar(
        origen, fuente["formato"], fuente["trae_crs"], unidad_lineal
    )
    m = fuente["medidas"]
    if not m["n"]:
        raise EntradaInvalida("la nube no tiene puntos")
    if max_puntos is not None and m["n"] > max_puntos:
        raise EntradaInvalida(
            f"la nube tiene {m['n']} puntos y este servidor convierte hasta {max_puntos}: prepare el "
            "octree en la oficina y súbalo como «Octree preparado»."
        )
    entero = np.floor(m["min"])
    extension = (
        np.rint((m["max"] - entero) / PASO_M) - np.rint((m["min"] - entero) / PASO_M)
    ) * PASO_M
    # el convertidor mide el cubo desde el mínimo en la grilla, que es el desplazamiento de salida
    if (extension > EXTENSION_MAX_M).any():
        medidas = " x ".join(f"{v:.3f}" for v in extension)
        raise EntradaInvalida(
            f"la nube mide {medidas} m y el máximo por lado es {EXTENSION_MAX_M:.0f} m. "
            "Puede deberse a un punto aislado: revísela y divídala antes; no se borran puntos."
        )

    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destino.parent) as tmp:
        trabajo = Path(tmp)
        avanzar("AJUSTANDO")
        grilla_laz, c = fuente["a_grilla"](trabajo, entero)
        if c["n"] != m["n"]:
            raise ErrorConversion("cambió el número de puntos al pasar a la grilla")
        if c["error_mm"] > ERROR_MAX_MM:
            raise ErrorConversion(f"error de guardado {c['error_mm']:.5f} mm sobre {ERROR_MAX_MM}")

        atributos = [a for a, hay in (("rgb", m["color"]), ("intensity", m["intensidad"])) if hay]
        octree = trabajo / "octree"
        # La posición va implícita: pedirla la duplica y deja `inf` en metadata.json (PotreeConverter 2.1.5).
        # Sin color ni intensidad se pide la intensidad (toda cero, la comprueba la huella); el
        # manifiesto no la declara.
        convertidor_de = convertir or _potreeconverter(convertidor, plazo_s)
        avanzar("CREANDO_OCTREE")
        convertidor_de(grilla_laz, octree, atributos or ["intensity"])
        avanzar("COMPROBANDO")
        o = _leer_octree(octree, entero, m["color"])
        if o["n"] != c["n"]:
            raise ErrorConversion(f"puntos publicados {o['n']} distintos de los válidos {c['n']}")
        if o["huella"] != c["huella"]:
            raise ErrorConversion(
                "las coordenadas o atributos publicados no coinciden con el origen"
            )

        paquete = trabajo / "paquete"
        paquete.mkdir()
        archivos = []
        for nombre in ARCHIVOS_POTREE:
            final = paquete / nombre
            shutil.move(octree / nombre, final)
            archivos.append(
                {
                    "ruta": nombre,
                    "tamano_bytes": final.stat().st_size,
                    "sha256": cabecera.sha256_archivo(final),
                }
            )
        manifiesto = {
            "schema": "jej.viewer-package/1",
            "id": id_paquete,
            "es_fixture": es_fixture,
            "tipo": "NUBE",
            "unidad": "m",
            "origen_local_m": [int(v) for v in entero],
            "caja_local_m": {
                "min": (c["min"] * PASO_M).tolist(),
                "max": (c["max"] * PASO_M).tolist(),
            },
            "origen": {
                "nombre": nombre_origen or origen.name,
                "formato": fuente["formato"],
                "sha256": fuente["sha256"],
                "tamano_bytes": fuente["tamano_bytes"],
                "unidad_lineal": {
                    "nombre": unidad_lineal["nombre"],
                    "factor_a_m": factor,
                    "fuente": unidad_lineal["fuente"],
                },
                "trae_crs": fuente["trae_crs"],
            },
            "herramientas": [
                {
                    "nombre": "PotreeConverter",
                    "version": version_convertidor,
                    "sha256": cabecera.sha256_archivo(convertidor),
                },
                {"nombre": "PDAL", "version": pdal.info.version},
                *fuente["herramientas"],
            ],
            "parametros": [],
            "entrada": "metadata.json",
            "archivos": archivos,
            "nube": {
                "formato": "POTREE2",
                "codificacion": "DEFAULT",
                "resolucion": {
                    "paso_guardado_m": PASO_M,
                    "original": fuente["original"],
                    "error_guardado_max_mm": c["error_mm"],
                    "fuente": "ADR 0048",
                },
                "atributos": [
                    n for n, hay in (("color", m["color"]), ("intensidad", m["intensidad"])) if hay
                ],
                "puntos_validos_adim": c["n"],
                "puntos_publicados_adim": o["n"],
                "puntos_invalidos_adim": fuente["invalidos"],
                "escaneos_adim": fuente["escaneos"],
                "imagenes_no_mostradas_adim": fuente["imagenes"],
            },
            "que_no_demuestra": [*QUE_NO_DEMUESTRA, *avisos_unidad, *fuente["avisos"]()],
        }
        contratos.validar("viewer-package-1", manifiesto)
        (paquete / MANIFIESTO).write_text(
            json.dumps(manifiesto, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        publicar(paquete, destino)
    return manifiesto
