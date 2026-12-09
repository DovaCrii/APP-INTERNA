import copy

import pytest
from jej_kernel import canonico, contratos, dxf_e2, intercambio

from . import helpers as h
from .dxf_fixture import generar_dxf

EX = h.cargar("linea_fx_v1.exchange.json")
LM = h.cargar("layer_map_fx.json")
PARAMS = h.parametros_fx()
ANCLAS = h.cargar("anclas_fx.json")
SHA_V1 = canonico.sha256_route(h.route_v1())


def _importar(tmp_path, variante):
    p = tmp_path / f"{variante}.dxf"
    generar_dxf(EX, variante, p)
    return dxf_e2.importar_dxf(
        p,
        LM,
        "FX-GEO-1",
        PARAMS["imp_tol_extremo_mm"]["valor"],
        PARAMS["imp_tol_insercion_mm"]["valor"],
        EX["relojes"],
        es_fixture=True,
    )


def test_exchange_fixture_coincide_con_route_v1_sin_anclas():
    r = h.route_v1()
    assert EX["nodos"] == [{k: v for k, v in n.items() if k != "ancla"} for n in r["nodos"]]
    assert EX["tramos"] == r["tramos"]
    assert EX["componentes"] == r["componentes"]
    assert EX["soportes"] == r["soportes"]
    contratos.validar("exchange-1", EX)


@pytest.mark.parametrize("variante", ["BASE", "PARTIDA_OK"])
def test_importacion_buena_mismo_sha_que_v1(tmp_path, variante):
    exchange, avisos = _importar(tmp_path, variante)
    contratos.validar("exchange-1", exchange)
    assert avisos == []
    route, refs = intercambio.a_route_model(
        exchange, "FX-L1", "PLATAFORMA", ANCLAS, h.route_v1()["relojes"]
    )
    contratos.validar("route-model-1", route)
    assert canonico.sha256_route(route) == SHA_V1
    # ToolElementRef: una referencia de handle por nodo/tramo/soporte/componente
    assert {r["tipo"] for r in refs} == {"HANDLE_DWG"}
    assert any(r["jej_id"] == "FX-L1-V1" for r in refs)


def test_exchange_e1_y_e2_producen_el_mismo_route_model(tmp_path):
    exchange, _ = _importar(tmp_path, "BASE")
    r_e2, _ = intercambio.a_route_model(exchange, "FX-L1", "PLATAFORMA", ANCLAS)
    r_e1, _ = intercambio.a_route_model(copy.deepcopy(EX), "FX-L1", "PLATAFORMA", ANCLAS)
    assert canonico.sha256_route(r_e2) == canonico.sha256_route(r_e1)


def test_bloque_sin_mapear_rechaza_con_un_solo_error(tmp_path):
    with pytest.raises(dxf_e2.ImportacionRechazada) as ei:
        _importar(tmp_path, "BLOQUE_SIN_MAPEAR")
    errs = ei.value.errores
    assert len(errs) == 1
    assert errs[0]["codigo"] == "BLOQUE_NO_MAPEADO"
    assert errs[0]["bloque"] == "FX_BLOQUE_DESCONOCIDO"


def test_extremo_abierto_5mm_rechaza_con_un_solo_error(tmp_path):
    with pytest.raises(dxf_e2.ImportacionRechazada) as ei:
        _importar(tmp_path, "EXTREMO_ABIERTO_5MM")
    errs = ei.value.errores
    assert len(errs) == 1
    assert errs[0] == {"codigo": "EXTREMO_ABIERTO", "nodo_id": "FX-L1-N06", "gap_mm": 5.0}


def test_archivo_demasiado_grande_y_demasiadas_entidades(tmp_path):
    p = tmp_path / "BASE.dxf"
    generar_dxf(EX, "BASE", p)
    args = (p, LM, "FX-GEO-1", 1.0, 1.0, EX["relojes"])
    with pytest.raises(dxf_e2.ImportacionRechazada) as ei:
        dxf_e2.importar_dxf(*args, max_bytes=100)
    assert ei.value.errores[0]["codigo"] == "ARCHIVO_DEMASIADO_GRANDE"
    with pytest.raises(dxf_e2.ImportacionRechazada) as ei:
        dxf_e2.importar_dxf(*args, max_entidades=2)
    assert ei.value.errores[0]["codigo"] == "DEMASIADAS_ENTIDADES"
    assert dxf_e2.MAX_BYTES == 50 * 1024 * 1024


def test_unidades_no_soportadas(tmp_path):
    import ezdxf

    p = tmp_path / "BASE.dxf"
    generar_dxf(EX, "BASE", p)
    doc = ezdxf.readfile(str(p))
    doc.header["$INSUNITS"] = 4  # mm
    doc.saveas(str(p))
    with pytest.raises(dxf_e2.ImportacionRechazada) as ei:
        dxf_e2.importar_dxf(p, LM, "FX-GEO-1", 1.0, 1.0, EX["relojes"])
    assert ei.value.errores == [{"codigo": "UNIDADES_NO_SOPORTADAS"}]


def test_xdata_faltante_o_inconsistente(tmp_path):
    import ezdxf

    p = tmp_path / "BASE.dxf"
    generar_dxf(EX, "BASE", p)
    doc = ezdxf.readfile(str(p))
    pl = next(iter(doc.modelspace().query("POLYLINE")))
    pl.discard_xdata("JEJ")
    doc.saveas(str(p))
    with pytest.raises(dxf_e2.ImportacionRechazada) as ei:
        dxf_e2.importar_dxf(p, LM, "FX-GEO-1", 1.0, 1.0, EX["relojes"])
    assert ei.value.errores[0]["codigo"] == "XDATA_INVALIDO"


def test_insercion_fuera_de_eje(tmp_path):
    import ezdxf

    p = tmp_path / "BASE.dxf"
    generar_dxf(EX, "BASE", p)
    doc = ezdxf.readfile(str(p))
    ins = next(i for i in doc.modelspace().query("INSERT") if i.dxf.name == "FX_VALVULA")
    ins.dxf.insert = (ins.dxf.insert.x, ins.dxf.insert.y + 0.5, ins.dxf.insert.z)
    doc.saveas(str(p))
    with pytest.raises(dxf_e2.ImportacionRechazada) as ei:
        dxf_e2.importar_dxf(p, LM, "FX-GEO-1", 1.0, 1.0, EX["relojes"])
    assert ei.value.errores[0]["codigo"] == "INSERCION_FUERA_DE_EJE"
    assert ei.value.errores[0]["id"] == "FX-L1-V1"
    assert ei.value.errores[0]["d_min_mm"] == pytest.approx(500.0, abs=1.0)


def test_nodo_sin_id_recibe_id_asignado():
    ex = copy.deepcopy(EX)
    ex["nodos"][1]["id"] = None
    # los tramos referencian el id original: se reasigna el mismo valor por orden de flujo
    route, _ = intercambio.a_route_model(ex, "FX-L1", "PLATAFORMA", ANCLAS)
    assert route["nodos"][1]["id"] == "FX-L1-N02"
    ex["nodos"][1]["id"] = None
    ex["nodos"][2]["id"] = "FX-L1-N02"
    with pytest.raises(intercambio.IdAsignadoColisiona):
        intercambio.a_route_model(ex, "FX-L1", "PLATAFORMA", ANCLAS)
