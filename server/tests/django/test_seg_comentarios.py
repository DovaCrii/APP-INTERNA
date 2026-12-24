"""Comentarios entre el equipo y el Mandante, marca y filtro de la lista interna (encargo 33, T5)."""

from __future__ import annotations

import pytest
from accounts.acceso import SinPermiso
from accounts.models import Membership
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from seguimiento import referencia, servicios
from seguimiento.models import ComentarioIncidencia, Incidencia

from tests.django.conftest import _usuario


@pytest.fixture
def mundo(proyecto, linea, dv1, coordinador, autor):
    return {
        "p": proyecto,
        "linea": linea,
        "co": coordinador,
        "pr": autor,
        "ma": _usuario("fx-mandante", proyecto, "CLIENTE_OBSERVADOR"),
    }


def _crear(mundo, titulo="Caso FIXTURE", compartir=True):
    inc = servicios.crear_incidencia(
        mundo["p"], mundo["co"], mundo["linea"], "FX-L1-S01", "DEFECTO", titulo, "ALTA", mundo["pr"]
    )
    if compartir:
        inc = servicios.transicionar(inc, mundo["co"], "COMPARTIR", 1, {"confirmar": True})
    return inc


def _cliente(user, **kwargs):
    c = Client(**kwargs)
    c.force_login(user)
    return c


def _url(inc):
    return reverse("seg:compartida", kwargs={"codigo": "FX-PROY", "ref": referencia.de(inc)})


def _interna(inc):
    return reverse("seg:incidencia", kwargs={"codigo": "FX-PROY", "numero": inc.numero})


def _visibilidades():
    return list(ComentarioIncidencia.objects.order_by("id").values_list("visibilidad", flat=True))


def test_el_del_mandante_queda_compartido_y_el_interno_sin_casilla_interno(mundo):
    inc = _crear(mundo)
    c = _cliente(mundo["ma"])
    r = c.post(_url(inc), {"texto": "Pregunta del Mandante"}, follow=True)
    html = r.content.decode()
    assert r.redirect_chain == [(_url(inc), 302)]
    assert "Comentario enviado." in html and "Usted" in html and "Pregunta del Mandante" in html
    _cliente(mundo["co"]).post(_interna(inc), {"accion": "COMENTAR", "texto": "solo equipo"})
    assert _visibilidades() == ["COMPARTIDO", "INTERNO"]
    assert "solo equipo" not in c.get(_url(inc)).content.decode()
    datos = {"accion": "COMENTAR", "texto": "Respuesta", "visible_mandante": "1"}
    _cliente(mundo["co"]).post(_interna(inc), datos)
    html = c.get(_url(inc)).content.decode()
    assert "Respuesta" in html and "Equipo J.E.J." in html and "coord" not in html
    html = _cliente(mundo["co"]).get(_interna(inc)).content.decode()
    assert "Interno" in html and "Visible para el Mandante" in html
    assert 'name="visible_mandante" value="1" aria-describedby="ayuda-visible">' in html


def test_la_casilla_solo_existe_en_una_compartida(mundo):
    inc = _crear(mundo, compartir=False)
    html = _cliente(mundo["co"]).get(_interna(inc)).content.decode()
    assert 'name="visible_mandante"' not in html


@pytest.mark.parametrize(
    ("texto", "mensaje"),
    [
        ("   ", "Escriba el comentario."),
        ("a" * 4001, "El comentario admite hasta 4.000 caracteres."),
        ("con\x00nulo", "El texto tiene un carácter no permitido."),
    ],
)
def test_errores_del_mandante_422_y_conservan_lo_escrito(mundo, texto, mensaje):
    inc = _crear(mundo)
    r = _cliente(mundo["ma"]).post(_url(inc), {"texto": texto})
    html = r.content.decode()
    assert r.status_code == 422 and mensaje in html and 'aria-invalid="true"' in html
    assert ComentarioIncidencia.objects.count() == 0
    if texto.strip() and "\x00" not in texto:
        assert texto in html


def test_4000_caracteres_con_saltos_del_navegador_entran(mundo):
    inc = _crear(mundo)
    texto = "a" * 1999 + "\r\n" + "b" * 2000
    assert _cliente(mundo["ma"]).post(_url(inc), {"texto": texto}).status_code == 302
    assert len(ComentarioIncidencia.objects.get().texto) == 4000


def test_el_mandante_no_cambia_estado_ni_visibilidad(mundo):
    inc = _crear(mundo)
    datos = {"texto": "hola", "accion": "INICIAR", "version": 2, "visible_mandante": "0"}
    assert _cliente(mundo["ma"]).post(_url(inc), datos).status_code == 302
    inc.refresh_from_db()
    assert inc.estado == "ABIERTA" and inc.version == 2
    assert _visibilidades() == ["COMPARTIDO"]


