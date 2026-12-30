"""Genera el patio sintético (FIXTURE) de la demostración de SOFOS Viewer: una nube LAZ y dos modelos IFC.

Uso (entorno `geo`, necesita PDAL e IfcOpenShell):
    python scripts/gen_patio_fx.py --salida <carpeta fuera del repo>

Una sola lista de cajas y cilindros produce la nube (`fx_patio_1000000.laz`, puntos sobre sus superficies) y
los modelos (`fx_estanques.ifc`, `fx_rack.ifc`), así ambos coinciden. Misma semilla, mismos puntos. Se niega a
escribir dentro de un repositorio y nunca sobrescribe.

Todas las medidas y colores son FIXTURE: copiados de la maqueta de pantallas
(`viewer_pantallas_v1/src/geom.js`, fuera del repositorio), sin relación con ninguna planta ni levantamiento.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from gen_nubes_fx import CAMPOS, PASO_M, carpeta_de_salida

SEMILLA = 20261230  # FIXTURE
PUNTOS = 1_000_000  # FIXTURE
RUIDO_M = 0.004  # FIXTURE
NUBE = f"fx_patio_{PUNTOS}.laz"
MODELOS = {"estanques": "fx_estanques.ifc", "rack": "fx_rack.ifc"}

# FIXTURE: colores de la maqueta
GRIS_ESTANQUE, AZUL_TUBO, GRIS_ESTRUCTURA = "#b7bfc8", "#7d97b0", "#848d97"
GRIS_PLATAFORMA, AZUL_BOMBA = "#9ea7b1", "#5f7f9f"
OSCURO, GALVANIZADO, AMARILLO, ROJO_L203 = "#354c62", "#a6b9c7", "#b4bcc5", "#D44959"
SUELO, BASE, TAPA, BASE_BOMBA, MOTOR, VOLANTE = (
    "#6d767f",
    "#77828d",
    "#c9d0d7",
    "#6b7682",
    "#46688c",
    "#8b98a6",
)
SUELO_M = (21.0, 13.0, -0.07)  # FIXTURE: ancho (X), largo (Y) y cota del piso de la nube
LUZ = np.array([7.0, -6.0, 13.0]) / math.sqrt(7**2 + 6**2 + 13**2)  # FIXTURE: para la intensidad


@dataclass(frozen=True)
class Caja:
    """Alineada a los ejes: centro y tamaños (X, Y, Z) en metros."""

    centro: tuple[float, float, float]
    tam: tuple[float, float, float]
    color: str


@dataclass(frozen=True)
class Cilindro:
    """Entre los centros de sus tapas, en metros."""

    a: tuple[float, float, float]
    b: tuple[float, float, float]
    r: float
    color: str


@dataclass(frozen=True)
class Prisma:
    """Polígono plano (vértices de la base, en metros) extruido `largo` metros según `eje` (unitario).

    Con `tapas=False` las bases no se muestrean (juntas entre tambores).
    """

    poligono: tuple[tuple[float, float, float], ...]
    eje: tuple[float, float, float]
    largo: float
    color: str
    tapas: bool = True


def plano(prisma: Prisma) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """(origen, u, v, contorno 2D antihorario) del polígono en el plano perpendicular al eje."""
    p = np.array(prisma.poligono, dtype=np.float64)
    u, v = _base(np.array(prisma.eje, dtype=np.float64))
    origen = p[0]
    q = np.column_stack([(p - origen) @ u, (p - origen) @ v])
    s = np.roll(q, -1, axis=0)
    if np.sum(q[:, 0] * s[:, 1] - s[:, 0] * q[:, 1]) < 0:
        q = q[::-1]
    return origen, u, v, q


def _superficies_prisma(parte: Prisma) -> list[tuple[float, object]]:
    origen, u, v, q = plano(parte)
    eje = np.array(parte.eje, dtype=np.float64)
    vertices = origen + q[:, :1] * u + q[:, 1:] * v
    lados = np.roll(vertices, -1, axis=0) - vertices
    largos = np.linalg.norm(lados, axis=1)
    normales = np.cross(lados, eje)
    normales /= np.linalg.norm(normales, axis=1)[:, None]

    def manto(g, n):
        i = g.choice(len(vertices), n, p=largos / largos.sum())
        t = g.uniform(0, 1, n)[:, None]
        return vertices[i] + lados[i] * t + eje * g.uniform(0, parte.largo, n)[:, None], normales[i]

    caras = [(float(largos.sum() * parte.largo), manto)]
    if parte.tapas:
        # abanico desde el primer vértice: solo para polígonos convexos, los únicos con tapas
        a, b = q[1:-1] - q[0], q[2:] - q[0]
        areas = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / 2

        def tapa(g, n, desplazamiento, signo):
            i = g.choice(len(areas), n, p=areas / areas.sum())
            r, s = np.sqrt(g.uniform(0, 1, n))[:, None], g.uniform(0, 1, n)[:, None]
            p = vertices[0] * (1 - r) + vertices[i + 1] * r * (1 - s) + vertices[i + 2] * r * s
            return p + eje * desplazamiento, np.tile(signo * eje, (n, 1))

        caras.append((float(areas.sum()), lambda g, n: tapa(g, n, 0.0, -1.0)))
        caras.append((float(areas.sum()), lambda g, n: tapa(g, n, parte.largo, 1.0)))
    return caras


@dataclass
class Elemento:
    modelo: str
    codigo: str
    nombre: str
    clase: str
    partes: list = field(default_factory=list)


def _z(x: float, y: float, z: float) -> tuple[float, float, float]:
    """La maqueta usa Y arriba; aquí Z arriba: (x, y, z) -> (x, -z, y)."""
    return (float(x), float(-z), float(y))


def _caja(x, y, z, ancho, alto, fondo, color) -> Caja:
    return Caja(_z(x, y, z), (float(ancho), float(fondo), float(alto)), color)


def _tubo(a, b, r, color) -> Cilindro:
    return Cilindro(_z(*a), _z(*b), float(r), color)


def _vertical(x, y, z, r, alto, color) -> Cilindro:
    return _tubo((x, y - alto / 2, z), (x, y + alto / 2, z), r, color)


def elementos() -> list[Elemento]:
    """La planta FIXTURE: estanques con sus bombas, rack de tuberías y escalera."""
    lista: list[Elemento] = []

    def nuevo(modelo, codigo, nombre, clase) -> list:
        e = Elemento(modelo, codigo, nombre, clase)
        lista.append(e)
        return e.partes

    for i, x in enumerate((-5.0, 0.0, 5.0)):
        n = 101 + i
        p = nuevo("estanques", f"TK-{n}", f"Estanque {n}", "IfcTank")
        p.append(_caja(x, 0.1, -1.8, 4.35, 0.22, 4.35, BASE))
        p.append(_vertical(x, 2.86, -1.8, 1.88, 5.28, GRIS_ESTANQUE))
        # tapa cónica de la maqueta, como tres discos decrecientes
        for k, r in enumerate((1.66, 1.2, 0.74)):
            p.append(_vertical(x, 5.59 + k * 0.19, -1.8, r, 0.19, TAPA))
        p.append(_vertical(x, 6.14, -1.8, 0.44, 0.19, OSCURO))
        for y in (0.3, 0.46, 1.8, 3.1, 4.4, 5.47):
            p.append(_vertical(x, y, -1.8, 1.91, 0.055, OSCURO))
        p.append(_vertical(x, 4.78, -1.8, 1.89, 0.28, AZUL_BOMBA))

        p = nuevo("estanques", f"PL-0{i + 1}", f"Plataforma y escala TK-{n}", "IfcRailing")

        def borde(t, alto, x=x):
            return (x + 1.88 * math.cos(t), alto, -1.8 + 1.88 * math.sin(t))

        for j in range(18):
            t = j * math.pi / 9
            p.append(_tubo(borde(t, 5.48), borde(t, 6.4), 0.023, GRIS_PLATAFORMA))
            for alto in (6.0, 6.4):
                fin = borde(t + math.pi / 9, alto)
                p.append(_tubo(borde(t, alto), fin, 0.024, GRIS_PLATAFORMA))
        for o in (-0.21, 0.21):
            lado = x - 0.66 + o
            p.append(_tubo((lado, 0.4, 0.18), (lado, 6.4, 0.18), 0.034, GRIS_PLATAFORMA))
        for j in range(21):
            p.append(_caja(x - 0.66, 0.45 + j * 0.28, 0.18, 0.49, 0.035, 0.055, GRIS_PLATAFORMA))

        p = nuevo("estanques", f"L-{n}", f"Línea de descarga TK-{n}", "IfcPipeSegment")
        s = x + 0.5
        for a, b in (
            ((s, 0.87, -0.15), (s, 0.87, 4.3)),
            ((s, 0.87, 4.3), (s, 2.85, 4.3)),
            ((s, 2.85, 4.3), (s, 2.85, 3.4)),
        ):
            p.append(_tubo(a, b, 0.17, AZUL_TUBO))
        for z in (0.6, 1.4, 1.55, 2.5, 3.75):
            p.append(_tubo((s, 0.87, z), (s, 0.87, z + 0.08), 0.25, OSCURO))
        for y in (1.32, 1.45, 2.5):
            p.append(_vertical(s, y, 4.3, 0.245, 0.07, GALVANIZADO))
        p.append(_tubo((s, 1.92, 4.3), (s, 1.92, 4.78), 0.055, GALVANIZADO))
        p.append(_tubo((s, 1.92, 4.77), (s, 1.92, 4.83), 0.27, VOLANTE))

        p = nuevo("estanques", f"P-{n}", f"Bomba {n}", "IfcPump")
        p.append(_caja(x - 0.28, 0.22, 3.0, 2.55, 0.43, 1.24, BASE_BOMBA))
        p.append(_caja(x - 0.28, 0.49, 3.0, 2.35, 0.13, 1.0, OSCURO))
        p.append(_tubo((x - 1.28, 0.9, 3.0), (x + 0.28, 0.9, 3.0), 0.38, AZUL_BOMBA))
        for j in range(12):
            a, b = x - 1.18 + j * 0.09, x - 1.15 + j * 0.09
            p.append(_tubo((a, 0.9, 3.0), (b, 0.9, 3.0), 0.415, MOTOR))
        p.append(_vertical(x + 0.5, 0.9, 3.0, 0.38, 0.77, AZUL_BOMBA))

    columnas = nuevo("rack", "ST-01", "Columnas del soporte de tuberías", "IfcColumn")
    vigas = nuevo("rack", "ST-02", "Vigas y diagonales del soporte", "IfcBeam")
    for x in range(-8, 9, 4):
        for z in (1.25, 3.6):
            columnas.append(_caja(x, 2.06, z, 0.15, 4.12, 0.18, GRIS_ESTRUCTURA))
            columnas.append(_caja(x, 0.14, z, 0.52, 0.28, 0.52, GALVANIZADO))
            if x < 8 and z == 1.25:
                vigas.append(_tubo((x, 0.3, z), (x + 4, 3.85, z), 0.064, GRIS_ESTRUCTURA))
        for y in (2.6, 3.91):
            vigas.append(_caja(x, y, 2.43, 0.19, 0.18, 2.67, GRIS_ESTRUCTURA))
    for z in (1.25, 3.6):
        vigas.append(_caja(0, 3.88, z, 16.4, 0.24, 0.16, GRIS_ESTRUCTURA))
    vigas.append(_caja(0, 4.05, 2.43, 16.32, 0.08, 2.52, GALVANIZADO))

    for j in range(4):
        z = 1.65 + j * 0.59
        n = 201 + j
        color = ROJO_L203 if n == 203 else ("#6c90b4" if j % 2 else AZUL_TUBO)
        p = nuevo("rack", f"L-{n}", f"Línea de rack {n}", "IfcPipeSegment")
        p.append(_tubo((-8.5, 2.88, z), (8.5, 2.88, z), 0.165, color))
        for x in range(-8, 9, 2):
            p.append(_tubo((x, 2.88, z), (x + 0.1, 2.88, z), 0.209, OSCURO))

    p = nuevo("rack", "PL-04", "Baranda del soporte", "IfcRailing")
    for z in (1.21, 3.65):
        for x in range(-8, 9):
            p.append(_caja(x, 4.57, z, 0.042, 1.0, 0.042, GRIS_PLATAFORMA))
        for y in (4.14, 4.64, 5.08):
            p.append(_caja(0, y, z, 16.18, 0.048, 0.048, GRIS_PLATAFORMA))

    p = nuevo("rack", "PL-05", "Escalera de acceso", "IfcStair")
    for j in range(17):
        p.append(_caja(8.65, 0.24 * j, 5.24 - 0.24 * j, 1.0, 0.09, 0.28, GALVANIZADO))
        if j % 4 == 0:
            for x in (8.21, 9.09):
                p.append(
                    _caja(x, 0.24 * j + 0.48, 5.24 - 0.24 * j, 0.04, 1.0, 0.04, GRIS_PLATAFORMA)
                )
    for x in (8.21, 9.09):
        p.append(_tubo((x, 1.0, 5.24), (x, 4.84, 1.4), 0.035, AMARILLO))
    return lista


# --- nube ---


def _rgb(color: str) -> np.ndarray:
    return np.array([int(color[i : i + 2], 16) for i in (1, 3, 5)], dtype=np.float64)


def _base(eje: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Dos unitarios perpendiculares a `eje` (unitario)."""
    otro = np.array([0.0, 0.0, 1.0]) if abs(eje[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = np.cross(eje, otro)
    u /= np.linalg.norm(u)
    return u, np.cross(eje, u)


def _superficies(parte) -> list[tuple[float, object]]:
    """[(área m², muestreo(g, n) -> (puntos, normales))] de las caras de una caja, cilindro o prisma."""
    if isinstance(parte, Prisma):
        return _superficies_prisma(parte)
    if isinstance(parte, Caja):
        c, t = np.array(parte.centro), np.array(parte.tam)
        caras = []
        for eje in range(3):
            a, b = (eje + 1) % 3, (eje + 2) % 3
            for signo in (-1.0, 1.0):

                def cara(g, n, eje=eje, a=a, b=b, signo=signo):
                    p = np.tile(c, (n, 1))
                    p[:, eje] += signo * t[eje] / 2
                    p[:, a] += g.uniform(-t[a] / 2, t[a] / 2, n)
                    p[:, b] += g.uniform(-t[b] / 2, t[b] / 2, n)
                    normal = np.zeros((n, 3))
                    normal[:, eje] = signo
                    return p, normal

                caras.append((float(t[a] * t[b]), cara))
        return caras
    a, b = np.array(parte.a), np.array(parte.b)
    largo = float(np.linalg.norm(b - a))
    eje = (b - a) / largo
    u, v = _base(eje)

    def radial(g, n):
        t = g.uniform(0, 2 * math.pi, n)[:, None]
        return np.cos(t) * u + np.sin(t) * v

    def manto(g, n):
        d = radial(g, n)
        return a + eje * g.uniform(0, largo, n)[:, None] + parte.r * d, d

    def tapa(g, n, centro, signo):
        d = radial(g, n)
        p = centro + d * parte.r * np.sqrt(g.uniform(0, 1, n))[:, None]
        return p, np.tile(signo * eje, (n, 1))

    disco = math.pi * parte.r**2
    return [
        (2 * math.pi * parte.r * largo, manto),
        (disco, lambda g, n: tapa(g, n, a, -1.0)),
        (disco, lambda g, n: tapa(g, n, b, 1.0)),
    ]


def nube(
    puntos: int = PUNTOS,
    semilla: int = SEMILLA,
    lista: list[Elemento] | None = None,
    suelo: tuple[float, float, float] = SUELO_M,
    color_suelo: str = SUELO,
    ruido: float = RUIDO_M,
) -> np.ndarray:
    """Exactamente `puntos` puntos repartidos por área sobre `lista` (por defecto, el patio) y el piso."""
    ancho, fondo, cota = suelo

    def piso(g, n):
        p = np.column_stack(
            [g.uniform(-ancho / 2, ancho / 2, n), g.uniform(-fondo / 2, fondo / 2, n)]
        )
        normal = np.tile([0.0, 0.0, 1.0], (n, 1))
        return np.column_stack([p, np.full(n, cota)]), normal

    caras = [(ancho * fondo, piso, color_suelo)]
    caras += [
        (area, muestrear, parte.color)
        for e in (elementos() if lista is None else lista)
        for parte in e.partes
        for area, muestrear in _superficies(parte)
    ]
    areas = np.array([c[0] for c in caras])
    # reparto entero y exacto: cada cara recibe la diferencia de los acumulados redondeados
    cortes = np.round(np.cumsum(areas) / areas.sum() * puntos).astype(np.int64)
    cuantos = np.diff(cortes, prepend=0)

    g = np.random.default_rng(semilla)
    a = np.zeros(puntos, dtype=CAMPOS)
    i = 0
    for (_, muestrear, color), n in zip(caras, cuantos.tolist(), strict=True):
        if not n:
            continue
        p, normal = muestrear(g, n)
        p = p + g.normal(0, ruido, p.shape)
        tramo = slice(i, i + n)
        a["X"][tramo], a["Y"][tramo], a["Z"][tramo] = p[:, 0], p[:, 1], p[:, 2]
        difusa = np.clip(normal @ LUZ, 0, 1)
        a["Intensity"][tramo] = ((0.30 + 0.55 * difusa + 0.15 * g.random(n)) * 60_000).astype("u2")
        tono = np.clip(_rgb(color) * g.uniform(0.92, 1.0, n)[:, None], 0, 255)
        for k, canal in enumerate(("Red", "Green", "Blue")):
            a[canal][tramo] = (tono[:, k] * 257).astype("u2")
        i += n
    return a


def escribir_nube(ruta: Path, datos: np.ndarray) -> None:
    import pdal

    escritor = {
        "type": "writers.las",
        "filename": str(ruta),
        "compression": "laszip",
        "minor_version": 4,
        "dataformat_id": 7,
        "system_id": "FIXTURE",
        "software_id": "gen_patio_fx FIXTURE",
        "creation_year": 2026,
        "creation_doy": 1,
    }
    for eje in "xyz":
        escritor[f"scale_{eje}"] = PASO_M
        escritor[f"offset_{eje}"] = 0.0
    pdal.Pipeline(json.dumps([escritor]), arrays=[datos]).execute()


# --- modelos ---


def escribir_ifc(ruta: Path, lista: list[Elemento], proyecto: str = "Patio FX sintético") -> None:
    """Un IFC4 mínimo: cada elemento con su nombre y sus partes extruidas, cada una con su color."""
    import ifcopenshell
    import ifcopenshell.guid

    f = ifcopenshell.file(schema="IFC4")
    e = f.create_entity

    def punto(xyz):
        return e("IfcCartesianPoint", Coordinates=[float(v) for v in xyz])

    def direccion(xyz):
        return e("IfcDirection", DirectionRatios=[float(v) for v in xyz])

    origen = e("IfcAxis2Placement3D", Location=punto((0, 0, 0)))
    contexto = e(
        "IfcGeometricRepresentationContext",
        ContextType="Model",
        CoordinateSpaceDimension=3,
        WorldCoordinateSystem=origen,
        Precision=1e-5,
    )
    metro = e("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE")
    e(
        "IfcProject",
        GlobalId=ifcopenshell.guid.new(),
        Name=proyecto,
        UnitsInContext=e("IfcUnitAssignment", Units=[metro]),
        RepresentationContexts=[contexto],
    )

    estilos: dict = {}

    def estilo(color: str):
        if color not in estilos:
            r, v, a = (_rgb(color) / 255).tolist()
            tono = e("IfcColourRgb", Red=r, Green=v, Blue=a)
            superficie = e("IfcSurfaceStyleShading", SurfaceColour=tono)
            estilos[color] = e("IfcSurfaceStyle", Side="BOTH", Styles=[superficie])
        return estilos[color]

    def solido(parte):
        if isinstance(parte, Prisma):
            origen_p, u, _, q = plano(parte)
            vertices = [e("IfcCartesianPoint", Coordinates=[float(x), float(y)]) for x, y in q]
            curva = e("IfcPolyline", Points=[*vertices, vertices[0]])
            perfil = e("IfcArbitraryClosedProfileDef", ProfileType="AREA", OuterCurve=curva)
            posicion = e(
                "IfcAxis2Placement3D",
                Location=punto(origen_p),
                Axis=direccion(parte.eje),
                RefDirection=direccion(u),
            )
            alto = parte.largo
        elif isinstance(parte, Caja):
            x, y, z = parte.centro
            dx, dy, dz = parte.tam
            perfil = e("IfcRectangleProfileDef", ProfileType="AREA", XDim=dx, YDim=dy)
            posicion = e("IfcAxis2Placement3D", Location=punto((x, y, z - dz / 2)))
            alto = dz
        else:
            a, b = np.array(parte.a), np.array(parte.b)
            alto = float(np.linalg.norm(b - a))
            eje = (b - a) / alto
            perfil = e("IfcCircleProfileDef", ProfileType="AREA", Radius=parte.r)
            posicion = e(
                "IfcAxis2Placement3D",
                Location=punto(a),
                Axis=direccion(eje),
                RefDirection=direccion(_base(eje)[0]),
            )
        cuerpo = e(
            "IfcExtrudedAreaSolid",
            SweptArea=perfil,
            Position=posicion,
            ExtrudedDirection=direccion((0, 0, 1)),
            Depth=float(alto),
        )
        e("IfcStyledItem", Item=cuerpo, Styles=[estilo(parte.color)])
        return cuerpo

    for el in lista:
        forma = e(
            "IfcShapeRepresentation",
            ContextOfItems=contexto,
            RepresentationIdentifier="Body",
            RepresentationType="SweptSolid",
            Items=[solido(p) for p in el.partes],
        )
        e(
            el.clase,
            GlobalId=ifcopenshell.guid.new(),
            Name=f"{el.codigo} · {el.nombre}",
            ObjectPlacement=e("IfcLocalPlacement", RelativePlacement=origen),
            Representation=e("IfcProductDefinitionShape", Representations=[forma]),
        )
    f.write(str(ruta))


def escribir(destino: Path) -> list[Path]:
    destino.mkdir(parents=True, exist_ok=True)
    rutas = [destino / NUBE, *(destino / n for n in MODELOS.values())]
    hay = [r for r in rutas if r.exists()]
    if hay:
        raise FileExistsError(f"Ya existe y no se sobrescribe: {hay[0]}")
    escribir_nube(rutas[0], nube())
    for modelo, nombre in MODELOS.items():
        escribir_ifc(destino / nombre, [e for e in elementos() if e.modelo == modelo])
    return rutas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Patio sintético (FIXTURE): nube LAZ y modelos IFC.")
    p.add_argument("--salida", type=Path, required=True, help="carpeta fuera del repo")
    args = p.parse_args(argv)
    try:
        for ruta in escribir(carpeta_de_salida(args.salida)):
            print(f"FIXTURE: {ruta}")
    except (ValueError, FileExistsError) as e:
        print(f"gen-patio-fx: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
