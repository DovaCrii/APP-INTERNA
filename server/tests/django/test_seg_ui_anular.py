"""Anular una declaración desde el panel del tramo (encargo 32, T5). Datos FIXTURE."""

from __future__ import annotations

from io import StringIO

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from projects.models import Project
from seguimiento import cronograma as crono
from seguimiento.models import AnulacionAvance, AvanceElemento, CorteAvance

pytestmark = pytest.mark.django_db


@pytest.fixture
def sembrado():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    return Project.objects.get(codigo="FX-P1")


def _cliente(nombre="fx-coordinador") -> Client:
    c = Client()
    c.force_login(User.objects.get(username=nombre))
    return c


def _url(consulta="?elemento=FX-L1-S02", codigo="FX-P1") -> str:
    return reverse("seg:avance", kwargs={"codigo": codigo}) + consulta


def _decl() -> AvanceElemento:
    return AvanceElemento.objects.get(jej_id="FX-L1-S02")


def _anular(nombre="fx-coordinador", motivo="Tramo equivocado FIXTURE", pk=None, url=None):
    datos = {"accion": "ANULAR", "declaracion": pk or _decl().pk, "motivo": motivo}
    return _cliente(nombre).post(url or _url(), datos, follow=True)


def test_el_panel_ofrece_anular_con_su_ayuda(sembrado):
    html = _cliente().get(_url()).content.decode()
    assert "Declaraciones vigentes" in html and "Declarado completado el" in html
    assert "<summary>Anular declaración</summary>" in html
    assert "Deja de contarse desde ahora. Los cortes de avance emitidos no cambian." in html


def test_el_coordinador_anula_y_los_cortes_no_cambian(sembrado):
    sha = dict(CorteAvance.objects.values_list("pk", "resultado_sha256"))
    r = _anular()
    html = r.content.decode()
    assert r.redirect_chain[0][1] == 302
    assert "FX-L1-S02: declaración del 16-12-2026 anulada." in html
    assert AnulacionAvance.objects.filter(avance=_decl()).exists()
    assert "Declaraciones vigentes" not in html
    assert dict(CorteAvance.objects.values_list("pk", "resultado_sha256")) == sha
    assert all(crono.auditar_corte(c) for c in CorteAvance.objects.all())


def test_sin_motivo_422_y_ya_anulada_409(sembrado):
    r = _anular(motivo="  ")
    html = r.content.decode()
    assert r.status_code == 422 and "Escriba el motivo." in html
    assert '<details class="seg-accion" open>' in html
    assert not AnulacionAvance.objects.exists()
    r = _anular(motivo="a\x00")
    assert r.status_code == 422 and not AnulacionAvance.objects.exists()
    pk = _decl().pk
    assert _anular().status_code == 200
    r = _anular(pk=pk)
    assert r.status_code == 409 and "Esa declaración ya fue anulada." in r.content.decode()


def test_sin_permiso_403_y_boton_deshabilitado(sembrado):
    for nombre in ("fx-modelador", "fx-revisor", "fx-especialista"):
        r = _anular(nombre)
        assert r.status_code == 403
        assert "Solo un Coordinador o Dirección puede anular." in r.content.decode()
        html = _cliente(nombre).get(_url()).content.decode()
        assert "disabled>Anular declaración</button>" in html
        assert "<summary>Anular declaración</summary>" not in html
    assert _anular("fx-mandante").status_code == 404
    assert not AnulacionAvance.objects.exists()


def test_una_declaracion_de_otro_proyecto_da_404(sembrado):
    otro = Project.objects.create(codigo="FX-OTRO", nombre="Otro FIXTURE")
    u = User.objects.create_user("fx-co-otro", password=None)
    Membership.objects.create(user=u, project=otro, rol="COORDINADOR")
    r = _anular("fx-co-otro", url=_url("", "FX-OTRO"))
    assert r.status_code == 404 and not AnulacionAvance.objects.exists()
    assert _anular(pk="²").status_code == 404


def test_lo_escrito_para_anular_no_llena_el_formulario_de_verificar(sembrado):
    r = _cliente("fx-revisor").post(
        _url(), {"accion": "ANULAR", "declaracion": _decl().pk, "motivo": "ajeno FIXTURE"}
    )
    assert r.status_code == 403 and "ajeno FIXTURE</textarea>" not in r.content.decode()


def test_el_error_de_anular_queda_asociado_al_motivo(sembrado):
    atributos = 'aria-invalid="true" aria-describedby="error-avance" autofocus'
    assert atributos not in _cliente().get(_url()).content.decode()
    html = _anular(motivo="").content.decode()
    assert 'id="error-avance" role="alert"' in html
    assert f'<textarea name="motivo" {atributos}>' in html
