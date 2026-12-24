"""Declaración de avance por lote y regla de «sin cambio» (encargo 32, T1). Datos FIXTURE."""

from __future__ import annotations

import datetime as dt
from io import StringIO

import pytest
from accounts.acceso import SinPermiso
from accounts.models import User
from core.models import AuditEvent
from design.models import Line
from django.core.management import call_command
from projects.models import Project
from seguimiento import cronograma as crono
from seguimiento.models import AvanceElemento, CorteAvance, Cronograma

pytestmark = pytest.mark.django_db

HOY = dt.date(2026, 12, 31)
#: posterior al último corte sembrado (18-12): no es tardía
FECHA = dt.date(2026, 12, 23)


@pytest.fixture
def sembrado():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    project = Project.objects.get(codigo="FX-P1")
    return project, Line.objects.get(project=project, codigo="FX-L1")


def _u(nombre="fx-especialista"):
    return User.objects.get(username=nombre)


def _t(*nombres):
    return [f"FX-L1-{n}" for n in nombres]


def _declarar(project, linea, tramos, completado=True, fecha=FECHA, quien="fx-especialista", **kw):
    return crono.declarar_tramos(
        project, _u(quien), linea, tramos, completado, fecha, hoy=HOY, **kw
    )


def _cuenta():
    return (
        AvanceElemento.objects.count(),
        AuditEvent.objects.filter(accion="AVANCE_DECLARADO").count(),
    )


def test_tres_tramos_crean_tres_filas_y_tres_auditorias(sembrado):
    project, linea = sembrado
    filas, auditorias = _cuenta()
    creadas = _declarar(project, linea, _t("S07", "S08", "S09", "S08"))  # el repetido se quita
    assert [a.jej_id for a in creadas] == _t("S07", "S08", "S09")
    assert _cuenta() == (filas + 3, auditorias + 3)


@pytest.mark.parametrize("dia", [11, 18, 22])
def test_estados_declarados_coincide_con_la_vista_previa(sembrado, dia):
    project, linea = sembrado
    fecha = dt.date(2026, 12, dia)
    cron = Cronograma.objects.get(project=project)
    res = crono.vista_previa(project, _u("fx-coordinador"), linea, cron, fecha)
    estados = crono.estados_declarados(linea, fecha)
    elementos = [e for t in res["tareas"] for e in t["elementos"]]
    assert elementos
    for e in elementos:
        esperado = 2 if e["verificado"] else (1 if e["completado"] else 0)
        assert estados.get(e["id"], {"estado": 0})["estado"] == esperado, e["id"]


def test_un_tramo_malo_entre_tres_no_crea_nada(sembrado):
    project, linea = sembrado
    antes = _cuenta()
    with pytest.raises(crono.DatoInvalido):
        _declarar(project, linea, _t("S07", "S99", "S09"))
    assert _cuenta() == antes


def test_redeclarar_un_verificado_no_le_quita_la_verificacion(sembrado):
    project, linea = sembrado
    antes = _cuenta()
    with pytest.raises(crono.SinCambio) as e:
        _declarar(project, linea, _t("S07", "S01", "S02"))
    assert e.value.tramos == _t("S01", "S02") and isinstance(e.value, crono.Duplicado)
    assert _cuenta() == antes
    assert crono.estados_declarados(linea, FECHA)["FX-L1-S01"]["estado"] == 2


def test_no_completado_sin_eventos_o_ya_revertido_es_sin_cambio(sembrado):
    project, linea = sembrado
    with pytest.raises(crono.SinCambio):
        _declarar(project, linea, _t("S07"), completado=False)
    _declarar(project, linea, _t("S02"), completado=False)
    with pytest.raises(crono.SinCambio):
        _declarar(project, linea, _t("S02"), completado=False)


def test_se_acepta_una_fecha_anterior_a_una_declaracion_existente(sembrado):
    project, linea = sembrado
    # S04 se declaró el 19-12: al 10-12 no figuraba, así que declararlo cambia ese período
    _declarar(project, linea, _t("S04"), fecha=dt.date(2026, 12, 10), motivo="FIXTURE")
    assert crono.estados_declarados(linea, dt.date(2026, 12, 10))["FX-L1-S04"]["estado"] == 1


def test_tras_anular_se_puede_volver_a_declarar(sembrado):
    project, linea = sembrado
    a = AvanceElemento.objects.get(line=linea, jej_id="FX-L1-S02")
    crono.anular_avance(a, _u("fx-coordinador"), "tramo equivocado (FIXTURE)")
    assert "FX-L1-S02" not in crono.estados_declarados(linea, FECHA)
    assert len(_declarar(project, linea, _t("S02"))) == 1


def test_los_cortes_emitidos_no_cambian(sembrado):
    project, linea = sembrado
    sha = dict(CorteAvance.objects.values_list("pk", "resultado_sha256"))
    _declarar(project, linea, _t("S07", "S08"))
    _declarar(project, linea, _t("S09"), fecha=dt.date(2026, 12, 17), motivo="tardía FIXTURE")
    assert dict(CorteAvance.objects.values_list("pk", "resultado_sha256")) == sha
    assert all(crono.auditar_corte(c) for c in CorteAvance.objects.all())


@pytest.mark.parametrize(
    ("kw", "quien"),
    [
        ({"fecha": HOY + dt.timedelta(days=1)}, "fx-especialista"),
        ({"fecha": dt.date(2026, 12, 18)}, "fx-especialista"),  # tardía sin motivo
        ({"completado": "si"}, "fx-especialista"),
    ],
)
def test_un_dato_invalido_no_se_confunde_con_sin_cambio(sembrado, kw, quien):
    project, linea = sembrado
    antes = _cuenta()
    with pytest.raises(crono.DatoInvalido):
        _declarar(project, linea, _t("S02"), quien=quien, **kw)
    assert _cuenta() == antes


def test_el_revisor_no_declara_y_una_lista_vacia_no_vale(sembrado):
    project, linea = sembrado
    with pytest.raises(SinPermiso):
        _declarar(project, linea, _t("S07"), quien="fx-revisor")
    with pytest.raises(crono.DatoInvalido):
        _declarar(project, linea, [])


def test_una_declaracion_anulada_despues_no_cuenta(sembrado):
    """Control del filtro de anuladas: sin él, S01 seguiría verificado."""
    _, linea = sembrado
    a = AvanceElemento.objects.get(line=linea, jej_id="FX-L1-S01")
    crono.anular_avance(a, _u("fx-coordinador"), "FIXTURE")
    assert "FX-L1-S01" not in crono.estados_declarados(linea, FECHA)
