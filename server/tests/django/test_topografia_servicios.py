"""Servicios de topografía y georreferencia (T2). Todos los valores numéricos son FIXTURE marcados."""

from __future__ import annotations

import ast
import copy
import random
from pathlib import Path

import pytest
from accounts.models import Membership, User
from core.models import AuditEvent, AuditoriaInmutable
from django.core.exceptions import PermissionDenied
from django.db import connection
from jej_kernel import contratos, georref_estado
from topografia import servicios as svc
from topografia import textos
from topografia.models import (
    DerivadoTopo,
    ErrorInmutable,
    Levantamiento,
    MarcoLevantamiento,
)

EPSG_FX = 987654  # FIXTURE: código sintético, no es un EPSG real
EPSG_OTRO_FX = 987655  # FIXTURE
SHA = "a" * 64
VINC_FX = contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / "vinculo_fx.json")
TOL_VAL_FX = {  # FIXTURE: tolerancia y mínimo sintéticos
    "residuo_mm": {"valor": "5,0", "fuente": "FIXTURE: tolerancia sintética"},
    "puntos_comprobacion_min": {"valor": 3, "fuente": "FIXTURE: mínimo sintético"},
}
PTOS_OK_FX = [
    {"id": f"FX-PC-{i}", "residuo_mm": r, "fuente": "FIXTURE: punto independiente"}
    for i, r in enumerate(("1,5", "2,0", "0,8"), 1)
]
TOL_VINC_FX = {
    "residuo_2d_mm": {"valor": 5.0, "fuente": "FIXTURE: tolerancia sintética"},
    "residuo_h_mm": {"valor": 5.0, "fuente": "FIXTURE: tolerancia sintética"},
}
UNID = {"valor": "m", "fuente": "FIXTURE: declaración sintética"}
DOC = "FIXTURE: carta de declaración sintética"
VERT = {"descripcion": "FIXTURE: datum vertical sintético", "fuente": "FIXTURE: carta sintética"}


def _usuario(nombre, proyecto, rol):
    u = User.objects.create_user(nombre, password="x")
    if rol:
        Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


@pytest.fixture
def coord(proyecto):
    return _usuario("t-coord", proyecto, "COORDINADOR")


@pytest.fixture
def coord2(proyecto):
    return _usuario("t-coord2", proyecto, "DIRECCION")


@pytest.fixture
def topografo(proyecto):
    return _usuario("t-topo", proyecto, "TOPOGRAFO")


@pytest.fixture
def revisor_t(proyecto):
    return _usuario("t-rev", proyecto, "REVISOR")


@pytest.fixture
def mandante(proyecto):
    return _usuario("t-mand", proyecto, "CLIENTE_OBSERVADOR")


@pytest.fixture
def modelador(proyecto):
    return _usuario("t-mod", proyecto, "MODELADOR")


def _lev(proyecto, usuario, sha=SHA, nombre="Levantamiento FX", tipo="LAS", cabecera=None):
    lev, res = svc.registrar_levantamiento(
        proyecto, usuario, nombre=nombre, tipo=tipo, sha256=sha, cabecera=cabecera, es_fixture=True
    )
    assert res.estado == "PENDIENTE_DECLARAR"
    return lev


def _decl_a(lev, usuario, epsg=EPSG_FX, **kw):
    return svc.declarar(
        lev, usuario, caso="A", unidades_lineales=UNID, documento=DOC, epsg=epsg,
        wkt="FIXTURE: CRS sintético", crs_fuente="FIXTURE: carta sintética", vertical=VERT,
        confirmar=True, **kw,
    )  # fmt: skip


def _decl_c(lev, usuario, **kw):
    return svc.declarar(
        lev, usuario, caso="C", unidades_lineales=UNID, documento=DOC,
        sistema_local={"nombre": "Local de obra FX (FIXTURE)", "fuente": "FIXTURE: plano"},
        crs_fuente="FIXTURE: local", confirmar=True, **kw,
    )  # fmt: skip


def _foto():
    """Todo lo que una lectura o una operación rechazada no debe cambiar."""
    return (
        MarcoLevantamiento.objects.count(),
        list(MarcoLevantamiento.objects.order_by("pk").values_list("marco_id", "estado")),
        AuditEvent.objects.count(),
        Levantamiento.objects.count(),
        list(Levantamiento.objects.order_by("pk").values_list("archivado", "compartido_mandante")),
    )


