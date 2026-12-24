"""Detalle de una incidencia, acciones y comentarios en pantalla (encargo 30, T4). Solo datos sintéticos."""

from __future__ import annotations

import re
from io import StringIO

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from seguimiento import servicios
from seguimiento.models import ComentarioIncidencia, HistorialIncidencia, Incidencia

pytestmark = pytest.mark.django_db


def _miembro(proyecto, nombre, rol):
    u = User.objects.create_user(nombre, password=None)
    Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


@pytest.fixture
def mundo(proyecto, linea, dv1, coordinador, autor, revisor):
    inc = servicios.crear_incidencia(
        proyecto, coordinador, linea, "FX-L1-S01", "DEFECTO", "Caso FIXTURE <script>x</script>",
        "ALTA", autor, es_fixture=True,
    )  # fmt: skip
    return {"p": proyecto, "inc": inc, "co": coordinador, "pr": autor, "rv": revisor}


def _url(inc) -> str:
    return reverse("seg:incidencia", kwargs={"codigo": "FX-PROY", "numero": inc.numero})


def _cliente(usuario, csrf=False) -> Client:
    c = Client(enforce_csrf_checks=csrf)
    c.force_login(usuario)
    return c


def _foto(inc):
    i = Incidencia.objects.get(pk=inc.pk)
    return (
        i.estado, i.version, i.visibilidad, i.responsable_id, i.vence,
        HistorialIncidencia.objects.filter(incidencia=i).count(),
        ComentarioIncidencia.objects.filter(incidencia=i).count(),
    )  # fmt: skip


def _enviar(usuario, inc, accion, version=None, **datos):
    version = Incidencia.objects.get(pk=inc.pk).version if version is None else version
    return _cliente(usuario).post(_url(inc), {"accion": accion, "version": version, **datos})


def _resuelta(m):
    assert _enviar(m["pr"], m["inc"], "INICIAR").status_code == 302
    assert _enviar(m["pr"], m["inc"], "RESOLVER", texto="Listo.").status_code == 302


def test_recorrido_iniciar_resolver_y_cierra_otra_persona(mundo):
    _resuelta(mundo)
    r = _cliente(mundo["rv"]).post(
        _url(mundo["inc"]), {"accion": "VERIFICAR_CERRAR", "version": 3}, follow=True
    )
    html = r.content.decode()
    assert r.status_code == 200 and "Cerrada (verificada)" in html
    assert "<span>INC-000001: verificada y cerrada." in html


def test_el_titulo_con_script_sale_escapado(mundo):
    html = _cliente(mundo["co"]).get(_url(mundo["inc"])).content.decode()
    assert "<script>x</script>" not in html and "&lt;script&gt;x&lt;/script&gt;" in html


def test_quien_resolvio_no_puede_cerrar_ni_con_un_post_manual(mundo):
    _resuelta(mundo)
    antes = _foto(mundo["inc"])
    r = _enviar(mundo["pr"], mundo["inc"], "VERIFICAR_CERRAR")
    assert r.status_code == 403 and _foto(mundo["inc"]) == antes
    assert 'role="alert"' in r.content.decode()
    html = _cliente(mundo["pr"]).get(_url(mundo["inc"])).content.decode()
    assert "disabled>Verificar y cerrar</button>" in html
    assert "Solo un Revisor, un Coordinador o el autor puede verificar y cerrar." in html


def test_409_dice_el_estado_actual_y_quien_lo_cambio(mundo):
    assert _enviar(mundo["pr"], mundo["inc"], "INICIAR").status_code == 302
    antes = _foto(mundo["inc"])
    r = _enviar(mundo["co"], mundo["inc"], "INICIAR", version=1)
    assert r.status_code == 409 and _foto(mundo["inc"]) == antes
    assert "ahora está En curso (cambio de autor)" in r.content.decode()


@pytest.mark.parametrize("accion", ["RESOLVER", "DESCARTAR"])
def test_sin_el_texto_obligatorio_422_y_se_conserva_lo_escrito(mundo, accion):
    assert _enviar(mundo["pr"], mundo["inc"], "INICIAR").status_code == 302
    antes = _foto(mundo["inc"])
    r = _enviar(mundo["co"], mundo["inc"], accion, texto="   ")
    html = r.content.decode()
    assert r.status_code == 422 and _foto(mundo["inc"]) == antes
    assert "Escriba" in html and "<details" in html and " open>" in html


def test_reasignar(mundo):
    inc = mundo["inc"]
    rv = f"U-{mundo['rv'].pk:04d}"
    actual = f"U-{mundo['pr'].pk:04d}"
    antes = _foto(inc)
    r = _enviar(mundo["co"], inc, "REASIGNAR", responsable=actual, vence="")
    assert r.status_code == 422 and "distintos" in r.content.decode()
    r = _enviar(mundo["co"], inc, "REASIGNAR", responsable="U-99999", vence="")
    assert r.status_code == 422 and servicios.MSJ_RESPONSABLE in r.content.decode()
    r = _enviar(mundo["co"], inc, "REASIGNAR", responsable=rv, vence="2026-02-30")
    assert r.status_code == 422 and _foto(inc) == antes
    r = _enviar(mundo["co"], inc, "REASIGNAR", responsable=rv, vence="2027-01-15")
    assert r.status_code == 302
    inc.refresh_from_db()
    assert inc.responsable_id == mundo["rv"].pk and inc.vence.isoformat() == "2027-01-15"


