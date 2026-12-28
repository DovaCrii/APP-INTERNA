"""Hoja y plantilla base de gestión (T3, ADR 0035): 0 literales de color, escala tipográfica, foco y medios de accesibilidad."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from django.template.loader import render_to_string

RAIZ = Path(__file__).resolve().parents[3]
CSS = RAIZ / "server" / "core" / "static" / "ui" / "gestion.css"
JS = RAIZ / "server" / "core" / "static" / "ui" / "gestion.js"
TOKENS = RAIZ / "web-viewer" / "src" / "ui" / "tokens.css"
TEMA_TS = RAIZ / "web-viewer" / "src" / "ui" / "tema.ts"
DENSIDAD_TS = RAIZ / "web-viewer" / "src" / "ui" / "densidad.ts"

_COMENTARIO = re.compile(r"/\*.*?\*/", re.S)
_HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")
_FUNC_COLOR = re.compile(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|color-mix)\(", re.I)
_FONT_SIZE = re.compile(r"font-size\s*:\s*([^;}]+)")
_FONT_SHORTHAND = re.compile(r"(?<![\w-])font\s*:\s*([^;}]+)")


def _css(ruta: Path = CSS) -> str:
    return _COMENTARIO.sub("", ruta.read_text(encoding="utf-8"))


def _literales_de_color(css: str) -> list[str]:
    return _HEX.findall(css) + _FUNC_COLOR.findall(css)


def _tamanos_de_letra_fuera_de_escala(css: str) -> list[str]:
    malos = [v.strip() for v in _FONT_SIZE.findall(css) if not v.strip().startswith("var(--fs-")]
    malos += [v.strip() for v in _FONT_SHORTHAND.findall(css) if v.strip() != "inherit"]
    return malos


def _plantillas() -> list[Path]:
    return sorted((RAIZ / "server").glob("*/templates/**/*.html"))


# --- color ---------------------------------------------------------------------------------------------
def test_gestion_css_no_tiene_literales_de_color():
    assert _literales_de_color(_css()) == []


@pytest.mark.parametrize(
    "inyeccion",
    [
        "color: #fff;",
        "color: #1f6fa8;",
        "background: rgb(0 0 0);",
        "color: hsl(10 20% 30%);",
        "color: rgba(1,2,3,.5);",
    ],
)
def test_control_negativo_un_literal_inyectado_se_detecta(inyeccion):
    assert _literales_de_color(_css() + "\n.x { " + inyeccion + " }") != []


def test_los_comentarios_no_cuentan_pero_el_codigo_si():
    assert _literales_de_color(_COMENTARIO.sub("", "/* #abc123 */ a { color: var(--text); }")) == []


def test_toda_variable_usada_existe_en_tokens_o_en_gestion():
    css = _css()
    definidas = set(re.findall(r"(--[\w-]+)\s*:", _css(TOKENS))) | set(
        re.findall(r"(--[\w-]+)\s*:", css)
    )
    usadas = set(re.findall(r"var\((--[\w-]+)", css))
    assert sorted(usadas - definidas) == []


# --- tipografía ---------------------------------------------------------------------------------------
def test_tamanos_de_letra_solo_de_la_escala_fs():
    css = _css()
    assert _FONT_SIZE.findall(css), "la hoja debe declarar tamaños de letra"
    assert _tamanos_de_letra_fuera_de_escala(css) == []


@pytest.mark.parametrize(
    "inyeccion",
    ["font-size: 13px;", "font-size: 1rem;", "font: 600 14px Inter;", "font-size: small;"],
)
def test_control_negativo_tamano_fuera_de_escala_se_detecta(inyeccion):
    assert _tamanos_de_letra_fuera_de_escala(_css() + "\n.x { " + inyeccion + " }") != []


def test_font_synthesis_none_y_familias_de_marca():
    css = _css()
    assert re.search(r"font-synthesis\s*:\s*none", css)
    assert "var(--font-marca)" in css and "var(--font-mono)" in css and "var(--font-ui)" in css
    # Space Grotesk solo en el lockup (.marca): ninguna otra regla usa --font-marca
    usos = [m.start() for m in re.finditer(r"var\(--font-marca\)", css)]
    assert len(usos) == 1 and ".marca" in css[: usos[0]].rsplit("}", 1)[-1]


# --- foco y medios ------------------------------------------------------------------------------------
def test_foco_visible_anillo_de_2px_con_halo():
    css = _css()
    bloque = re.search(r":focus-visible\s*\{([^}]*)\}", css).group(1)
    assert "outline: 2px solid var(--focus)" in bloque
    assert "var(--focus-halo)" in bloque


def test_bloques_forced_colors_y_reduced_motion():
    css = _css()
    forzados = re.search(r"@media \(forced-colors: active\)\s*\{(.*)\}\s*$", css, re.S).group(1)
    assert re.search(r"\.no-verificado\s*\{[^}]*border-left:\s*6px double CanvasText", forzados)
    assert "outline: 2px solid Highlight" in forzados
    mov = re.search(r"@media \(prefers-reduced-motion: reduce\)\s*\{(.*?)\n\}", css, re.S).group(1)
    assert "animation: none" in mov and "transition-duration: 0s" in mov


def test_franja_achurada_a_45_grados_de_6px_con_token():
    css = _css()
    bloque = re.search(r"\.no-verificado\s*\{([^}]*)\}", css).group(1)
    assert "repeating-linear-gradient" in bloque and "45deg" in bloque
    assert "var(--aviso-fg)" in bloque and "var(--w-franja)" in bloque
    assert re.search(r"--w-franja:\s*6px", css)


# --- plantillas ---------------------------------------------------------------------------------------
def test_ninguna_plantilla_usa_atributo_title():
    con_title = [
        p.name
        for p in _plantillas()
        if re.search(r"<[^>]*\stitle\s*=", p.read_text(encoding="utf-8"))
    ]
    assert con_title == []


def test_control_negativo_title_inyectado_se_detecta():
    assert re.search(r"<[^>]*\stitle\s*=", '<span title="x">a</span>')
    assert not re.search(r"<[^>]*\stitle\s*=", "<title>Página</title>")


def test_base_html_landmarks_idioma_y_saltar():
    html = render_to_string("base.html")
    assert '<html lang="es-CL">' in html
    assert re.search(r'<a class="saltar" href="#contenido">Ir al contenido</a>', html)
    assert "<header" in html and re.search(r'<main id="contenido"', html)
    assert "ui/tokens.css" in html and "ui/gestion.css" in html
    assert "http://" not in html and "https://" not in html


def test_tema_y_densidad_usan_las_claves_del_visor():
    clave_tema = re.search(r'CLAVE_TEMA = "([^"]+)"', TEMA_TS.read_text(encoding="utf-8")).group(1)
    clave_dens = re.search(
        r'CLAVE_DENSIDAD = "([^"]+)"', DENSIDAD_TS.read_text(encoding="utf-8")
    ).group(1)
    js = JS.read_text(encoding="utf-8")
    assert f'"{clave_tema}"' in js and f'"{clave_dens}"' in js
    assert clave_tema == "jej.tema"


def test_en_forced_colors_el_borde_doble_va_despues_del_borde_de_estado():
    """Orden de cascada: `.estado` (borde 1px) no debe pisar el borde doble de `.no-verificado` con la misma especificidad."""
    forzados = re.search(r"@media \(forced-colors: active\)\s*\{(.*)\}\s*$", _css(), re.S).group(1)
    assert forzados.index(".estado {") < forzados.index(".no-verificado {")


# --- encargo 28 (T4): cabecera y paneles ----------------------------------------------------------------
_CON_SOMBRA = {".tabla-region", ".cajetin", ".vacio", ".error-pagina"}


def _con_sombra(css: str) -> set[str]:
    """Selectores que llevan `box-shadow: var(--elev-panel)`."""
    salida = set()
    for selectores, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if "var(--elev-panel)" in cuerpo:
            salida |= {s.strip() for s in selectores.split(",")}
    return salida


def test_la_sombra_de_panel_solo_en_los_cuatro_paneles():
    assert _con_sombra(_css()) == _CON_SOMBRA


def test_control_negativo_una_sombra_en_las_tarjetas_de_cifras_se_detecta():
    css = _css() + "\n.cifras > div { box-shadow: var(--elev-panel); }"
    assert _con_sombra(css) != _CON_SOMBRA


def _token(tema_selector: str, nombre: str) -> str:
    cuerpo = _css(TOKENS).split(tema_selector + " {", 1)[1].split("}", 1)[0]
    return re.search(rf"--{nombre}:\s*(#[0-9a-fA-F]{{6}})", cuerpo).group(1)


def _razon(a: str, b: str) -> float:
    def lum(c: str) -> float:
        v = [int(c[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b_ = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b_

    alto, bajo = sorted((lum(a), lum(b)), reverse=True)
    return (alto + 0.05) / (bajo + 0.05)


def test_foco_de_la_cabecera_con_on_header_y_no_con_primary():
    css = _css()
    bloque = re.search(r"\.cabecera :focus-visible\s*\{([^}]*)\}", css).group(1)
    assert "outline-color: var(--on-header)" in bloque
    cabecera = _token(":root", "header")
    assert _razon(_token(":root", "on-header"), cabecera) >= 3
    # control negativo: el foco general (--primary) sobre la cabecera clara no llega a 3
    assert _razon(_token(":root", "primary"), cabecera) < 3


# --- encargo 28 (S2): barra lateral ----------------------------------------------------------------------
def test_contraste_de_la_barra_sobre_su_chasis():
    """Variante A (ADR 0046, enmienda 2026-12-23): la barra es «chasis tinta» en ambos temas."""
    css = _css()
    bloque = re.search(r"\n\.barra-lateral\s*\{([^}]*)\}", css).group(1)
    assert "background: var(--surface-3)" in bloque and "color: var(--text)" in bloque
    zona = re.search(r"\.barra-lateral,\s*\.menu-dialogo,\s*\.pie-marco\s*\{([^}]*)\}", css).group(
        1
    )
    assert (
        "--surface-3: var(--gestion-chasis);" in zona
        and "--text: var(--gestion-chasis-text);" in zona
    )
    fondo = _token(":root", "gestion-chasis")
    assert _razon(_token(":root", "gestion-chasis-text"), fondo) >= 11  # enlaces
    assert _razon(_token(":root", "gestion-chasis-text-muted"), fondo) >= 7  # secundarios


def test_la_linea_de_marco_declara_su_color():
    """Sin `color` propio heredaba el texto del `body` y quedaba oscuro sobre el chasis."""
    bloque = re.search(r"\.pie-marco\s*\{([^}]*position: sticky[^}]*)\}", _css()).group(1)
    assert "color: var(--text);" in bloque


# --- los colores de datos son del visor: gestión no los usa sin recalibrarlos ------------------------------
_DATOS_VISOR = re.compile(r"--(?:cat|cmp)-")


def test_gestion_no_usa_los_colores_de_datos_del_visor():
    fuentes = [_css()] + [p.read_text(encoding="utf-8") for p in _plantillas()]
    assert not any(_DATOS_VISOR.search(f) for f in fuentes)


def test_control_negativo_un_color_de_datos_en_gestion_se_detecta():
    assert _DATOS_VISOR.search(_css() + "\n.x { color: var(--cat-3); }")


# --- estados del botón principal y limpieza (E41 T7, hallazgos A-16 y A-19) ------------------------------


def _reglas_del_primario(css: str, pseudo: str) -> list[str]:
    """Cuerpos de las reglas cuyo selector es el botón principal en ese estado."""
    cuerpos = []
    for selectores, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        cuerpos += [cuerpo for s in _lista_de_selectores(selectores) if _es_del_primario(s, pseudo)]
    return cuerpos


def _lista_de_selectores(selectores: str) -> list[str]:
    """Separa por las comas de fuera de paréntesis (`:not(a, b)` es un solo selector)."""
    return [s.strip() for s in re.split(r",(?![^()]*\))", selectores)]


def _es_del_primario(selector: str, pseudo: str) -> bool:
    return ".boton--primario" in selector and selector.endswith(pseudo)


def _problemas_del_pulsado(css: str) -> list[str]:
    reglas = _reglas_del_primario(css, ":active")
    if not reglas:
        return ["sin regla :active propia: gana la de `button:active`"]
    malos = []
    for cuerpo in reglas:
        if "--pulsado-bg" in cuerpo:
            malos.append("fondo --pulsado-bg bajo texto --on-primary")
    junto = "".join(reglas)
    for exigido in (
        "background: var(--primary)",
        "color: var(--on-primary)",
        "inset 0 0 0 2px var(--on-primary)",
    ):
        if exigido not in junto:
            malos.append(f"falta {exigido}")
    return malos


def test_el_primario_pulsado_conserva_el_contraste():
    assert _problemas_del_pulsado(_css()) == []
    assert all(":not(:disabled" in s for s in _selectores_del_primario(_css(), ":active"))


def _selectores_del_primario(css: str, pseudo: str) -> list[str]:
    return [
        s
        for selectores, _ in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
        for s in _lista_de_selectores(selectores)
        if _es_del_primario(s, pseudo)
    ]


def test_control_negativo_el_fondo_de_pulsado_se_detecta():
    malo = _css() + "\n.boton--primario:active { background: var(--pulsado-bg); }"
    assert "fondo --pulsado-bg bajo texto --on-primary" in _problemas_del_pulsado(malo)


def test_el_primario_con_hover_subraya_y_no_cambia_el_fondo():
    reglas = "".join(_reglas_del_primario(_css(), ":hover"))
    assert "text-decoration: underline" in reglas and "background: var(--primary)" in reglas
    assert all(":not(:disabled" in s for s in _selectores_del_primario(_css(), ":hover"))


def test_border_se_reasigna_con_el_divisor_de_gestion():
    bloque = _css().split(":root:root:root {", 1)[1].split("}", 1)[0]
    assert "--border: var(--gestion-divisor);" in bloque


def test_sin_reglas_repetidas_ni_sin_efecto():
    css = _css()
    assert len(re.findall(r"^\.ultimo > \.seccion \{", css, re.M)) == 1
    # el `flex-wrap` repetido no vuelve; la separación por `gap` de E41b T5 sí tiene efecto
    assert all(
        "flex-wrap" not in c
        for c in re.findall(r"^\.ultimo__marco \.linea-marco \{([^{}]*)\}", css, re.M)
    )
    cabecera = re.search(r"^thead th \{([^{}]*)\}", css, re.M).group(1)
    assert "min-block-size" not in cabecera
