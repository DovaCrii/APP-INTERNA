"""Página «Cargar» de un proyecto (encargo 66, T8). Solo datos FIXTURE."""

from __future__ import annotations

import os
import time

import pytest
from accounts import servicios
from accounts.models import Membership, User
from django.urls import reverse
from django.utils import timezone
from visor import cargas, cola
from visor.models import Carga

from tests.viewer.ayudas import armar_mundo, cliente, persona
from tests.viewer.test_cargas import contenido, nueva
from tests.viewer.test_cola import publicada


@pytest.fixture
def mundo(db, tmp_path, settings, monkeypatch):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    settings.CARGAS_DIR = tmp_path / "cargas"
    settings.CONVERSION_DIR = tmp_path / "conversion"
    settings.DISCO_RESERVA_GB = 0
    monkeypatch.setattr(cargas, "PARTE_BYTES", 1000)
    return armar_mundo(tmp_path, settings)


def ver(u, mundo, codigo=None):
    codigo = codigo or mundo["project"].codigo
    return cliente(u).get(reverse("portal:cargar_proyecto", args=[codigo]))


def html(u, mundo) -> str:
    r = ver(u, mundo)
    assert r.status_code == 200
    return r.content.decode()


def test_permisos(mundo):
    assert ver(mundo["publicador"], mundo).status_code == 200
    assert ver(mundo["admin"], mundo).status_code == 200
    assert ver(mundo["revisor"], mundo).status_code == 403
    assert ver(mundo["vecino"], mundo).status_code == 404
    assert ver(None, mundo).status_code == 302
    sin = User.objects.create_user("fx-sin", password="x", tipo=None)
    Membership.objects.create(user=sin, project=mundo["project"], rol="COORDINADOR")
    assert ver(sin, mundo).status_code == 403


def test_solo_quien_administra_ve_los_botones_de_personas(mundo):
    agregar = reverse("portal:personas_agregar", args=["FX-VIS"])
    assert agregar in html(mundo["admin"], mundo)
    assert agregar not in html(mundo["publicador"], mundo)


def test_por_emitir_con_abrir_y_emitir(mundo):
    pagina = html(mundo["publicador"], mundo)
    assert "Por emitir (1)" in pagina and "Patio norte" in pagina
    args = ["FX-VIS", mundo["archivo"].pk, mundo["paquete"].version]
    assert reverse("visor:emitir", args=args) in pagina


def test_carga_subiendo_muestra_avance_y_acciones(mundo):
    ident = nueva(cliente(mundo["publicador"]), mundo, contenido(500))
    pagina = html(mundo["publicador"], mundo)
    assert "Subida incompleta: 0 %" in pagina and f'data-carga="{ident}"' in pagina
    assert "Subiendo" not in pagina  # eso solo lo escribe `carga.js` mientras esa pestaña sube
    assert 'data-accion="reanudar"' in pagina and 'data-accion="cancelar"' in pagina
    assert "Puede cargar hasta" in pagina and "de 2 GB" in pagina
    assert "Disponible en el servidor:" in pagina and "‹ Proyectos" in pagina
    assert "Originales en espera" not in pagina  # solo el administrador general


def test_falla_con_motivo_y_reintentar(mundo):
    nueva(cliente(mundo["publicador"]), mundo, contenido(500))
    Carga.objects.update(estado=Carga.FALLO, motivo="<b>FIXTURE</b>", actualizada=timezone.now())
    pagina = html(mundo["publicador"], mundo)
    assert "Falló" in pagina and 'data-accion="reintentar"' in pagina and "data-descartar" in pagina
    assert "&lt;b&gt;FIXTURE" in pagina and "se borra el" in pagina


def test_otro_publicador_no_ve_las_acciones_y_el_administrador_si_descarta(mundo):
    nueva(cliente(mundo["publicador"]), mundo, contenido(500))
    otro = persona("fx-otro-publica")
    Membership.objects.create(user=otro, project=mundo["project"], rol="COORDINADOR")
    assert "data-accion=" not in html(otro, mundo)
    pagina = html(mundo["admin"], mundo)
    assert 'data-accion="cancelar"' in pagina and 'data-accion="reanudar"' not in pagina