def test_sin_csrf_403_y_el_script_sale_escapado(mundo):
    inc = _crear(mundo)
    c = _cliente(mundo["ma"], enforce_csrf_checks=True)
    assert c.post(_url(inc), {"texto": "x"}).status_code == 403
    assert ComentarioIncidencia.objects.count() == 0
    r = _cliente(mundo["ma"]).post(_url(inc), {"texto": "<script>y()</script>"}, follow=True)
    html = r.content.decode()
    assert "<script>y()" not in html and "&lt;script&gt;y()" in html


def test_con_un_objeto_desactualizado_nadie_deja_un_comentario_compartido(mundo):
    viejo = _crear(mundo)
    Incidencia.objects.filter(pk=viejo.pk).update(visibilidad="INTERNA")
    assert viejo.visibilidad == "COMPARTIDA_MANDANTE"
    with pytest.raises(SinPermiso):
        servicios.comentar(viejo, mundo["ma"], "hola")
    with pytest.raises(servicios.DatoInvalido):
        servicios.comentar(viejo, mundo["co"], "hola", visible_mandante=True)
    assert ComentarioIncidencia.objects.count() == 0


def test_si_deja_de_compartirse_al_enviar_da_404(mundo, monkeypatch):
    inc = _crear(mundo)
    url = _url(inc)
    real = servicios.comentar

    def antes_de_guardar(*args, **kwargs):
        Incidencia.objects.filter(pk=inc.pk).update(visibilidad="INTERNA")
        return real(*args, **kwargs)

    monkeypatch.setattr(servicios, "comentar", antes_de_guardar)
    assert _cliente(mundo["ma"]).post(url, {"texto": "hola"}).status_code == 404
    assert ComentarioIncidencia.objects.count() == 0


def _marcas(mundo, consulta=""):
    url = reverse("seg:incidencias", kwargs={"codigo": "FX-PROY"})
    return _cliente(mundo["co"]).get(url + consulta).content.decode()


def test_marca_y_filtro_de_sin_respuesta(mundo):
    interna = _crear(mundo, "Solo interna", compartir=False)
    inc = _crear(mundo, "Con pregunta")
    otra = _crear(mundo, "Sin preguntas")
    assert "Comentario del Mandante sin respuesta" not in _marcas(mundo).split("<tbody>")[1]
    servicios.comentar(inc, mundo["ma"], "¿?")
    servicios.comentar(inc, mundo["co"], "nota interna")  # no responde
    filas = _marcas(mundo, "?mandante=sin_respuesta")
    assert "Con pregunta" in filas and "Sin preguntas" not in filas and "1 de 3" in filas
    assert filas.count("Comentario del Mandante sin respuesta</span>") == 1
    filas = _marcas(mundo, "?mandante=compartidas")
    assert "Sin preguntas" in filas and "Solo interna" not in filas and "2 de 3" in filas
    servicios.comentar(inc, mundo["co"], "respuesta", visible_mandante=True)
    assert "1 de 3" not in _marcas(mundo, "?mandante=sin_respuesta")
    assert "Sin resultados" in _marcas(mundo, "?mandante=sin_respuesta")
    assert "Un filtro no es válido" in _marcas(mundo, "?mandante=x")
    assert interna.numero and otra.numero


AVISO_PENDIENTE = "El último comentario es del Mandante y no tiene respuesta."


def test_sin_respuesta_solo_cuenta_mientras_este_compartida(mundo):
    inc = _crear(mundo, "Con pregunta")
    co = _cliente(mundo["co"])
    assert AVISO_PENDIENTE not in co.get(_interna(inc)).content.decode()
    servicios.comentar(inc, mundo["ma"], "¿?")
    assert AVISO_PENDIENTE in co.get(_interna(inc)).content.decode()

    inc = servicios.transicionar(inc, mundo["co"], "DEJAR_DE_COMPARTIR", 2, {"motivo": "x"})
    assert "Sin resultados" in _marcas(mundo, "?mandante=sin_respuesta")
    assert "Comentario del Mandante sin respuesta</span>" not in _marcas(mundo)
    assert AVISO_PENDIENTE not in co.get(_interna(inc)).content.decode()

    servicios.transicionar(inc, mundo["co"], "COMPARTIR", 3, {"confirmar": True})
    filas = _marcas(mundo, "?mandante=sin_respuesta")
    assert "Con pregunta" in filas and "Comentario del Mandante sin respuesta</span>" in filas


def test_si_quien_escribio_ya_no_es_mandante_no_queda_pendiente(mundo):
    inc = _crear(mundo)
    servicios.comentar(inc, mundo["ma"], "¿?")
    Membership.objects.filter(user=mundo["ma"]).update(rol="REVISOR")
    assert "Sin resultados" in _marcas(mundo, "?mandante=sin_respuesta")


def test_la_lista_interna_no_consulta_por_fila(mundo):
    def consultas() -> int:
        with CaptureQueriesContext(connection) as c:
            _marcas(mundo)
        return len(c.captured_queries)

    servicios.comentar(_crear(mundo), mundo["ma"], "¿?")
    una = consultas()
    for n in range(9):
        servicios.comentar(_crear(mundo, f"Caso {n}"), mundo["ma"], "¿?")
    assert consultas() == una
