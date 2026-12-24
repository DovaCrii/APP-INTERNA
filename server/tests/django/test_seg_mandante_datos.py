"""Datos que recibe el Mandante (encargo 33, T2): lista blanca, sin fuentes internas y sin consultas por fila."""

from __future__ import annotations

import json
import re

import pytest
from accounts.models import Membership
from django.db import connection
from django.test.utils import CaptureQueriesContext
from jej_kernel import seguimiento as kernel
from seguimiento import mandante, presentacion, referencia, servicios
from seguimiento.models import Incidencia

from tests.django.conftest import _usuario

#: claves exactas que puede recibir una plantilla (tabla escrita a mano, ficha §4.1)
CLAVES = {
    "referencia", "titulo", "descripcion", "tipo", "prioridad", "alta", "estado", "vence", "linea",
    "elemento", "responsable", "resolucion", "motivo", "compartida_el", "novedades",
}  # fmt: skip


@pytest.fixture
def mundo(proyecto, linea, dv1, coordinador, autor, revisor):
    return {
        "co": coordinador,
        "pr": autor,
        "rv": revisor,
        "ma": _usuario("cent-mandante", proyecto, "CLIENTE_OBSERVADOR"),
        "otro": _usuario("cent-otro", proyecto, "COORDINADOR"),
    }


def _crear(proyecto, linea, mundo, **extra):
    return servicios.crear_incidencia(
        proyecto, mundo["co"], linea, "FX-L1-S01", "DEFECTO", "Título visible", "ALTA",
        mundo["pr"], descripcion="Descripción visible", **extra,
    )  # fmt: skip


def _t(inc, quien, accion, **datos):
    inc.refresh_from_db()
    return servicios.transicionar(inc, quien, accion, inc.version, datos)


def _historia_con_centinelas(proyecto, linea, mundo):
    co, pr, rv = mundo["co"], mundo["pr"], mundo["rv"]
    inc = _crear(proyecto, linea, mundo)
    servicios.comentar(inc, co, "CENT-COMENTARIO-INTERNO")
    _t(inc, co, "INICIAR")  # evento previo a compartir
    _t(inc, co, "COMPARTIR", confirmar=True)
    _t(inc, pr, "RESOLVER", resolucion="CENT-RESOLUCION-RECHAZADA")
    _t(inc, rv, "RECHAZAR_RESOLUCION", motivo="CENT-RECHAZO")
    _t(inc, co, "REASIGNAR", responsable=mundo["otro"], vence="2027-03-04")
    _t(inc, co, "DEJAR_DE_COMPARTIR", motivo="CENT-DEJAR")
    _t(inc, co, "DESCARTAR", motivo="CENT-DESCARTE")
    _t(inc, co, "REABRIR", motivo="CENT-REAPERTURA")
    _t(inc, co, "COMPARTIR", confirmar=True)
    inc.refresh_from_db()
    return inc


def test_claves_exactas_y_ninguna_fuente_interna(proyecto, linea, mundo):
    inc = _historia_con_centinelas(proyecto, linea, mundo)
    ref = referencia.de(inc)
    d = mandante.detalle(inc, ref, mundo["ma"])
    assert set(d) == CLAVES | {"comentarios"}
    assert d["referencia"] == ref and d["titulo"] == "Título visible"
    assert d["vence"] == "04-03-2027" and d["linea"] == "FX-L1" and d["elemento"] == "FX-L1-S01"
    assert d["responsable"] == "Equipo J.E.J." and d["estado"]["texto"] == "Abierta"
    assert d["comentarios"] == [] and d["resolucion"] == "" and d["motivo"] == ""
    todo = json.dumps(d, default=str, ensure_ascii=False)
    assert "CENT" not in todo and "cent-" not in todo
    assert not re.search(r"U-\d{4}|INC-\d+|\b[0-9a-f]{64}\b|route_sha|coord|autor|revisor", todo)
    assert [n["hecho"] for n in d["novedades"]] == [
        "Compartida con usted",  # la segunda vez
        "Se actualizó el responsable o el vencimiento",
        "Volvió a estar en curso",
        "Resuelta, por verificar",
        "Compartida con usted",
    ]


