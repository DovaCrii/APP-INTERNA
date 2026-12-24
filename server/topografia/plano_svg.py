"""Plano de control en SVG para Inicio (encargo 31, T6). Solo geometría de presentación: no calcula ni ajusta.

Entra lo que ya entrega `presentacion.puntos_control` (E/N de destino en metros y residuos en mm); sale un
diccionario en coordenadas de pantalla para `topografia/_plano_control.html`. Sin coordenadas, `None`.
Las medidas en píxeles son valores de interfaz (maqueta D2 y E28 T1), no de ingeniería.
"""

from __future__ import annotations

import math
import re

from core import formato

ANCHO, ALTO = 318, 282
IZQ, BASE, DER_VECTOR, DERECHA, ARRIBA = 50, ALTO - 24, 20, ANCHO - 8, 8
MARGEN_X, MARGEN_Y = 96, 48
PASO_MINIMO_PX = 35  # separación mínima de la cuadrícula
LARGO_FLECHA = 24
RUMBOS = ("este", "noreste", "norte", "noroeste", "oeste", "suroeste", "sur", "sureste")
NUMEROS = (
    "cero", "un", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez",
)  # fmt: skip


def _px(v: float) -> str:
    return f"{v:.1f}"


def escala(de: float, dn: float) -> float:
    """Píxeles por metro que caben en ambos ejes; puntos coincidentes (sin extensión) no dividen por cero."""
    posibles = []
    if de > 0:
        posibles.append((DERECHA - IZQ - MARGEN_X) / de)
    if dn > 0:
        posibles.append((BASE - DER_VECTOR - ARRIBA - MARGEN_Y) / dn)
    return min(posibles) if posibles else 1.0


def _paso(z: float) -> float:
    """Menor paso 1-2-5 cuya separación en pantalla llega a `PASO_MINIMO_PX`."""
    minimo = PASO_MINIMO_PX / z
    base = 10.0 ** math.floor(math.log10(minimo))
    return next(m * base for m in (1, 2, 5, 10) if m * base >= minimo)


def rumbo(de: float, dn: float) -> str:
    return RUMBOS[round(math.atan2(dn, de) / (math.pi / 4)) % 8]


def _numero(n: int) -> str:
    return NUMEROS[n] if n < len(NUMEROS) else str(n)


def _consecutivos(ids: list[str]) -> bool:
    """PC-1, PC-2, PC-3: mismo prefijo y número que sube de uno en uno."""
    partes = [re.fullmatch(r"(.*?)(\d+)", i) for i in ids]
    if not all(partes) or len({p[1] for p in partes}) != 1:
        return False
    numeros = [int(p[2]) for p in partes]
    return numeros == list(range(numeros[0], numeros[0] + len(numeros)))


def _lista(ids: list[str]) -> str:
    """«A a C» solo si el rango nombra a todos; si no, cada identificador."""
    if len(ids) > 2 and _consecutivos(ids):
        return f"{ids[0]} a {ids[-1]}"
    return " y ".join([", ".join(ids[:-1]), ids[-1]] if len(ids) > 1 else ids)


def _descripcion(codigo: str, ajuste: list[dict], comprobacion: list[dict]) -> str:
    partes = []
    if ajuste:
        n = len(ajuste)
        partes.append(
            f"{_numero(n)} {'punto' if n == 1 else 'puntos'} de ajuste, "
            f"{_lista([p['id'] for p in ajuste])}"
        )
    for p in comprobacion:
        texto = f"uno de comprobación, {p['id']}"
        if p["residuo"]:
            texto += f", con residuo de {p['residuo']} mm"
            if p["rumbo"]:
                texto += f" hacia el {p['rumbo']}"
        partes.append(texto)
    return f"Plano de {codigo}: {', y '.join(partes)}. Coordenadas en metros."


