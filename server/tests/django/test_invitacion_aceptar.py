"""Aceptar una invitación (encargo 35-ext, X4)."""

from __future__ import annotations

import logging

import pytest
from accounts import invitaciones, totp
from accounts.models import SegundoFactor, User
from django.test import Client
from django.urls import reverse

from tests.django.cuentas_ayudas import codigo_vigente, cuenta

CLAVE = "frase elegida por la persona 58"  # FIXTURE
INVALIDO = "Pida uno nuevo a quien lo invitó."


@pytest.fixture(autouse=True)
def _obligatorio(settings):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = True


@pytest.fixture
def enlace(proyecto):
    jefe = cuenta("fx-jefe", proyecto=proyecto, rol="ADMIN")
    _, token = invitaciones.crear(
        proyecto, jefe, nombre="Persona FIXTURE", usuario="fx-nueva", rol="TOPOGRAFO"
    )
    return token


def _abrir(c, token):
    r = c.get(reverse("portal:invitacion"), {"t": token})
    assert r.status_code == 302 and r["Location"] == reverse("portal:invitacion")
    assert "no-store" in r["Cache-Control"]
    return c.get(r["Location"])


def _crear(c, clave=CLAVE, repetir=None):
    datos = {"password": clave, "repetir": repetir or clave}
    return c.post(reverse("portal:invitacion"), datos)


def test_flujo_completo_hasta_el_segundo_factor(client, proyecto, enlace, caplog):
    caplog.set_level(logging.DEBUG)
    r = _abrir(client, enlace)
    html = r.content.decode()
    assert r.status_code == 200 and "Proyecto fixture" in html and "Topógrafo" in html
    assert enlace not in html and enlace not in str(dict(client.session))
    assert "no-store" in r["Cache-Control"]

    r = _crear(client)
    assert r.status_code == 302 and r["Location"] == reverse("portal:inicio")
    assert "no-store" in r["Cache-Control"]
    r = client.get(reverse("portal:inicio"))
    assert r["Location"].startswith(reverse("portal:segundo_factor"))
    client.get(reverse("portal:segundo_factor"))
    factor = SegundoFactor.objects.get(user__username="fx-nueva")
    client.post(reverse("portal:segundo_factor"), {"codigo": codigo_vigente(factor)})
    assert client.get(reverse("portal:inicio")).status_code == 200
    assert client.get(f"/proyectos/{proyecto.codigo}/").status_code == 200
    assert enlace not in caplog.text and invitaciones.huella(enlace) not in caplog.text
    assert totp.factor_activo(User.objects.get(username="fx-nueva"))


def test_tres_aperturas_sin_enviar_no_lo_gastan(enlace):
    for _ in range(3):
        assert _abrir(Client(), enlace).status_code == 200
    assert _crear_tras_abrir(enlace).status_code == 302


def _crear_tras_abrir(token):
    c = Client()
    _abrir(c, token)
    return _crear(c)


def test_usado_o_inventado_dan_el_mismo_texto_y_404(enlace):
    a, b = Client(), Client()
    _abrir(a, enlace)
    _abrir(b, enlace)
    assert _crear(a).status_code == 302
    for r in (_crear(b), _abrir(Client(), enlace), _abrir(Client(), "inventado")):
        assert r.status_code == 404 and INVALIDO in r.content.decode()
        assert "no-store" in r["Cache-Control"]
    cuerpos = {_abrir(Client(), t).content for t in (enlace, "inventado", "otro-inventado")} | {
        Client().get(reverse("portal:invitacion")).content
    }
    assert len(cuerpos) == 1  # el cuerpo no distingue los casos
    assert Client().get(reverse("portal:invitacion")).status_code == 404
    assert User.objects.filter(username="fx-nueva").count() == 1


@pytest.mark.parametrize(
    ("clave", "repetir", "texto"),
    [("corta", None, "15 caracteres"), (CLAVE, "otra distinta larga 000", "no coinciden")],
)
def test_errores_no_crean_la_cuenta(client, enlace, clave, repetir, texto):
    _abrir(client, enlace)
    r = _crear(client, clave, repetir)
    html = r.content.decode()
    assert r.status_code == 422 and texto in html and 'aria-invalid="true"' in html
    assert not User.objects.filter(username="fx-nueva").exists()


def test_con_otra_sesion_abierta_pide_cerrarla(client, enlace):
    client.force_login(cuenta("fx-otra", tipo="EXTERNO"))
    r = _abrir(client, enlace)
    assert "Cierre la sesión actual para aceptar esta invitación." in r.content.decode()
    _crear(client)
    assert not User.objects.filter(username="fx-nueva").exists()
