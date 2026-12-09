import copy
from pathlib import Path

import pytest
from jej_kernel import canonico, changeset, contratos

from . import helpers as h

V2 = h.cargar("linea_fx_v2.mods.json")
OPS_V2 = [
    {"op": "MOVER_NODO", "nodo_id": "FX-L1-N05", "e_m": 300030.0, "n_m": 6000010.05, "el_m": 99.65},
    {"op": "QUITAR_SOPORTE", "soporte_id": "FX-L1-SP1"},
    {
        "op": "AGREGAR_SOPORTE",
        "soporte": {
            "id": "FX-L1-SP3",
            "tipo": "FX-SOP-TIPO-A",
            "tramo": "FX-L1-S04",
            "offset_m": 5.0,
            "catalog_item": "FX-SOP-A",
        },
    },
    {
        "op": "FIJAR_ATRIBUTO_COMPONENTE",
        "componente_id": "FX-L1-V1",
        "atributo": "catalog_item",
        "valor": "FX-VALV-B",
    },
]
# Variante antigua (SP3 en S10/0,0): deja el vano N01->SP2 en 70,003 m y R-VANO da FALLA (control negativo).
OPS_V2_NEG_VANO = [
    {**op, "soporte": {**op["soporte"], "tramo": "FX-L1-S10", "offset_m": 0.0}}
    if op["op"] == "AGREGAR_SOPORTE"
    else op
    for op in OPS_V2
]
SHA_FILE = Path(contratos.DIR_FIXTURES / "linea_fx" / "sha_v1.txt")
SHA_FILE_V2 = Path(contratos.DIR_FIXTURES / "linea_fx" / "sha_v2.txt")


def test_sha_v1_coincide_con_archivo_versionado():
    assert canonico.sha256_route(h.route_v1()) == SHA_FILE.read_text(encoding="utf-8").strip()


def test_v2_sha_qa_y_vanos():
    from jej_kernel import reglas

    v2 = changeset.aplicar(h.route_v1(), OPS_V2)
    assert canonico.sha256_route(v2) == SHA_FILE_V2.read_text(encoding="utf-8").strip()
    inf = reglas.evaluar(v2, h.parametros_fx(), {"proyecto": "FX-PROY", "version": 1})
    assert inf["resumen"] == {"ok": 44, "falla": 0, "no_evaluado": 0} and inf["publicable"]
    vanos = {r["elemento_id"]: r["valor"] for r in inf["resultados"] if r["regla"] == "R-VANO"}
    assert vanos == pytest.approx(
        {
            "VANO:FX-L1-N01->FX-L1-SP3": 35.001499962501875,
            "VANO:FX-L1-SP3->FX-L1-SP2": 35.00124997968869,
            "VANO:FX-L1-SP2->FX-L1-N12": 40.001999950002514,
        },
        abs=1e-6,
    )


def test_v2_variante_negativa_falla_r_vano():
    from jej_kernel import reglas

    v2 = changeset.aplicar(h.route_v1(), OPS_V2_NEG_VANO)
    inf = reglas.evaluar(v2, h.parametros_fx(), {"proyecto": "FX-PROY", "version": 1})
    fallas = [
        (r["regla"], r["elemento_id"]) for r in inf["resultados"] if r["veredicto"] == "FALLA"
    ]
    assert fallas == [("R-VANO", "VANO:FX-L1-N01->FX-L1-SP2")]
    assert inf["publicable"] is False


def test_sha_ignora_relojes_y_orden_de_colecciones():
    r = h.route_v1()
    s0 = canonico.sha256_route(r)
    r2 = copy.deepcopy(r)
    r2["relojes"]["diseno"]["valor"] = "2030-01-01T00:00:00Z"
    r2["nodos"].reverse()
    r2["tramos"].reverse()
    assert canonico.sha256_route(r2) == s0


