"""Compartir y dejar de compartir desde el detalle interno (encargo 33, T3)."""

from __future__ import annotations

import pytest
from core.models import AuditEvent
from django.test import Client
from django.urls import reverse
from seguimiento import mandante, referencia, servicios
from seguimiento.models import HistorialIncidencia, Incidencia

from tests.django.conftest import _usuario

SIN_PERMISO = "Solo un Coordinador o Dirección puede cambiar esta visibilidad."
NO_DISPONIBLE = (
    "La vista del Mandante no está disponible para esta incidencia. Avise al administrador."
)


@pytest.fixture
def mundo(proyecto, linea, dv1, coordinador, autor, revisor):
    inc = servicios.crear_incidencia(
        proyecto, coordinador, linea, "FX-L1-S01", "DEFECTO", "Caso FIXTURE", "ALTA", autor,
        descripcion="Descripción FIXTURE",
    )  # fmt: skip
    return {"p": proyecto, "inc": inc, "co": coordinador, "pr": autor, "rv": revisor}


def _cliente(user):
    c = Client()
    c.force_login(user)
    return c


def _url(inc):
    return reverse("seg:incidencia", kwargs={"codigo": inc.project.codigo, "numero": inc.numero})


def _foto(inc):
    inc.refresh_from_db()
    return (
        inc.visibilidad,
        inc.version,
        HistorialIncidencia.objects.filter(incidencia=inc).count(),
        AuditEvent.objects.count(),
    )


def _enviar(user, inc, accion, version=None, **extra):
    inc.refresh_from_db()
    datos = {"accion": accion, "version": inc.version if version is None else version, **extra}
    return _cliente(user).post(_url(inc), datos)


def test_compartir_dejar_y_volver_a_compartir_con_historial_y_auditoria(mundo):
    inc, co = mundo["inc"], mundo["co"]
    html = _cliente(co).get(_url(inc)).content.decode()
    assert "Interna: el Mandante no la ve." in html and "Esto verá el Mandante" in html
    ref = referencia.de(inc)
    assert ref in html and "Leí lo que verá el Mandante" in html

    c = _cliente(co)
    r = c.post(_url(inc), {"accion": "COMPARTIR", "version": 1, "leido": "1"}, follow=True)
    html = r.content.decode()
    assert "INC-000001: compartida con el Mandante." in html
    assert "Compartida con el Mandante desde el" in html and ref in html
    assert "Esto verá el Mandante" not in html and "Dejar de compartir" in html

    datos = {"accion": "DEJAR_DE_COMPARTIR", "version": 2, "texto": "Falta revisar."}
    html = c.post(_url(inc), datos, follow=True).content.decode()
    assert "INC-000001: se dejó de compartir con el Mandante." in html
    assert "Interna: el Mandante no la ve." in html

    assert _enviar(co, inc, "COMPARTIR", leido="1").status_code == 302
    inc.refresh_from_db()
    assert inc.visibilidad == "COMPARTIDA_MANDANTE" and referencia.de(inc) == ref
    acciones = list(
        HistorialIncidencia.objects.filter(incidencia=inc).values_list("accion", flat=True)
    )
    assert acciones == ["CREAR", "COMPARTIR", "DEJAR_DE_COMPARTIR", "COMPARTIR"]
    assert AuditEvent.objects.filter(accion="INCIDENCIA_COMPARTIR").count() == 2
    assert AuditEvent.objects.filter(accion="INCIDENCIA_DEJAR_DE_COMPARTIR").count() == 1


@pytest.mark.parametrize("rol", ["REVISOR", "ESPECIALISTA", "MODELADOR", "TOPOGRAFO", "ADMIN"])
def test_los_demas_roles_reciben_403_y_nada_cambia(mundo, rol):
    u = _usuario(f"fx-{rol.lower()}", mundo["p"], rol)
    inc = mundo["inc"]
    for compartida in (False, True):
        if compartida:
            servicios.transicionar(inc, mundo["co"], "COMPARTIR", 1, {"confirmar": True})
        antes = _foto(inc)
        for accion in ("COMPARTIR", "DEJAR_DE_COMPARTIR"):
            r = _enviar(u, inc, accion, leido="1", texto="x")
            assert r.status_code == 403 and SIN_PERMISO in r.content.decode()
        assert _foto(inc) == antes
        html = _cliente(u).get(_url(inc)).content.decode()
        assert "Visibilidad para el Mandante" in html and 'name="leido"' not in html
        assert ("disabled>" in html) is (rol != "ADMIN")


