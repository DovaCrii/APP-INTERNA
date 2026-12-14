"""T15.2: el glosario de Topografía (docs/ux/GLOSARIO_UI.md) y `topografia/textos.py` coinciden en ambos sentidos.

Además ningún término de la columna «No usar» aparece en las cadenas del servidor ni en el texto visible de las plantillas HTML.
Las funciones de extracción y de análisis son puras para poder probarlas con controles negativos.
Ninguno de los textos de aquí es un valor de ingeniería.
"""

from __future__ import annotations

import ast
import re
from html.parser import HTMLParser
from pathlib import Path

from topografia import textos

RAIZ = Path(__file__).resolve().parents[3]
RUTA_TEXTOS = RAIZ / "server" / "topografia" / "textos.py"
RUTA_GLOSARIO = RAIZ / "docs" / "ux" / "GLOSARIO_UI.md"
CARPETA_PLANTILLAS = RAIZ / "server" / "topografia" / "templates"

SECCION_CADENAS = "Topografía · cadenas del servidor"
SECCION_TERMINOS = "Topografía · términos"
TIPOS = {"Error", "Advertencia", "Información", "Correcto"}
# Se actualiza en el mismo commit cada vez que cambie `textos.py` (T15.2, prueba 4).
TOTAL_CADENAS = 13


# --- extracción desde el código fuente -------------------------------------------------------------------


def _nombre_marcador(nodo: ast.expr) -> str:
    """Nombre del marcador de un valor formateado: el Name, o el del primer argumento de un Call (recursivo)."""
    if isinstance(nodo, ast.Name):
        return nodo.id
    if isinstance(nodo, ast.Call) and nodo.args:
        return _nombre_marcador(nodo.args[0])
    return ast.unparse(nodo)


def _plantilla(js: ast.JoinedStr) -> str:
    partes: list[str] = []
    for v in js.values:
        if isinstance(v, ast.Constant) and isinstance(v.value, str):
            partes.append(v.value)
        elif isinstance(v, ast.FormattedValue):
            partes.append("{" + _nombre_marcador(v.value) + "}")
    return "".join(partes)


def _asignacion_simple(nodo: ast.stmt) -> tuple[str, ast.expr] | None:
    if (
        isinstance(nodo, ast.Assign)
        and len(nodo.targets) == 1
        and isinstance(nodo.targets[0], ast.Name)
    ):
        return nodo.targets[0].id, nodo.value
    return None


def extraer_cadenas(src: str) -> dict[str, str]:
    """Cadenas visibles de `textos.py` -> nombre de la constante o función que las define (reglas E1-E4)."""
    arbol = ast.parse(src)
    salida: dict[str, str] = {}
    for nodo in arbol.body:
        asig = _asignacion_simple(nodo)
        if asig is None:
            continue
        nombre, valor = asig
        # E1: constantes MSJ_* / FRASE_* con valor str
        if re.fullmatch(r"(MSJ|FRASE)_[A-Z_]+", nombre):
            if isinstance(valor, ast.Constant) and isinstance(valor.value, str):
                salida[valor.value] = nombre
        # E2: tuplas QUE_NO_DEMUESTRA*: los literales llevan NOMBRE[i]; los nombres remiten a E1 (ya contados)
        elif re.fullmatch(r"QUE_NO_DEMUESTRA\w*", nombre) and isinstance(valor, ast.Tuple):
            for i, el in enumerate(valor.elts):
                if isinstance(el, ast.Constant) and isinstance(el.value, str):
                    salida[el.value] = f"{nombre}[{i}]"
        # E4 (futuro): diccionarios ETIQUETA_* con valores str
        elif re.fullmatch(r"ETIQUETA_\w+", nombre) and isinstance(valor, ast.Dict):
            for k, v in zip(valor.keys, valor.values, strict=True):
                if isinstance(v, ast.Constant) and isinstance(v.value, str):
                    clave = k.value if isinstance(k, ast.Constant) else ast.unparse(k) if k else "?"
                    salida[v.value] = f"{nombre}[{clave}]"
    # E3: funciones públicas cuyo return es un f-string
    for nodo in arbol.body:
        if isinstance(nodo, ast.FunctionDef) and not nodo.name.startswith("_"):
            for sub in ast.walk(nodo):
                if isinstance(sub, ast.Return) and isinstance(sub.value, ast.JoinedStr):
                    salida[_plantilla(sub.value)] = f"{nodo.name}()"
    return salida


