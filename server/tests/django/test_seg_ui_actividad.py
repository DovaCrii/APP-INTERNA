"""Actividad del proyecto en pantalla (encargo 30, T10). Datos FIXTURE."""

from __future__ import annotations

from io import StringIO

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from seguimiento import servicios
from seguimiento.models import Incidencia

pytestmark = pytest.mark.django_db


@pytest.fixture
def sembrado():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())


def _ver(consulta="", usuario="fx-coordinador"):
    c = Client()
    c.force_login(User.objects.get(username=usuario))
    return c.get(reverse("seg:actividad", kwargs={"codigo": "FX-P1"}) + consulta)


def test_fecha_del_hecho_y_de_registro_si_difieren(sembrado):
    html = _ver("?tipo=AVANCE").content.decode()
    assert "15-12-2026</h3>" in html and "registrado el" in html
    r = _ver("?tipo=INCIDENCIA")
    assert all(e["hecho"] == e["registro_fecha"] for d in r.context["dias"] for e in d["eventos"])
    assert "registrado el" not in r.content.decode()


def test_el_texto_de_los_comentarios_no_aparece(sembrado):
    inc = Incidencia.objects.first()
    u = User.objects.get(username="fx-coordinador")
    servicios.comentar(inc, u, "Comentario reservado FIXTURE")
    for consulta in ("", f"?elemento={inc.jej_id}", "?tipo=INCIDENCIA"):
        html = _ver(consulta).content.decode()
        assert "reservado" not in html and "próxima visita" not in html


def test_filtros_pagina_e_invalidos(sembrado):
    r = _ver("?elemento=FX-L1-S02&linea=FX-L1")
    textos = [e["texto"] for d in r.context["dias"] for e in d["eventos"]]
    assert textos and all("S02" in t or "INC-" in t for t in textos)
    assert _ver("?elemento=NO-HAY").context["total"] == 0
    r = _ver("?tipo=COMENTARIO")
    assert "Un filtro no es válido" in r.content.decode() and r.context["total"] > 0
    assert _ver("?pagina=99").context["pagina"] == _ver().context["paginas"]


def test_administrador_403_mandante_404(sembrado):
    from projects.models import Project

    admin = User.objects.create_user("fx-admin-act", password=None)
    Membership.objects.create(user=admin, project=Project.objects.get(codigo="FX-P1"), rol="ADMIN")
    assert _ver(usuario="fx-admin-act").status_code == 403
    assert _ver(usuario="fx-mandante").status_code == 404


def test_cada_hecho_lleva_icono_y_tipo_para_lectores(sembrado):
    html = _ver().content.decode()
    for tipo in ("Avance", "Incidencias", "Cronograma y cortes", "Diseño"):
        assert f'<span class="solo-lectores">{tipo}: </span>' in html
    assert html.count('class="seg-evento"') == html.count('class="seg-evento__texto"') > 0


def test_marca_fixture_en_actividad(sembrado):
    assert _ver().context["hay_fixture"] is True
    Incidencia.objects.filter(project__codigo="FX-P1").update(es_fixture=False)
    assert _ver().context["hay_fixture"] is False


# --- E41b T6 (V-18): el texto de la actividad vacía corresponde a su causa --------------------------------


def test_actividad_vacia_sin_filtros_no_habla_de_filtros(proyecto):
    u = User.objects.create_user("fx-sin-actividad", password=None)
    Membership.objects.create(user=u, project=proyecto, rol="COORDINADOR")
    c = Client()
    c.force_login(u)
    url = reverse("seg:actividad", kwargs={"codigo": proyecto.codigo})
    html = c.get(url).content.decode()
    assert "Aún no hay actividad en este proyecto." in html
    assert "Sin registros para estos filtros." not in html
    # control negativo: con filtro y sin resultados se mantiene el texto de los filtros
    html = c.get(url + "?elemento=NO-HAY").content.decode()
    assert "Sin registros para estos filtros." in html and "Aún no hay actividad" not in html
