"""Cabecera D (encargo 28, T4): marca, migas, menú de usuario y nada del proyecto en las páginas de error."""

from __future__ import annotations

import re

import pytest
from accounts.models import User
from django.core.management import call_command
from topografia.models import Levantamiento


@pytest.fixture
def lev(db):
    call_command("sembrar_topo_fx", verbosity=0)
    return Levantamiento.objects.get(nombre="Nube FX patio norte")


def _url(lev) -> str:
    return f"/proyectos/{lev.project.codigo}/topografia/{lev.pk}/"


def _pagina(client, lev, usuario: str | None = "fx-topografo"):
    if usuario:
        client.force_login(User.objects.get(username=usuario))
    r = client.get(_url(lev))
    return r.status_code, r.content.decode()


def _cabecera(html: str) -> str:
    return re.search(r'<header class="cabecera">.*?</header>', html, re.S).group(0)


def test_cabecera_con_marca_migas_y_menu_de_usuario(client, lev):
    estado, html = _pagina(client, lev)
    cab = _cabecera(html)
    assert estado == 200
    assert "ui/marca/LD_icono_oscuro.svg" in cab and "Levantamiento Digital" in cab
    assert 'aria-label="Migas de pan"' in cab and html.count('aria-label="Migas de pan"') == 1
    for texto in (lev.project.codigo, "Topografía", f"LEV-{lev.pk}"):
        assert texto in cab
    assert "<a " not in cab  # lo que no tiene ruta va como texto
    menu = re.search(r'<details class="menu-usuario">.*?</details>', cab, re.S).group(0)
    assert "Usuario: fx-topografo" in menu and 'id="boton-tema"' in menu
    assert 'id="boton-densidad"' in menu
    assert "Salir" not in html and "Perfil<" not in html
    assert f"<title>Levantamiento: {lev.nombre} · Plataforma J.E.J.</title>" in html


@pytest.mark.parametrize("usuario", ["fx-mandante", None])
def test_el_403_no_muestra_nombre_ni_codigo_del_proyecto(client, lev, usuario):
    estado, html = _pagina(client, lev, usuario)
    assert estado == 403
    visible = html.replace(_url(lev), "")
    assert lev.project.codigo not in visible and lev.project.nombre not in visible
    assert lev.nombre not in visible and "Migas de pan" not in visible


def test_el_404_no_muestra_nombre_ni_codigo_del_proyecto(client, lev):
    User.objects.create_user("ajeno", password=None)
    estado, html = _pagina(client, lev, "ajeno")
    assert estado == 404
    assert lev.project.codigo not in html and lev.project.nombre not in html
    assert lev.nombre not in html


def test_control_negativo_la_pagina_con_acceso_si_muestra_el_codigo(client, lev):
    assert lev.project.codigo in _pagina(client, lev)[1]