# --- números es-CL ---------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("texto", "valor"),
    [
        ("1234,5", 1234.5),
        ("1234.5", 1234.5),
        ("-0,25", -0.25),
        ("0", 0.0),
        ("6000000,123456", 6000000.123456),
    ],
)
def test_leer_decimal_acepta_un_solo_separador(texto, valor):
    assert textos.leer_decimal(texto) == valor


@pytest.mark.parametrize(
    "texto", ["1.234,5,6", "1.234.567", "1.234,5", "1,234.5", "1,2,3", "12.3.4"]
)
def test_leer_decimal_rechaza_varios_separadores(texto):
    with pytest.raises(textos.NumeroInvalido) as e:
        textos.leer_decimal(texto)
    assert str(e.value) == "Use un solo separador decimal, sin separador de miles."


@pytest.mark.parametrize(
    "texto", ["", "abc", "1e5", "--1", "1 000", ",5", "5,", "nan", "inf", None, True]
)
def test_leer_decimal_rechaza_basura(texto):
    with pytest.raises(textos.NumeroInvalido) as e:
        textos.leer_decimal(texto)
    assert str(e.value) == textos.MSJ_NUMERO_INVALIDO


def test_golden_ida_y_vuelta_es_cl_float64_pantalla_copia_tecnica_con_diferencia_cero():
    for t in ("1234,5", "0,1", "-6000000,123456", "5,0", "0,000001"):
        x = textos.leer_decimal(t)
        pantalla, tecnica = textos.mostrar_decimal(x), textos.copia_tecnica(x)
        assert textos.leer_decimal(pantalla) == x and textos.leer_decimal(tecnica) == x
        assert float(tecnica) == x and "," not in tecnica and "e" not in tecnica.lower()
    rng = random.Random(20261214)  # FIXTURE: semilla fija
    for _ in range(3000):
        x = rng.uniform(-1e7, 1e7) * rng.choice((1, 1e-6, 1e-3))
        assert textos.leer_decimal(textos.mostrar_decimal(x)) == x
        assert textos.leer_decimal(textos.copia_tecnica(x)) == x


# --- declarar ----------------------------------------------------------------------------------------
def test_declarar_los_tres_casos_deriva_el_estado_con_el_kernel(proyecto, coord):
    a = _lev(proyecto, coord, sha="1" * 64)
    b = _lev(proyecto, coord, sha="2" * 64)
    c = _lev(proyecto, coord, sha="3" * 64)
    assert svc.estado_de(a) == "PENDIENTE_DECLARAR"
    ra = _decl_a(a, coord)
    rb = svc.declarar(
        b,
        coord,
        caso="B",
        unidades_lineales=UNID,
        documento=DOC,
        crs_fuente="FIXTURE",
        confirmar=True,
    )
    rc = _decl_c(c, coord)
    assert (ra.estado, rb.estado, rc.estado) == (
        "EPSG_DECLARADO",
        "SIN_GEOREFERENCIA",
        "LOCAL_DECLARADO",
    )
    for lev in (a, b, c):
        m = svc.vigente(lev)
        assert m.estado == georref_estado.derivar_estado(m.datos)  # solo la salida del kernel
        assert m.datos["estado_georreferencia"] == m.estado
        assert any(textos.FRASE_NO_VALIDADA in f for f in m.datos["que_no_demuestra"])
        assert svc.verificar_integridad(lev)
    assert svc.vigente(a).datos["declaracion"]["persona"] == f"U-{coord.pk:04d}"


@pytest.mark.parametrize("confirmar", [False, None, "si", 1, 0])
def test_declarar_sin_confirmar_es_error_y_el_estado_queda_intacto(proyecto, coord, confirmar):
    lev = _lev(proyecto, coord)
    antes = _foto()
    with pytest.raises(svc.ConfirmacionRequerida):
        svc.declarar(
            lev,
            coord,
            caso="A",
            unidades_lineales=UNID,
            documento=DOC,
            epsg=EPSG_FX,
            confirmar=confirmar,
        )
    assert _foto() == antes and svc.estado_de(lev) == "PENDIENTE_DECLARAR"


