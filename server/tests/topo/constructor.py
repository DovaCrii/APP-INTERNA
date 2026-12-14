"""Constructores de archivos sintéticos para las pruebas de cabeceras (todo FIXTURE, sin datos reales).

Los bytes se escriben a mano según la especificación (ASPRS LAS 1.4, TIFF 6.0 / BigTIFF), no con la
librería bajo prueba. Las coordenadas son valores FIXTURE arbitrarios; no representan ningún sitio real.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

# Bytes por registro de punto por formato (ASPRS LAS 1.4, tabla de formatos de punto).
LONGITUD_REGISTRO = {0: 20, 1: 28, 2: 26, 3: 34, 6: 30, 7: 36, 8: 38}

# FIXTURE: puntos (x, y, z) sintéticos y marco de escala/desplazamiento sintético.
PUNTOS_FX = [
    (1000.00, 2000.00, 10.00),
    (1001.50, 2003.25, 10.75),
    (1004.00, 2001.00, 11.50),
    (1002.25, 2007.75, 9.25),
    (1008.00, 2005.50, 12.00),
]
ESCALA_FX = (0.01, 0.01, 0.01)
DESPLAZAMIENTO_FX = (900.0, 1900.0, 0.0)

WKT_FX = (
    'PROJCS["FIXTURE proyectado",GEOGCS["FIXTURE geografico",'
    'DATUM["FIXTURE datum",SPHEROID["FIXTURE",6378137,298.257223563]],'
    'PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],'
    'PROJECTION["Transverse_Mercator"],UNIT["metre",1,AUTHORITY["EPSG","9001"]],'
    'AUTHORITY["EPSG","{epsg}"]]'
)


def vlr(usuario: bytes, registro: int, datos: bytes) -> bytes:
    return (
        struct.pack("<H", 0)
        + usuario.ljust(16, b"\x00")[:16]
        + struct.pack("<HH", registro, len(datos))
        + b"".ljust(32, b"\x00")
        + datos
    )


def geoclaves(epsg: int, proyectado: bool = True) -> bytes:
    """VLR LASF_Projection/34735 (geoclaves GeoTIFF) con una sola clave en línea."""
    clave = 3072 if proyectado else 2048
    return vlr(b"LASF_Projection", 34735, struct.pack("<8H", 1, 1, 0, 1, clave, 0, 1, epsg))


def las_bytes(
    *,
    version=(1, 2),
    formato=2,
    puntos=PUNTOS_FX,
    cuenta_declarada=None,
    escala=ESCALA_FX,
    desplazamiento=DESPLAZAMIENTO_FX,
    comprimido=False,
    copc=False,
    epsg=None,
    wkt="",
    software="jej_topo pruebas",
    con_puntos=True,
) -> bytes:
    """LAS con puntos reales (si no está comprimido); LAZ/COPC solo con cabecera sintética."""
    tam_cab = 375 if version >= (1, 4) else 227
    vlrs = b""
    n_vlr = 0
    if copc:
        vlrs += vlr(b"copc", 1, bytes(160))
        n_vlr += 1
    if epsg is not None:
        vlrs += geoclaves(epsg)
        n_vlr += 1
    if wkt:
        vlrs += vlr(b"LASF_Projection", 2112, wkt.encode() + b"\x00")
        n_vlr += 1
    n = len(puntos) if cuenta_declarada is None else cuenta_declarada
    xs, ys, zs = zip(*puntos, strict=True)
    cab = bytearray(tam_cab)
    cab[0:4] = b"LASF"
    struct.pack_into("<H", cab, 6, 0b10000 if (wkt and version >= (1, 4)) else 0)
    cab[24], cab[25] = version
    cab[58:90] = software.encode().ljust(32, b"\x00")[:32]
    struct.pack_into("<H", cab, 94, tam_cab)
    struct.pack_into("<I", cab, 96, tam_cab + len(vlrs))
    struct.pack_into("<I", cab, 100, n_vlr)
    cab[104] = formato | (0x80 if comprimido else 0)
    struct.pack_into("<H", cab, 105, LONGITUD_REGISTRO[formato])
    struct.pack_into("<I", cab, 107, 0 if version >= (1, 4) else n)
    struct.pack_into("<3d", cab, 131, *escala)
    struct.pack_into("<3d", cab, 155, *desplazamiento)
    # Orden de la cabecera: max x, min x, max y, min y, max z, min z.
    struct.pack_into("<6d", cab, 179, max(xs), min(xs), max(ys), min(ys), max(zs), min(zs))
    if version >= (1, 4):
        struct.pack_into("<Q", cab, 247, n)
    datos = b""
    if con_puntos and not comprimido:
        for x, y, z in puntos:
            reg = struct.pack(
                "<3i",
                round((x - desplazamiento[0]) / escala[0]),
                round((y - desplazamiento[1]) / escala[1]),
                round((z - desplazamiento[2]) / escala[2]),
            )
            datos += reg.ljust(LONGITUD_REGISTRO[formato], b"\x00")
    return bytes(cab) + vlrs + datos


def copc_bytes(**kw) -> bytes:
    """COPC sintético: LAS 1.4, formato 7, comprimido, VLR copc el primero. Solo cabecera (sin datos)."""
    base = {"version": (1, 4), "formato": 7, "comprimido": True, "copc": True, "con_puntos": False}
    base.update(kw)
    return las_bytes(**base)


# --- TIFF ---


def _entrada(orden, big, etiqueta, tipo, valores):
    """Entrada IFD con valores en línea (cabe en el hueco) o apuntados (se devuelven aparte)."""
    ancho_hueco = 8 if big else 4
    fmt = {3: "H", 4: "I", 12: "d", 16: "Q"}[tipo]
    tam = struct.calcsize(fmt)
    crudo = struct.pack(f"{orden}{len(valores)}{fmt}", *valores)
    return etiqueta, tipo, len(valores), crudo, tam * len(valores) <= ancho_hueco


def tiff_bytes(
    *,
    big=False,
    little=True,
    ancho=40,
    alto=30,
    escala=(0.5, 0.5),
    atadura=(0, 0, 0, 5000.0, 6000.0, 0.0),
    epsg=None,
    teselado=False,
) -> bytes:
    """GeoTIFF mínimo (un IFD, sin datos de imagen) con escala, punto de atadura y geoclaves opcionales."""
    o = "<" if little else ">"
    campos = [
        _entrada(o, big, 256, 4, [ancho]),
        _entrada(o, big, 257, 4, [alto]),
        _entrada(o, big, 258, 3, [8]),
        _entrada(o, big, 259, 3, [1]),
        _entrada(o, big, 277, 3, [1]),
    ]
    if teselado:
        campos += [_entrada(o, big, 322, 4, [16]), _entrada(o, big, 323, 4, [16])]
    if escala:
        campos.append(_entrada(o, big, 33550, 12, [escala[0], escala[1], 0.0]))
    if atadura:
        campos.append(_entrada(o, big, 33922, 12, list(atadura)))
    if epsg is not None:
        campos.append(_entrada(o, big, 34735, 3, [1, 1, 0, 1, 3072, 0, 1, epsg]))
    campos.sort(key=lambda c: c[0])
    tam_entrada, tam_hueco = (20, 8) if big else (12, 4)
    inicio_ifd = 16 if big else 8
    tam_cuenta = 8 if big else 2
    fin_ifd = inicio_ifd + tam_cuenta + tam_entrada * len(campos) + tam_hueco
    extras = b""
    cuerpo = b""
    for etiqueta, tipo, cuenta, crudo, en_linea in campos:
        if en_linea:
            hueco = crudo.ljust(tam_hueco, b"\x00")
        else:
            hueco = struct.pack(f"{o}{'Q' if big else 'I'}", fin_ifd + len(extras))
            extras += crudo
        cuerpo += struct.pack(f"{o}HH{'Q' if big else 'I'}", etiqueta, tipo, cuenta) + hueco
    n = struct.pack(f"{o}{'Q' if big else 'H'}", len(campos))
    siguiente = struct.pack(f"{o}{'Q' if big else 'I'}", 0)
    marca = b"II" if little else b"MM"
    if big:
        cab = marca + struct.pack(f"{o}HHHQ", 43, 8, 0, inicio_ifd)
    else:
        cab = marca + struct.pack(f"{o}HI", 42, inicio_ifd)
    return cab + n + cuerpo + siguiente + extras


# --- Terreno sintético de forma cerrada (ADR 0034, T3) ---

RUTA_TERRENO_FX = (
    Path(__file__).resolve().parents[3] / "scripts" / "datos_fx" / "topo_terreno_fx.json"
)


def cargar_terreno_fx(ruta: Path | str = RUTA_TERRENO_FX) -> dict:
    """Lee el terreno FIXTURE y exige que TODO parámetro `{valor, unidad, fuente}` esté rotulado FIXTURE.

    Un parámetro numérico sin el rótulo FIXTURE (o sin fuente) levanta ValueError: nada de valores por defecto.
    """
    datos = json.loads(Path(ruta).read_text(encoding="utf-8"))
    if datos.get("es_fixture") is not True:
        raise ValueError("terreno: falta es_fixture=true")

    def revisar(nodo, ruta_nodo):
        if isinstance(nodo, dict):
            if "valor" in nodo:
                if nodo.get("fuente") != "FIXTURE":
                    raise ValueError(f"terreno: parámetro sin rótulo FIXTURE en {ruta_nodo}")
                if not nodo.get("unidad"):
                    raise ValueError(f"terreno: parámetro sin unidad en {ruta_nodo}")
                return
            for k, v in nodo.items():
                revisar(v, f"{ruta_nodo}/{k}")

    for clave in ("semilla", "origen_e", "origen_n", "malla", "plano", "paraboloide"):
        if clave not in datos:
            raise ValueError(f"terreno: falta {clave}")
        revisar(datos[clave], clave)
    return datos


def _v(bloque: dict, nombre: str) -> float:
    return bloque[nombre]["valor"]


def cota_plano(fx: dict, e: float, n: float) -> float:
    """Cota exacta del plano (forma cerrada): z = z0 + sE·(E−E0) + sN·(N−N0)."""
    p = fx["plano"]
    return (
        _v(p, "cota_origen")
        + _v(p, "pendiente_e") * (e - fx["origen_e"]["valor"])
        + _v(p, "pendiente_n") * (n - fx["origen_n"]["valor"])
    )


def cota_paraboloide(fx: dict, e: float, n: float) -> float:
    """Cota exacta del paraboloide de revolución: z = zv + c·((E−Ec)² + (N−Nc)²)."""
    p = fx["paraboloide"]
    return _v(p, "cota_vertice") + _v(p, "curvatura") * (
        (e - _v(p, "centro_e")) ** 2 + (n - _v(p, "centro_n")) ** 2
    )


def puntos_terreno(fx: dict, forma: str) -> list[tuple[float, float, float]]:
    """Malla regular con desfase horizontal pseudoaleatorio (semilla FIXTURE) sobre la superficie exacta.

    La cota es EXACTA en la posición desfasada: no hay ruido vertical. Misma semilla → mismos puntos.
    """
    if forma not in ("plano", "paraboloide"):
        raise ValueError(f"forma desconocida: {forma}")
    cota = cota_plano if forma == "plano" else cota_paraboloide
    m = fx["malla"]
    nx, ny = int(_v(m, "nx")), int(_v(m, "ny"))
    paso, desfase = _v(m, "paso"), _v(m, "desfase_max")
    rng = np.random.default_rng(int(fx["semilla"]["valor"]))
    e0, n0 = fx["origen_e"]["valor"], fx["origen_n"]["valor"]
    pts = []
    for j in range(ny):
        for i in range(nx):
            de, dn = (rng.random(2) * 2.0 - 1.0) * desfase
            e, n = e0 + i * paso + de, n0 + j * paso + dn
            pts.append((e, n, cota(fx, e, n)))
    return pts


def las_terreno_bytes(fx: dict, forma: str, **kw) -> bytes:
    """LAS 1.2 formato 2 con el terreno sintético. Determinista: misma semilla → mismos bytes."""
    kw.setdefault("desplazamiento", (fx["origen_e"]["valor"], fx["origen_n"]["valor"], 0.0))
    return las_bytes(puntos=puntos_terreno(fx, forma), **kw)
