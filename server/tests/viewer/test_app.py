"""SOFOS Viewer como aplicación aparte (ADR 0054, tanda S2). Solo datos FIXTURE."""

from __future__ import annotations

import re

import pytest
from accounts import invitaciones, roles
from accounts.models import Membership, SegundoFactor, User
from django.apps import apps
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import Client
from django.urls import reverse
from visor import servicios

from tests.django.cuentas_ayudas import codigo_vigente
from tests.viewer.ayudas import CLAVE, TRAMO, armar_mundo, cliente, persona, urls

AJENAS = ("design_", "topografia_", "seguimiento_", "registro_", "django_task")


@pytest.fixture
def mundo(db, tmp_path, settings):
    return armar_mundo(tmp_path, settings)


def test_la_base_vacia_migra_sin_tablas_ajenas(db):
    tablas = connection.introspection.table_names()
    assert "visor_paquetevisor" in tablas and "accounts_user" in tablas
    assert not [t for t in tablas if t.startswith(AJENAS)]
    for app in ("design", "topografia", "seguimiento", "registro", "admin", "jej_worker"):
        assert not apps.is_installed(app)


@pytest.mark.parametrize(
    "ruta",
    [
        "/proyectos/FX-VIS/topografia/",
        "/proyectos/FX-VIS/seguimiento/",
        "/proyectos/FX-VIS/seguimiento/compartidas/",
        "/api/entregables",
        "/api/docs",
        "/api/v1/docs",
        "/admin/",
        "/_e2e/login/fx-admin/",
    ],
)
def test_las_rutas_de_otros_modulos_responden_404(mundo, ruta):
    assert cliente(mundo["admin"]).get(ruta).status_code == 404


def test_menu_sin_modulos_ajenos(mundo):
    html = cliente(mundo["admin"]).get(urls(mundo)["lista"]).content.decode()
    assert "<span>Proyecto</span>" in html and "Personas" in html
    assert "Topografía" not in html and "Seguimiento" not in html


def test_ingreso_y_segundo_factor(db, settings):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = True
    persona("fx-nuevo")
    c = Client()
    r = c.post(reverse("portal:ingresar"), {"username": "fx-nuevo", "password": CLAVE})
    assert r.status_code == 302 and r["Location"] == reverse("portal:inicio")
    r = c.get(reverse("portal:inicio"))
    assert r["Location"].startswith(reverse("portal:segundo_factor"))
    c.get(reverse("portal:segundo_factor"))
    factor = SegundoFactor.objects.get(user__username="fx-nuevo")
    r = c.post(reverse("portal:segundo_factor"), {"codigo": codigo_vigente(factor)})
    assert r.status_code == 302 and r["Location"] == reverse("portal:inicio")
    assert c.get(reverse("portal:inicio")).status_code == 200


def _general(user) -> None:
    """Invitar es solo del administrador general (ADR 0055)."""
    User.objects.filter(pk=user.pk).update(administra_viewer=True)


def test_invitacion_solo_ofrece_publicador_y_revisor(mundo):
    assert invitaciones.roles_ofrecidos() == ("REVISOR", "COORDINADOR")
    _general(mundo["admin"])
    c = cliente(mundo["admin"])
    invitar = reverse("portal:personas_invitar", args=["FX-VIS"])
    datos = {"nombre": "Persona FIXTURE", "usuario": "fx-inv", "rol": "TOPOGRAFO"}
    assert c.post(invitar, datos).status_code == 422
    r = c.post(invitar, {**datos, "rol": "REVISOR"})
    assert "Cuando acepte, verá solo los archivos que le emita." in r.content.decode()
    assert r.status_code == 200
    token = r.context["enlace"].split("?t=")[1]
    n = Client()
    r = n.get(reverse("portal:invitacion"), {"t": token})
    assert r.status_code == 302
    assert n.get(r["Location"]).status_code == 200
    r = n.post(reverse("portal:invitacion"), {"password": CLAVE, "repetir": CLAVE})
    assert r.status_code == 302
    assert Membership.objects.get(user__username="fx-inv").rol == "REVISOR"


@pytest.mark.parametrize("vista", ["personas_invitar", "personas_agregar"])
def test_el_rol_preseleccionado_es_revisor(mundo, settings, vista):
    _general(mundo["admin"])

    def primero() -> str:
        html = cliente(mundo["admin"]).get(reverse(f"portal:{vista}", args=["FX-VIS"])).content
        selector = re.search(rb'<select id="rol".*?</select>', html, re.S)[0]
        assert b"selected" not in selector  # sin marca, el navegador elige la primera opción
        return re.search(rb'<option value="([A-Z_]+)"', selector)[1].decode()

    assert primero() == "REVISOR"
    settings.INVITACION_ROLES = ("COORDINADOR", "REVISOR")  # control: manda el orden del ajuste
    assert primero() == "COORDINADOR"


def test_quitar_persona_sin_seguimiento(mundo):
    m = Membership.objects.get(user=mundo["revisor"])
    c = cliente(mundo["admin"])
    ruta = reverse("portal:personas_quitar", args=["FX-VIS", m.pk])
    assert c.get(ruta).status_code == 200
    assert c.post(ruta).status_code == 302
    assert not Membership.objects.filter(pk=m.pk).exists()


def test_administrador_y_publicador_cargan_y_el_revisor_no(mundo, settings):
    project = mundo["project"]
    servicios.exigir_publicador(mundo["admin"], project)
    servicios.exigir_publicador(mundo["publicador"], project)
    with pytest.raises(PermissionDenied):
        servicios.exigir_publicador(mundo["revisor"], project)
    settings.VISOR_ADMIN_PUBLICA = False  # control: así se comporta la plataforma
    with pytest.raises(PermissionDenied):
        servicios.exigir_publicador(mundo["admin"], project)
    assert "ADMIN" not in roles.roles_con("visor.publicar")


def test_publicar_y_abrir(mundo):
    u = urls(mundo)
    c = cliente(mundo["publicador"])
    assert c.get(u["lista"]).status_code == 200
    assert c.get(u["pagina"]).status_code in (200, 503)  # 503: visor sin compilar
    assert c.get(u["datos"], **TRAMO).status_code == 206
    r = c.get(reverse("portal:inicio"))
    assert r.status_code == 200 and "Patio norte" in r.content.decode()
    r = c.get(reverse("portal:resumen", args=["FX-VIS"]))
    assert r.status_code == 302 and r["Location"] == u["lista"]


def test_no_miembro_404_y_sin_sesion_401(mundo):
    u = urls(mundo)
    vecino = cliente(mundo["vecino"])
    for nombre, ruta in u.items():
        assert vecino.get(ruta).status_code == 404, nombre
    assert Client().get(u["datos"]).status_code == 401
    assert Client().get(u["miniatura"]).status_code == 401
    assert Client().get(u["lista"]).status_code == 302


def test_una_sesion_de_la_plataforma_no_sirve(mundo):
    assert settings.SESSION_COOKIE_NAME == "sofosviewer_sesion"
    assert settings.CSRF_COOKIE_NAME == "sofosviewer_csrf"
    c = cliente(mundo["publicador"])
    valor = c.cookies[settings.SESSION_COOKIE_NAME].value
    otro = Client()
    otro.cookies["sessionid"] = valor  # nombre de la plataforma
    otro.cookies["__Host-plataforma_sesion"] = valor
    assert otro.get(urls(mundo)["datos"]).status_code == 401
    assert User.objects.count()
