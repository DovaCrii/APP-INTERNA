"""Las notas en las páginas de SOFOS Viewer (ADR 0057): Detalle, revisión y Emitir. Datos FIXTURE."""

from __future__ import annotations

import pytest
from django.urls import reverse
from visor import notas

from tests.viewer.ayudas_notas import actuar, armar_notas, crear, emitir, nueva_version

pytestmark = pytest.mark.django_db


@pytest.fixture
def mundo(tmp_path, settings):
    m = armar_notas(tmp_path, settings)
    emitir(m, None, m["revisor"], m["revisor_b"])
    return m


def pagina(client, mundo, usuario, nombre, version=1, consulta=""):
    client.force_login(usuario)
    args = [mundo["project"].codigo, mundo["archivo"].pk]
    if nombre != "visor:detalle":
        args.append(version)
    respuesta = client.get(reverse(nombre, args=args) + consulta)
    assert respuesta.status_code == 200
    return respuesta.content.decode()


def test_detalle_cuenta_enviadas_y_no_borradores(client, mundo):
    crear(mundo, mundo["revisor"], texto="Abierta FIXTURE")
    cerrada = crear(mundo, mundo["revisor_b"], texto="Cerrada FIXTURE")
    actuar(mundo, mundo["publicador"], cerrada, "resolver")
    crear(mundo, mundo["revisor"], texto="Borrador ajeno FIXTURE", enviar=False)
    html = pagina(client, mundo, mundo["publicador"], "visor:detalle")
    assert "<dt>Notas</dt><dd>1 abierta · 1 cerrada</dd>" in html
    assert "Borrador ajeno FIXTURE" not in html


def test_revision_muestra_solo_lo_propio_y_avisa_borradores(client, mundo):
    mia = crear(mundo, mundo["revisor"], texto="<script>mia FIXTURE</script>")
    otra = crear(mundo, mundo["revisor_b"], texto="Secreta de B FIXTURE")
    crear(mundo, mundo["revisor_b"], texto="Borrador de B FIXTURE", enviar=False)
    crear(mundo, mundo["revisor"], texto="Mi borrador FIXTURE", enviar=False)
    html = pagina(client, mundo, mundo["revisor"], "visor:revision")
    assert "&lt;script&gt;mia FIXTURE&lt;/script&gt;" in html
    assert notas.codigo_de(mia) in html
    assert "Tiene 1 borrador de nota sin enviar. Quien publica no lo ve." in html
    # control negativo: ni texto, ni código, ni conteo de B (tampoco en Inicio)
    inicio = client.get(reverse("portal:inicio")).content.decode()
    for pagina_html in (html, inicio):
        assert "de B FIXTURE" not in pagina_html
        assert notas.codigo_de(otra) not in pagina_html
    assert "borradores de nota" not in html


def test_sin_notas_la_revision_no_agrega_seccion(client, mundo):
    assert "Sus notas" not in pagina(client, mundo, mundo["revisor"], "visor:revision")


def test_emitir_avisa_las_abiertas_de_versiones_anteriores(client, mundo):
    crear(mundo, mundo["revisor"], texto="Uno FIXTURE")
    resuelta = crear(mundo, mundo["revisor"], texto="Dos FIXTURE")
    actuar(mundo, mundo["publicador"], resuelta, "resolver")
    crear(mundo, mundo["revisor"], texto="Borrador FIXTURE", enviar=False)
    nueva_version(mundo)
    html = pagina(client, mundo, mundo["publicador"], "visor:emitir", version=2)
    assert "Hay 1 nota abierta de versiones anteriores. No se cierra sola." in html
    crear(mundo, mundo["revisor_b"], texto="Tres FIXTURE")
    html = pagina(client, mundo, mundo["publicador"], "visor:emitir", version=2)
    assert "Hay 2 notas abiertas de versiones anteriores. No se cierran solas." in html


def test_con_dos_borradores_la_revision_habla_en_plural(client, mundo):
    for texto in ("Uno FIXTURE", "Dos FIXTURE"):
        crear(mundo, mundo["revisor"], texto=texto, enviar=False)
    html = pagina(client, mundo, mundo["revisor"], "visor:revision")
    assert "Tiene 2 borradores de nota sin enviar. Quien publica no los ve." in html
