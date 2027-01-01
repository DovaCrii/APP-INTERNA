"""El proyecto como centro (adenda 2 de la ficha E66, etapa C). Solo datos FIXTURE."""

from __future__ import annotations

import pytest
from accounts.models import Membership
from django.contrib.messages import get_messages
from django.urls import reverse
from projects.models import Project
from visor import cargas, emisiones, publicacion, servicios
from visor.models import Carga

from tests.viewer.ayudas import armar_mundo, cliente, persona
from tests.viewer.test_cola import en_cola


@pytest.fixture
def mundo(db, tmp_path, settings, monkeypatch):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    settings.CARGAS_DIR = tmp_path / "cargas"
    settings.CONVERSION_DIR = tmp_path / "conversion"
    settings.DISCO_RESERVA_GB = 0
    settings.CARGA_WEB = True
    monkeypatch.setattr(cargas, "PARTE_BYTES", 1000)
    return armar_mundo(tmp_path, settings)


def _ver(u, mundo, consulta=""):
    r = cliente(u).get(reverse("visor:visor", args=["FX-VIS"]) + consulta)
    assert r.status_code == 200, r.status_code
    return r.content.decode()


def _m(mundo, quien):
    return Membership.objects.get(user=mundo[quien], project=mundo["project"])


def _secreto(mundo):
    carpeta = servicios.crear_carpeta(mundo["project"], mundo["publicador"], "Carpeta reservada")
    publicacion.publicar(
        mundo["project"], mundo["publicador"], mundo["origen"], carpeta, "Borrador oculto"
    )


@pytest.mark.parametrize(
    "consulta",
    ["", "?carpeta=todas", "?estado=emitir", "?estado=atencion", "?estado=cargando", "?estado=zz"],
)
def test_revisor_no_ve_nada_no_emitido_ni_con_filtros(mundo, consulta):
    emisiones.emitir(mundo["paquete"], mundo["publicador"], [_m(mundo, "revisor")], "")
    _secreto(mundo)
    en_cola(mundo, nombre="Carga secreta")
    html = _ver(mundo["revisor"], mundo, consulta)
    for oculto in ("Borrador oculto", "Carpeta reservada", "Carga secreta", 'class="resumen"'):
        assert oculto not in html, oculto
    assert "Patio norte" in html
    for accion in (
        "Emitir",
        "Mover o renombrar",
        "Nueva carpeta",
        "Datos del proyecto",
        "<summary",
    ):
        assert accion not in html.split('<main id="mundo"')[1].split("</main>")[0], accion


def test_revisor_sin_nada_emitido(mundo):
    html = _ver(mundo["revisor"], mundo)
    assert "No tiene archivos para revisar." in html and "Patio" not in html
    assert "Aparecerán aquí cuando se los emitan." in html
    assert "Todavía no hay archivos publicados." not in html


def test_resumen_y_filtros_recorren_todas_las_carpetas(mundo):
    _secreto(mundo)
    carga = en_cola(mundo, nombre="En cola")
    html = _ver(mundo["publicador"], mundo, "?estado=emitir")
    assert "Borrador oculto" in html and "Patio norte" in html and "Carpeta reservada" in html
    assert "<b>2</b><span>Por emitir</span>" in html and "<b>1</b><span>Cargando</span>" in html
    assert carga.nombre not in html
    assert 'data-carga="' in _ver(mundo["publicador"], mundo, "?estado=cargando")
    Carga.objects.filter(pk=carga.pk).update(estado="FALLO", motivo="Motivo FIXTURE")
    html = _ver(mundo["publicador"], mundo, "?estado=atencion")
    assert "Motivo FIXTURE" in html and "Patio norte" not in html
    emisiones.emitir(mundo["paquete"], mundo["publicador"], [_m(mundo, "revisor")], "")
    html = _ver(mundo["publicador"], mundo, "?estado=revision")
    assert "Patio norte" in html and "Borrador oculto" not in html
    assert cliente(mundo["publicador"]).get("/proyectos/FX-VIS/visor/?estado=zz").status_code == 404


def test_acciones_segun_rol(mundo):
    admin, publicador = _ver(mundo["admin"], mundo), _ver(mundo["publicador"], mundo)
    personas = reverse("portal:personas", args=["FX-VIS"])
    datos = reverse("portal:datos", args=["FX-VIS"])
    assert "Compartir proyecto" in admin and datos in admin and personas in admin
    assert "Compartir proyecto" not in publicador and datos not in publicador
    subir = reverse("portal:cargar_proyecto", args=["FX-VIS"])
    en_carpeta = _ver(mundo["publicador"], mundo, f"?carpeta={mundo['carpeta'].pk}")
    assert "Cargar aquí" in en_carpeta and "Renombrar carpeta" in en_carpeta
    for html in (admin, publicador):
        assert f'href="{subir}">Cargar</a>' in html
        assert "Mover o renombrar" in html and "Retirar" in html and "Nueva carpeta" in html
    assert subir not in _ver(mundo["revisor"], mundo)
    assert "Unidad de las nubes: metro" in publicador


def test_proyecto_cerrado_no_ofrece_cambios(mundo):
    Project.objects.filter(pk=mundo["project"].pk).update(estado="CERRADO")
    html = _ver(mundo["admin"], mundo, f"?carpeta={mundo['carpeta'].pk}")
    for accion in ("Cargar aquí", "Nueva carpeta", "Mover o renombrar", "Compartir proyecto"):
        assert accion not in html, accion
    assert "Datos del proyecto" in html and "Retirar" in html


@pytest.mark.parametrize(("rol", "avisa"), [("REVISOR", True), ("COORDINADOR", False)])
def test_aviso_al_agregar_un_revisor(mundo, rol, avisa):
    persona("fx-nuevo")
    r = cliente(mundo["admin"]).post(
        reverse("portal:personas_agregar", args=["FX-VIS"]), {"usuario": "fx-nuevo", "rol": rol}
    )
    assert r.status_code == 302
    textos = [str(m) for m in get_messages(r.wsgi_request)]
    assert any("cuando se lo emita" in t for t in textos) is avisa


def test_la_entrada_muestra_todas_las_carpetas(mundo):
    _secreto(mundo)
    html = _ver(mundo["publicador"], mundo)
    assert "Patio norte" in html and "Borrador oculto" in html
    emisiones.emitir(mundo["paquete"], mundo["publicador"], [_m(mundo, "revisor")], "")
    html = _ver(mundo["revisor"], mundo)
    assert "Patio norte" in html and "Borrador oculto" not in html


def test_proyecto_vacio_y_navegacion_cerrada(mundo):
    publicacion.retirar(mundo["archivo"], 1, mundo["publicador"], "FIXTURE")
    subir = reverse("portal:cargar_proyecto", args=["FX-VIS"])
    nav = f'href="{subir}">'
    assert nav in _ver(mundo["publicador"], mundo)
    Project.objects.filter(pk=mundo["project"].pk).update(estado="CERRADO")
    assert nav not in _ver(mundo["publicador"], mundo)
