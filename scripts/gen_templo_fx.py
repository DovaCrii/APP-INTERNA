"""Genera el templo sintético (FIXTURE) de SOFOS Viewer: nube LAZ, modelo IFC y geometría del fondo web.

© 2026 Cristobal Muñoz Montiel. Todos los derechos reservados.

Uso:
    python scripts/gen_templo_fx.py --salida <carpeta fuera del repo>   (entorno `geo`: PDAL e IfcOpenShell)
    python scripts/gen_templo_fx.py --web                               (solo NumPy)

`--salida` escribe `fx_templo_1000000.laz` y `fx_templo.ifc`; nunca sobrescribe ni escribe dentro de un
repositorio. `--web` regenera `server/viewer_ui/static/viewer/templo.bin`, que sí está versionado; la nube
del fondo la muestrea `templo.js` sobre esas mallas, así que el archivo no trae puntos.

El templo es un dórico inventado: no reproduce ningún edificio. Todas las medidas y colores son FIXTURE.
Origen al centro, Z arriba, X a lo largo, en metros.

Formato de `templo.bin` (little-endian): `STF1`, cuatro u32 (puntos: siempre 0; vértices del resto, vértices
de una columna, columnas), caja mínima y máxima (6 f32) y relleno hasta 48 bytes; después los registros de
8 bytes (X, Y, Z u16 dentro de la caja; tono u8; clase u8) del resto y de la columna, y las posiciones (3 f32).
El tono es el oscurecimiento de la estría o la junta. Los triángulos giran en sentido antihorario vistos desde
fuera.
"""

from __future__ import annotations

import argparse
import math
import struct
import sys
from pathlib import Path

import numpy as np
from gen_nubes_fx import carpeta_de_salida
from gen_patio_fx import (
    Caja,
    Cilindro,
    Elemento,
    Prisma,
    _base,
    escribir_ifc,
    escribir_nube,
    nube,
    plano,
)

SEMILLA = 20261231  # FIXTURE
PUNTOS = 1_000_000  # FIXTURE
RUIDO_M = 0.004  # FIXTURE
NUBE = f"fx_templo_{PUNTOS}.laz"
MODELO = "fx_templo.ifc"
WEB = Path(__file__).resolve().parent.parent / "server/viewer_ui/static/viewer/templo.bin"

PIEDRA, SOMBRA, ROJO, SUELO = "#CFC6B4", "#A89F8E", "#D44959", "#5D5850"  # FIXTURE
CLASES = {PIEDRA: 0, SOMBRA: 1, ROJO: 2}
SUELO_M = (60.0, 40.0, 0.0)  # FIXTURE

EJE_M = 4.0  # FIXTURE: separación entre ejes (6 x 11)
PISO = 1.35  # tres gradas de 0,45
TAMBORES, ESTRIAS = 8, 20
ARQ0, ARQ1, FRISO1, COR1 = 10.15, 11.35, 12.55, 13.0
MEDIO_FRONTON = 11.35  # FIXTURE: vuelo de la cornisa desde el eje
PENDIENTE = math.tan(math.radians(13.0))  # FIXTURE
CUMBRE = COR1 + MEDIO_FRONTON * PENDIENTE

# FIXTURE: pose de la cámara; debe coincidir con la de templo.js
CAMARA, MIRA = np.array([44.0, -36.0, 2.2]), np.array([3.0, 1.0, 2.2])
CAJA_WEB = (np.array([-22.0, -12.0, 0.0]), np.array([22.0, 12.0, 17.4]))


# --- geometría ---


def posiciones() -> list[tuple[float, float]]:
    """Las 30 columnas del perímetro de la trama de 6 x 11 ejes."""
    return [
        (-20.0 + EJE_M * i, -10.0 + EJE_M * j)
        for j in range(6)
        for i in range(11)
        if i in (0, 10) or j in (0, 5)
    ]


def _caja(x0, x1, y0, y1, z0, z1, color=PIEDRA) -> Caja:
    return Caja(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), color)