def test_declarar_sin_confirmar_tampoco_con_el_valor_por_omision(proyecto, coord):
    lev = _lev(proyecto, coord)
    with pytest.raises(svc.ConfirmacionRequerida):
        svc.declarar(lev, coord, caso="A", unidades_lineales=UNID, documento=DOC, epsg=EPSG_FX)


@pytest.mark.parametrize("origen", ["JOB", "AI", "SISTEMA"])
def test_actor_de_servicio_o_ia_no_declara_ni_con_confirmar(proyecto, coord, origen):
    lev = _lev(proyecto, coord)
    antes = _foto()
    with pytest.raises(PermissionDenied):
        _decl_a(lev, coord, origen=origen)
    assert _foto() == antes


def test_sin_usuario_sin_rol_o_con_rol_insuficiente_se_deniega(
    proyecto, coord, mandante, modelador, revisor_t
):
    lev = _lev(proyecto, coord)
    sin_membresia = _usuario("t-ext", proyecto, None)
    antes = _foto()
    for u in (None, sin_membresia, mandante, modelador, revisor_t):
        with pytest.raises(PermissionDenied):
            _decl_a(lev, u)
    assert _foto() == antes


def test_caso_a_exige_epsg_escrito_por_una_persona_y_los_otros_no_lo_admiten(proyecto, coord):
    lev = _lev(proyecto, coord)
    antes = _foto()
    with pytest.raises(svc.ErrorTopografia):
        svc.declarar(lev, coord, caso="A", unidades_lineales=UNID, documento=DOC, confirmar=True)
    with pytest.raises(svc.ErrorTopografia):
        svc.declarar(
            lev,
            coord,
            caso="B",
            unidades_lineales=UNID,
            documento=DOC,
            epsg=EPSG_FX,
            confirmar=True,
        )
    with pytest.raises(svc.ErrorTopografia):  # caso C sin nombre del sistema local
        svc.declarar(
            lev,
            coord,
            caso="C",
            unidades_lineales=UNID,
            documento=DOC,
            sistema_local={},
            confirmar=True,
        )
    with pytest.raises(svc.ErrorTopografia):  # sin documento que respalde
        svc.declarar(
            lev,
            coord,
            caso="A",
            unidades_lineales=UNID,
            documento=" ",
            epsg=EPSG_FX,
            confirmar=True,
        )
    assert _foto() == antes


def test_declarar_nunca_toma_el_epsg_de_la_cabecera_del_archivo(proyecto, coord):
    lev = _lev(proyecto, coord, cabecera={"crs_declarado": {"epsg": EPSG_OTRO_FX, "wkt": None}})
    with pytest.raises(svc.ErrorTopografia):  # el archivo trae EPSG pero la persona no lo escribió
        svc.declarar(lev, coord, caso="A", unidades_lineales=UNID, documento=DOC, confirmar=True)
    assert svc.estado_de(lev) == "PENDIENTE_DECLARAR"


def test_nueva_declaracion_baja_el_estado_y_se_anuncia(proyecto, coord, revisor_t):
    lev = _lev(proyecto, coord)
    _decl_a(lev, coord)
    r = svc.validar(
        lev, revisor_t, tolerancias=TOL_VAL_FX, puntos_comprobacion=PTOS_OK_FX, confirmar=True
    )
    assert r.estado == "EPSG_VALIDADO" and r.anuncio is None
    r2 = _decl_a(lev, coord)  # misma declaración de nuevo: versión nueva SIN validación (R3)
    assert r2.estado == "EPSG_DECLARADO" and r2.estado_anterior == "EPSG_VALIDADO"
    assert r2.anuncio and "EPSG_VALIDADO" in r2.anuncio and "EPSG_DECLARADO" in r2.anuncio
    ev = AuditEvent.objects.filter(accion="GEORREF_BAJADA").get()
    assert ev.antes == {"estado": "EPSG_VALIDADO"}
    assert svc.vigente(lev).datos["validacion"] == {"validador": None, "fecha": None}


def test_archivado_no_admite_declarar(proyecto, coord):
    lev = _lev(proyecto, coord)
    svc.archivar(lev, coord, "FIXTURE: duplicado")
    with pytest.raises(svc.ErrorTopografia):
        _decl_a(lev, coord)


