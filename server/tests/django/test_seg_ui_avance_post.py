"""Verificar avance y emitir corte de avance desde la pantalla (encargo 30, T9). Datos FIXTURE."""

from __future__ import annotations

from io import StringIO

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from projects.models import Project
from seguimiento import cronograma as crono
from seguimiento.models import AvanceElemento, CorteAvance

pytestmark = pytest.mark.django_db


@pytest.fixture
def sembrado():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    return Project.objects.get(codigo="FX-P1")


def _cliente(nombre) -> Client:
    c = Client()
    c.force_login(User.objects.get(username=nombre))
    return c


def _url(consulta="") -> str:
    return reverse("seg:avance", kwargs={"codigo": "FX-P1"}) + consulta


def _decl(tramo="S02") -> AvanceElemento:
    return AvanceElemento.objects.get(jej_id=f"FX-L1-{tramo}")


def _verificar(nombre, a, fecha="2026-12-22", motivo="Se revisó después del corte FIXTURE"):
    return _cliente(nombre).post(
        _url(f"?elemento={a.jej_id}"),
        {"accion": "VERIFICAR", "declaracion": a.pk, "fecha": fecha, "motivo": motivo},
    )


def _emitir(nombre="fx-coordinador", fecha="2026-12-25", **datos):
    cuerpo = {
        "accion": "EMITIR", "linea": "FX-L1", "cronograma": "1", "fecha": fecha, "entiendo": "1",
    }  # fmt: skip
    cuerpo.update(datos)
    return _cliente(nombre).post(_url(), {k: v for k, v in cuerpo.items() if v is not None})


def test_el_revisor_verifica_y_el_corte_emitido_no_cambia(sembrado):
    sha = dict(CorteAvance.objects.values_list("pk", "resultado_sha256"))
    html = _cliente("fx-revisor").get(_url("?elemento=FX-L1-S02")).content.decode()
    assert "Verificar avance</button>" in html and "disabled>Verificar avance" not in html
    assert _verificar("fx-revisor", _decl()).status_code == 302
    assert _decl().verificado_por.username == "fx-revisor"
    assert dict(CorteAvance.objects.values_list("pk", "resultado_sha256")) == sha
    assert all(crono.auditar_corte(c) for c in CorteAvance.objects.all())
    assert _verificar("fx-revisor", _decl()).status_code == 409


def test_quien_no_es_revisor_o_declaro_no_verifica(sembrado):
    r = _verificar("fx-coordinador", _decl())
    assert r.status_code == 403 and _decl().verificado_por is None
    html = _cliente("fx-coordinador").get(_url("?elemento=FX-L1-S02")).content.decode()
    assert "disabled>Verificar avance</button>" in html
    # el declarante, aunque hoy sea Revisor, no verifica lo suyo
    u = _decl().declarado_por
    Membership.objects.filter(user=u, project=sembrado).update(rol="REVISOR")
    assert _verificar(u.username, _decl()).status_code == 403 and _decl().verificado_por is None


@pytest.mark.parametrize(
    ("fecha", "motivo"), [("2026-12-18", ""), ("2026-12-01", "x"), ("2099-01-01", "x"), ("", "x")]
)
def test_verificar_con_fecha_mala_o_tardia_sin_motivo_422(sembrado, fecha, motivo):
    r = _verificar("fx-revisor", _decl(), fecha, motivo)
    assert r.status_code == 422 and 'role="alert"' in r.content.decode()
    assert _decl().verificado_por is None


def test_una_declaracion_de_otro_proyecto_da_404(sembrado):
    otro = Project.objects.create(codigo="FX-OTRO", nombre="Otro FIXTURE")
    u = User.objects.create_user("fx-rv-otro", password=None)
    Membership.objects.create(user=u, project=otro, rol="REVISOR")
    url = reverse("seg:avance", kwargs={"codigo": "FX-OTRO"})
    r = _cliente("fx-rv-otro").post(
        url, {"accion": "VERIFICAR", "declaracion": _decl().pk, "fecha": "2026-12-22"}
    )
    assert r.status_code == 404 and _decl().verificado_por is None


def test_emitir_sobre_la_fecha_en_vista_previa(sembrado, monkeypatch):
    import datetime as dt

    from seguimiento import servicios

    monkeypatch.setattr(servicios, "hoy_santiago", lambda: dt.date(2026, 12, 31))
    monkeypatch.setattr(crono, "hoy_santiago", lambda: dt.date(2026, 12, 31))
    html = _cliente("fx-coordinador").get(_url("?ver=previa&fecha=2026-12-25")).content.decode()
    assert "Entiendo que el corte emitido no se recalcula" in html
    r = _emitir()
    assert r.status_code == 302 and "ver=2026-12-25" in r["Location"]
    assert CorteAvance.objects.filter(fecha_corte="2026-12-25").exists()


@pytest.mark.parametrize(
    ("cambios", "codigo"),
    [
        ({"fecha": "2026-12-24"}, 422),  # no es el día de corte declarado
        ({"fecha": "2099-12-25"}, 422),  # futura
        ({"fecha": "2026-12-18"}, 409),  # ya emitido
        ({"fecha": "2026-12-04"}, 409),  # anterior al último
        ({"fecha": "2026-12-25", "entiendo": None}, 422),
        ({"fecha": "ayer"}, 422),
    ],
)
def test_rechazos_sin_crear_filas(sembrado, monkeypatch, cambios, codigo):
    import datetime as dt

    from seguimiento import servicios

    monkeypatch.setattr(servicios, "hoy_santiago", lambda: dt.date(2026, 12, 31))
    antes = CorteAvance.objects.count()
    r = _emitir(**cambios)
    assert r.status_code == codigo and 'role="alert"' in r.content.decode()
    assert CorteAvance.objects.count() == antes


def test_solo_coordinador_o_direccion_emiten(sembrado):
    antes = CorteAvance.objects.count()
    for nombre in ("fx-revisor", "fx-modelador"):
        assert _emitir(nombre, "2026-12-11").status_code == 403
    assert _emitir("fx-mandante").status_code == 404
    assert CorteAvance.objects.count() == antes
    html = _cliente("fx-revisor").get(_url("?ver=previa&fecha=2026-12-25")).content.decode()
    assert "disabled>Emitir corte de avance</button>" in html


# --- E41 T5: el motivo demasiado largo en las pantallas de verificar y anular -----------------------------


@pytest.mark.parametrize(
    ("usuario", "accion"), [("fx-revisor", "VERIFICAR"), ("fx-coordinador", "ANULAR")]
)
def test_un_motivo_demasiado_largo_no_cambia_la_declaracion(sembrado, usuario, accion):
    a = _decl()
    antes = (AvanceElemento.objects.count(), a.verificado_por)
    r = _cliente(usuario).post(
        _url(f"?elemento={a.jej_id}"),
        {"accion": accion, "declaracion": a.pk, "fecha": "2026-12-22", "motivo": "x" * 4001},
    )
    assert r.status_code == 422 and "El texto admite hasta 4.000 caracteres." in r.content.decode()
    assert (AvanceElemento.objects.count(), _decl().verificado_por) == antes
