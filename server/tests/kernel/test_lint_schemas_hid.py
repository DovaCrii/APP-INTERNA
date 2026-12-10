"""Control del lint de unidades con los sufijos SI hidráulicos (encargo H1, ADR 0025)."""

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "scripts"))
import lint_schemas  # noqa: E402


def _esquema(nombre: str) -> dict:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "properties": {nombre: {"type": "number"}},
    }


def test_presion_sin_sufijo_da_un_hallazgo():
    h = lint_schemas.revisar(_esquema("presion"))
    assert len(h) == 1 and "presion" in h[0]


@pytest.mark.parametrize(
    "nombre",
    [
        "presion_pa",
        "caudal_m3_s",
        "velocidad_m_s",
        "densidad_kg_m3",
        "viscosidad_pa_s",
        "viscosidad_cinematica_m2_s",
        "temperatura_k",
        "potencia_w",
        "velocidad_angular_rad_s",
        "fraccion_frac",
        "reynolds_adim",
    ],
)
def test_sufijos_si_nuevos_son_aceptados(nombre):
    assert lint_schemas.revisar(_esquema(nombre)) == []


def test_esquemas_existentes_siguen_con_cero_hallazgos():
    import json

    total = []
    for ruta in sorted((RAIZ / "contracts" / "schemas").glob("*.schema.json")):
        total += lint_schemas.revisar(json.loads(ruta.read_text(encoding="utf-8")))
    assert total == []
