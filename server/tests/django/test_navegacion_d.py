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
    # lo que no tiene ruta va como texto: solo Inicio y el proyecto son enlaces
    assert re.findall(r'<a href="([^"]+)">([^<]+)</a>', cab) == [
        ("/inicio/", "Inicio"),
        (f"/proyectos/{lev.project.codigo}/", lev.project.codigo),
        ("/cuenta/contrasena/", "Cambiar contraseña"),  # menú de usuario (encargo 35)
        ("/cuenta/segundo-factor/", "Segundo factor"),
    ]
    assert cab.count("<a ") == 4
    assert "<li>Topografía</li>" in cab and f'<li aria-current="page">{lev}</li>' in cab
    menu = re.search(r'<details class="menu-usuario">.*?</details>', cab, re.S).group(0)
    assert "Usuario: fx-topografo" in menu and 'id="boton-tema"' in menu
    assert 'id="boton-densidad"' in menu
    assert "Salir" not in html and "Perfil<" not in html
    assert f"<title>Levantamiento: {lev.nombre} · Levantamiento Digital</title>" in html


def _sin_datos_del_proyecto(html: str, lev) -> None:
    visible = html.replace(_url(lev), "")
    assert lev.project.codigo not in visible and lev.project.nombre not in visible
    assert lev.nombre not in visible and "Migas de pan" not in visible


def test_el_404_del_mandante_no_muestra_nombre_ni_codigo_del_proyecto(client, lev):
    estado, html = _pagina(client, lev, "fx-mandante")
    assert estado == 404 and "Página no encontrada." in html
    _sin_datos_del_proyecto(html, lev)


def test_el_anonimo_va_a_ingresar_sin_datos_del_proyecto(client, lev):
    r = client.get(_url(lev))
    assert r.status_code == 302 and r["Location"] == f"/ingresar/?next={_url(lev)}"
    assert r.content == b""
    seguida = client.get(r["Location"])
    assert seguida.status_code == 200
    _sin_datos_del_proyecto(seguida.content.decode(), lev)


def test_el_404_no_muestra_nombre_ni_codigo_del_proyecto(client, lev):
    User.objects.create_user("ajeno", password=None)
    estado, html = _pagina(client, lev, "ajeno")
    assert estado == 404
    assert lev.project.codigo not in html and lev.project.nombre not in html
    assert lev.nombre not in html


def test_control_negativo_la_pagina_con_acceso_si_muestra_el_codigo(client, lev):
    assert lev.project.codigo in _pagina(client, lev)[1]


# --- E41b T7 (V-19): migas del levantamiento con enlaces ---------------------------------------------------


def test_migas_del_levantamiento_enlazan_inicio_y_proyecto(client, lev):
    html = _pagina(client, lev)[1]
    migas = re.search(r'<nav class="migas".*?</nav>', html, re.S).group(0)
    assert re.findall(r'<a href="([^"]+)">([^<]+)</a>', migas) == [
        ("/inicio/", "Inicio"),
        (f"/proyectos/{lev.project.codigo}/", lev.project.codigo),
    ]
    niveles = [
        re.sub(r"<[^>]+>", "", li).strip() for li in re.findall(r"<li[^>]*>(.*?)</li>", migas)
    ]
    assert niveles == ["Inicio", lev.project.codigo, "Topografía", str(lev)]