def test_direccion_puede_compartir(mundo):
    u = _usuario("fx-direccion", mundo["p"], "DIRECCION")
    assert _enviar(u, mundo["inc"], "COMPARTIR", leido="1").status_code == 302


def test_sin_casilla_sin_motivo_o_con_version_vieja_nada_cambia(mundo):
    inc, co = mundo["inc"], mundo["co"]
    antes = _foto(inc)
    r = _enviar(co, inc, "COMPARTIR", confirmar="1")
    assert r.status_code == 422 and "Marque que leyó lo que verá el Mandante." in r.content.decode()
    assert " open>" in r.content.decode()
    r = _enviar(co, inc, "COMPARTIR", version=9, leido="1")
    assert r.status_code == 409 and "La incidencia cambió" in r.content.decode()
    assert _foto(inc) == antes

    assert _enviar(co, inc, "COMPARTIR", leido="1").status_code == 302
    antes = _foto(inc)
    r = _enviar(co, inc, "DEJAR_DE_COMPARTIR", texto="  ")
    assert r.status_code == 422 and "Escriba por qué deja de compartirla." in r.content.decode()
    r = _enviar(co, inc, "DEJAR_DE_COMPARTIR", version=1, texto="Motivo que se conserva")
    assert r.status_code == 409 and "Motivo que se conserva" in r.content.decode()
    r = _enviar(co, inc, "COMPARTIR", leido="1")
    assert r.status_code == 409
    assert _foto(inc) == antes


def test_sin_clave_no_comparte_pero_si_deja_de_compartir(mundo, settings):
    inc, co = mundo["inc"], mundo["co"]
    settings.CLAVE_SEUDONIMO = None
    antes = _foto(inc)
    html = _cliente(co).get(_url(inc)).content.decode()
    assert (
        f'disabled>Compartir con el Mandante</button> <span class="muted">{NO_DISPONIBLE}' in html
    )
    r = _enviar(co, inc, "COMPARTIR", leido="1")
    assert r.status_code == 422 and NO_DISPONIBLE in r.content.decode() and _foto(inc) == antes

    servicios.transicionar(inc, co, "COMPARTIR", 1, {"confirmar": True})
    html = _cliente(co).get(_url(inc)).content.decode()
    assert "La ve con la referencia" not in html and "Dejar de compartir" in html
    assert _enviar(co, inc, "DEJAR_DE_COMPARTIR", texto="x").status_code == 302
    assert Incidencia.objects.get(pk=inc.pk).visibilidad == "INTERNA"


def test_sin_vista_previa_no_comparte_aunque_se_arme_el_envio(mundo, monkeypatch):
    inc, co = mundo["inc"], mundo["co"]
    monkeypatch.setattr(mandante, "vista_previa", lambda inc, ref: None)
    antes = _foto(inc)
    r = _enviar(co, inc, "COMPARTIR", leido="1")
    assert r.status_code == 422 and NO_DISPONIBLE in r.content.decode() and _foto(inc) == antes


def test_compartida_que_no_se_puede_mostrar_no_afirma_que_la_ve(mundo, monkeypatch):
    inc, co = mundo["inc"], mundo["co"]
    assert _enviar(co, inc, "COMPARTIR", leido="1").status_code == 302
    monkeypatch.setattr(mandante, "vista_previa", lambda inc, ref: None)
    html = _cliente(co).get(_url(inc)).content.decode()
    assert "La ve con la referencia" not in html and NO_DISPONIBLE in html
    assert _enviar(co, inc, "DEJAR_DE_COMPARTIR", texto="x").status_code == 302
    assert Incidencia.objects.get(pk=inc.pk).visibilidad == "INTERNA"


@pytest.mark.parametrize("accion", ["RESOLVER", "DESCARTAR"])
def test_en_una_compartida_se_avisa_que_el_mandante_vera_el_texto(mundo, accion):
    inc, co = mundo["inc"], mundo["co"]
    servicios.transicionar(inc, co, "INICIAR", 1)
    assert "El Mandante verá este texto." not in _cliente(co).get(_url(inc)).content.decode()
    servicios.transicionar(inc, co, "COMPARTIR", 2, {"confirmar": True})
    html = _cliente(co).get(_url(inc)).content.decode()
    assert f'aria-describedby="vera-{accion}"' in html and f'id="vera-{accion}"' in html
