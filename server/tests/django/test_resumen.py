"""Resumen mínimo del proyecto (encargo 31, T7; K4 = A). Solo datos sintéticos."""

from __future__ import annotations

import re

import pytest
from accounts import roles
from accounts.models import Membership, User
from django.urls import reverse
from projects.models import Project
from seguimiento import referencia, servicios
from seguimiento.management.commands.sembrar_seguimiento_fx import _linea, _parametros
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
    #: tabla escrita a mano: Seguimiento y Archivos 3D son las secciones con ruta (la lista de Topografía no existe)
    interno = [seguimiento, "/proyectos/FX-RES/visor/", detalle]
    tabla = {
        # encargo 35-ext: ADMIN suma Personas
        "ADMIN": [seguimiento, "/proyectos/FX-RES/visor/", "/proyectos/FX-RES/personas/", detalle],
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


def _compartidas(project, n: int, compartir: bool = True) -> None:
    """`n` incidencias FIXTURE en el proyecto, compartidas o internas."""
    co = User.objects.get_or_create(username="fx-res-co")[0]
    Membership.objects.get_or_create(user=co, project=project, defaults={"rol": "COORDINADOR"})
    modelador = User.objects.get_or_create(username="fx-res-mod")[0]
    revisor = User.objects.get_or_create(username="fx-res-rev")[0]
    Membership.objects.get_or_create(user=modelador, project=project, defaults={"rol": "MODELADOR"})
    Membership.objects.get_or_create(user=revisor, project=project, defaults={"rol": "REVISOR"})
    _parametros(project)
    linea = _linea(project, {"modelador": modelador, "revisor": revisor})
    for i in range(n):
        inc = servicios.crear_incidencia(
            project, co, linea, "FX-L1-S01", "TAREA", f"Caso FIXTURE {i}", "BAJA", modelador
        )
        if compartir:
            servicios.transicionar(inc, co, "COMPARTIR", 1, {"confirmar": True})


@pytest.mark.parametrize(
    ("n", "texto"),
    [(1, "1 incidencia compartida con usted."), (2, "2 incidencias compartidas con usted.")],
)
def test_el_mandante_ve_el_conteo_y_un_solo_enlace(client, mundo, n, texto):
    project, _ = mundo
    _compartidas(project, n)
    _compartidas(project, 1, compartir=False)
    otro = Project.objects.create(codigo="FX-RES2", nombre="Otro FIXTURE")
    _compartidas(otro, 1)
    html = _pagina(client, project, roles.CLIENTE_OBSERVADOR)
    assert texto in html and VACIO not in html and "Ver incidencias compartidas" in html
    assert _enlaces(html) == ["/proyectos/FX-RES/seguimiento/compartidas/"]
    assert "INC-" not in html


AVISO = "Hay contenido que no se puede mostrar en este momento. Avise al equipo J.E.J."


def test_sin_clave_y_con_compartida_avisa_en_vez_de_decir_que_no_hay(client, mundo, settings):
    project, _ = mundo
    _compartidas(project, 1)
    settings.CLAVE_SEUDONIMO = None
    html = _pagina(client, project, roles.CLIENTE_OBSERVADOR)
    assert AVISO in html and VACIO not in html and _enlaces(html) == []
    assert "/seguimiento/compartidas/" not in html and "compartida con usted." not in html


def test_sin_clave_y_sin_compartidas_queda_vacio(client, mundo, settings):
    project, _ = mundo
    _compartidas(project, 1, compartir=False)
    settings.CLAVE_SEUDONIMO = None
    html = _pagina(client, project, roles.CLIENTE_OBSERVADOR)
    assert VACIO in html and AVISO not in html


def test_con_una_visible_y_otra_oculta_hay_conteo_aviso_y_enlace(client, mundo, monkeypatch):
    project, _ = mundo
    _compartidas(project, 3)
    reales = referencia.calcular
    monkeypatch.setattr(
        referencia,
        "calcular",
        lambda pk, n: "R-0000000000" if n in (2, 3) else reales(pk, n),
    )
    html = _pagina(client, project, roles.CLIENTE_OBSERVADOR)
    assert "1 incidencia compartida con usted." in html and AVISO in html and VACIO not in html
    assert _enlaces(html) == ["/proyectos/FX-RES/seguimiento/compartidas/"]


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
