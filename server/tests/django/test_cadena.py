"""Cadena de etapas y plano en Inicio (encargo 31, T6). Solo datos sintéticos."""

from __future__ import annotations

import re

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.urls import reverse
from projects.models import Project
from topografia import presentacion
from topografia.models import DerivadoTopo, Levantamiento, MarcoLevantamiento

SIN_COORDENADAS = "Este control no incluye coordenadas"


@pytest.fixture
def sembrado(db):
    call_command("sembrar_topo_fx", verbosity=0)


def _lev_fx() -> Levantamiento:
    return Levantamiento.objects.get(nombre="Nube FX patio norte")


def _etapas(lev, derivados=()):
    marco = lev.marcos.order_by("-version").first()
    puntos = presentacion.puntos_control(marco)
    return presentacion.etapas_cadena(lev, marco, puntos, list(derivados))


def _inicio(client, usuario) -> str:
    client.force_login(User.objects.get(username=usuario))
    return client.get(reverse("portal:inicio")).content.decode()


def test_control_en_tolerancia_no_valida_la_georreferencia(sembrado):
    registro, georref, control, derivados = _etapas(_lev_fx(), _lev_fx().derivados.all())
    assert (registro["nivel"], registro["texto"]) == ("correcto", "Registrado")
    assert (georref["nivel"], georref["texto"]) == ("advertencia", "Vinculado, NO validada")
    assert (control["nivel"], control["texto"]) == ("correcto", "1 de 1 en tolerancia")
    assert control["detalle"].startswith("Comprobación ")
    assert (derivados["nivel"], derivados["texto"]) == ("error", "1 falló")
    assert derivados["detalle"] == "1 de 4 terminados"


def test_la_pagina_nunca_dice_validada_ni_traza_continua_tras_georreferencia(client, sembrado):
    html = _inicio(client, "fx-topografo")
    cadena = html.split('<ol class="cadena">')[1].split("</ol>")[0]
    assert "Georreferencia validada" not in cadena
    assert re.findall(r'class="riel riel--([\w-]+) d\d{3}"', cadena) == [
        "correcto", "advertencia", "correcto", "error",
    ]  # fmt: skip
    assert "El control en tolerancia no valida la georreferencia." in html and "style=" not in html
    # Archivos 3D existe: Inicio no puede decir que el visor no está disponible
    assert "procese el MDT" not in html and ">Visor<" not in cadena


@pytest.mark.parametrize(
    ("estados", "esperado"),
    [
        ((), ("sin-dato", "sin dato")),
        (("TERMINADO", "PENDIENTE"), ("informacion", "Pendiente")),
        (("PENDIENTE", "EN_CURSO"), ("informacion", "En curso")),
        (("FALLIDO", "EN_CURSO", "FALLIDO"), ("error", "2 fallaron")),
        (("TERMINADO", "TERMINADO"), ("correcto", "Terminado")),
    ],
)
def test_prioridad_de_derivados(sembrado, estados, esperado):
    etapa = _etapas(_lev_fx(), [DerivadoTopo(estado=e) for e in estados])[3]
    assert (etapa["nivel"], etapa["texto"]) == esperado


def test_plano_con_linea_de_marco_del_destino_y_estado_del_levantamiento(client, sembrado):
    lev = _lev_fx()
    destino = lev.marcos.order_by("-version").first().vinculo.marco_destino
    html = _inicio(client, "fx-topografo")
    pie = html.split('class="ultimo__marco"')[1].split("</ul>")[0]
    assert str(lev) in pie and destino.marco_id in pie and "Georreferencia NO validada" in pie
    base = reverse("topografia:levantamiento", args=["FX-P1", lev.pk])
    assert f'href="{base}?pestana=control"' in html
    assert 'role="img" aria-label="Plano de ' in html and SIN_COORDENADAS not in html


def test_caso_a_sin_coordenadas_no_dibuja_ni_pone_linea_de_marco(client, db):
    project = Project.objects.create(codigo="FX-CASOA", nombre="Proyecto FIXTURE caso A")
    usuario = User.objects.create_user("fx-casoa", password=None)
    Membership.objects.create(user=usuario, project=project, rol="TOPOGRAFO")
    lev = Levantamiento.objects.create(project=project, nombre="FX A", tipo="LAS", sha256="a" * 64)
    MarcoLevantamiento.objects.create(
        levantamiento=lev,
        version=1,
        marco_id="FX-MARCO-A",
        estado="EPSG_DECLARADO",
        datos={
            "puntos_comprobacion": [{"id": "CK-A", "residuo_mm": 1.0, "fuente": "FIXTURE: prueba"}],
            "tolerancias": {"residuo_mm": {"valor": 5.0, "fuente": "FIXTURE: prueba"}},
        },
    )
    html = _inicio(client, "fx-casoa")
    assert SIN_COORDENADAS in html and "1 punto" in html
    assert 'class="linea-marco"' not in html and 'class="plano"' not in html