# --- validar -----------------------------------------------------------------------------------------
def test_validador_igual_al_declarante_se_rechaza_y_nada_cambia(proyecto, coord):
    lev = _lev(proyecto, coord)
    _decl_a(lev, coord)
    antes = _foto()
    with pytest.raises(svc.ValidadorIgualDeclarante) as e:
        svc.validar(
            lev, coord, tolerancias=TOL_VAL_FX, puntos_comprobacion=PTOS_OK_FX, confirmar=True
        )
    assert str(e.value) == textos.MSJ_VALIDADOR_IGUAL
    assert _foto() == antes and svc.estado_de(lev) == "EPSG_DECLARADO"


@pytest.mark.parametrize("validador", ["revisor_t", "coord2"])
def test_validan_revisor_coordinador_y_direccion_distintos_del_declarante(
    proyecto, coord, revisor_t, coord2, validador
):
    lev = _lev(proyecto, coord)
    _decl_a(lev, coord)
    quien = {"revisor_t": revisor_t, "coord2": coord2}[validador]
    r = svc.validar(
        lev, quien, tolerancias=TOL_VAL_FX, puntos_comprobacion=PTOS_OK_FX, confirmar=True
    )
    assert r.estado == "EPSG_VALIDADO"
    d = svc.vigente(lev).datos
    assert d["validacion"]["validador"] == f"U-{quien.pk:04d}" != d["declaracion"]["persona"]
    assert d["crs_horizontal"]["estado"] == "VALIDADO"
    assert svc.verificar_integridad(lev)


def test_validar_controles_negativos(proyecto, coord, revisor_t, modelador, topografo):
    lev = _lev(proyecto, coord)
    _decl_a(lev, coord)
    antes = _foto()
    with pytest.raises(PermissionDenied):
        svc.validar(
            lev, modelador, tolerancias=TOL_VAL_FX, puntos_comprobacion=PTOS_OK_FX, confirmar=True
        )
    with pytest.raises(PermissionDenied):  # el topógrafo declara pero no valida
        svc.validar(
            lev, topografo, tolerancias=TOL_VAL_FX, puntos_comprobacion=PTOS_OK_FX, confirmar=True
        )
    with pytest.raises(PermissionDenied):
        svc.validar(
            lev, revisor_t, tolerancias=TOL_VAL_FX, puntos_comprobacion=PTOS_OK_FX, confirmar=True,
            origen="AI",
        )  # fmt: skip
    with pytest.raises(svc.ConfirmacionRequerida):
        svc.validar(lev, revisor_t, tolerancias=TOL_VAL_FX, puntos_comprobacion=PTOS_OK_FX)
    sin_fuente = copy.deepcopy(TOL_VAL_FX)
    sin_fuente["residuo_mm"]["fuente"] = " "
    with pytest.raises(svc.ErrorTopografia, match="fuente"):
        svc.validar(
            lev, revisor_t, tolerancias=sin_fuente, puntos_comprobacion=PTOS_OK_FX, confirmar=True
        )
    with pytest.raises(svc.ErrorTopografia, match="mínimo de puntos"):
        svc.validar(
            lev, revisor_t,
            tolerancias={**TOL_VAL_FX, "puntos_comprobacion_min": {"valor": "3,5", "fuente": "FIXTURE"}},
            puntos_comprobacion=PTOS_OK_FX, confirmar=True,
        )  # fmt: skip
    pocos = PTOS_OK_FX[:2]
    with pytest.raises(svc.ErrorTopografia, match="2 puntos"):
        svc.validar(
            lev, revisor_t, tolerancias=TOL_VAL_FX, puntos_comprobacion=pocos, confirmar=True
        )
    excede = [*PTOS_OK_FX[:2], {"id": "FX-PC-9", "residuo_mm": "55,0", "fuente": "FIXTURE"}]
    with pytest.raises(svc.ErrorTopografia, match="Residuo en FX-PC-9 supera la tolerancia"):
        svc.validar(
            lev, revisor_t, tolerancias=TOL_VAL_FX, puntos_comprobacion=excede, confirmar=True
        )
    with pytest.raises(svc.ErrorTopografia, match="datum vertical"):
        sin_vert = _lev(proyecto, coord, sha="4" * 64)
        svc.declarar(
            sin_vert, coord, caso="A", unidades_lineales=UNID, documento=DOC, epsg=EPSG_FX,
            crs_fuente="FIXTURE", confirmar=True,
        )  # fmt: skip
        svc.validar(
            sin_vert,
            revisor_t,
            tolerancias=TOL_VAL_FX,
            puntos_comprobacion=PTOS_OK_FX,
            confirmar=True,
        )
    # lo único que cambió son las filas del levantamiento auxiliar creado dentro del último bloque
    assert svc.estado_de(lev) == "EPSG_DECLARADO"
    assert _foto()[0] == antes[0] + 2  # versión inicial y declaración del auxiliar
    assert svc.estado_de(sin_vert) == "EPSG_DECLARADO"


