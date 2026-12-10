"""T9: aislamiento de importaciones por AST (ADR 0025).

- jej_hidraulica no importa django y, del kernel, solo contratos, ruta y canonico.
- jej_kernel nunca importa jej_hidraulica.
- Los motor_* no se importan entre sí y base no importa ningún motor_*.
"""

import ast
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[2]
HID = SERVER / "jej_hidraulica"
KERNEL = SERVER / "jej_kernel"
PERMITIDOS_DEL_KERNEL = {"contratos", "ruta", "canonico"}


def importaciones(fuente: str, paquete: str) -> set[str]:
    """Nombres de módulo completos que importa `fuente` (resuelve imports relativos desde `paquete`)."""
    out: set[str] = set()
    for nodo in ast.walk(ast.parse(fuente)):
        if isinstance(nodo, ast.Import):
            out |= {a.name for a in nodo.names}
        elif isinstance(nodo, ast.ImportFrom):
            if nodo.level:
                partes = paquete.split(".")
                base = partes[: len(partes) - nodo.level + 1]
                modulo = ".".join(base + ([nodo.module] if nodo.module else []))
            else:
                modulo = nodo.module or ""
            out.add(modulo)
            out |= {f"{modulo}.{a.name}" for a in nodo.names}
    return out


def paquete_de(archivo: Path) -> str:
    rel = archivo.relative_to(SERVER).with_suffix("")
    return ".".join(rel.parts[:-1])  # el paquete es la carpeta del archivo (también para __init__)


def archivos(raiz: Path):
    return sorted(p for p in raiz.rglob("*.py"))


def viola_django_y_kernel(imps: set[str]) -> list[str]:
    malos = [i for i in imps if i == "django" or i.startswith("django.")]
    for i in imps:
        if i.startswith("jej_kernel."):
            sub = i.split(".")[1]
            # `from jej_kernel import x` agrega 'jej_kernel.x'; `from jej_kernel.x import y`, 'jej_kernel.x.y'
            if sub not in PERMITIDOS_DEL_KERNEL:
                malos.append(i)
    return malos


def viola_motores(imps: set[str], motor_propio: str | None) -> list[str]:
    malos = []
    for i in imps:
        if i.startswith("jej_hidraulica.motor_"):
            otro = i.split(".")[1]
            if otro != motor_propio:
                malos.append(i)
    return malos


def test_hidraulica_no_importa_django_ni_otras_partes_del_kernel():
    assert archivos(HID)
    for a in archivos(HID):
        malos = viola_django_y_kernel(importaciones(a.read_text(encoding="utf-8"), paquete_de(a)))
        assert malos == [], (a.name, malos)


def test_kernel_no_importa_hidraulica():
    assert archivos(KERNEL)
    for a in archivos(KERNEL):
        imps = importaciones(a.read_text(encoding="utf-8"), paquete_de(a))
        assert [i for i in imps if i.split(".")[0] == "jej_hidraulica"] == [], a.name


def test_motores_no_se_importan_entre_si_y_base_no_importa_motores():
    motores = sorted(p.name for p in HID.glob("motor_*") if p.is_dir())
    assert "motor_1d" in motores
    for a in archivos(HID):
        rel = a.relative_to(HID).parts
        propio = rel[0] if rel[0].startswith("motor_") else None
        imps = importaciones(a.read_text(encoding="utf-8"), paquete_de(a))
        if propio is not None or rel[0] == "base":
            assert viola_motores(imps, propio) == [], (a.name, imps)


@pytest.mark.parametrize(
    "fuente,paquete,esperado_django,esperado_motor",
    [
        ("import django.db", "jej_hidraulica.base", True, False),
        ("from django.conf import settings", "jej_hidraulica.base", True, False),
        ("from jej_kernel.reglas import evaluar", "jej_hidraulica.base", True, False),
        ("from jej_kernel import reglas", "jej_hidraulica.base", True, False),
        ("from jej_kernel import contratos, ruta, canonico", "jej_hidraulica.base", False, False),
        ("from jej_hidraulica.motor_pulpa import x", "jej_hidraulica.motor_1d", False, True),
        ("from ..motor_pulpa import x", "jej_hidraulica.motor_1d", False, True),
        ("from .solver import resolver", "jej_hidraulica.motor_1d", False, False),
        ("from ..base import friccion", "jej_hidraulica.motor_1d", False, False),
    ],
)
def test_control_negativo_el_verificador_detecta_violaciones(
    fuente, paquete, esperado_django, esperado_motor
):
    imps = importaciones(fuente, paquete)
    assert bool(viola_django_y_kernel(imps)) is esperado_django
    assert bool(viola_motores(imps, "motor_1d")) is esperado_motor


def test_el_kernel_detecta_importacion_de_hidraulica():
    imps = importaciones("from jej_hidraulica import catalogo", "jej_kernel")
    assert [i for i in imps if i.split(".")[0] == "jej_hidraulica"]
