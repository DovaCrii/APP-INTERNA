"""Resumen mínimo del proyecto (encargo 31, T7; K4 = A). Solo datos sintéticos."""

from __future__ import annotations

import re

import pytest
from accounts import roles
from accounts.models import Membership, User
from django.urls import reverse
from projects.models import Project
from topografia.models import Levantamiento

MODO = "Modo lectura · Mandante"
VACIO = "Aún no hay contenido compartido con usted en este proyecto."


@pytest.fixture
def mundo(db):
    project = Project.objects.create(codigo="FX-RES", nombre="Proyecto FIXTURE del resumen")
    lev = Levantamiento.objects.create(
        project=project, nombre="Nube FX resumen", tipo="LAS", sha256="b" * 64
    )
    return project, lev


def _pagina(client, project, rol) -> str:
    u = User.objects.create_user(f"fx-res-{rol.lower()}", password=None)
    Membership.objects.create(user=u, project=project, rol=rol)
    client.force_login(u)
    r = client.get(reverse("portal:resumen", kwargs={"codigo": project.codigo}))
    assert r.status_code == 200
    return r.content.decode()


def _enlaces(html: str) -> list[str]:
    principal = html.split("<main", 1)[1].split("</main>")[0]
    return re.findall(r'<a [^>]*href="([^"]+)"', principal)


@pytest.mark.parametrize("rol", roles.ROLES)
def test_los_enlaces_por_rol_son_los_de_la_tabla(client, mundo, rol):
    project, lev = mundo
    detalle = f"/proyectos/FX-RES/topografia/{lev.pk}/"
    seguimiento = "/proyectos/FX-RES/seguimiento/incidencias/"
    #: tabla escrita a mano: Seguimiento es la única sección con ruta (la lista de Topografía no existe)
    interno = [seguimiento, detalle]
    tabla = {
        "ADMIN": interno,
        "DIRECCION": interno,
        "COORDINADOR": interno,
        "ESPECIALISTA": interno,
        "MODELADOR": interno,
        "TOPOGRAFO": interno,
        "REVISOR": interno,
        "CLIENTE_OBSERVADOR": [],
    }
    html = _pagina(client, project, rol)
    assert _enlaces(html) == tabla[rol]
    assert "Proyecto FIXTURE del resumen" in html and "FX-RES" in html and "Estado: Activo" in html
    assert (MODO in html) is (rol == roles.CLIENTE_OBSERVADOR)
    assert not re.search("próximamente|en construcción", html, re.IGNORECASE)


@pytest.mark.parametrize("rol", [roles.TOPOGRAFO, roles.CLIENTE_OBSERVADOR])
def test_la_barra_marca_resumen_como_pagina_actual(client, mundo, rol):
    project, _ = mundo
    html = _pagina(client, project, rol)
    barra = html.split('id="barra-lateral"', 1)[1].split("</nav>")[0]
    actuales = re.findall(r'<a href="([^"]+)" aria-current="page"', barra)
    assert actuales == [f"/proyectos/{project.codigo}/"] and barra.count("aria-current") == 1


def test_el_mandante_no_recibe_nada_interno(client, mundo):
    project, lev = mundo
    html = _pagina(client, project, roles.CLIENTE_OBSERVADOR)
    assert MODO in html and VACIO in html
    assert "Nube FX resumen" not in html and "/topografia/" not in html and "LEV-" not in html


def test_inicio_enlaza_el_codigo_al_resumen(client, mundo):
    project, _ = mundo
    u = User.objects.create_user("fx-res-enlace", password=None)
    Membership.objects.create(user=u, project=project, rol="REVISOR")
    client.force_login(u)
    html = client.get(reverse("portal:inicio")).content.decode()
    assert 'href="/proyectos/FX-RES/">FX-RES</a>' in html


def test_no_miembro_404_y_anonimo_a_ingresar(client, mundo):
    project, _ = mundo
    ruta = reverse("portal:resumen", kwargs={"codigo": project.codigo})
    r = client.get(ruta)
    assert r.status_code == 302 and r["Location"].startswith(reverse("portal:ingresar"))
    client.force_login(User.objects.create_user("fx-res-ajeno", password=None))
    r = client.get(ruta)
    assert r.status_code == 404 and "Proyecto FIXTURE del resumen" not in r.content.decode()