def test_compartir_por_post_no_cambia_nada(mundo):
    antes = _foto(mundo["inc"])
    r = _enviar(mundo["co"], mundo["inc"], "COMPARTIR", confirmar="1")
    assert r.status_code == 422 and _foto(mundo["inc"]) == antes


def test_sin_csrf_403(mundo):
    antes = _foto(mundo["inc"])
    r = _cliente(mundo["co"], csrf=True).post(
        _url(mundo["inc"]), {"accion": "INICIAR", "version": 1}
    )
    assert r.status_code == 403 and _foto(mundo["inc"]) == antes


def test_comentarios_siempre_internos(mundo):
    r = _enviar(mundo["co"], mundo["inc"], "COMENTAR", texto="Revisar.", visible_mandante="1")
    assert r.status_code == 422 and ComentarioIncidencia.objects.count() == 0
    assert "La incidencia no está compartida: el comentario no se guardó." in r.content.decode()
    r = _enviar(mundo["co"], mundo["inc"], "COMENTAR", texto="Revisar.")
    assert r.status_code == 302
    assert list(ComentarioIncidencia.objects.values_list("visibilidad", flat=True)) == ["INTERNO"]
    assert _enviar(mundo["co"], mundo["inc"], "COMENTAR", texto="  ").status_code == 422


def test_el_administrador_lee_sin_acciones_y_no_puede_enviar(mundo):
    ad = _miembro(mundo["p"], "fx-admin", "ADMIN")
    html = _cliente(ad).get(_url(mundo["inc"])).content.decode()
    assert "h-acciones" not in html and 'name="accion"' not in html
    antes = _foto(mundo["inc"])
    for accion in ("INICIAR", "COMENTAR"):
        assert _enviar(ad, mundo["inc"], accion, texto="x").status_code == 403
    assert _foto(mundo["inc"]) == antes


def test_mandante_e_incidencia_inexistente_404(mundo):
    ma = _miembro(mundo["p"], "fx-ma", "CLIENTE_OBSERVADOR")
    assert _cliente(ma).get(_url(mundo["inc"])).status_code == 404
    assert _enviar(ma, mundo["inc"], "COMENTAR", texto="x").status_code == 404
    url = reverse("seg:incidencia", kwargs={"codigo": "FX-PROY", "numero": 999})
    assert _cliente(mundo["co"]).get(url).status_code == 404


def test_punto_guardado_sin_coordenadas(mundo, proyecto, linea):
    punto = {
        "e_m": 12.5,
        "n_m": 7.25,
        "el_m": 3.0,
        "georeference_id": "FX-GEO-1",
        "georef_validada": False,
    }
    inc = servicios.crear_incidencia(
        proyecto, mundo["co"], linea, "FX-L1-S01", "TAREA", "Con punto FIXTURE", "BAJA",
        mundo["co"], punto=punto, es_fixture=True,
    )  # fmt: skip
    html = _cliente(mundo["co"]).get(_url(inc)).content.decode()
    assert "Punto guardado; se verá en el visor." in html
    assert "12.5" not in html and "12,5" not in html and "7,25" not in html


def test_boton_primario_solo_en_las_acciones_que_avanzan():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    c = Client()
    c.force_login(User.objects.get(username="fx-coordinador"))
    html = c.get(
        reverse("seg:incidencia", kwargs={"codigo": "FX-P1", "numero": 2})
    ).content.decode()
    primarios = re.findall(r'class="boton--primario">([^<]+)</button>', html)
    assert primarios == ["Iniciar"]
    assert '<button type="submit">Descartar</button>' in html


def test_el_historial_va_de_lo_mas_reciente_a_lo_mas_antiguo():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    c = Client()
    c.force_login(User.objects.get(username="fx-coordinador"))
    inc = Incidencia.objects.filter(estado="CERRADA").first()
    r = c.get(reverse("seg:incidencia", kwargs={"codigo": "FX-P1", "numero": inc.numero}))
    hechos = [h["hecho"] for h in r.context["historial"]]
    assert len(hechos) > 1 and hechos[-1] == "Creada"


def test_exito_y_error_se_distinguen():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    c = Client()
    c.force_login(User.objects.get(username="fx-coordinador"))
    inc = Incidencia.objects.get(numero=2)
    url = reverse("seg:incidencia", kwargs={"codigo": "FX-P1", "numero": inc.numero})
    mal = c.post(url, {"accion": "DESCARTAR", "version": inc.version, "texto": ""}).content.decode()
    bien = c.post(url, {"accion": "INICIAR", "version": inc.version}, follow=True).content.decode()
    assert 'seg-aviso--error" role="alert"' in mal and "seg-aviso--ok" not in mal
    assert 'seg-aviso--ok" role="status"' in bien and "seg-aviso--error" not in bien