def test_solo_un_marco_con_epsg_declarado_se_valida(proyecto, coord, revisor_t):
    lev = _lev(proyecto, coord)
    with pytest.raises(svc.ErrorTopografia):
        svc.validar(
            lev, revisor_t, tolerancias=TOL_VAL_FX, puntos_comprobacion=PTOS_OK_FX, confirmar=True
        )
    _decl_c(lev, coord)
    with pytest.raises(svc.ErrorTopografia):
        svc.validar(
            lev, revisor_t, tolerancias=TOL_VAL_FX, puntos_comprobacion=PTOS_OK_FX, confirmar=True
        )


# --- vincular ----------------------------------------------------------------------------------------
def _puntos_vinculo():
    return [
        {k: p[k] for k in ("id", "uso", "origen_m", "destino_m", "fuente")}
        for p in VINC_FX["puntos"]
    ]


def _par(proyecto, coord):
    destino = _lev(proyecto, coord, sha="d" * 64, nombre="Destino FX")
    _decl_a(destino, coord)
    origen = _lev(proyecto, coord, sha="e" * 64, nombre="Origen FX")
    _decl_c(origen, coord)
    return origen, destino


def test_vincular_confirmado_dentro_de_tolerancia_deriva_vinculado(proyecto, coord):
    origen, destino = _par(proyecto, coord)
    r = svc.vincular(
        svc.vigente(origen), svc.vigente(destino), coord, puntos=_puntos_vinculo(),
        tolerancias=TOL_VINC_FX, confirmar=True,
    )  # fmt: skip
    assert r.estado == "VINCULADO" and r.estado_anterior == "LOCAL_DECLARADO"
    m = svc.vigente(origen)
    assert (
        m.vinculo.datos["estado"] == "CONFIRMADO" and m.datos["vinculo_id"] == m.vinculo.vinculo_id
    )
    assert m.vinculo.datos["confirmacion"]["persona"] == f"U-{coord.pk:04d}"
    contratos.validar("frame-link-1", m.vinculo.datos)
    assert svc.verificar_integridad(origen)
    # R3: una declaración nueva descarta el vínculo y baja el estado, anunciándolo
    r2 = _decl_c(origen, coord)
    assert r2.estado == "LOCAL_DECLARADO" and "VINCULADO" in r2.anuncio


def test_vincular_acepta_coordenadas_es_cl_y_da_el_mismo_ajuste(proyecto, coord):
    origen, destino = _par(proyecto, coord)
    en_texto = []
    for p in _puntos_vinculo():
        q = dict(p)
        for k in ("origen_m", "destino_m"):
            q[k] = [textos.mostrar_decimal(v) for v in p[k]]
        en_texto.append(q)
    r = svc.vincular(
        svc.vigente(origen), svc.vigente(destino), coord, puntos=en_texto,
        tolerancias={k: {"valor": "5,0", "fuente": v["fuente"]} for k, v in TOL_VINC_FX.items()},
        confirmar=True,
    )  # fmt: skip
    par = r.marco.vinculo.datos["parametros"]
    for k, v in VINC_FX["parametros"].items():
        assert par[k] == pytest.approx(v, abs=1e-6)