def _flecha(px: float, py: float, de: float, dn: float) -> str:
    """Flecha de largo fijo (sin escala) en la dirección real del residuo; vacía si el residuo es cero."""
    largo = math.hypot(de, dn)
    if not largo:
        return ""
    ux, uy = de / largo, -dn / largo
    x0, y0 = px + 12 * ux, py + 12 * uy
    x1, y1 = x0 + LARGO_FLECHA * ux, y0 + LARGO_FLECHA * uy
    a, b = [(x1 - 6 * ux + s * 4 * uy, y1 - 6 * uy - s * 4 * ux) for s in (1, -1)]
    return (
        f"M{_px(x0)} {_px(y0)}L{_px(x1)} {_px(y1)}"
        f"M{_px(a[0])} {_px(a[1])}L{_px(x1)} {_px(y1)}L{_px(b[0])} {_px(b[1])}"
    )


def plano(codigo: str, puntos: dict | None) -> dict | None:
    """Geometría del plano; `None` si el control no trae coordenadas (caso A o sin puntos)."""
    if not puntos or puntos["tipo"] != "vinculo":
        return None
    filas = [f for f in puntos["filas"] if f["e"] is not None and f["n"] is not None]
    if not filas:
        return None
    es = [f["e"] for f in filas]
    ns = [f["n"] for f in filas]
    z = escala(max(es) - min(es), max(ns) - min(ns))
    e_medio, n_medio = (min(es) + max(es)) / 2, (min(ns) + max(ns)) / 2
    cx, cy = (IZQ + DERECHA) / 2, (ARRIBA + BASE - DER_VECTOR) / 2

    def x(e: float) -> float:
        return cx + (e - e_medio) * z

    def y(n: float) -> float:
        return cy - (n - n_medio) * z

    paso = _paso(z)
    decimales = max(0, -math.floor(math.log10(paso)))

    def lineas(desde: float, hasta: float):
        for k in range(math.ceil(desde / paso), math.floor(hasta / paso) + 1):
            v = k * paso
            yield v, formato.formato_es_cl(v, decimales, miles=False) if k % 2 == 0 else ""

    verticales = [
        {"x": _px(x(v)), "rotulo": t}
        for v, t in lineas(e_medio + (IZQ - cx) / z, e_medio + (DERECHA - cx) / z)
        if IZQ + 4 < x(v) < DERECHA - 4
    ]
    horizontales = [
        {"y": _px(y(v)), "yt": _px(y(v) + 4), "rotulo": t}
        for v, t in lineas(n_medio - (BASE - cy) / z, n_medio + (cy - ARRIBA) / z)
        if 14 < y(v) < BASE - 4
    ]

    ajuste, comprobacion = [], []
    for f in filas:
        px, py = x(f["e"]), y(f["n"])
        punto = {"id": f["id"], "x": _px(px), "y": _px(py)}
        if f["uso"] == "Comprobación":
            de, dn, d2d = f["de"] or 0, f["dn"] or 0, f["d2d"]
            flecha = _flecha(px, py, de, dn)
            punto |= {
                "residuo": formato.milimetros(d2d) if d2d is not None else "",
                "rumbo": rumbo(de, dn) if flecha else "",
                "flecha": flecha,
                "id_x": _px(px - 48),
                "id_y": _px(py - 9),
                "res_x": _px(px + 14),
                "res_y": _px(py + 17),
            }
            comprobacion.append(punto)
        else:
            punto |= {
                "triangulo": f"M{_px(px)} {_px(py - 6)}l6 11h-12z",
                "id_x": _px(px + 11),
                "id_y": _px(py - 6),
            }
            ajuste.append(punto)

    poligono = "M" + "L".join(f"{p['x']} {p['y']}" for p in ajuste) + "z" if len(ajuste) > 1 else ""
    return {
        "verticales": verticales,
        "horizontales": horizontales,
        "ajuste": ajuste,
        "poligono": poligono,
        "comprobacion": comprobacion,
        "descripcion": _descripcion(codigo, ajuste, comprobacion),
    }
