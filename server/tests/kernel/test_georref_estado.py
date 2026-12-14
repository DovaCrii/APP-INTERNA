"""georref_estado (G1-T4): estado derivado, R1/R2, permisos, matriz 6x6 y comparables. Todo FIXTURE."""

import copy
import itertools

import pytest
from jej_kernel import contratos
from jej_kernel import georref_estado as ge

G = contratos.DIR_FIXTURES / "georref"


def _m(n):
    return contratos.cargar_json(G / f"marco_{n}_fx.json")


PEND, SINGEO, LOCAL, VINC = _m("pendiente"), _m("sin_georref"), _m("local"), _m("vinculado")
DECL, VALID = _m("epsg_declarado"), _m("epsg_validado")
LINK = contratos.cargar_json(G / "vinculo_fx.json")
MATRIZ = contratos.cargar_json(G / "matriz_permisos.json")


def test_estado_derivado_de_cada_fixture():
    assert ge.derivar_estado(PEND) == "PENDIENTE_DECLARAR"
    assert ge.derivar_estado(SINGEO) == "SIN_GEOREFERENCIA"
    assert ge.derivar_estado(LOCAL) == "LOCAL_DECLARADO"
    assert ge.derivar_estado(VINC, LINK, DECL) == "VINCULADO"
    assert ge.derivar_estado(DECL) == "EPSG_DECLARADO"
    assert ge.derivar_estado(VALID) == "EPSG_VALIDADO"


def test_cada_fixture_es_coherente_con_su_estado_copiado():
    for m, args in (
        (PEND, ()),
        (SINGEO, ()),
        (LOCAL, ()),
        (VINC, (LINK, DECL)),
        (DECL, ()),
        (VALID, ()),
    ):
        assert ge.verificar_marco(m, *args) == m["estado_georreferencia"]


def test_r1_sin_declaracion_no_hay_estado_mas_alla_de_pendiente():
    for base in (DECL, SINGEO, LOCAL, VALID):
        x = copy.deepcopy(base)
        x["declaracion"] = None
        assert ge.derivar_estado(x) == "PENDIENTE_DECLARAR"
    x = copy.deepcopy(DECL)
    x["caso"] = "PENDIENTE"
    assert ge.derivar_estado(x) == "PENDIENTE_DECLARAR"


def test_r2_estado_copiado_distinto_del_derivado_se_rechaza():
    for estado in ge.ESTADOS:
        x = copy.deepcopy(DECL)
        x["estado_georreferencia"] = estado
        if estado == "EPSG_DECLARADO":
            assert ge.verificar_marco(x) == estado
        else:
            with pytest.raises(ge.ErrorIncoherente):
                ge.verificar_marco(x)


def test_falta_la_frase_obligatoria_fuera_de_validado():
    x = copy.deepcopy(DECL)
    x["que_no_demuestra"] = ["otra cosa"]
    with pytest.raises(ge.ErrorIncoherente, match="NO validada"):
        ge.verificar_marco(x)
    y = copy.deepcopy(VALID)  # en EPSG_VALIDADO la frase no es obligatoria
    y["que_no_demuestra"] = ["otra cosa"]
    assert ge.verificar_marco(y) == "EPSG_VALIDADO"


def test_validador_igual_al_declarante_se_rechaza():
    x = copy.deepcopy(VALID)
    x["validacion"]["validador"] = x["declaracion"]["persona"]
    assert ge.derivar_estado(x) == "EPSG_DECLARADO"
    with pytest.raises(ge.ErrorIncoherente):
        ge.verificar_marco(x)  # afirma EPSG_VALIDADO


@pytest.mark.parametrize(
    "cambio",
    [
        lambda m: m["puntos_comprobacion"].pop(),  # menos puntos que el mínimo con fuente
        lambda m: m["puntos_comprobacion"][0].update(
            residuo_mm=999.0
        ),  # residuo sobre la tolerancia
        lambda m: m["tolerancias"].update(residuo_mm=None),  # sin tolerancia con fuente
        lambda m: m["tolerancias"].update(puntos_comprobacion_min=None),
        lambda m: m["crs_vertical"].update(descripcion="PENDIENTE"),
        lambda m: m["crs_vertical"].update(fuente=""),
        lambda m: m["validacion"].update(fecha=None),
        lambda m: m["validacion"].update(validador=None),
    ],
)
def test_no_hay_validacion_si_falta_un_requisito(cambio):
    x = copy.deepcopy(VALID)
    cambio(x)
    assert ge.derivar_estado(x) == "EPSG_DECLARADO"


