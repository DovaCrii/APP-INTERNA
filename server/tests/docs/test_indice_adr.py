"""El índice `docs/adr/README.md` debe coincidir con los archivos de `docs/adr/`.

La comprobación vive en `comprobar_indice`, una función pura sobre una carpeta, para poder
probarla sobre el árbol real y sobre copias alteradas (controles negativos).
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
ADR_REAL = RAIZ / "docs" / "adr"

_ESTADOS = ("propuesto", "aceptado", "reemplazado")
_ARCHIVO = re.compile(r"^(\d{4})-.+\.md$")
_FILA = re.compile(r"^\|\s*(\d{4})\s*\|(.*)\|\s*$")


def _estado(texto: str) -> str | None:
    """Primera palabra de estado reconocida (ignora negritas y detalles tras ella)."""
    m = re.search(r"\b(propuesto|aceptado|reemplazado)\b", texto.replace("*", "").lower())
    return m.group(1) if m else None


def _secciones(readme: str) -> dict[str, list[str]]:
    """Filas de tabla por sección `## …` (la clave es el título en minúscula)."""
    out: dict[str, list[str]] = {}
    actual = None
    for linea in readme.splitlines():
        if linea.startswith("## "):
            actual = linea[3:].strip().lower()
            out[actual] = []
        elif actual is not None:
            out[actual].append(linea)
    return out


def _clave(secciones: dict[str, list[str]], prefijo: str) -> str:
    return next(k for k in secciones if k.startswith(prefijo))


def comprobar_indice(adr_dir: Path) -> list[str]:
    """Devuelve la lista de incumplimientos (vacía si el índice y los archivos concuerdan)."""
    errores: list[str] = []
    archivos: dict[str, list[Path]] = {}
    for p in sorted(adr_dir.glob("0*.md")):
        m = _ARCHIVO.match(p.name)
        if m and m.group(1) != "0000":
            archivos.setdefault(m.group(1), []).append(p)

    for num, lista in archivos.items():
        if len(lista) > 1:
            errores.append(f"número repetido {num}: {[p.name for p in lista]}")

    secciones = _secciones((adr_dir / "README.md").read_text(encoding="utf-8"))
    existentes = {}
    for linea in secciones[_clave(secciones, "adr existentes")]:
        m = _FILA.match(linea)
        if m:
            celdas = [c.strip() for c in m.group(2).split("|")]
            existentes.setdefault(m.group(1), []).append(celdas)
    sin_archivo = {}
    for prefijo in ("planificados", "números reservados"):
        for linea in secciones[_clave(secciones, prefijo)]:
            m = _FILA.match(linea)
            if m:
                sin_archivo.setdefault(m.group(1), []).append(prefijo)

    todos = [n for n, v in existentes.items() for _ in v] + [
        n for n, v in sin_archivo.items() for _ in v
    ]
    for num in sorted({n for n in todos if todos.count(n) > 1}):
        errores.append(f"número {num} figura en más de una fila o tabla del índice")

    for num, lista in archivos.items():
        if num not in existentes:
            errores.append(f"{lista[0].name} no figura en «ADR existentes»")
            continue
        celdas = existentes[num][0]
        est_indice = _estado(celdas[1]) if len(celdas) > 1 else None
        est_archivo = None
        for linea in lista[0].read_text(encoding="utf-8").splitlines():
            if linea.startswith("- Estado:"):
                est_archivo = _estado(linea)
                break
        if est_archivo not in _ESTADOS:
            errores.append(f"{lista[0].name}: línea «- Estado:» ausente o no reconocida")
        elif est_indice != est_archivo:
            errores.append(f"{num}: estado del índice «{est_indice}» ≠ archivo «{est_archivo}»")

    for num in existentes:
        if num not in archivos:
            errores.append(f"{num} figura como existente pero no tiene archivo")
    for num, tablas in sin_archivo.items():
        if num in archivos:
            errores.append(f"{num} está en {tablas[0]} pero tiene archivo {archivos[num][0].name}")
    return errores


def _copia(destino: Path) -> Path:
    shutil.copytree(ADR_REAL, destino)
    return destino


def test_indice_coincide_con_los_archivos():
    assert comprobar_indice(ADR_REAL) == []


def test_control_negativo_estado_alterado(tmp_path):
    copia = _copia(tmp_path / "adr")
    archivo = copia / "0030-visibilidad-del-mandante.md"
    archivo.write_text(
        archivo.read_text(encoding="utf-8").replace(
            "- Estado: **propuesto**", "- Estado: **aceptado**", 1
        ),
        encoding="utf-8",
    )
    errores = comprobar_indice(copia)
    assert any("0030" in e and "estado" in e for e in errores)


def test_control_negativo_reservado_con_archivo(tmp_path):
    copia = _copia(tmp_path / "adr")
    (copia / "0037-mandante-en-topografia.md").write_text(
        "# ADR 0037\n\n- Estado: propuesto\n", encoding="utf-8"
    )
    errores = comprobar_indice(copia)
    assert any("0037" in e and "tiene archivo" in e for e in errores)


def test_control_negativo_adr_fuera_del_indice_y_numero_repetido(tmp_path):
    copia = _copia(tmp_path / "adr")
    (copia / "0044-nuevo.md").write_text("# ADR 0044\n\n- Estado: propuesto\n", encoding="utf-8")
    (copia / "0042-otro.md").write_text("# ADR 0042\n\n- Estado: propuesto\n", encoding="utf-8")
    errores = comprobar_indice(copia)
    assert any("0044" in e and "no figura" in e for e in errores)
    assert any("repetido 0042" in e for e in errores)
