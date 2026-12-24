"""Genera la escena decorativa del ingreso (encargo 31, T4; B1 de D2).

Porta `escena()` de `docs/ux/maqueta_D2_2026-12-22.html`: fórmula fija, sin datos de proyecto. La salida es
determinista y se versiona en `server/core/templates/core/_escena_ingreso.html`; `server/tests/ui` compara ambos.
El SVG no lleva colores ni estilos en línea: todo sale de las clases `.escena` de `gestion.css`.

Uso: `python scripts/gen_escena_ingreso.py` (reescribe la plantilla).
"""

from __future__ import annotations

import math
from pathlib import Path

SALIDA = (
    Path(__file__).resolve().parents[1]
    / "server"
    / "core"
    / "templates"
    / "core"
    / "_escena_ingreso.html"
)

ALTURA_Z = 3.2


def _h(x: float, y: float) -> float:
    return (
        2.1 * math.exp(-((x - 3.5) ** 2 + (y - 5) ** 2) / 8)
        + 1.7 * math.exp(-((x - 13) ** 2 + (y - 5) ** 2) / 12)
        + 0.22 * math.sin(x * 0.9)
        + 0.2 * math.cos(y * 0.8)
    )


def _s(x: float, y: float, z: float) -> tuple[float, float]:
    """Proyección isométrica a píxeles de la escena (912×800)."""
    return 456 + (x - y) * 26, 176 + (x + y) * 15 - z * 30


def _t(x: float, y: float) -> tuple[float, float]:
    return _s(x, y, _h(x, y))


def _linea(puntos: list[tuple[float, float]]) -> str:
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in puntos)


def _rango(a: float, b: float, paso: float = 1) -> list[float]:
    return [a + i * paso for i in range(round((b - a) / paso) + 1)]


def _nube() -> str:
    trazos = []
    for b in range(7):
        puntos = []
        for x in (b, b + 0.5):
            for y in _rango(0, 16, 0.5):
                k = x * 7.3 + y * 3.1
                px, py = _t(x + 0.16 * math.sin(k), y + 0.16 * math.cos(k * 1.7))
                puntos.append(f"M{px:.1f} {py:.1f}h0")
        trazos.append(f'<path class="ap d{b * 7:03d}" d="{"".join(puntos)}"/>')
    return "".join(trazos)


def generar() -> str:
    malla = "".join(_linea([_t(x, y) for x in _rango(7, 16)]) for y in _rango(0, 16))
    malla += "".join(_linea([_t(x, y) for y in _rango(0, 16)]) for x in _rango(7, 16))
    z = ALTURA_Z
    tubo = _linea([_s(7, 1, z), _s(7, 9, z), _s(12, 9, z), _s(12, 15, z), _s(12, 15, 1)])
    soportes = "".join(
        _linea([_s(x, y, z), _t(x, y)])
        for x, y in ((7, 2), (7, 4), (7, 6), (7, 8), (9, 9), (11, 9), (12, 11), (12, 13))
    )
    bridas = "".join(
        _linea([_s(x, y, z - 0.32), _s(x, y, z + 0.32)]) for x, y in ((7, 5), (9.5, 9), (12, 12))
    )
    return (
        '<svg class="escena__dibujo" viewBox="0 0 912 800" aria-hidden="true" focusable="false">\n'
        f'<g class="nube">{_nube()}</g>\n'
        f'<path class="malla ap d040" d="{malla}"/>\n'
        f'<path class="soporte ap d100" d="{soportes}"/>\n'
        f'<path class="tubo tz" pathLength="1" d="{tubo}"/>\n'
        f'<path class="tubo-interior tz" pathLength="1" d="{tubo}"/>\n'
        f'<path class="brida ap d140" d="{bridas}"/>\n'
        '<g class="ejes"><path d="M70 690V640M70 690l43 25M70 690l43-25"/></g>\n'
        '<g class="ejes-rotulo"><text x="62" y="632">EL</text><text x="118" y="721">E</text>'
        '<text x="118" y="667">N</text></g>\n'
        "</svg>\n"
    )


def main() -> None:
    SALIDA.write_bytes(generar().encode("utf-8"))
    print(f"escena: {SALIDA} ({len(generar().encode('utf-8'))} bytes)")


if __name__ == "__main__":
    main()
