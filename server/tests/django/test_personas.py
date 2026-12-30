"""Sección «Personas» (encargo 35-ext, X3)."""

from __future__ import annotations

import pytest
from accounts import totp
from accounts.models import Invitacion, Membership
from django.db import connection
from django.test import Client, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from projects.models import Project

from tests.django.cuentas_ayudas import con_factor, cuenta


@pytest.fixture
def jefe(proyecto):
    return cuenta("fx-jefe", proyecto=proyecto, rol="ADMIN")


@pytest.fixture
def c(jefe):
    cliente = Client()
    cliente.force_login(jefe)
    return cliente


def _url(nombre, proyecto, *args):
    return reverse(f"portal:{nombre}", args=[proyecto.codigo, *args])


def _miembro(proyecto, usuario, rol="REVISOR", **extra):
    u = cuenta(usuario, proyecto=proyecto, rol=rol, **extra)
    return u, Membership.objects.get(user=u, project=proyecto)


@override_settings(SEGUNDO_FACTOR_OBLIGATORIO=True)
def test_la_lista_muestra_estados_y_la_fila_admin_sin_acciones(c, proyecto, jefe):
    # con el factor obligatorio, quien mira necesita el suyo y la sesión verificada
    factor = con_factor(jefe)
    sesion = c.session
    sesion[totp.SESION_VERIFICADA] = totp._sello(factor)
    sesion.save()
    u, _ = _miembro(proyecto, "fx-uno")
    con_factor(u)
    _miembro(proyecto, "fx-dos")
    _, apagada = _miembro(proyecto, "fx-tres", is_active=False)
    html = c.get(_url("personas", proyecto)).content.decode()
    for texto in ("Activa", "Falta segundo factor", "Desactivada", "Se administra por comando"):
        assert texto in html
    admin = Membership.objects.get(user=jefe)
    assert _url("personas_quitar", proyecto, admin.pk) not in html
    assert _url("personas_quitar", proyecto, apagada.pk) in html


@override_settings(SEGUNDO_FACTOR_OBLIGATORIO=False)
def test_sin_segundo_factor_obligatorio_no_se_marca_la_falta(c, proyecto):
    _miembro(proyecto, "fx-dos")
    html = c.get(_url("personas", proyecto)).content.decode()
    assert "Activa" in html and "Falta segundo factor" not in html


def test_mismo_numero_de_consultas_con_1_y_50_personas(c, proyecto):
    _miembro(proyecto, "fx-p0")

    def contar():
        with CaptureQueriesContext(connection) as q:
            assert c.get(_url("personas", proyecto)).status_code == 200
        return len(q)

    antes = contar()
    for i in range(1, 50):
        u, _ = _miembro(proyecto, f"fx-p{i}")
        if i % 2:
            con_factor(u)
    assert contar() == antes


def test_personas_solo_se_ofrece_al_admin(proyecto, c):
    resumen = f"/proyectos/{proyecto.codigo}/"
    assert _url("personas", proyecto) in c.get(resumen).content.decode()
    otro = Client()
    otro.force_login(_miembro(proyecto, "fx-coord", "COORDINADOR")[0])
    assert _url("personas", proyecto) not in otro.get(resumen).content.decode()
    assert otro.get(_url("personas", proyecto)).status_code == 403


def test_invitar_muestra_el_enlace_una_vez(c, proyecto):
    datos = {"nombre": "Persona FIXTURE", "usuario": "fx-nueva", "rol": "TOPOGRAFO"}
    r = c.post(_url("personas_invitar", proyecto), datos)
    html = r.content.decode()
    assert r.status_code == 200 and "http://testserver/invitacion/?t=" in html
    assert r["Cache-Control"] == "no-store"
    token = html.split("/invitacion/?t=")[1].split('"')[0]
    assert token not in str(dict(c.session))
    assert token not in c.get(_url("personas", proyecto)).content.decode()


@pytest.mark.parametrize(
    "cambio", [{"rol": "ADMIN"}, {"rol": "CLIENTE_OBSERVADOR"}, {"tipo": "EXTERNO"}]
)
def test_formulario_alterado_se_rechaza(c, proyecto, cambio):
    datos = {"nombre": "F", "usuario": "fx-nueva", "rol": "REVISOR", **cambio}
    r = c.post(_url("personas_invitar", proyecto), datos)
    assert r.status_code == 422 and 'role="alert"' in r.content.decode()
    assert not Invitacion.objects.exists()