# --- lectura del glosario --------------------------------------------------------------------------------


def seccion(md: str, titulo: str) -> str:
    """Texto de la sección `## titulo` hasta el siguiente `## `."""
    m = re.search(rf"^## {re.escape(titulo)}\s*$", md, re.M)
    assert m, f"falta la sección «{titulo}» en el glosario"
    resto = md[m.end() :]
    sig = re.search(r"^## ", resto, re.M)
    return resto[: sig.start()] if sig else resto


def filas_tabla(texto: str) -> list[list[str]]:
    """Filas de datos de la primera tabla del texto (sin encabezado ni separador), como listas de celdas."""
    filas: list[list[str]] = []
    for linea in texto.split("\n"):
        if not linea.startswith("|"):
            continue
        celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
        filas.append(celdas)
    # filas[0] = encabezado, filas[1] = separador
    return filas[2:]


def filas_con_celdas_distintas_de(texto: str, n: int) -> list[list[str]]:
    return [f for f in filas_tabla(texto) if len(f) != n]


def glosario_cadenas(md: str) -> dict[str, str]:
    """término -> constante, de la sección «cadenas del servidor»."""
    return {f[0]: f[1] for f in filas_tabla(seccion(md, SECCION_CADENAS))}


def prohibidos(md: str) -> list[str]:
    """Términos de la columna «No usar» de la sección «términos» (se ignoran paréntesis y «—»)."""
    out: list[str] = []
    for f in filas_tabla(seccion(md, SECCION_TERMINOS)):
        crudo = re.sub(r"\([^)]*\)", "", f[3])
        for p in crudo.split(","):
            p = p.strip()
            if p and p != "—":
                out.append(p)
    return out