def test_resolucion_y_motivo_solo_los_vigentes(proyecto, linea, mundo):
    inc = _crear(proyecto, linea, mundo)
    _t(inc, mundo["co"], "COMPARTIR", confirmar=True)
    _t(inc, mundo["co"], "INICIAR")
    inc = _t(inc, mundo["pr"], "RESOLVER", resolucion="Se corrigió")
    assert mandante.detalle(inc, "R-0000000000")["resolucion"] == "Se corrigió"
    _t(inc, mundo["rv"], "RECHAZAR_RESOLUCION", motivo="interno")
    inc = _t(inc, mundo["co"], "DESCARTAR", motivo="Duplicada")
    d = mandante.detalle(inc, "R-0000000000")
    assert (
        d["motivo"] == "Duplicada"
        and d["resolucion"] == ""
        and "interno" not in json.dumps(d, default=str)
    )


def test_un_campo_nuevo_en_la_proyeccion_no_se_muestra(proyecto, linea, mundo, monkeypatch):
    inc = _crear(proyecto, linea, mundo)
    inc = _t(inc, mundo["co"], "COMPARTIR", confirmar=True)
    real = kernel.proyectar_para_mandante
    monkeypatch.setattr(
        kernel, "proyectar_para_mandante", lambda d: {**real(d), "campo_nuevo": "CENT-NUEVO"}
    )
    d = mandante.detalle(inc, "R-0000000000")
    assert set(d) == CLAVES | {"comentarios"} and "CENT-NUEVO" not in json.dumps(d, default=str)


def test_una_proyeccion_invalida_se_omite_y_activa_el_aviso(proyecto, linea, mundo):
    buena = _crear(proyecto, linea, mundo)
    _t(buena, mundo["co"], "COMPARTIR", confirmar=True)
    mala = _crear(proyecto, linea, mundo)
    Incidencia.objects.filter(pk=mala.pk).update(visibilidad="COMPARTIDA_MANDANTE")  # sin eventos
    filas, ocultas = mandante.lista(proyecto)
    assert ocultas is True and [f["referencia"] for f in filas] == [referencia.de(buena)]
    mala.refresh_from_db()
    assert mandante.detalle(mala, "R-0000000000") is None


def test_lista_sin_internas_lo_ultimo_primero_y_sin_consultas_por_fila(proyecto, linea, mundo):
    def compartida():
        inc = _crear(proyecto, linea, mundo)
        return _t(inc, mundo["co"], "COMPARTIR", confirmar=True)

    primera = compartida()
    _crear(proyecto, linea, mundo)  # interna
    with CaptureQueriesContext(connection) as una:
        filas, ocultas = mandante.lista(proyecto)
    assert len(filas) == 1 and ocultas is False
    resto = [compartida() for _ in range(9)]
    with CaptureQueriesContext(connection) as diez:
        filas, _ = mandante.lista(proyecto)
    assert len(diez) == len(una)
    assert [f["referencia"] for f in filas] == [
        referencia.de(i) for i in [*reversed(resto), primera]
    ]
    assert mandante.lista(proyecto, "CERRADA") == ([], False)


def test_autor_segun_el_rol_vigente(proyecto, linea, mundo):
    inc = _crear(proyecto, linea, mundo)
    inc = _t(inc, mundo["co"], "COMPARTIR", confirmar=True)
    otro_ma = _usuario("cent-mandante-2", proyecto, "CLIENTE_OBSERVADOR")
    for quien in (mundo["ma"], otro_ma, mundo["co"], mundo["otro"]):
        servicios.comentar(inc, quien, "hola", visible_mandante=True)

    Membership.objects.filter(user=mundo["otro"], project=proyecto).delete()
    assert [c["quien"] for c in mandante.comentarios(inc, mundo["ma"])] == [
        "Usted", "Mandante", "Equipo J.E.J.", "Participante anterior",
    ]  # fmt: skip


def test_vista_previa_no_guarda_y_coincide_con_la_pantalla(proyecto, linea, mundo):
    inc = _crear(proyecto, linea, mundo)
    version = inc.version
    previa = mandante.vista_previa(inc, "R-0000000000")
    inc.refresh_from_db()
    assert inc.visibilidad == "INTERNA" and inc.version == version
    assert [n["hecho"] for n in previa["novedades"]] == ["Compartida con usted"]
    inc = _t(inc, mundo["co"], "COMPARTIR", confirmar=True)
    assert mandante.detalle(inc, "R-0000000000") == previa


def test_toda_accion_que_puede_ver_el_mandante_tiene_texto():
    assert set(presentacion.NOVEDADES) == set(kernel.ACCIONES) - {"CREAR", "DEJAR_DE_COMPARTIR"}
