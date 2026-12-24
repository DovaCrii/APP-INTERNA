"""Aviso por versión nueva (encargo 30, T11). Datos FIXTURE de `sembrar_seguimiento_fx`."""

from __future__ import annotations

from io import StringIO

import pytest
from accounts.models import User
from design.models import DesignVersion, Line
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from jej_kernel import comparar
from projects.models import Project, ProjectParameters
from seguimiento import consultas, servicios
from seguimiento.models import Incidencia

pytestmark = pytest.mark.django_db


@pytest.fixture
def sembrado():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    return Project.objects.get(codigo="FX-P1")


def _todas(project):
    return list(Incidencia.objects.filter(project=project))


def test_la_siembra_publica_v2_y_solo_avisa_el_elemento_que_cambio(sembrado):
    assert DesignVersion.objects.get(line__codigo="FX-L1", estado="VIGENTE").numero == 2
    avisos = consultas.avisos_ancla(sembrado, _todas(sembrado))
    s05 = Incidencia.objects.get(jej_id="FX-L1-S05")
    assert list(avisos) == [s05.pk] and avisos[s05.pk]["categoria"] == "MODIFICADO"


def test_mismo_resultado_que_el_servicio(sembrado):
    avisos = consultas.avisos_ancla(sembrado, _todas(sembrado))
    for i in _todas(sembrado):
        if i.estado in ("ABIERTA", "EN_CURSO", "RESUELTA"):
            assert avisos.get(i.pk) == servicios.ancla_obsoleta(i), i.jej_id
        else:
            assert i.pk not in avisos


def test_20_incidencias_del_mismo_par_una_sola_comparacion(sembrado, monkeypatch):
    s05 = Incidencia.objects.get(jej_id="FX-L1-S05")
    llamadas = []
    real = comparar.comparar_c1
    monkeypatch.setattr(
        comparar, "comparar_c1", lambda *a, **k: llamadas.append(1) or real(*a, **k)
    )
    assert len(consultas.avisos_ancla(sembrado, [s05] * 20)) == 1
    assert len(llamadas) == 1


def test_sin_tolerancia_no_evaluado_y_la_incidencia_no_cambia(sembrado):
    s05 = Incidencia.objects.get(jej_id="FX-L1-S05")
    antes = (s05.estado, s05.version)
    par = ProjectParameters.objects.get(project=sembrado, estado="VIGENTE")
    datos = par.datos
    datos["parametros"].pop("c1_tol_pos_mm")
    ProjectParameters.objects.filter(pk=par.pk).update(datos=datos)
    assert consultas.avisos_ancla(sembrado, [s05])[s05.pk]["categoria"] == "NO_EVALUADO"
    s05.refresh_from_db()
    assert (s05.estado, s05.version) == antes


def test_el_aviso_se_lee_en_lista_detalle_y_bandeja(sembrado):
    c = Client()
    c.force_login(User.objects.get(username="fx-modelador"))
    s05 = Incidencia.objects.get(jej_id="FX-L1-S05")
    kw = {"codigo": "FX-P1"}
    lista = c.get(reverse("seg:incidencias", kwargs=kw)).content.decode()
    assert lista.count("El elemento cambió") == 1
    for url in (
        reverse("seg:incidencia", kwargs={**kw, "numero": s05.numero}),
        reverse("seg:bandeja", kwargs=kw),
    ):
        assert "cambió en la versión de diseño 2 (modificado)" in c.get(url).content.decode()


def test_control_negativo_con_una_sola_version_no_hay_aviso(sembrado):
    linea = Line.objects.get(project=sembrado, codigo="FX-L1")
    v1 = DesignVersion.objects.get(line=linea, numero=1)
    DesignVersion.objects.filter(line=linea, numero=2).update(estado="OBSOLETA")
    DesignVersion.objects.filter(pk=v1.pk).update(estado="VIGENTE")
    assert consultas.avisos_ancla(sembrado, _todas(sembrado)) == {}
