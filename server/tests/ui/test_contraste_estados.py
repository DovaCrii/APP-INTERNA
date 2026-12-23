"""Contraste de los fondos por estado (encargo 27), leído de `tokens.css` en tema claro y oscuro. No prueba WCAG global."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
TOKENS = RAIZ / "web-viewer" / "src" / "ui" / "tokens.css"

#: (fondo tintado, -fg propio)
FONDOS = (
    ("error-bg", "error-fg"),
    ("aviso-bg", "aviso-fg"),
    ("ok-bg", "ok-fg"),
    ("info-bg", "info-fg"),
)
#: (objeto no textual, fondo)
NO_TEXTO = (
    ("aviso-fg", "aviso-bg"),  # franja sobre el estado de advertencia
    ("aviso-fg", "surface"),  # franja sobre FIXTURE
    ("border-strong", "surface-2"),  # borde discontinuo de «sin dato»
)


def _bloque(css: str, selector: str) -> dict[str, str]:
    cuerpo = re.search(rf"(?m)^{re.escape(selector)}\s*\{{(.*?)^\}}", css, re.S).group(1)
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})\b", cuerpo))


def _temas() -> dict[str, dict[str, str]]:
    css = TOKENS.read_text(encoding="utf-8")
    claro = _bloque(css, ":root")
    return {"claro": claro, "oscuro": {**claro, **_bloque(css, ':root[data-tema="oscuro"]')}}


def _luminancia(color: str) -> float:
    canales = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canales]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def razon(a: str, b: str) -> float:
    alto, bajo = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (alto + 0.05) / (bajo + 0.05)


def test_los_dos_temas_se_leen_distintos():
    temas = _temas()
    assert temas["claro"]["surface"] != temas["oscuro"]["surface"]


@pytest.mark.parametrize("tema", ["claro", "oscuro"])
@pytest.mark.parametrize(("fondo", "propio"), FONDOS)
def test_texto_sobre_fondo_tintado_al_menos_4_5(tema, fondo, propio):
    t = _temas()[tema]
    for texto in ("text", "text-muted", propio):
        assert razon(t[texto], t[fondo]) >= 4.5, (tema, texto, fondo, razon(t[texto], t[fondo]))


@pytest.mark.parametrize("tema", ["claro", "oscuro"])
@pytest.mark.parametrize(("objeto", "fondo"), NO_TEXTO)
def test_objetos_no_textuales_al_menos_3(tema, objeto, fondo):
    t = _temas()[tema]
    assert razon(t[objeto], t[fondo]) >= 3, (tema, objeto, fondo, razon(t[objeto], t[fondo]))


#: superficies de lectura de la paleta D2 (encargo 28)
SUPERFICIES = ("bg", "surface", "surface-2", "surface-3", "sel-bg")


@pytest.mark.parametrize("tema", ["claro", "oscuro"])
@pytest.mark.parametrize("superficie", SUPERFICIES)
def test_colores_de_estado_sobre_las_superficies_al_menos_4_5(tema, superficie):
    t = _temas()[tema]
    for _, propio in FONDOS:
        assert razon(t[propio], t[superficie]) >= 4.5, (tema, propio, superficie)


def test_control_negativo_el_acento_como_texto_sobre_ok_bg_claro_falla():
    t = _temas()["claro"]
    assert razon(t["accent"], t["ok-bg"]) < 4.5
