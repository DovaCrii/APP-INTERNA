"""Entradas inválidas y casos de la revisión de las pantallas de Seguimiento (encargo 30). Datos FIXTURE."""

from __future__ import annotations

from io import StringIO

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from projects.models import Project, ProjectParameters
from seguimiento import presentacion, servicios
from seguimiento.models import Incidencia

pytestmark = pytest.mark.django_db

KW = {"codigo": "FX-P1"}


@pytest.fixture
def sembrado():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())


def _cliente(usuario="fx-coordinador"):
    c = Client()
    c.force_login(User.objects.get(username=usuario))
    return c


def _detalle(inc):
    return reverse("seg:incidencia", kwargs={**KW, "numero": inc.numero})


@pytest.mark.parametrize("consulta", ["?pagina=%C2%B2", "?q=%00", "?elemento=%00"])
def test_filtros_con_caracteres_raros_no_dan_500(sembrado, consulta):
    for nombre in ("seg:incidencias", "seg:actividad", "seg:avance"):
        assert _cliente().get(reverse(nombre, kwargs=KW) + consulta).status_code == 200


def test_post_con_nul_o_superindice_no_da_500(sembrado):
    inc = Incidencia.objects.get(numero=2)
    c = _cliente()
    r = c.post(_detalle(inc), {"accion": "COMENTAR", "texto": "a\x00b"})
    assert r.status_code == 422 and inc.comentarios.count() == 0
    assert c.post(_detalle(inc), {"accion": "INICIAR", "version": "²"}).status_code == 422
    avance = reverse("seg:avance", kwargs=KW)
    assert c.post(avance, {"accion": "VERIFICAR", "declaracion": "²"}).status_code == 404
    antes = Incidencia.objects.count()
    r = c.post(reverse("seg:crear", kwargs=KW), {"linea": "FX-L1", "titulo": "a\x00"})
    assert r.status_code == 422 and Incidencia.objects.count() == antes


def test_cambiar_solo_el_vencimiento_no_reasigna_si_el_responsable_ya_no_opera(sembrado):
    inc = Incidencia.objects.get(numero=2)
    actual = inc.responsable_id
    Membership.objects.filter(project__codigo="FX-P1", user_id=actual).delete()
    html = _cliente().get(_detalle(inc)).content.decode()
    assert f'value="U-{actual:04d}" selected' in html and "(ya no opera incidencias)" in html
    r = _cliente().post(
        _detalle(inc),
        {"accion": "REASIGNAR", "version": inc.version, "responsable": f"U-{actual:04d}",
         "vence": "2026-12-30"},
    )  # fmt: skip
    assert r.status_code == 302
    inc.refresh_from_db()
    assert inc.responsable_id == actual and inc.vence.isoformat() == "2026-12-30"
    html = _cliente().get(_detalle(inc)).content.decode()
    assert "Vencimiento: antes " in html and "-> " not in html and "-&gt;" not in html


def test_nota_de_reasignacion_en_texto():
    nota = "responsable U-0002 -> U-0003; vence None -> 2026-12-30"
    assert presentacion.nota_reasignacion(nota, {"U-0002": "a", "U-0003": "b"}) == (
        "Responsable: antes a, ahora b. Vencimiento: antes sin fecha, ahora 30-12-2026."
    )


def test_sin_tolerancia_la_lista_no_afirma_un_cambio(sembrado):
    par = ProjectParameters.objects.get(
        project=Project.objects.get(codigo="FX-P1"), estado="VIGENTE"
    )
    datos = par.datos
    datos["parametros"].pop("c1_tol_pos_mm")
    ProjectParameters.objects.filter(pk=par.pk).update(datos=datos)
    html = _cliente().get(reverse("seg:incidencias", kwargs=KW)).content.decode()
    assert "Cambio no evaluado" in html and "El elemento cambió" not in html


def test_en_un_conflicto_no_se_pierde_lo_escrito(sembrado):
    inc = Incidencia.objects.get(numero=3)  # en curso
    u = User.objects.get(username="fx-coordinador")
    version = inc.version
    servicios.transicionar(
        inc, u, "RESOLVER", version, {"resolucion": "Resuelta por otra persona."}
    )
    r = _cliente().post(
        _detalle(inc), {"accion": "RESOLVER", "version": version, "texto": "Mi texto FIXTURE"}
    )
    html = r.content.decode()
    assert r.status_code == 409 and "Texto que no se guardó" in html and "Mi texto FIXTURE" in html
    assert "No quedó registrado. Cópielo si lo necesita." in html
