"""Línea de marco (encargo 28, T5): contenido por estado de georreferencia y marco de las coordenadas mostradas."""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from accounts.models import User
from django.core.management import call_command
from django.template.loader import render_to_string
from jej_kernel import georref_estado
from topografia import presentacion
from topografia import servicios as svc
from topografia.models import Levantamiento

from tests.ui.test_parciales import TERMINOS, _texto_visible


@pytest.fixture
def sembrado(db):
    call_command("sembrar_topo_fx", verbosity=0)
    return {
        "origen": Levantamiento.objects.get(nombre="Nube FX patio norte"),
        "destino": Levantamiento.objects.get(nombre="Ortomosaico FX acceso"),
    }


def _marco(estado, datos=None, marco_id="MARCO-X"):
    return SimpleNamespace(estado=estado, marco_id=marco_id, datos=datos or {})


def _lev():
    return SimpleNamespace(pk=7, project=SimpleNamespace(codigo="FX-P1"))


def _linea(client, lev, pestana: str) -> str:
    client.force_login(User.objects.get(username="fx-topografo"))
    url = f"/proyectos/{lev.project.codigo}/topografia/{lev.pk}/?pestana={pestana}"
    html = client.get(url).content.decode()
    pie = re.search(r'<footer class="pie-marco" aria-label="Marco">.*?</footer>', html, re.S)
    return _texto_visible(pie.group(0))


@pytest.mark.parametrize("estado", georref_estado.ESTADOS)
def test_solo_epsg_validado_dice_validada(db, estado):
    linea = presentacion.linea_marco(_lev(), _marco(estado))
    esperado = "validada" if estado == "EPSG_VALIDADO" else "NO validada"
    assert linea["georref"] == f"Georreferencia {esperado}"
    html = render_to_string("core/_linea_marco.html", {"linea": linea})
    assert _texto_visible(html).endswith(f"Georreferencia {esperado}")
    assert f"Georreferencia {esperado}" in TERMINOS
    assert "pestana=georreferencia" in html and "no-verificado" not in html


@pytest.mark.parametrize(
    "marco",
    [
        None,
        _marco("PENDIENTE_DECLARAR", {"unidades_lineales": {"valor": "PENDIENTE"}}),
        _marco("LOCAL_DECLARADO", {"crs_horizontal": {"epsg": None}}),
    ],
)
def test_lo_ausente_o_pendiente_se_lee_sin_dato(db, marco):
    linea = presentacion.linea_marco(_lev(), marco)
    assert (linea["epsg"], linea["datum"], linea["unidad"]) == ("sin dato",) * 3
    if marco is None:
        assert linea["marco"] == "sin dato" and linea["georref"] == "Georreferencia sin dato"
    html = render_to_string("core/_linea_marco.html", {"linea": linea})
    assert "None" not in html and "PENDIENTE<" not in html


def test_resumen_usa_el_marco_propio_y_control_el_de_destino(client, sembrado):
    origen = svc.vigente(sembrado["origen"])
    destino = origen.vinculo.marco_destino
    assert destino.marco_id != origen.marco_id
    resumen = _linea(client, sembrado["origen"], "resumen")
    control = _linea(client, sembrado["origen"], "control")
    assert origen.marco_id in resumen and destino.marco_id not in resumen
    # control negativo: si Control describiera el marco propio, estas dos comprobaciones fallarían
    assert destino.marco_id in control and origen.marco_id not in control
    assert str(destino.datos["crs_horizontal"]["epsg"]) in control and "Unidad m" in control
    # el estado es siempre el del propio levantamiento
    assert "Georreferencia NO validada" in control


def test_control_sin_vinculo_describe_el_marco_propio(client, sembrado):
    propio = svc.vigente(sembrado["destino"])
    assert propio.marco_id in _linea(client, sembrado["destino"], "control")
