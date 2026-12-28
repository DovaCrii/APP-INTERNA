"""Siembra FIXTURE de Seguimiento (encargo 30, T2): solo por servicios, idempotente y fiel al oráculo."""

from __future__ import annotations

from io import StringIO

import pytest
from accounts.models import User
from design.models import ChangeSet, DesignVersion
from django.core.management import CommandError, call_command
from jej_kernel import contratos
from projects.models import Project
from seguimiento import cronograma as crono
from seguimiento.models import (
    AvanceElemento,
    ComentarioIncidencia,
    CorteAvance,
    Cronograma,
    Incidencia,
)

pytestmark = pytest.mark.django_db
ORACULO = contratos.cargar_json(contratos.DIR_FIXTURES / "cronograma" / "avance_esperado_fx.json")
MODELOS = (
    ChangeSet,
    DesignVersion,
    Cronograma,
    CorteAvance,
    AvanceElemento,
    Incidencia,
    ComentarioIncidencia,
)


def _sembrar():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())


def _conteos():
    return [m.objects.count() for m in MODELOS]


def test_dos_siembras_dejan_los_mismos_conteos_y_los_cinco_estados():
    _sembrar()
    antes = _conteos()
    _sembrar()
    assert _conteos() == antes and all(antes)
    assert set(Incidencia.objects.values_list("estado", flat=True)) == {
        "ABIERTA",
        "EN_CURSO",
        "RESUELTA",
        "CERRADA",
        "DESCARTADA",
    }
    assert all(Incidencia.objects.values_list("es_fixture", flat=True))


def test_el_corte_del_18_coincide_con_el_oraculo_y_no_cambia():
    _sembrar()
    corte = CorteAvance.objects.get(fecha_corte="2026-12-18")
    esperado = next(c for c in ORACULO["casos"] if c["fecha_corte"] == "2026-12-18")
    assert corte.resultado["estado"] == esperado["estado"]
    for clave, valor in esperado["global"].items():
        assert corte.resultado["global"][clave] == pytest.approx(valor, abs=1e-4), clave
    assert crono.auditar_corte(corte)


def test_siembra_sobre_los_datos_de_topografia():
    call_command("sembrar_topo_fx", verbosity=0)
    _sembrar()
    assert Incidencia.objects.filter(project__codigo="FX-P1").count() == 8


def test_sin_permiso_de_siembra_falla_y_no_crea_nada(settings):
    settings.SIEMBRA_FX = False
    with pytest.raises(CommandError, match="SIEMBRA_FX"):
        _sembrar()
    assert not Project.objects.exists() and not User.objects.exists()
    assert not any(_conteos())