def _marco(medio_x, medio_y, ancho, z0, z1, color=PIEDRA) -> list[Caja]:
    """Cuatro cajas en anillo: `medio_x` y `medio_y` son las caras exteriores."""
    ix, iy = medio_x - ancho, medio_y - ancho
    return [
        _caja(-medio_x, medio_x, -medio_y, -iy, z0, z1, color),
        _caja(-medio_x, medio_x, iy, medio_y, z0, z1, color),
        _caja(-medio_x, -ix, -iy, iy, z0, z1, color),
        _caja(ix, medio_x, -iy, iy, z0, z1, color),
    ]


def radio(t: float) -> float:
    """Radio del fuste a la fracción de altura `t` (éntasis)."""
    return 0.80 - 0.18 * t**1.6


def columna(x: float, y: float) -> list:
    partes: list = []
    n = ESTRIAS * 4
    for k in range(TAMBORES):
        r = radio((k + 0.5) / TAMBORES)
        anillo = []
        for i in range(n):
            a = 2 * math.pi * i / n
            ri = r * (1 - 0.055 * math.sin(math.pi * (i % 4) / 4))
            anillo.append((x + ri * math.cos(a), y + ri * math.sin(a), PISO + k))
        partes.append(Prisma(tuple(anillo), (0.0, 0.0, 1.0), 1.0, PIEDRA, tapas=False))
    z = PISO + TAMBORES
    for r in (0.68, 0.80, 0.92):
        partes.append(Cilindro((x, y, z), (x, y, z + 0.14), r, PIEDRA))
        z += 0.14
    partes.append(_caja(x - 0.98, x + 0.98, y - 0.98, y + 0.98, z, ARQ0))
    return partes


def _yz(x0: float, largo: float, puntos, color=PIEDRA) -> Prisma:
    """Prisma a lo largo de X a partir de un polígono (y, z)."""
    return Prisma(tuple((x0, float(y), float(z)) for y, z in puntos), (1.0, 0.0, 0.0), largo, color)


def palmeta(x: float, y: float, z: float, alto: float) -> Prisma:
    """Palmeta de nueve puntas. El primer vértice (centro del pie) ve todo el contorno: admite abanico."""
    contorno = [(0.0, 0.0), (0.16, 0.0), (0.20, 0.14)]
    for i in range(9):
        a = math.radians(14 + 19 * i)
        punta = 0.62 + 0.38 * math.sin(math.radians(22.5 * i))  # la del centro es la más alta
        contorno.append((punta * 0.52 * math.cos(a), 0.14 + punta * 0.86 * math.sin(a)))
        if i < 8:
            b = a + math.radians(9.5)
            contorno.append((0.17 * math.cos(b), 0.14 + 0.30 * math.sin(b)))
    contorno += [(-0.20, 0.14), (-0.16, 0.0)]
    escala = alto / max(v for _, v in contorno)
    return _yz(x - 0.1, 0.2, [(y + u * escala, z + v * escala) for u, v in contorno])


