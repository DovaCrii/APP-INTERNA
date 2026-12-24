"""SVG del servidor para el avance (encargo 30, T8): curva por corte y barra de fechas de una tarea.

Determinista: los mismos datos dan los mismos bytes. Sin colores ni estilos en el SVG: todo va por clases de
`gestion.css`. Las series se distinguen por el trazo y la forma del marcador, no solo por el color.
"""

from __future__ import annotations

from datetime import date

ANCHO, ANCHO_ANGOSTO, ALTO = 560, 320, 206
_X0, _Y0, _Y1 = 52, 22, 172
SERIES = (
    ("programado_pct", "prog", "Programado"),
    ("real_declarado_pct", "decl", "Real declarado"),
    ("real_verificado_pct", "veri", "Verificado"),
)
BARRA_ANCHO, BARRA_ALTO = 200, 18


def _n(v: float) -> str:
    return f"{v:.2f}"


def _x(fecha: date, inicio: date, fin: date, x0: float, x1: float) -> float:
    dias = (fin - inicio).days
    return (x0 + x1) / 2 if dias <= 0 else x0 + (x1 - x0) * (fecha - inicio).days / dias


def _y(pct: float) -> float:
    return _Y1 - (_Y1 - _Y0) * pct / 100


def _marcador(clase: str, x: float, y: float, hueco: bool) -> str:
    c = f"seg-marca seg-marca--{clase}" + (" seg-marca--hueca" if hueco else "")
    if clase == "veri":
        return f'<rect class="{c}" x="{_n(x - 4)}" y="{_n(y - 4)}" width="8" height="8"/>'
    return f'<circle class="{c}" cx="{_n(x)}" cy="{_n(y)}" r="4.5"/>'


def curva_svg(puntos: list[dict], previa: bool = False, ancho: int = ANCHO) -> str:
    """`puntos`: la `curva` de `progress-cut/1`. Con `previa`, el último punto se dibuja hueco.

    Con `ancho` menor que el normal se dibuja la variante para pantallas angostas (cabe sin desplazar).
    """
    if not puntos:
        return ""
    fechas = [date.fromisoformat(p["fecha"]) for p in puntos]
    x1 = ancho - 20
    xs = [_x(f, fechas[0], fechas[-1], _X0, x1) for f in fechas]
    clase_svg = "seg-curva" if ancho == ANCHO else "seg-curva seg-curva--angosta"
    partes = [
        f'<svg class="{clase_svg}" viewBox="0 0 {ancho} {ALTO}" role="img" '
        'aria-label="Curva de avance por corte. Los valores están en la tabla siguiente.">'
    ]
    for v in (0, 50, 100):
        partes.append(f'<path class="seg-grilla" d="M{_X0} {_n(_y(v))}H{x1}"/>')
        partes.append(f'<text x="{_X0 - 8}" y="{_n(_y(v) + 4)}" text-anchor="end">{v} %</text>')
    ultimo = -100.0
    for i, (f, x) in enumerate(zip(fechas, xs, strict=True)):
        es_ultimo = i == len(fechas) - 1
        if not es_ultimo and (x - ultimo < 48 or xs[-1] - x < 64):
            continue  # sin rótulos encimados: la tabla trae todas las fechas
        ancla = "end" if i == len(fechas) - 1 and len(fechas) > 1 else "middle"
        partes.append(f'<text x="{_n(x)}" y="196" text-anchor="{ancla}">{f:%d-%m}</text>')
        ultimo = x
    for campo, clase, _ in SERIES:
        serie = [(i, _y(p[campo])) for i, p in enumerate(puntos) if p.get(campo) is not None]
        if len(serie) > 1:
            linea = " ".join(f"{_n(xs[i])},{_n(y)}" for i, y in serie)
            partes.append(f'<polyline class="seg-serie seg-serie--{clase}" points="{linea}"/>')
        if clase == "prog" and len(serie) > 1:
            continue
        for i, y in serie:
            partes.append(_marcador(clase, xs[i], y, previa and i == len(puntos) - 1))
    partes.append("</svg>")
    return "".join(partes)


def barra_svg(inicio: str, fin: str, desde: str, hasta: str, marcas: tuple = ()) -> str:
    """Barra de fechas de una tarea dentro del rango del cronograma, con las fechas comparadas como líneas."""
    a, b, i, f = (date.fromisoformat(s) for s in (desde, hasta, inicio, fin))
    total = (b - a).days + 1
    ancho = BARRA_ANCHO * ((f - i).days + 1) / total
    partes = [
        f'<svg class="seg-barra" viewBox="0 0 {BARRA_ANCHO} {BARRA_ALTO}" aria-hidden="true" focusable="false">',
        f'<rect class="seg-barra__fondo" x="0" y="0" width="{BARRA_ANCHO}" height="{BARRA_ALTO}"/>',
        f'<rect class="seg-barra__tarea" x="{_n(BARRA_ANCHO * (i - a).days / total)}" y="5" '
        f'width="{_n(ancho)}" height="8"/>',
    ]
    for n, (marca, clase) in enumerate(marcas):
        d = (date.fromisoformat(marca) - a).days + 1
        if 0 <= d <= total:
            x = _n(BARRA_ANCHO * d / total)
            partes.append(
                f'<path class="seg-barra__{clase}" d="M{x} 0V{BARRA_ALTO}" data-m="{n}"/>'
            )
    partes.append("</svg>")
    return "".join(partes)