def test_vinculado_exige_vinculo_confirmado_en_tolerancia_hacia_marco_absoluto():
    assert ge.derivar_estado(VINC) == "LOCAL_DECLARADO"  # sin vínculo ni destino
    assert ge.derivar_estado(VINC, LINK) == "LOCAL_DECLARADO"  # sin destino
    prop = copy.deepcopy(LINK)
    prop["estado"], prop["confirmacion"] = "PROPUESTO", None
    assert ge.derivar_estado(VINC, prop, DECL) == "LOCAL_DECLARADO"
    fuera = copy.deepcopy(LINK)
    fuera["tolerancias"]["residuo_2d_mm"]["valor"] = 1e-9
    assert ge.derivar_estado(VINC, fuera, DECL) == "LOCAL_DECLARADO"
    alterado = copy.deepcopy(LINK)
    alterado["puntos"][0]["destino_m"][0] += 0.2
    assert (
        ge.derivar_estado(VINC, alterado, DECL) == "LOCAL_DECLARADO"
    )  # residuos guardados ya no cuadran
    assert ge.derivar_estado(VINC, LINK, LOCAL) == "LOCAL_DECLARADO"  # destino no absoluto
    otro = copy.deepcopy(VINC)
    otro["vinculo_id"] = "FX-OTRO"
    assert ge.derivar_estado(otro, LINK, DECL) == "LOCAL_DECLARADO"
    assert ge.derivar_estado(DECL, LINK, VALID) == "EPSG_DECLARADO"  # el caso A no se vincula


def test_georef_fx_validada_es_incoherente_r2():
    geo = contratos.cargar_json(contratos.DIR_FIXTURES / "visor_fx" / "georef_fx_validada.json")
    with pytest.raises(ge.ErrorIncoherente):
        ge.verificar_georeference(geo)
    geo["validacion"] = {"estado": "PENDIENTE", "validador": None, "fecha": None}
    assert (
        ge.verificar_georeference(geo) == "PENDIENTE_DECLARAR"
    )  # control: sin la afirmación es coherente
    geo["estado_georreferencia"] = "EPSG_DECLARADO"
    with pytest.raises(ge.ErrorIncoherente):
        ge.verificar_georeference(geo)


def test_georef_fx_validada_es_excepcion_explicita_del_paquete():
    """H2: el fixture por defecto del visor (georef-validada.json del paquete) es una excepcion conocida a R2:
    validacion VALIDADO con epsg null. Esta prueba la fija; si alguien corrige el fixture (EPSG_DECLARADO) o lo
    empeora, debe actualizar este test y la nota de jej_paquete/visor_fx.py a proposito."""
    geo = contratos.cargar_json(contratos.DIR_FIXTURES / "visor_fx" / "georef_fx_validada.json")
    assert geo["validacion"]["estado"] == "VALIDADO" and geo["crs_horizontal"]["epsg"] is None
    with pytest.raises(ge.ErrorIncoherente):
        ge.verificar_georeference(geo)


def test_permisos_por_estado_y_matriz_completa():
    assert list(MATRIZ["permisos"]) == list(ge.ESTADOS)
    for e in ge.ESTADOS:
        p = ge.permisos(e)
        assert p["medir_distancias"] is True
        assert (p["coordenadas_absolutas"] != "NO") is (e in ge.ABSOLUTOS)
        assert p["coordenadas_locales"] is (e not in ge.ABSOLUTOS)
        assert p["coordenadas_mandante"] is p["exportar_sig"] is (e == "EPSG_VALIDADO")
    assert ge.permisos("EPSG_DECLARADO")["coordenadas_absolutas"] == "SI_CON_AVISO"
    assert ge.permisos("EPSG_VALIDADO")["coordenadas_absolutas"] == "SI"
    with pytest.raises(ValueError):
        ge.permisos("VALIDADO")


def test_matriz_6x6_exhaustiva():
    m = MATRIZ["comparacion_marcos_distintos_mismo_crs"]
    assert set(m) == set(ge.ESTADOS) and all(set(f) == set(ge.ESTADOS) for f in m.values())
    esperados = 0
    for a, b in itertools.product(ge.ESTADOS, repeat=2):
        assert ge.comparable_por_estados(a, b) == m[a][b], (a, b)
        esperados += m[a][b] == "PRELIMINAR"
    assert esperados == 4  # solo EPSG_DECLARADO y EPSG_VALIDADO entre sí


def test_comparables_reglas():
    assert ge.comparables(DECL, DECL) == {
        "comparable": True,
        "via": "MISMO_MARCO",
        "preliminar": False,
        "motivo": "",
    }
    otro = copy.deepcopy(DECL)
    otro["id"] = "FX-MARCO-9"
    r = ge.comparables(DECL, otro)
    assert r["comparable"] and r["via"] == "MISMO_CRS" and r["preliminar"] is True
    # vertical sin declarar: no es el mismo CRS vertical
    sin_v = copy.deepcopy(DECL), copy.deepcopy(otro)
    for m in sin_v:
        m["crs_vertical"]["descripcion"] = "PENDIENTE"
    assert ge.comparables(*sin_v) == {
        "comparable": False,
        "via": None,
        "preliminar": False,
        "motivo": "marcos distintos",
    }
    # otro EPSG horizontal
    dist = copy.deepcopy(otro)
    dist["crs_horizontal"]["epsg"] = 987655
    assert not ge.comparables(DECL, dist)["comparable"]
    # estados no absolutos: nunca por CRS
    assert not ge.comparables(LOCAL, SINGEO)["comparable"]
    # vínculo confirmado entre ambos (en cualquier orden); propuesto no vale
    assert ge.comparables(VINC, DECL, [LINK])["via"] == "VINCULO"
    assert ge.comparables(DECL, VINC, [LINK])["via"] == "VINCULO"
    prop = dict(LINK, estado="PROPUESTO")
    assert not ge.comparables(VINC, DECL, [prop])["comparable"]