def test_vincular_controles_negativos(proyecto, coord, revisor_t, modelador):
    origen, destino = _par(proyecto, coord)
    mo, md = svc.vigente(origen), svc.vigente(destino)
    antes = _foto()
    base = dict(puntos=_puntos_vinculo(), tolerancias=TOL_VINC_FX)
    with pytest.raises(svc.ConfirmacionRequerida):
        svc.vincular(mo, md, coord, **base)
    for u in (modelador, revisor_t):  # el revisor valida pero no confirma vínculos
        with pytest.raises(PermissionDenied):
            svc.vincular(mo, md, u, confirmar=True, **base)
    with pytest.raises(PermissionDenied):
        svc.vincular(mo, md, coord, confirmar=True, origen="AI", **base)
    mala = copy.deepcopy(base["puntos"])
    mala[-1]["destino_m"][0] += 0.05  # +50 mm en el punto de comprobación
    with pytest.raises(svc.ErrorTopografia, match=r"Residuo en FX-C1 supera la tolerancia"):
        svc.vincular(mo, md, coord, puntos=mala, tolerancias=TOL_VINC_FX, confirmar=True)
    sin_fuente = {**TOL_VINC_FX, "residuo_2d_mm": {"valor": 5.0, "fuente": ""}}
    with pytest.raises(svc.ErrorTopografia, match="fuente"):
        svc.vincular(mo, md, coord, puntos=base["puntos"], tolerancias=sin_fuente, confirmar=True)
    with pytest.raises(svc.ErrorTopografia):  # menos de 3 puntos de ajuste
        svc.vincular(
            mo, md, coord, puntos=base["puntos"][2:], tolerancias=TOL_VINC_FX, confirmar=True
        )
    with pytest.raises(svc.ErrorTopografia, match="un solo separador"):
        raro = copy.deepcopy(base["puntos"])
        raro[0]["origen_m"][0] = "1.234,5,6"
        svc.vincular(mo, md, coord, puntos=raro, tolerancias=TOL_VINC_FX, confirmar=True)
    with pytest.raises(svc.ErrorTopografia):  # el destino debe tener EPSG: se invierte el par
        svc.vincular(md, mo, coord, confirmar=True, **base)
    assert _foto() == antes and svc.estado_de(origen) == "LOCAL_DECLARADO"


# --- manifiesto, cabecera, lecturas ------------------------------------------------------------------
def test_importar_manifiesto_no_cambia_el_estado_de_nadie(proyecto, coord, topografo, mandante):
    declarado = _lev(proyecto, coord, sha="5" * 64)
    _decl_a(declarado, coord)
    otro = _lev(proyecto, coord, sha="6" * 64)
    _decl_c(otro, coord)
    estados = {m.pk: svc.estado_de(m) for m in Levantamiento.objects.all()}
    marcos = MarcoLevantamiento.objects.count()
    lev, creado = svc.importar_manifiesto(
        proyecto, topografo, {"nombre": "Manifiesto FX", "sha256": "7" * 64, "es_fixture": True}
    )
    assert creado and lev.tipo == "MANIFIESTO" and svc.estado_de(lev) == "PENDIENTE_DECLARAR"
    assert {m.pk: svc.estado_de(m) for m in Levantamiento.objects.exclude(pk=lev.pk)} == estados
    assert MarcoLevantamiento.objects.count() == marcos + 1  # solo la versión inicial del nuevo
    # reimportar uno que ya existe (y está declarado) no escribe nada y no toca su estado
    antes = _foto()
    igual, creado2 = svc.importar_manifiesto(
        proyecto, topografo, {"nombre": "Otro nombre", "sha256": "5" * 64}
    )
    assert (
        creado2 is False and igual.pk == declarado.pk and svc.estado_de(igual) == "EPSG_DECLARADO"
    )
    assert _foto() == antes
    with pytest.raises(PermissionDenied):
        svc.importar_manifiesto(proyecto, mandante, {"nombre": "X", "sha256": "8" * 64})
    with pytest.raises(PermissionDenied):
        svc.importar_manifiesto(
            proyecto, topografo, {"nombre": "X", "sha256": "8" * 64}, origen="JOB"
        )
    with pytest.raises(svc.ErrorTopografia):
        svc.importar_manifiesto(proyecto, topografo, {"nombre": "X", "sha256": "no-es-sha"})


