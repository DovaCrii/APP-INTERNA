"""Fuera de los `urls.py` no se escriben rutas literales (ADR 0040 §1; encargo 31, T2).

Se excluyen `urls*.py` y `api.py` (declaran sus rutas), las pruebas, las migraciones, los comentarios y los docstrings.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[2]
_RUTA = re.compile(r"^/(proyectos|inicio|ingresar|salir|topografia)(/|\?|$)")
_ATRIBUTO = re.compile(r"""\b(?:href|action|src|hx-get|hx-post)\s*=\s*["']/(?!static/)""")


def _docstrings(arbol: ast.AST) -> set[int]:
    nodos = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    salida = set()
    for n in ast.walk(arbol):
        if isinstance(n, nodos) and n.body and isinstance(n.body[0], ast.Expr):
            if isinstance(n.body[0].value, ast.Constant):
                salida.add(id(n.body[0].value))
    return salida


def literales_en_python(fuente: str) -> list[str]:
    arbol = ast.parse(fuente)
    docs = _docstrings(arbol)
    return [
        n.value
        for n in ast.walk(arbol)
        if isinstance(n, ast.Constant)
        and isinstance(n.value, str)
        and id(n) not in docs
        and _RUTA.match(n.value)
    ]


def literales_en_plantilla(fuente: str) -> list[str]:
    sin_comentarios = re.sub(r"\{#.*?#\}|<!--.*?-->", "", fuente, flags=re.S)
    return _ATRIBUTO.findall(sin_comentarios)


def _fuentes_python() -> list[Path]:
    return [
        p
        for p in SERVER.rglob("*.py")
        if not {"tests", "migrations", ".local"} & set(p.relative_to(SERVER).parts)
        and not p.name.startswith("urls")
        and p.name != "api.py"
    ]


def test_python_sin_rutas_literales():
    assert len(_fuentes_python()) > 20
    malos = {
        p.name: literales_en_python(p.read_text(encoding="utf-8"))
        for p in _fuentes_python()
        if literales_en_python(p.read_text(encoding="utf-8"))
    }
    assert malos == {}


def test_plantillas_sin_rutas_literales():
    plantillas = list(SERVER.glob("*/templates/**/*.html"))
    assert plantillas
    malas = [p.name for p in plantillas if literales_en_plantilla(p.read_text(encoding="utf-8"))]
    assert malas == []


@pytest.mark.parametrize(
    "fuente",
    ['x = "/inicio/"', 'x = f"/proyectos/{c}/"', 'def f():\n    return "/ingresar/?next=a"'],
)
def test_control_negativo_python(fuente):
    assert literales_en_python(fuente)


def test_docstrings_y_comentarios_no_cuentan():
    assert literales_en_python('"""/proyectos/x/"""\n# "/inicio/"\n') == []
    assert literales_en_plantilla('{# href="/inicio/" #}<a href="{% url \'x\' %}">a</a>') == []


@pytest.mark.parametrize("fuente", ['<a href="/inicio/">a</a>', "<form action='/salir/'>"])
def test_control_negativo_plantilla(fuente):
    assert literales_en_plantilla(fuente)
