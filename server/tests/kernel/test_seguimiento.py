"""T-d3: máquina de estados de incidencias. Matriz exhaustiva contra un oráculo escrito aparte."""

from __future__ import annotations

import ast
import copy
import itertools
from pathlib import Path

import pytest
from jej_kernel import contratos
from jej_kernel import seguimiento as sg

POS = contratos.cargar_json(contratos.DIR_FIXTURES / "seguimiento" / "issue_fx.json")
SUBCONJUNTOS = [frozenset(c) for n in range(4) for c in itertools.combinations(sg.RELACIONES, n)]
TS = "2026-12-13T10:00:00Z"


def esperado(estado, accion, rol, rel, vis="INTERNA") -> bool:
    """Oráculo literal de la ficha (no consulta TRANSICIONES)."""
    if rol not in ("CO", "PR", "RV"):
        return False  # AD no opera; MA solo lectura
    A, R, X = "AUTOR" in rel, "RESPONSABLE" in rel, "RESUELTA_POR" in rel
    if accion == "CREAR":
        return False  # con estado existente nunca; la creación se prueba aparte
    if accion == "INICIAR":
        return estado == "ABIERTA" and (rol == "CO" or R)
    if accion == "RESOLVER":
        return estado == "EN_CURSO" and (rol == "CO" or R)
    if accion in ("VERIFICAR_CERRAR", "RECHAZAR_RESOLUCION"):
        return estado == "RESUELTA" and (rol in ("RV", "CO") or A) and not X
    if accion == "DESCARTAR":
        return estado in ("ABIERTA", "EN_CURSO") and rol in ("CO", "RV") and not R
    if accion == "REABRIR":
        return estado in ("CERRADA", "DESCARTADA") and rol in ("CO", "RV")
    if accion == "REASIGNAR":
        return estado in ("ABIERTA", "EN_CURSO") and (rol == "CO" or A)
    if accion == "COMPARTIR":
        return rol == "CO" and vis == "INTERNA"
    if accion == "DEJAR_DE_COMPARTIR":
        return rol == "CO" and vis == "COMPARTIDA_MANDANTE"
    raise AssertionError(accion)


VIS = ("INTERNA", "COMPARTIDA_MANDANTE")


def test_la_matriz_cubre_5_estados_10_acciones_5_roles_relaciones_y_visibilidad():
    assert len(sg.ESTADOS) == 5 and len(sg.ACCIONES) == 10 and len(sg.ROLES) == 5
    assert set(sg.TRANSICIONES) == set(sg.ACCIONES)
    casos = list(itertools.product(sg.ESTADOS, sg.ACCIONES, sg.ROLES, SUBCONJUNTOS, VIS))
    assert len(casos) == 5 * 10 * 5 * 8 * 2
    permitidos = 0
    for estado, accion, rol, rel, vis in casos:
        got = sg.evaluar(estado, accion, rol, rel, vis)
        assert got.permitido == esperado(estado, accion, rol, rel, vis), (
            estado,
            accion,
            rol,
            set(rel),
            vis,
        )
        assert got.permitido or got.motivo  # toda negación explica el motivo
        permitidos += got.permitido
    assert permitidos > 0


def test_cada_tercero_sin_relacion_ejemplos_literales():
    assert sg.evaluar("ABIERTA", "INICIAR", "PR", {"RESPONSABLE"}).permitido
    assert not sg.evaluar("ABIERTA", "INICIAR", "PR", set()).permitido
    assert sg.evaluar("RESUELTA", "VERIFICAR_CERRAR", "PR", {"AUTOR"}).permitido  # el autor puede
    assert not sg.evaluar("RESUELTA", "VERIFICAR_CERRAR", "RV", {"RESUELTA_POR"}).permitido
    assert not sg.evaluar("RESUELTA", "VERIFICAR_CERRAR", "CO", {"AUTOR", "RESUELTA_POR"}).permitido
    assert not sg.evaluar("EN_CURSO", "DESCARTAR", "CO", {"RESPONSABLE"}).permitido
    for a in sg.ACCIONES:
        assert not sg.evaluar("ABIERTA", a, "AD", sg.RELACIONES).permitido  # Administrador no opera
        assert not sg.evaluar("ABIERTA", a, "MA", sg.RELACIONES).permitido  # Mandante no opera


def test_crear_solo_desde_cero_y_por_rol():
    for rol in sg.ROLES:
        assert sg.evaluar(None, "CREAR", rol).permitido == (rol in ("CO", "PR", "RV"))
    assert not sg.evaluar("ABIERTA", "CREAR", "CO").permitido
    for a in sg.ACCIONES:
        if a != "CREAR":
            assert not sg.evaluar(
                None, a, "CO", sg.RELACIONES
            ).permitido  # nada sobre algo inexistente