def elementos() -> list[Elemento]:
    lista: list[Elemento] = []

    def nuevo(codigo, nombre, clase, partes) -> None:
        lista.append(Elemento("templo", codigo, nombre, clase, list(partes)))

    for i, (mx, my) in enumerate(((22.0, 12.0), (21.5, 11.5), (21.0, 11.0))):
        nuevo(
            f"GR-{i + 1}",
            "Grada",
            "IfcSlab",
            [_caja(-mx, mx, -my, my, 0.45 * i, 0.45 * (i + 1))],
        )
    for i, (x, y) in enumerate(posiciones()):
        nuevo(f"C-{i + 1:02d}", "Columna dórica", "IfcColumn", columna(x, y))

    # arquitrabe de 1,50 con la tenia roja (único rojo del templo)
    cuerpo = _marco(20.75, 10.75, 1.50, ARQ0, ARQ1 - 0.10)
    tenia = _marco(20.81, 10.81, 1.62, ARQ1 - 0.10, ARQ1, ROJO)
    for i, partes in enumerate(zip(cuerpo, tenia, strict=True)):
        nuevo(f"AR-{i + 1}", "Arquitrabe", "IfcBeam", partes)
    for i, parte in enumerate(_marco(20.70, 10.70, 1.40, ARQ1, FRISO1, SOMBRA)):
        nuevo(f"FS-{i + 1}", "Friso", "IfcBeam", [parte])

    n = 0
    largos = [(True, s, -20.0 + 2.0 * k) for s in (-1, 1) for k in range(21)]
    cortos = [(False, s, -10.0 + 2.0 * k) for s in (-1, 1) for k in range(11)]
    for en_x, signo, c in largos + cortos:
        cara = 10.70 if en_x else 20.70
        partes = []
        for d0, d1, z0, z1, sale in (
            (-0.40, -0.20, ARQ1, FRISO1 - 0.14, 0.10),
            (-0.10, 0.10, ARQ1, FRISO1 - 0.14, 0.10),
            (0.20, 0.40, ARQ1, FRISO1 - 0.14, 0.10),
            (-0.40, 0.40, FRISO1 - 0.14, FRISO1, 0.11),
        ):
            f0, f1 = sorted((signo * cara, signo * (cara + sale)))
            if en_x:
                partes.append(_caja(c + d0, c + d1, f0, f1, z0, z1))
            else:
                partes.append(_caja(f0, f1, c + d0, c + d1, z0, z1))
        n += 1
        nuevo(f"TG-{n:02d}", "Triglifo", "IfcMember", partes)

    bajo = _marco(21.10, 11.10, 1.85, FRISO1, FRISO1 + 0.17, SOMBRA)
    alto = _marco(21.35, 11.35, 2.10, FRISO1 + 0.17, COR1)
    for i, partes in enumerate(zip(bajo, alto, strict=True)):
        nuevo(f"CO-{i + 1}", "Cornisa", "IfcBeam", partes)

    h, canto = MEDIO_FRONTON, 0.40
    pie = h - canto / PENDIENTE
    for codigo, x_borde, x_timpano in (("O", -21.35, -20.35), ("E", 20.35, 19.95)):
        for lado, s in (("1", -1), ("2", 1)):
            cornisa = [(s * h, COR1), (0, CUMBRE), (0, CUMBRE - canto), (s * pie, COR1)]
            nuevo(
                f"FC-{codigo}{lado}",
                "Cornisa de frontón",
                "IfcBeam",
                [_yz(x_borde, 1.0, cornisa)],
            )
        timpano = [(-pie, COR1), (pie, COR1), (0, CUMBRE - canto)]
        nuevo(f"TI-{codigo}", "Tímpano", "IfcWall", [_yz(x_timpano, 0.4, timpano, SOMBRA)])

    for lado, s in (("1", -1), ("2", 1)):
        faldon = [
            (s * h, COR1 - 0.02),
            (0, CUMBRE - 0.02),
            (0, CUMBRE - 0.27),
            (s * h, COR1 - 0.27),
        ]
        nuevo(f"TE-{lado}", "Faldón", "IfcRoof", [_yz(-4.0, 24.35, faldon)])
    nuevo(
        "CU-1",
        "Cumbrera",
        "IfcBeam",
        [_caja(-20.35, -4.0, -0.15, 0.15, CUMBRE - 0.32, CUMBRE - 0.02)],
    )
    pie = h - 0.25 / PENDIENTE
    n = 0
    for x in (-20.0, -16.0, -12.0, -8.0, -4.0):
        for s in (-1, 1):
            par = [(s * h, COR1), (0, CUMBRE - 0.30), (0, CUMBRE - 0.55), (s * pie, COR1)]
            n += 1
            nuevo(f"PA-{n:02d}", "Par de cubierta", "IfcMember", [_yz(x - 0.25, 0.25, par)])

    # acroteras del frontón este y antefijas de los dos aleros
    for i, (y, z, alto) in enumerate(
        ((0.0, CUMBRE - 0.06, 1.5), (-h + 0.55, COR1 + 0.02, 0.9), (h - 0.55, COR1 + 0.02, 0.9))
    ):
        nuevo(f"AT-{i + 1}", "Acrótera", "IfcMember", [palmeta(20.95, y, z, alto)])
    n = 0
    for s in (-1, 1):
        for k in range(21):
            n += 1
            x, y = -20.0 + 2.0 * k, s * (h - 0.17)
            perfil = ((-0.175, 0), (0.175, 0), (0.175, 0.30), (0, 0.50), (-0.175, 0.30))
            contorno = tuple((x + dx, y - 0.06, COR1 + dz) for dx, dz in perfil)
            placa = Prisma(contorno, (0.0, 1.0, 0.0), 0.12, PIEDRA)
            nuevo(f"AF-{n:02d}", "Antefija", "IfcMember", [placa])

    # cella de 28 x 12 con el vano en +X
    for codigo, partes in (
        ("MU-1", [_caja(-14, 14, -6, -5.2, PISO, ARQ1, SOMBRA)]),
        ("MU-2", [_caja(-14, 14, 5.2, 6, PISO, ARQ1, SOMBRA)]),
        ("MU-3", [_caja(-14, -13.2, -5.2, 5.2, PISO, ARQ1, SOMBRA)]),
        (
            "MU-4",
            [
                _caja(13.2, 14, -5.2, -1.6, PISO, ARQ1, SOMBRA),
                _caja(13.2, 14, 1.6, 5.2, PISO, ARQ1, SOMBRA),
                _caja(13.2, 14, -1.6, 1.6, PISO + 6.5, ARQ1, SOMBRA),
            ],
        ),
    ):
        nuevo(codigo, "Muro de la cella", "IfcWall", partes)
    return lista


