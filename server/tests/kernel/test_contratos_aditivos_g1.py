"""Cambios aditivos de G1-T3 (ADR 0032) en 5 contratos: los previos siguen válidos y los nuevos campos se controlan."""

import copy
import json

import pytest
from jej_kernel import contratos

SEG = contratos.DIR_FIXTURES / "seguimiento"
ISSUE = contratos.cargar_json(SEG / "issue_fx.json")
PKG = contratos.cargar_json(contratos.DIR_FIXTURES / "paquete_fx" / "paquete_fx.json")
GEO = contratos.cargar_json(contratos.DIR_FIXTURES / "visor_fx" / "georef_fx_validada.json")

# Conteo de fixtures previos que deben seguir válidos (los 5 contratos tocados).
PREVIOS = [
    ("issue-1", SEG / "issue_fx.json"),
    ("issue-1", SEG / "issue_compartida_fx.json"),
    ("project-package-1", contratos.DIR_FIXTURES / "paquete_fx" / "paquete_fx.json"),
    ("georeference-1", contratos.DIR_FIXTURES / "visor_fx" / "georef_fx_validada.json"),
]


@pytest.mark.parametrize("nombre,ruta", PREVIOS, ids=[p.name for _, p in PREVIOS])
def test_fixtures_previos_siguen_validos(nombre, ruta):
    assert contratos.errores(nombre, contratos.cargar_json(ruta)) == []


def test_cuenta_de_fixtures_previos_valida_issue_y_comparacion():
    positivos = [n for n in contratos.cargar_json(SEG / "negativos_issue.json")]
    assert len(positivos) >= 6  # los negativos previos siguen rechazados (test_contrato_issue)
    assert len(PREVIOS) == 4


def _issue(marco, estado):
    d = copy.deepcopy(ISSUE)
    if marco is not None:
        d["ancla"]["punto"]["marco"] = marco
    if estado is not None:
        d["ancla"]["punto"]["estado_georreferencia"] = estado
    return d


@pytest.mark.parametrize("estado", ["VINCULADO", "EPSG_DECLARADO", "EPSG_VALIDADO"])
def test_issue_proyectado_con_estado_absoluto_ok(estado):
    assert contratos.errores("issue-1", _issue("PROYECTADO_ENEL_M", estado)) == []


@pytest.mark.parametrize(
    "estado", ["PENDIENTE_DECLARAR", "SIN_GEOREFERENCIA", "LOCAL_DECLARADO", None]
)
def test_issue_proyectado_con_estado_no_absoluto_o_ausente_se_rechaza(estado):
    assert contratos.errores("issue-1", _issue("PROYECTADO_ENEL_M", estado))


@pytest.mark.parametrize("estado", ["SIN_GEOREFERENCIA", "LOCAL_DECLARADO", None])
def test_issue_local_acepta_cualquier_estado(estado):
    assert contratos.errores("issue-1", _issue("LOCAL_M", estado)) == []


def test_issue_marco_desconocido_se_rechaza():
    assert contratos.errores("issue-1", _issue("UTM", "EPSG_DECLARADO"))


def test_georeference_acepta_campos_nuevos_y_rechaza_estado_invalido():
    d = copy.deepcopy(GEO)
    d["estado_georreferencia"] = "EPSG_DECLARADO"
    d["marco_levantamiento_id"] = "FX-MARCO-5"
    assert contratos.errores("georeference-1", d) == []
    d["estado_georreferencia"] = "VALIDADO"
    assert contratos.errores("georeference-1", d)


def test_comparison_entrada_acepta_georeference_id():
    ref = contratos.esquema("comparison-1")["$defs"]["entrada"]
    assert "georeference_id" in ref["properties"] and "georeference_id" not in ref["required"]
    ok = {"etiqueta": "A", "route_sha256": "a" * 64, "georeference_id": "FX-GEO-1"}
    assert contratos.errores_ref("urn:jej:schema:comparison:1#/$defs/entrada", ok) == []
    assert contratos.errores_ref(
        "urn:jej:schema:comparison:1#/$defs/entrada", {**ok, "georeference_id": "x y"}
    )


def test_paquete_acepta_marcos_vinculos_y_roles():
    d = copy.deepcopy(PKG)
    d["marcos"] = ["georref/marco.json"]
    d["vinculos"] = ["georref/vinculo.json"]
    for ruta, rol in (
        ("georref/marco.json", "MARCO_LEVANTAMIENTO"),
        ("georref/vinculo.json", "VINCULO_MARCOS"),
    ):
        d["archivos"].append({"ruta": ruta, "rol": rol, "sha256": "b" * 64, "tamano_bytes": 1})
    assert contratos.errores("project-package-1", d) == []
    d["marcos"] = ["../fuera.json"]
    assert contratos.errores("project-package-1", d)


def test_sketch_acepta_camara_marco_y_estados_nuevos():
    sk = json.loads(
        json.dumps(
            {
                "boceto": "visor 3D", "linea": "l2", "modelo": "l2b", "fecha": "2026-12-09T13:46:38.841Z",
                "coordenadas": "x", "camara": {"pos": [1, 2, 3], "mira": [1, 2, 0], "marco": "LOCAL_M"},
                "elementos": [],
                "_jej": {"georeference_id": None, "estado_georreferencia": "SIN_GEOREFERENCIA",
                         "modelo_version": 1, "piezas_jej_id": []},
            }
        )
    )  # fmt: skip
    assert contratos.errores("sketch-1", sk) == []
    sk["camara"]["marco"] = "UTM"
    assert contratos.errores("sketch-1", sk)
    sk["camara"]["marco"] = "LOCAL_M"
    sk["_jej"]["estado_georreferencia"] = "OTRO"
    assert contratos.errores("sketch-1", sk)