def test_acciones_o_estados_desconocidos_se_niegan():
    assert not sg.evaluar("ABIERTA", "BORRAR", "CO").permitido
    assert not sg.evaluar("ABIERTA", "INICIAR", "ROOT").permitido
    assert not sg.evaluar("FANTASMA", "INICIAR", "CO").permitido


def test_destinos_de_mover_a_solo_incluye_permitidos():
    assert sg.destinos_permitidos("ABIERTA", "CO") == ["EN_CURSO", "DESCARTADA"]
    assert sg.destinos_permitidos("EN_CURSO", "PR", {"RESPONSABLE"}) == ["RESUELTA"]
    assert sg.destinos_permitidos("RESUELTA", "RV") == ["CERRADA", "EN_CURSO"]
    assert sg.destinos_permitidos("RESUELTA", "RV", {"RESUELTA_POR"}) == []
    assert sg.destinos_permitidos("ABIERTA", "MA") == []


# --- aplicar
def _inc(estado="ABIERTA", **personas):
    d = copy.deepcopy(POS)
    d.update(estado=estado, resolucion="", motivo="", version=1)
    d["personas"] = {
        "autor": "U-0001",
        "responsable": "U-0002",
        "resuelta_por": None,
        "cerrada_por": None,
    }
    d["personas"].update(personas)
    d["historial"] = d["historial"][:1]
    return d


def test_flujo_completo_valida_contra_el_contrato_en_cada_paso():
    i = _inc()
    pasos = [
        ("INICIAR", "U-0002", "PR", {}),
        ("RESOLVER", "U-0002", "PR", {"resolucion": "Reubicado (FIXTURE)."}),
        ("VERIFICAR_CERRAR", "U-0003", "RV", {}),
        ("REABRIR", "U-0004", "CO", {"motivo": "Reapareció."}),
    ]
    estados = []
    for accion, actor, rol, datos in pasos:
        i = sg.aplicar(i, accion, actor, rol, TS, datos)
        assert contratos.errores("issue-1", i) == [] and sg.errores_semanticos(i) == []
        estados.append(i["estado"])
    assert estados == ["EN_CURSO", "RESUELTA", "CERRADA", "ABIERTA"]
    assert i["version"] == 5 and len(i["historial"]) == 5
    assert i["personas"]["resuelta_por"] is None and i["resolucion"] == ""


def test_verificar_registra_cerrada_por_y_resolver_registra_resuelta_por():
    i = sg.aplicar(_inc("EN_CURSO"), "RESOLVER", "U-0002", "PR", TS, {"resolucion": "ok"})
    assert i["personas"]["resuelta_por"] == "U-0002"
    j = sg.aplicar(i, "VERIFICAR_CERRAR", "U-0003", "RV", TS)
    assert j["personas"]["cerrada_por"] == "U-0003" and j["estado"] == "CERRADA"


def test_no_permitido_no_modifica_y_lanza_con_motivo():
    i = _inc("RESUELTA", resuelta_por="U-0002")
    antes = copy.deepcopy(i)
    with pytest.raises(sg.TransicionInvalida, match="quien resolvió"):
        sg.aplicar(i, "VERIFICAR_CERRAR", "U-0002", "RV", TS)
    assert i == antes


@pytest.mark.parametrize(
    ("estado", "accion", "actor", "rol"),
    [
        ("EN_CURSO", "RESOLVER", "U-0002", "PR"),
        ("ABIERTA", "DESCARTAR", "U-0004", "CO"),
        ("CERRADA", "REABRIR", "U-0004", "CO"),
    ],
)
def test_texto_obligatorio(estado, accion, actor, rol):
    i = _inc(estado)
    for datos in ({}, {"resolucion": "  ", "motivo": ""}):
        with pytest.raises(sg.TransicionInvalida, match="texto obligatorio"):
            sg.aplicar(i, accion, actor, rol, TS, datos)


def test_rechazar_resolucion_vuelve_a_en_curso_con_motivo():
    i = _inc("RESUELTA", resuelta_por="U-0002")
    i["resolucion"] = "ok"
    j = sg.aplicar(i, "RECHAZAR_RESOLUCION", "U-0003", "RV", TS, {"motivo": "Falta evidencia."})
    assert j["estado"] == "EN_CURSO" and j["personas"]["resuelta_por"] is None
    assert j["historial"][-1]["nota"] == "Falta evidencia."
    assert contratos.errores("issue-1", j) == []


def test_descartar_exige_motivo_y_no_el_responsable():
    i = _inc("ABIERTA")
    with pytest.raises(sg.TransicionInvalida):
        sg.aplicar(i, "DESCARTAR", "U-0002", "CO", TS, {"motivo": "x"})  # CO pero es el responsable
    j = sg.aplicar(i, "DESCARTAR", "U-0004", "CO", TS, {"motivo": "Duplicada."})
    assert j["estado"] == "DESCARTADA" and j["motivo"] == "Duplicada."
    assert contratos.errores("issue-1", j) == []