# --- nube y modelo ---


def nube_templo(puntos: int = PUNTOS, semilla: int = SEMILLA) -> np.ndarray:
    return nube(puntos, semilla, elementos(), SUELO_M, SUELO, RUIDO_M)


def escribir(destino: Path) -> list[Path]:
    destino.mkdir(parents=True, exist_ok=True)
    rutas = [destino / NUBE, destino / MODELO]
    hay = [r for r in rutas if r.exists()]
    if hay:
        raise FileExistsError(f"Ya existe y no se sobrescribe: {hay[0]}")
    escribir_nube(rutas[0], nube_templo())
    escribir_ifc(rutas[1], elementos(), "Templo FX sintético")
    return rutas


# --- fondo web ---


def camara(grados: float) -> np.ndarray:
    a = math.radians(grados)
    giro = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    return MIRA + giro @ (CAMARA - MIRA)


def _triangulos(parte) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """[(vértices 3x3, tono por vértice, normal exterior)] de una caja, un cilindro o un prisma."""
    salida = []

    def cara(vertices, tonos, normal):
        for i in range(1, len(vertices) - 1):
            ids = [0, i, i + 1]
            salida.append((np.array(vertices)[ids], np.array(tonos)[ids], np.array(normal, float)))

    if isinstance(parte, Caja):
        c, t = np.array(parte.centro), np.array(parte.tam) / 2
        for eje in range(3):
            a, b = (eje + 1) % 3, (eje + 2) % 3
            for signo in (-1.0, 1.0):
                normal = np.zeros(3)
                normal[eje] = signo
                v = []
                for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    p = c.copy()
                    p[eje] += signo * t[eje]
                    p[a] += sa * t[a]
                    p[b] += sb * t[b]
                    v.append(p)
                cara(v, [1.0] * 4, normal)
    elif isinstance(parte, Cilindro):
        a, b = np.array(parte.a), np.array(parte.b)
        eje = (b - a) / np.linalg.norm(b - a)
        u, w = _base(eje)
        angulos = [2 * math.pi * i / 24 for i in range(24)]
        d = [math.cos(t) * u + math.sin(t) * w for t in angulos]
        for i in range(24):
            j = (i + 1) % 24
            v = [a + parte.r * d[i], a + parte.r * d[j], b + parte.r * d[j], b + parte.r * d[i]]
            cara(v, [1.0] * 4, d[i] + d[j])
        cara([a + parte.r * x for x in d], [0.9] * 24, -eje)
        cara([b + parte.r * x for x in d], [1.0] * 24, eje)
    else:
        origen, u, w, q = plano(parte)
        eje = np.array(parte.eje)
        base = origen + q[:, :1] * u + q[:, 1:] * w
        arriba = base + eje * (parte.largo + (0.0 if parte.tapas else 0.04))
        n = len(base)
        estriado = not parte.tapas
        for i in range(n):
            j = (i + 1) % n
            ti, tj = (
                ((1.0, 0.82, 0.66, 0.82)[i % 4], (1.0, 0.82, 0.66, 0.82)[j % 4])
                if estriado
                else (1.0, 1.0)
            )
            junta = 0.93 if estriado else 1.0  # el pie de cada tambor se oscurece
            cara(
                [base[i], base[j], arriba[j], arriba[i]],
                [ti * junta, tj * junta, tj, ti],
                np.cross(base[j] - base[i], eje),
            )
        if parte.tapas:
            cara(list(base), [1.0] * n, -eje)
            cara(list(arriba), [1.0] * n, eje)
    return salida


