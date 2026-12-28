"""Nueva incidencia en pantalla (encargo 30, T5). Solo datos sintéticos."""

from __future__ import annotations

import pytest
from accounts.models import Membership, User
from django.test import Client
from django.urls import reverse
from jej_kernel import contratos
from seguimiento import contrato, servicios
from seguimiento.models import ContadorIncidencia, Incidencia

pytestmark = pytest.mark.django_db


def _miembro(proyecto, nombre, rol):
    u = User.objects.create_user(nombre, password=None)
    Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


def _url() -> str:
    return reverse("seg:crear", kwargs={"codigo": "FX-PROY"})


def _cliente(usuario) -> Client:
    c = Client()
    c.force_login(usuario)
    return c


@pytest.fixture
def mundo(proyecto, linea, dv1, coordinador, autor):
    return {"p": proyecto, "co": coordinador, "pr": autor}


def _datos(m, **cambios):
    return {
        "linea": "FX-L1", "jej_id": "FX-L1-S01", "tipo": "DEFECTO", "titulo": "Caso FIXTURE",
        "descripcion": "", "prioridad": "ALTA", "responsable": f"U-{m['pr'].pk:04d}", "vence": "",
        **cambios,
    }  # fmt: skip


def test_crea_y_lleva_al_detalle(mundo):
    r = _cliente(mundo["co"]).post(_url(), _datos(mundo, vence="2027-01-10"), follow=True)
    inc = Incidencia.objects.get()
    assert r.redirect_chain[-1][0].endswith(f"/incidencias/{inc.numero}/")
    assert "<span>INC-000001: creada.</span>" in r.content.decode()
    assert (inc.estado, inc.prioridad, inc.vence.isoformat()) == ("ABIERTA", "ALTA", "2027-01-10")


def test_sin_prioridad_ni_responsable_elegidos(mundo):
    html = _cliente(mundo["co"]).get(_url()).content.decode()
    assert "selected" not in html.split('name="prioridad"')[1].split("</select>")[0]
    assert "selected" not in html.split('name="responsable"')[1].split("</select>")[0]
    assert '<option value="FX-L1-S01">' in html


@pytest.mark.parametrize(
    "cambios",
    [
        {"jej_id": "NO-EXISTE"},
        {"linea": "OTRA"},
        {"tipo": "X"},
        {"titulo": "  "},
        {"titulo": "a" * 201},
        {"prioridad": ""},
        {"responsable": ""},
        {"responsable": "U-99999"},
        {"vence": "mañana"},
    ],
)
def test_un_error_da_422_conserva_lo_escrito_y_no_consume_correlativo(mundo, cambios):
    r = _cliente(mundo["co"]).post(
        _url(), _datos(mundo, **{"descripcion": "Texto FIXTURE", **cambios})
    )
    html = r.content.decode()
    assert r.status_code == 422 and 'role="alert"' in html and "Texto FIXTURE</textarea>" in html
    assert not Incidencia.objects.exists()
    assert not ContadorIncidencia.objects.filter(ultimo__gt=0).exists()


def test_responsable_ajeno_o_que_no_opera_mismo_texto(mundo):
    ajeno = User.objects.create_user("fx-ajeno", password=None)
    ma = _miembro(mundo["p"], "fx-ma", "CLIENTE_OBSERVADOR")
    for u in (ajeno, ma):
        r = _cliente(mundo["co"]).post(_url(), _datos(mundo, responsable=f"U-{u.pk:04d}"))
        assert r.status_code == 422 and r.context["error"] == servicios.MSJ_RESPONSABLE


def test_administrador_403_y_mandante_404(mundo):
    for rol, codigo in (("ADMIN", 403), ("CLIENTE_OBSERVADOR", 404)):
        u = _miembro(mundo["p"], f"fx-{rol.lower()}", rol)
        assert _cliente(u).get(_url()).status_code == codigo
        assert _cliente(u).post(_url(), _datos(mundo)).status_code == codigo
    assert not Incidencia.objects.exists()


def test_el_enlace_para_crear_solo_lo_ve_quien_opera(mundo):
    lista = reverse("seg:incidencias", kwargs={"codigo": "FX-PROY"})
    assert f'href="{_url()}"' in _cliente(mundo["co"]).get(lista).content.decode()
    ad = _miembro(mundo["p"], "fx-admin", "ADMIN")
    assert f'href="{_url()}"' not in _cliente(ad).get(lista).content.decode()


def test_el_error_al_crear_lleva_la_clase_de_error():
    from io import StringIO

    from django.core.management import call_command

    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    c = Client()
    c.force_login(User.objects.get(username="fx-coordinador"))
    r = c.post(reverse("seg:crear", kwargs={"codigo": "FX-P1"}), {"linea": "FX-L1"})
    assert r.status_code == 422 and 'seg-aviso--error" role="alert"' in r.content.decode()


def test_si_la_incidencia_no_cumple_el_contrato_da_422_y_no_guarda(mundo, monkeypatch):
    def rechazar(inc):
        raise contratos.ContratoInvalido("issue-1", ["FIXTURE"])

    monkeypatch.setattr(contrato, "validar", rechazar)
    r = _cliente(mundo["co"]).post(_url(), _datos(mundo))
    assert r.status_code == 422 and not Incidencia.objects.exists()