def test_sha_cambia_con_un_cambio_de_1mm():
    r = h.route_v1()
    r2 = h.aplicar_mods(
        r,
        [{"op": "set", "coleccion": "nodos", "id": "FX-L1-N05", "campo": "el_m", "valor": 99.651}],
    )
    assert canonico.sha256_route(r2) != canonico.sha256_route(r)


def test_redondeo_por_sufijo_y_menos_cero():
    r = h.route_v1()
    r["nodos"][1]["e_m"] = 300010.0000004  # < 6 decimales: no cambia el SHA
    assert canonico.sha256_route(r) == canonico.sha256_route(h.route_v1())
    assert (
        canonico.texto_canonico({"x": [{"id": "a", "v_m": -0.0, "w_mm": 1.00049}]})
        == '{"x":[{"id":"a","v_m":0,"w_mm":1}]}'
    )


CASOS = contratos.cargar_json(contratos.DIR_FIXTURES / "geo" / "canonico_casos.json")["casos"]


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: f"{c['clave']}={c['valor']}")
def test_casos_de_referencia_canonico_2(caso):
    assert canonico.formatear_numero(caso["valor"], caso["clave"]) == caso["esperado"]


def test_canonico_rechaza_nan_e_infinitos():
    for malo in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            canonico.formatear_numero(malo, "x_m")


def test_canonico_version_declarada():
    assert canonico.CANONICO_VERSION == "jej.canonico/2"


def test_ops_v2_equivalen_a_mods_v2_mismo_sha():
    base = h.route_v1()
    por_ops = changeset.aplicar(base, OPS_V2)
    por_mods = h.aplicar_mods(base, V2["mods"])
    assert canonico.sha256_route(por_ops) == canonico.sha256_route(por_mods)
    assert canonico.sha256_route(por_ops) != canonico.sha256_route(base)


def test_aplicar_no_modifica_la_base():
    base = h.route_v1()
    copia = copy.deepcopy(base)
    changeset.aplicar(base, OPS_V2)
    assert base == copia


def test_operaciones_validan_contra_esquema():
    changeset.validar_operaciones(OPS_V2)
    with pytest.raises(changeset.ChangeSetInvalido):
        changeset.validar_operaciones([{"op": "MOVER_NODO", "nodo_id": "X"}])


def test_elemento_inexistente_y_partir_tramo_no_implementado():
    with pytest.raises(changeset.ElementoInexistente):
        changeset.aplicar(h.route_v1(), [{"op": "FIJAR_EL_NODO", "nodo_id": "NO", "el_m": 1.0}])
    with pytest.raises(changeset.OperacionNoImplementada):
        changeset.aplicar(
            h.route_v1(),
            [
                {
                    "op": "PARTIR_TRAMO",
                    "tramo_id": "FX-L1-S01",
                    "nodo_nuevo": {
                        "id": "X1",
                        "tipo": "LIBRE",
                        "e_m": 1.0,
                        "n_m": 1.0,
                        "el_m": 1.0,
                    },
                    "tramo_a_id": "A1",
                    "tramo_b_id": "B1",
                }
            ],
        )


def test_reemplazar_modelo_es_unica_operacion():
    r = h.route_v1()
    op = {"op": "REEMPLAZAR_MODELO", "route_model": r, "import_ref": "dxf:abc"}
    assert canonico.sha256_route(changeset.aplicar(None, [op])) == canonico.sha256_route(r)
    with pytest.raises(changeset.ChangeSetInvalido):
        changeset.aplicar(r, [op, OPS_V2[1]])


def test_resultado_invalido_se_rechaza():
    with pytest.raises(contratos.ContratoInvalido):
        changeset.aplicar(
            h.route_v1(),
            [
                {
                    "op": "AGREGAR_SOPORTE",
                    "soporte": {
                        "id": "FX-L1-SP9",
                        "tipo": "T",
                        "tramo": "FX-L1-S10",
                        "offset_m": -1.0,
                        "catalog_item": "C",
                    },
                }
            ],
        )