def test_cabecera_solo_se_muestra_despues_de_declarar_y_solo_para_comparar(
    proyecto, coord, topografo
):
    cab = {"crs_declarado": {"epsg": EPSG_OTRO_FX, "wkt": None}}
    lev, _ = svc.importar_manifiesto(
        proyecto,
        topografo,
        {"nombre": "M", "sha256": "9" * 64, "cabecera": cab, "es_fixture": True},
    )
    assert svc.comparar_cabecera(lev) is None  # D-U1 (b): nada antes de confirmar la declaración
    _decl_a(lev, coord, epsg=EPSG_FX)
    c = svc.comparar_cabecera(lev)
    assert c["epsg_archivo"] == EPSG_OTRO_FX and c["epsg_declarado"] == EPSG_FX
    assert c["avisos"] == ["El CRS de la cabecera difiere del declarado"]
    assert svc.estado_de(lev) == "EPSG_DECLARADO"  # comparar no cambia nada
    _decl_a(lev, coord, epsg=EPSG_OTRO_FX)
    assert svc.comparar_cabecera(lev)["avisos"] == []


def test_ninguna_lectura_ni_job_terminado_cambia_el_estado(proyecto, coord, topografo):
    lev = _lev(proyecto, coord, cabecera={"crs_declarado": {"epsg": EPSG_FX, "wkt": None}})
    _decl_a(lev, coord)
    antes = _foto()
    for _ in range(3):  # sondeos repetidos
        svc.estado_de(lev)
        svc.vigente(lev)
        svc.comparar_cabecera(lev)
        assert svc.verificar_integridad(lev)
        georref_estado.permisos(svc.estado_de(lev))
    assert _foto() == antes
    d = svc.solicitar_derivado(lev, topografo, "COPC")
    assert d.estado == "PENDIENTE"
    svc.registrar_resultado_job(d, "TERMINADO", salida_sha256="b" * 64)
    d.refresh_from_db()
    assert d.estado == "TERMINADO" and DerivadoTopo.objects.count() == 1
    assert _foto() == antes and svc.estado_de(lev) == "EPSG_DECLARADO"
    with pytest.raises(PermissionDenied):
        svc.solicitar_derivado(lev, topografo, "COPC", origen="JOB")


# --- R3: el estado solo baja sin persona -------------------------------------------------------------
def test_el_estado_no_sube_sin_accion_humana(proyecto, coord, monkeypatch):
    lev = _lev(proyecto, coord)
    _decl_c(lev, coord)
    ver, mid = svc._siguiente(lev)
    doc = svc.vigente(lev).datos
    base = copy.deepcopy(doc)
    base["caso"], base["crs_horizontal"] = "A", {**doc["crs_horizontal"], "epsg": EPSG_FX}
    antes = _foto()
    with pytest.raises(svc.EstadoNoPuedeSubir):  # EPSG_DECLARADO > LOCAL_DECLARADO sin confirmar
        svc._guardar_version(lev, ver, mid, base, None, confirmado=False)
    assert _foto() == antes
    # reevaluar (sin persona) tampoco sube: si el cálculo diera más, pide acción humana y no escribe
    monkeypatch.setattr(georref_estado, "derivar_estado", lambda *a, **k: "EPSG_VALIDADO")
    r = svc.reevaluar(lev)
    assert r.requiere_accion_humana and not r.cambio and r.estado == "LOCAL_DECLARADO"
    assert _foto() == antes


def test_reevaluar_puede_bajar_y_lo_anuncia(proyecto, coord, monkeypatch):
    lev = _lev(proyecto, coord)
    _decl_a(lev, coord)
    assert svc.reevaluar(lev).cambio is False  # coherente: no escribe
    n = MarcoLevantamiento.objects.count()
    monkeypatch.setattr(georref_estado, "derivar_estado", lambda *a, **k: "PENDIENTE_DECLARAR")
    r = svc.reevaluar(lev)
    assert r.cambio and r.estado == "PENDIENTE_DECLARAR" and "bajó de EPSG_DECLARADO" in r.anuncio
    assert MarcoLevantamiento.objects.count() == n + 1
    ev = AuditEvent.objects.filter(accion="GEORREF_BAJADA").latest("pk")
    assert ev.origen == "SISTEMA" and ev.actor is None