def test_reasignar_y_compartir_no_cambian_el_estado_y_se_auditan():
    i = _inc("EN_CURSO")
    j = sg.aplicar(
        i, "REASIGNAR", "U-0001", "PR", TS, {"responsable": "U-0005", "vence": "2026-12-30"}
    )
    assert (
        j["estado"] == "EN_CURSO"
        and j["personas"]["responsable"] == "U-0005"
        and j["vence"] == "2026-12-30"
    )
    assert "U-0005" in j["historial"][-1]["nota"]
    with pytest.raises(sg.TransicionInvalida):
        sg.aplicar(i, "REASIGNAR", "U-0001", "PR", TS, {})
    with pytest.raises(sg.TransicionInvalida):
        sg.aplicar(i, "REASIGNAR", "U-0001", "PR", TS, {"responsable": ""})
    k = sg.aplicar(i, "COMPARTIR", "U-0004", "CO", TS)
    assert k["visibilidad"] == "COMPARTIDA_MANDANTE" and k["estado"] == "EN_CURSO"
    with pytest.raises(sg.TransicionInvalida):
        sg.aplicar(i, "COMPARTIR", "U-0001", "PR", TS)


def test_crear_exige_responsable_y_rol():
    base = {
        k: POS[k]
        for k in (
            "id",
            "proyecto",
            "tipo",
            "titulo",
            "descripcion",
            "prioridad",
            "visibilidad",
            "ancla",
            "vence",
            "relojes",
            "es_fixture",
        )
    }
    inc = sg.crear(base, "U-0001", "PR", TS, "U-0002")
    assert (
        inc["estado"] == "ABIERTA"
        and inc["version"] == 1
        and contratos.errores("issue-1", inc) == []
    )
    with pytest.raises(sg.TransicionInvalida):
        sg.crear(base, "U-0001", "PR", TS, None)
    with pytest.raises(sg.TransicionInvalida):
        sg.crear(base, "U-0001", "MA", TS, "U-0002")
    with pytest.raises(sg.TransicionInvalida):
        sg.crear(base, "U-0001", "AD", TS, "U-0002")


def test_errores_semanticos_cerrada_por_igual_resuelta_por():
    i = _inc("CERRADA", resuelta_por="U-0002", cerrada_por="U-0002")
    i["resolucion"] = "ok"
    assert contratos.errores("issue-1", i) == []  # el esquema no lo ve
    assert any("igual" in e for e in sg.errores_semanticos(i))
    assert sg.errores_semanticos(_inc("CERRADA", resuelta_por="U-0002", cerrada_por="U-0003")) == []
    assert sg.errores_semanticos(_inc("CERRADA", resuelta_por="U-0002")) != []


def test_sin_imports_de_django_ni_de_otros_paquetes():
    fuente = Path(sg.__file__).read_text(encoding="utf-8")
    mods = set()
    for n in ast.walk(ast.parse(fuente)):
        if isinstance(n, ast.Import):
            mods |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            mods.add(n.module.split(".")[0])
    # `jej_kernel` solo para validar la vista del mandante contra issue/1 (mismo paquete, Python puro).
    assert mods <= {"__future__", "copy", "dataclasses", "jej_kernel"}


# --- ADR 0030: dejar de compartir y vista del mandante
def _compartida(*pasos):
    """Incidencia ABIERTA a la que se aplican (accion, actor, rol, datos) en orden."""
    i = _inc("ABIERTA")
    for n, (accion, actor, rol, datos) in enumerate(pasos):
        i = sg.aplicar(i, accion, actor, rol, f"2026-12-{14 + n}T10:00:00Z", datos)
    return i


def test_compartir_repetido_se_deniega_y_dejar_de_compartir_exige_motivo_y_estar_compartida():
    i = _inc("ABIERTA")
    assert (
        sg.evaluar("ABIERTA", "DEJAR_DE_COMPARTIR", "CO", visibilidad="INTERNA").permitido is False
    )
    k = sg.aplicar(i, "COMPARTIR", "U-0004", "CO", TS)
    with pytest.raises(sg.TransicionInvalida, match="Ya está compartida"):
        sg.aplicar(k, "COMPARTIR", "U-0004", "CO", TS)
    with pytest.raises(sg.TransicionInvalida, match="motivo"):
        sg.aplicar(k, "DEJAR_DE_COMPARTIR", "U-0004", "CO", TS, {})
    with pytest.raises(sg.TransicionInvalida):
        sg.aplicar(k, "DEJAR_DE_COMPARTIR", "U-0004", "CO", TS, {"motivo": "  "})
    for rol in ("PR", "RV", "MA", "AD"):  # solo el Coordinador
        with pytest.raises(sg.TransicionInvalida):
            sg.aplicar(k, "DEJAR_DE_COMPARTIR", "U-0001", rol, TS, {"motivo": "x"})
    j = sg.aplicar(k, "DEJAR_DE_COMPARTIR", "U-0004", "CO", TS, {"motivo": "por error"})
    assert j["visibilidad"] == "INTERNA" and j["historial"][-1]["nota"] == "por error"
    assert contratos.errores("issue-1", j) == []