@pytest.mark.parametrize("rol", ["ADMIN", "CLIENTE_OBSERVADOR", "INVENTADO"])
def test_cambiar_rol_no_acepta_roles_no_ofrecidos(c, proyecto, rol):
    _, m = _miembro(proyecto, "fx-uno")
    assert c.post(_url("personas_rol", proyecto, m.pk), {"rol": rol}).status_code == 422
    m.refresh_from_db()
    assert m.rol == "REVISOR"


def test_agregar_cambiar_rol_y_quitar(c, proyecto):
    u = cuenta("fx-ya")
    r = c.post(_url("personas_agregar", proyecto), {"usuario": "fx-ya", "rol": "REVISOR"})
    assert r.status_code == 302
    m = Membership.objects.get(user=u)
    c.post(_url("personas_rol", proyecto, m.pk), {"rol": "MODELADOR"})
    m.refresh_from_db()
    assert m.rol == "MODELADOR"

    con_factor(u)
    sesion = Client()
    sesion.force_login(u)
    from accounts import totp

    s = sesion.session
    s[totp.SESION_VERIFICADA] = totp._sello(u.segundo_factor)
    s.save()
    resumen = f"/proyectos/{proyecto.codigo}/"
    assert sesion.get(resumen).status_code == 200
    assert (
        "Su cuenta y su historial se conservan"
        in c.get(_url("personas_quitar", proyecto, m.pk)).content.decode()
    )
    assert c.post(_url("personas_quitar", proyecto, m.pk)).status_code == 302
    assert sesion.get(resumen).status_code == 404


def test_lo_de_otro_proyecto_y_el_admin_dan_404(c, proyecto, jefe):
    otro = Project.objects.create(codigo="FX-OTRO", nombre="FIXTURE")
    _, ajena = _miembro(otro, "fx-ajena")
    jefe2 = cuenta("fx-jefe2", proyecto=otro, rol="ADMIN")
    from accounts import invitaciones

    inv, _ = invitaciones.crear(otro, jefe2, nombre="F", usuario="fx-otra", rol="REVISOR")
    admin = Membership.objects.get(user=jefe)
    for url in (
        _url("personas_quitar", proyecto, ajena.pk),
        _url("personas_rol", proyecto, ajena.pk),
        _url("personas_quitar", proyecto, admin.pk),
        _url("personas_anular", proyecto, inv.pk),
        _url("personas_otro_enlace", proyecto, inv.pk),
    ):
        assert c.post(url, {"rol": "REVISOR"}).status_code == 404, url
    inv.refresh_from_db()
    assert inv.anulada_en is None and Membership.objects.filter(pk=ajena.pk).exists()


def test_anular_y_crear_otro_enlace(c, proyecto, jefe):
    from accounts import invitaciones

    inv, _ = invitaciones.crear(proyecto, jefe, nombre="F", usuario="fx-n", rol="REVISOR")
    r = c.post(_url("personas_otro_enlace", proyecto, inv.pk))
    assert "/invitacion/?t=" in r.content.decode()
    nueva = invitaciones.pendientes(proyecto).get()
    assert nueva.pk != inv.pk
    assert c.get(_url("personas_anular", proyecto, nueva.pk)).status_code == 405
    c.post(_url("personas_anular", proyecto, nueva.pk))
    assert not invitaciones.pendientes(proyecto).exists()


@pytest.mark.parametrize("pantalla", ["personas_invitar", "personas_agregar"])
def test_los_roles_se_ofrecen_en_orden_y_parte_en_topografo(c, proyecto, pantalla):
    html = c.get(_url(pantalla, proyecto)).content.decode()
    selector = html.split('<select id="rol"')[1].split("</select>")[0]
    valores = [v.split('"')[0] for v in selector.split('value="')[1:]]
    assert valores == [
        "TOPOGRAFO",
        "COORDINADOR",
        "DIRECCION",
        "ESPECIALISTA",
        "MODELADOR",
        "REVISOR",
    ]
    assert "selected" not in selector  # sin elección previa, el navegador toma el primero
