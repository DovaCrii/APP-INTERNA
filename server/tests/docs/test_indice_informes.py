"""`knowledge/INDEX.md` nombra todos los informes y no cita archivos que no existen (encargo 60)."""

from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
INDICE = (RAIZ / "knowledge" / "INDEX.md").read_text(encoding="utf-8")


def _sin_listar(indice: str) -> list[str]:
    informes = sorted(f"docs/{p.name}" for p in (RAIZ / "docs").glob("INFORME_*.md"))
    assert informes
    return [r for r in informes if f"`{r}`" not in indice]


def _rotos(indice: str) -> list[str]:
    citas = re.findall(r"`((?:docs|knowledge|contracts)/[A-Za-z0-9_./-]+|DESIGN\.md)`", indice)
    assert citas
    return [c for c in citas if not (RAIZ / c).exists()]


def test_todo_informe_esta_en_el_indice():
    assert _sin_listar(INDICE) == []
    # control negativo: sin una cita, se ve
    assert _sin_listar(INDICE.replace("`docs/INFORME_ENCARGO60.md`", "")) == [
        "docs/INFORME_ENCARGO60.md"
    ]


def test_lo_que_cita_el_indice_existe():
    assert _rotos(INDICE) == []
    assert _rotos(INDICE + " `docs/INFORME_INEXISTENTE.md`") == ["docs/INFORME_INEXISTENTE.md"]
