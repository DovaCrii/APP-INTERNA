"""Clave temporal y sesión limitada (encargo 35, T6). Claves sintéticas."""

from __future__ import annotations

from datetime import timedelta

import pytest
from accounts.models import User
from core.models import AuditEvent
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from tests.django.cuentas_ayudas import CLAVE, cuenta

NUEVA = "otra frase larga de prueba 93"  # FIXTURE


@pytest.fixture(autouse=True)
def _obligatorio(settings):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = True


@pytest.fixture
def pendiente(proyecto):
    u = cuenta("fx-pend", tipo="EXTERNO", proyecto=proyecto, rol="CLIENTE_OBSERVADOR")
    u.debe_cambiar_clave = True
    u.clave_temporal_vence = timezone.now() + timedelta(hours=1)
    u.save()
    return u


def _ingresar(c, clave=CLAVE, nombre="fx-pend", **extra):
    return c.post(reverse("portal:ingresar"), {"username": nombre, "password": clave, **extra})


def _cambiar(c, actual=CLAVE, nueva=NUEVA, repetir=None, **extra):
    datos = {"actual": actual, "nueva": nueva, "repetir": repetir or nueva, **extra}
    return c.post(reverse("portal:contrasena"), datos)


def test_con_cambio_pendiente_solo_quedan_la_pantalla_y_salir(client, proyecto, pendiente):
    _ingresar(client)
    cambio = reverse("portal:contrasena")
    for url in (reverse("portal:inicio"), f"/proyectos/{proyecto.codigo}/"):
        r = client.get(url)
        assert r.status_code == 302 and r["Location"] == f"{cambio}?next={url}"
    r = client.get(reverse("portal:inicio"), HTTP_HX_REQUEST="true")
    assert r.status_code == 401 and r["HX-Redirect"].startswith(cambio)
    assert client.get("/api/v1/notificaciones").status_code == 403
    assert client.post(f"/api/proyectos/{proyecto.codigo}/membresias").status_code == 403
    html = client.get(cambio).content.decode()
    assert "barra-lateral" not in html and "Cerrar sesión" in html
    assert "Al menos 15 caracteres. Puede ser una frase." in html
    r = client.post(reverse("portal:salir"))
    assert r["Location"] == reverse("portal:ingresar")


def test_cambiar_la_clave_abre_el_resto_y_respeta_el_destino(client, proyecto, pendiente):
    destino = f"/proyectos/{proyecto.codigo}/"
    _ingresar(client)
    r = _cambiar(client, next=destino)
    assert r.status_code == 302 and r["Location"] == destino
    assert client.get(destino).status_code == 200
    u = User.objects.get(pk=pendiente.pk)
    assert u.check_password(NUEVA) and not u.debe_cambiar_clave and u.clave_temporal_vence is None
    ev = AuditEvent.objects.get(accion="CLAVE_CAMBIADA")
    assert ev.antes is None and ev.despues is None


def test_cambiar_la_clave_cierra_las_otras_sesiones(pendiente):
    esta, otra = Client(), Client()
    _ingresar(esta)
    _ingresar(otra)
    _cambiar(esta)
    assert esta.get(reverse("portal:inicio")).status_code == 200
    r = otra.get(reverse("portal:inicio"))
    assert r.status_code == 302 and r["Location"].startswith(reverse("portal:ingresar"))


@pytest.mark.parametrize(
    ("datos", "texto"),
    [
        ({"actual": "no-es-la-clave-000"}, "La contraseña actual no es correcta."),
        ({"repetir": "otra cosa distinta 000"}, "Las contraseñas no coinciden."),
        ({"nueva": "corta-1234abc"}, "15 caracteres"),
        ({"nueva": CLAVE}, "distinta de la actual"),
    ],
)
def test_errores_del_cambio_no_guardan(client, pendiente, datos, texto):
    _ingresar(client)
    r = _cambiar(client, **datos)
    html = r.content.decode()
    assert r.status_code == 200 and texto in html
    assert 'role="alert"' in html and 'aria-invalid="true"' in html and "autofocus" in html
    assert User.objects.get(pk=pendiente.pk).check_password(CLAVE)


def test_clave_temporal_vencida_no_se_puede_cambiar(client, pendiente):
    pendiente.clave_temporal_vence = timezone.now() - timedelta(seconds=1)
    pendiente.save()
    _ingresar(client)
    assert (
        "La contraseña temporal venció."
        in client.get(reverse("portal:contrasena")).content.decode()
    )
    _cambiar(client)
    assert User.objects.get(pk=pendiente.pk).check_password(CLAVE)
    assert client.get(reverse("portal:inicio")).status_code == 302


def test_cambio_voluntario_desde_el_menu(client, db):
    u = cuenta("fx-vol", tipo="EXTERNO")
    client.force_login(u)
    assert reverse("portal:contrasena") in client.get(reverse("portal:inicio")).content.decode()
    assert "barra-lateral" in client.get(reverse("portal:contrasena")).content.decode()
    assert _cambiar(client).status_code == 302


def test_anonimo_va_a_ingresar(client, db):
    r = client.get(reverse("portal:contrasena"))
    assert r.status_code == 302 and r["Location"].startswith(reverse("portal:ingresar"))


# --- superusuario en producción -------------------------------------------------------------------
def test_superusuario_rechazado_como_credenciales_invalidas(client, db, settings):
    cuenta("fx-pend", is_superuser=True)
    settings.INGRESO_SUPERUSUARIO = False
    r = _ingresar(client)
    assert "Usuario o contraseña incorrectos." in r.content.decode()
    assert "_auth_user_id" not in client.session


def test_superusuario_con_sesion_previa_la_pierde(client, db, settings):
    u = cuenta(
        "fx-super", tipo="EXTERNO", is_superuser=True
    )  # sin segundo factor obligado (ADR 0049)
    client.force_login(u)
    assert client.get(reverse("portal:inicio")).status_code == 200  # control: en desarrollo entra
    settings.INGRESO_SUPERUSUARIO = False
    assert client.get(reverse("portal:inicio")).status_code == 302
