"""Constructores de archivos sintéticos para las pruebas de cabeceras (todo FIXTURE, sin datos reales).

Los bytes se escriben a mano según la especificación (ASPRS LAS 1.4, TIFF 6.0 / BigTIFF), no con la
librería bajo prueba. Las coordenadas son valores FIXTURE arbitrarios; no representan ningún sitio real.
"""

from __future__ import annotations

import struct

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