def test_publicada_muestra_original_extension_y_estado(mundo, settings):
    carga = publicada(mundo, settings)
    pagina = html(mundo["publicador"], mundo)
    assert "Original en el servidor, pendiente de copia" in pagina
    assert "Extensión:" in pagina and "Por emitir (2)" in pagina
    casos = (
        ("CONFIRMADO", "Copia comprobada, liberando espacio"),
        ("ATENCION", "No se pudo copiar el original. Avise al administrador"),
        ("EN_OFICINA", "Original guardado en la oficina el "),
    )
    for estado, texto in casos:
        Carga.objects.filter(pk=carga.pk).update(
            original_estado=estado, original_borrado_en=timezone.now()
        )
        assert texto in html(mundo["publicador"], mundo)
    assert cola.pasada() is True


def test_el_general_ve_los_originales_en_espera(mundo, settings):
    publicada(mundo, settings)
    general = persona("fx-general")
    servicios.nombrar_administrador(general, usuario_so="fx-so")
    assert "Originales en espera de copia: 1" in html(general, mundo)


def test_cerrado_y_carga_apagada(mundo, settings):
    mundo["project"].estado = "CERRADO"
    mundo["project"].save()
    pagina = html(mundo["publicador"], mundo)
    assert "form-carga" not in pagina and "El proyecto está cerrado." in pagina
    settings.CARGA_WEB = False
    assert "no está habilitada" in html(mundo["publicador"], mundo)


def test_lo_terminado_va_al_historial_y_lo_pendiente_queda_a_la_vista(mundo, settings):
    publicada(mundo, settings)  # por emitir
    nueva(cliente(mundo["publicador"]), mundo, contenido(500), nombre="Vieja")
    Carga.objects.filter(nombre="Vieja").update(estado=Carga.CANCELADA)
    pagina = html(mundo["publicador"], mundo)
    assert "Cargas anteriores (1)" in pagina
    antes, despues = pagina.split("Cargas anteriores")
    assert "Patio sur" in antes and "Vieja" not in antes and "Vieja" in despues


@pytest.mark.parametrize("caso", ["ausente", "enlace", "futura", "carpeta"])
def test_ultima_conexion_no_muestra_una_fecha_falsa(mundo, settings, tmp_path, caso):
    ruta = settings.CARGAS_DIR / "copia" / "conexion" / "ultima"
    ruta.parent.mkdir(parents=True)
    if caso == "enlace":
        (tmp_path / "otro").write_bytes(b"")
        try:
            ruta.symlink_to(tmp_path / "otro")
        except OSError:
            pytest.skip("el equipo no permite crear enlaces")
    elif caso == "futura":
        ruta.write_bytes(b"")
        os.utime(ruta, (time.time() + 86400, time.time() + 86400))
    elif caso == "carpeta":
        ruta.mkdir()
    general = persona("fx-general")
    servicios.nombrar_administrador(general, usuario_so="fx-so")
    pagina = html(general, mundo)
    assert "todavía no se ha conectado" in pagina and "Última conexión" not in pagina


def test_ultima_conexion_vieja_con_originales_en_espera(mundo, settings):
    publicada(mundo, settings)
    general = persona("fx-general")
    servicios.nombrar_administrador(general, usuario_so="fx-so")
    ruta = settings.CARGAS_DIR / "copia" / "conexion" / "ultima"
    ruta.parent.mkdir(parents=True)
    ruta.write_bytes(b"")
    pagina = html(general, mundo)
    assert "Última conexión de la tarea de copia: " in pagina
    assert 'class="meta aviso-t"' not in pagina
    os.utime(ruta, (time.time() - 49 * 3600,) * 2)
    assert 'class="meta aviso-t"' in html(general, mundo)
    assert "Última conexión" not in html(mundo["publicador"], mundo)


def test_sin_conversion_de_nubes_no_se_ofrece(mundo, settings):
    assert 'value="NUBE"' in html(mundo["publicador"], mundo)
    settings.CONVERSION_NUBES = False
    assert 'value="NUBE"' not in html(mundo["publicador"], mundo)


def test_mis_proyectos_lleva_a_la_pagina_de_carga(mundo):
    r = cliente(mundo["publicador"]).get(reverse("portal:cargar"))
    assert reverse("portal:cargar_proyecto", args=["FX-VIS"]) in r.content.decode()