def _malla(partes, desplazamientos) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Triángulos de `partes` que miran a la cámara en algún giro y desde alguna posición."""
    vertices, tonos, clases = [], [], []
    ojos = np.array([camara(g) for g in (-10.0, -5.0, 0.0, 5.0)])
    for parte in partes:
        for v, t, normal in _triangulos(parte):
            centros = v.mean(axis=0) + desplazamientos
            if not np.any((ojos[:, None, :] - centros[None, :, :]) @ normal > 0):
                continue
            if np.dot(np.cross(v[1] - v[0], v[2] - v[0]), normal) < 0:
                v, t = v[[0, 2, 1]], t[[0, 2, 1]]
            vertices.append(v)
            tonos.append(t)
            clases.append([CLASES[parte.color]] * 3)
    return np.concatenate(vertices), np.concatenate(tonos), np.concatenate(clases)


def _registros(pos: np.ndarray, tono: np.ndarray, clase: np.ndarray) -> bytes:
    lo, hi = CAJA_WEB
    a = np.zeros(len(pos), dtype=[("p", "<u2", 3), ("t", "u1"), ("c", "u1")])
    a["p"] = np.round(np.clip((pos - lo) / (hi - lo), 0, 1) * 65535)
    a["t"] = np.round(np.clip(tono, 0, 1) * 255)
    a["c"] = clase
    return a.tobytes()


def web() -> bytes:
    lista = elementos()
    lugares = posiciones()
    columnas = np.array([(x, y, 0.0) for x, y in lugares])
    resto = [p for e in lista if e.clase != "IfcColumn" for p in e.partes]
    malla_resto = _malla(resto, np.zeros((1, 3)))
    malla_columna = _malla(columna(0.0, 0.0), columnas)
    lo, hi = CAJA_WEB
    cabecera = struct.pack(
        "<4sIIII6f",
        b"STF1",
        0,
        len(malla_resto[0]),
        len(malla_columna[0]),
        len(lugares),
        *lo,
        *hi,
    )
    return b"".join(
        [
            cabecera.ljust(48, b"\0"),
            _registros(*malla_resto),
            _registros(*malla_columna),
            columnas.astype("<f4").tobytes(),
        ]
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Templo sintético (FIXTURE): nube, modelo y fondo web.")
    p.add_argument("--salida", type=Path, help="carpeta fuera del repo para LAZ e IFC")
    p.add_argument(
        "--web", type=Path, nargs="?", const=WEB, help="templo.bin (por defecto, static)"
    )
    args = p.parse_args(argv)
    if not args.salida and not args.web:
        p.error("falta --salida o --web")
    try:
        if args.salida:
            for ruta in escribir(carpeta_de_salida(args.salida)):
                print(f"FIXTURE: {ruta}")
        if args.web:
            datos = web()
            args.web.write_bytes(datos)
            print(f"FIXTURE: {args.web} ({len(datos)} bytes)")
    except (ValueError, FileExistsError) as e:
        print(f"gen-templo-fx: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