# --- inmutabilidad, archivo, integridad --------------------------------------------------------------
def test_archivar_con_motivo_no_elimina_ni_toca_la_georreferencia(proyecto, coord, topografo):
    lev = _lev(proyecto, coord)
    _decl_a(lev, coord)
    antes = _foto()
    with pytest.raises(PermissionDenied):  # solo el Coordinador BIM archiva
        svc.archivar(lev, topografo, "FIXTURE: motivo")
    with pytest.raises(PermissionDenied):
        svc.archivar(lev, coord, "FIXTURE: motivo", origen="AI")
    for vacio in ("", "   ", None):
        with pytest.raises(svc.ErrorTopografia, match="motivo"):
            svc.archivar(lev, coord, vacio)
    assert _foto() == antes
    svc.archivar(lev, coord, "FIXTURE: levantamiento duplicado")
    lev.refresh_from_db()
    assert lev.archivado and lev.motivo_archivo == "FIXTURE: levantamiento duplicado"
    assert lev.archivado_por == coord and svc.estado_de(lev) == "EPSG_DECLARADO"
    with pytest.raises(svc.ErrorTopografia):
        svc.archivar(lev, coord, "otra vez")
    with pytest.raises(ErrorInmutable):
        lev.delete()
    assert Levantamiento.objects.filter(pk=lev.pk).exists()


def test_sha256_inmutable_y_marcos_de_solo_agregar(proyecto, coord):
    lev = _lev(proyecto, coord)
    lev.sha256 = "f" * 64
    with pytest.raises(ErrorInmutable):
        lev.save()
    m = svc.vigente(lev)
    m.estado = "EPSG_VALIDADO"
    with pytest.raises(AuditoriaInmutable):
        m.save()
    with pytest.raises(AuditoriaInmutable):
        MarcoLevantamiento.objects.filter(pk=m.pk).update(estado="EPSG_VALIDADO")
    with pytest.raises(AuditoriaInmutable):
        m.delete()


def test_un_estado_editado_a_mano_se_detecta(proyecto, coord):
    lev = _lev(proyecto, coord)
    _decl_a(lev, coord)
    pk = svc.vigente(lev).pk
    with connection.cursor() as cur:  # salta el ORM a propósito
        cur.execute(
            "UPDATE topografia_marcolevantamiento SET estado = %s WHERE id = %s",
            ["EPSG_VALIDADO", pk],
        )
    with pytest.raises(georref_estado.ErrorIncoherente):
        svc.verificar_integridad(lev)


def test_registrar_levantamiento_exige_topo_subir(proyecto, coord, topografo, modelador, mandante):
    for u in (modelador, mandante, None):
        with pytest.raises(PermissionDenied):
            svc.registrar_levantamiento(proyecto, u, nombre="X", tipo="LAS", sha256="c" * 64)
    lev, _ = svc.registrar_levantamiento(
        proyecto, topografo, nombre="X", tipo="COPC", sha256="c" * 64
    )
    assert lev.tipo == "COPC" and not lev.compartido_mandante
    with pytest.raises(svc.ErrorTopografia):
        svc.registrar_levantamiento(proyecto, topografo, nombre="X", tipo="DWG", sha256="d" * 64)


# --- reglas sobre el código --------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parents[2] / "topografia"


def test_los_servicios_no_traen_valores_numericos_por_defecto():
    """Regla de ingeniería: tolerancias y mínimos los entrega la persona, con fuente."""
    arbol = ast.parse((RAIZ / "servicios.py").read_text(encoding="utf-8"))
    for f in ast.walk(arbol):
        if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef):
            for d in [*f.args.defaults, *[k for k in f.args.kw_defaults if k is not None]]:
                assert not (
                    isinstance(d, ast.Constant)
                    and isinstance(d.value, int | float)
                    and not isinstance(d.value, bool)
                ), f"{f.name}: valor numérico por defecto"


def test_servicios_no_sugieren_epsg_ni_importan_la_sugerencia_de_la_cabecera():
    fuente = (RAIZ / "servicios.py").read_text(encoding="utf-8")
    assert "sugerir_declaracion" not in fuente and "crs_horizontal_sugerido" not in fuente


def test_el_estado_se_guarda_solo_como_salida_de_derivar_estado():
    fuente = (RAIZ / "servicios.py").read_text(encoding="utf-8")
    assert fuente.count("georref_estado.derivar_estado(") >= 3
    assert fuente.count("MarcoLevantamiento.objects.create(") == 1  # un único punto de escritura
    assert (
        "estado="
        not in fuente.split("MarcoLevantamiento.objects.create(")[0].split("def _guardar_version")[
            0
        ]
    )