def coincidencias(texto: str, terminos: list[str]) -> list[str]:
    """Términos prohibidos presentes en el texto: sin distinguir mayúsculas, sí acentos, con límite de palabra."""
    return [t for t in terminos if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", texto, re.I)]


class _TextoVisible(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.partes: list[str] = []
        self._omitir = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._omitir += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._omitir:
            self._omitir -= 1

    def handle_data(self, data):
        if not self._omitir:
            self.partes.append(data)


def texto_visible(html: str) -> str:
    p = _TextoVisible()
    p.feed(html)
    return " ".join(p.partes)


def _fuente() -> str:
    return RUTA_TEXTOS.read_text(encoding="utf-8")


def _glosario() -> str:
    return RUTA_GLOSARIO.read_text(encoding="utf-8")


# --- pruebas ---------------------------------------------------------------------------------------------


def test_1_textos_estan_en_el_glosario():
    en_textos = set(extraer_cadenas(_fuente()))
    en_glosario = set(glosario_cadenas(_glosario()))
    assert sorted(en_textos - en_glosario) == []


def test_2_glosario_esta_en_textos():
    en_textos = set(extraer_cadenas(_fuente()))
    en_glosario = set(glosario_cadenas(_glosario()))
    assert sorted(en_glosario - en_textos) == []


def test_3_columna_constante_coincide_con_la_extraccion():
    assert glosario_cadenas(_glosario()) == extraer_cadenas(_fuente())


def test_4_total_de_cadenas():
    assert len(extraer_cadenas(_fuente())) == TOTAL_CADENAS
    assert len(glosario_cadenas(_glosario())) == TOTAL_CADENAS


def test_5_plantillas_funcionan():
    md = _glosario()
    terminos = set(glosario_cadenas(md))
    # anuncio_baja: con los marcadores como valores devuelve exactamente la fila del glosario
    assert textos.anuncio_baja("{anterior}", "{nuevo}", "{motivo}") in terminos
    # aviso_residuo: el resultado real calza completo con la plantilla (marcador -> .+?)
    plantilla = next(t for t, c in glosario_cadenas(md).items() if c == "aviso_residuo()")
    patron = "".join(
        ".+?" if re.fullmatch(r"\{\w+\}", trozo) else re.escape(trozo)
        for trozo in re.split(r"(\{\w+\})", plantilla)
    )
    real = textos.aviso_residuo("P-1", 1.5, 2.0)
    assert re.fullmatch(patron, real), real
    # control negativo: un texto distinto no calza
    assert not re.fullmatch(patron, "Residuo en P-1 dentro de la tolerancia")


def test_6_tipo_es_valido():
    filas = filas_tabla(seccion(_glosario(), SECCION_CADENAS))
    assert len(filas) == TOTAL_CADENAS
    assert [f[2] for f in filas if f[2] not in TIPOS] == []


def test_7_filas_de_las_secciones_nuevas_tienen_cuatro_celdas():
    md = _glosario()
    for titulo in (SECCION_CADENAS, SECCION_TERMINOS):
        assert filas_con_celdas_distintas_de(seccion(md, titulo), 4) == []
    # control negativo: una fila de 3 celdas se detecta
    tabla = "| A | B | C | D |\n|---|---|---|---|\n| 1 | 2 | 3 | 4 |\n| 1 | 2 | 3 |\n"
    assert filas_con_celdas_distintas_de(tabla, 4) == [["1", "2", "3"]]


def test_8_ningun_no_usar_aparece_en_las_cadenas_ni_en_plantillas():
    md = _glosario()
    lista = prohibidos(md)
    assert len(lista) >= 10  # la columna existe y se leyó
    halladas = {c: coincidencias(c, lista) for c in extraer_cadenas(_fuente())}
    assert {c: h for c, h in halladas.items() if h} == {}
    for ruta in sorted(CARPETA_PLANTILLAS.rglob("*.html")) if CARPETA_PLANTILLAS.is_dir() else []:
        vis = texto_visible(ruta.read_text(encoding="utf-8"))
        assert coincidencias(vis, lista) == [], ruta.name


# --- controles negativos ---------------------------------------------------------------------------------


def test_negativo_constante_nueva_en_el_codigo_aparece_como_diferencia():
    nuevo = _fuente() + '\nMSJ_FALSO = "Inventado."\n'
    extraidas = extraer_cadenas(nuevo)
    assert extraidas["Inventado."] == "MSJ_FALSO"
    assert set(extraidas) - set(glosario_cadenas(_glosario())) == {"Inventado."}


def test_negativo_fila_quitada_del_glosario_aparece_como_diferencia():
    md = _glosario()
    linea = next(ln for ln in md.split("\n") if "| MSJ_CONFIRMAR |" in ln)
    sin_fila = md.replace(linea + "\n", "")
    faltantes = set(extraer_cadenas(_fuente())) - set(glosario_cadenas(sin_fila))
    assert faltantes == {textos.MSJ_CONFIRMAR}


def test_negativo_no_usar_con_limite_de_palabra():
    lista = prohibidos(_glosario())
    assert coincidencias("Eliminar levantamiento", lista) == ["Eliminar"]
    assert coincidencias("Archivar exige un motivo; no se elimina.", lista) == []
    assert coincidencias("Georeferencia", lista) == ["Georeferencia"]
    assert coincidencias("Georreferencia", lista) == []


def test_negativo_patron_privado_no_se_extrae():
    cadenas = extraer_cadenas(_fuente())
    assert "_DECIMAL" not in cadenas.values()
    assert not any("[+-]?" in c for c in cadenas)
