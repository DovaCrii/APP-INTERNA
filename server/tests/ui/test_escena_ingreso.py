"""Escena decorativa del ingreso (encargo 31, T4; B1 de D2): generada, liviana, sin colores ni datos."""

from __future__ import annotations

import hashlib
import importlib.util
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from accounts.models import User
from django.urls import reverse

RAIZ = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "gen_escena_ingreso", RAIZ / "scripts" / "gen_escena_ingreso.py"
)
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)

_HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")


def _versionado() -> str:
    return gen.SALIDA.read_text(encoding="utf-8")


def _coincide(texto: str) -> bool:
    return texto == gen.generar()


def test_dos_ejecuciones_dan_el_mismo_sha():
    assert len({hashlib.sha256(gen.generar().encode()).hexdigest() for _ in range(2)}) == 1


def test_la_plantilla_versionada_es_la_salida_del_generador():
    assert _coincide(_versionado())


def test_control_negativo_editar_el_svg_a_mano_se_detecta():
    assert not _coincide(_versionado().replace('x="62"', 'x="63"'))


def test_peso_nodos_y_sin_colores_ni_estilos():
    svg = _versionado()
    assert len(svg.encode("utf-8")) <= 25_000
    assert sum(1 for _ in ET.fromstring(svg).iter()) <= 60
    assert not _HEX.search(svg) and "style=" not in svg and "rgb(" not in svg
    assert 'aria-hidden="true"' in svg


def test_cada_clase_de_retardo_existe_en_la_hoja():
    css = (RAIZ / "server" / "core" / "static" / "ui" / "gestion.css").read_text(encoding="utf-8")
    usadas = set(re.findall(r"\b(d\d{3})\b", _versionado()))
    assert usadas and all(f".{c} {{" in css for c in usadas)


def test_la_pagina_de_ingreso_rotula_el_dibujo(client, db):
    html = client.get(reverse("portal:ingresar")).content.decode()
    assert "Dibujo decorativo" in html and 'class="escena__dibujo"' in html
    assert "escena--animada" in html and "autofocus" not in html and "style=" not in html


def test_tras_un_error_la_escena_queda_quieta_y_el_foco_va_a_la_clave(client, db):
    r = client.post(reverse("portal:ingresar"), {"username": "fx-nadie", "password": "mala-0000"})
    html = r.content.decode()
    assert "escena--animada" not in html
    assert re.search(r'<input id="cl"[^>]*\sautofocus', html)
    assert 'value="fx-nadie"' in html and "mala-0000" not in html


def test_el_pie_toma_los_limites_de_los_ajustes(client, db, settings):
    settings.LOGIN_MAX_FALLOS = 7
    settings.LOGIN_BLOQUEO_SEGUNDOS = 600
    html = client.get(reverse("portal:ingresar")).content.decode()
    assert "Tras 7 intentos fallidos el ingreso se bloquea 10 minutos." in html


@pytest.mark.parametrize(("entorno", "se_ve"), [("PRUEBA", True), ("PRODUCCION", False)])
def test_entorno_de_prueba_solo_fuera_de_produccion(client, db, settings, entorno, se_ve):
    settings.ENTORNO = entorno
    assert ("Entorno de prueba" in client.get(reverse("portal:ingresar")).content.decode()) is se_ve
    client.force_login(User.objects.create_user("fx-entorno", password=None))
    html = client.get(reverse("portal:inicio")).content.decode()
    assert ("Entorno de prueba" in html) is se_ve
    assert re.search(rf'action="{reverse("portal:salir")}"', html) and "Cerrar sesión" in html