def test_proyeccion_sin_eventos_anteriores_al_primer_compartir_ni_internos():
    i = _compartida(
        ("INICIAR", "U-0002", "PR", {}),  # evento INTERNO
        ("COMPARTIR", "U-0004", "CO", {}),
        ("RESOLVER", "U-0002", "PR", {"resolucion": "visible-1"}),
        ("RECHAZAR_RESOLUCION", "U-0004", "RV", {"motivo": "visible-2"}),
        ("DEJAR_DE_COMPARTIR", "U-0004", "CO", {"motivo": "secreto-1"}),
        ("REASIGNAR", "U-0004", "CO", {"responsable": "U-0005"}),  # interno
        ("COMPARTIR", "U-0004", "CO", {}),
    )
    v = sg.proyectar_para_mandante(i)
    acciones = [e["accion"] for e in v["historial"]]
    assert acciones == ["COMPARTIR", "RESOLVER", "RECHAZAR_RESOLUCION", "COMPARTIR"]
    texto = str(v)
    assert "secreto-1" not in texto and "CREAR" not in acciones and "INICIAR" not in acciones
    assert "REASIGNAR" not in acciones and "DEJAR_DE_COMPARTIR" not in acciones
    assert i["historial"][0]["accion"] == "CREAR"  # el original no se modifica
    assert contratos.errores("issue-1", v) == []


def test_proyeccion_decide_por_orden_y_no_por_ts():
    i = _compartida(("COMPARTIR", "U-0004", "CO", {}), ("INICIAR", "U-0002", "PR", {}))
    i["historial"][1]["ts"] = "2000-01-01T00:00:00Z"  # un ts raro no cambia el orden
    i["historial"][2]["ts"] = "1999-01-01T00:00:00Z"
    assert [e["accion"] for e in sg.proyectar_para_mandante(i)["historial"]] == [
        "COMPARTIR",
        "INICIAR",
    ]


def test_proyeccion_de_incidencia_interna_o_sin_eventos_compartidos_falla():
    with pytest.raises(sg.ProyeccionInvalida):
        sg.proyectar_para_mandante(_inc("ABIERTA"))
    rota = _compartida(("COMPARTIR", "U-0004", "CO", {}))
    rota["historial"] = rota["historial"][:1]  # visibilidad compartida pero sin evento COMPARTIR
    with pytest.raises(sg.ProyeccionInvalida):
        sg.proyectar_para_mandante(rota)


def test_fixture_compartida_se_proyecta():
    c = contratos.cargar_json(contratos.DIR_FIXTURES / "seguimiento" / "issue_compartida_fx.json")
    assert [e["accion"] for e in sg.proyectar_para_mandante(c)["historial"]] == [
        "COMPARTIR",
        "COMPARTIR",
    ]  # un evento por periodo compartido; el interno intermedio no aparece


def test_sin_dato_de_visibilidad_compartir_y_dejar_de_compartir_se_deniegan():
    assert sg.evaluar("ABIERTA", "COMPARTIR", "CO").permitido is False
    assert sg.evaluar("ABIERTA", "DEJAR_DE_COMPARTIR", "CO").permitido is False
    assert sg.evaluar("ABIERTA", "COMPARTIR", "CO", visibilidad="INTERNA").permitido is True


def test_proyeccion_mandante_ignora_estado_georreferencia_del_cliente():
    """H1: el estado que trae el punto (cliente) no desbloquea coordenadas para el Mandante."""
    i = _compartida(("COMPARTIR", "U-0004", "CO", {}))
    i["ancla"]["punto"] = {
        "e_m": 1.0, "n_m": 2.0, "el_m": 3.0, "marco": "PROYECTADO_ENEL_M",
        "estado_georreferencia": "EPSG_VALIDADO", "georeference_id": "FX-GEO-1",
        "georef_validada": True,
    }  # fmt: skip
    assert sg.estado_georreferencia_verificado(i["ancla"]) is None
    assert "punto" not in sg.proyectar_para_mandante(i)["ancla"]
    assert "punto" in i["ancla"]  # la incidencia original (roles internos) no se altera
