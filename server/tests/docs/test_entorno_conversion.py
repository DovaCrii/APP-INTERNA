"""El entorno `conversion` trae lo que la preparación importa (ADR 0055). Sin instalarlo: manifiesto y lock."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

RAIZ = Path(__file__).parents[3]


def test_pyproj_esta_declarado_y_en_el_lock():
    # `preparar/unidad_declarada.py` lo importa para todo LAS o LAZ que traiga CRS
    pixi = tomllib.loads((RAIZ / "pixi.toml").read_text("utf-8"))
    assert "pyproj" in pixi["feature"]["conversion"]["dependencies"]
    lock = (RAIZ / "pixi.lock").read_text("utf-8")
    entorno = re.search(r"^  conversion:\n(.*?)(?=^  \S|^packages:)", lock, re.M | re.S).group(1)
    assert re.search(r"/linux-64/pyproj-", entorno)


def test_el_trabajo_de_linux_corre_la_prueba_de_la_unidad_declarada():
    ci = (RAIZ / ".github/workflows/ci.yml").read_text("utf-8")
    trabajo = ci[ci.index("  conversion-linux:") :]
    assert 'server/tests/topo -k "preparar or unidad_declarada"' in trabajo
