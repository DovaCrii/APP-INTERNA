"""Lista de incidencias en pantalla y panel del Resumen (encargo 30, T3). Solo datos sintéticos."""

from __future__ import annotations

import re
from io import StringIO

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from projects.models import Project
from seguimiento import servicios
from seguimiento.models import Incidencia

from tests.ui.test_contraste_estados import _temas, razon

pytestmark = pytest.mark.django_db


def _sin_token(html: str) -> str:
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]*"', "", html)


def _url(codigo: str = "FX-PROY") -> str:
    return reverse("seg:incidencias", kwargs={"codigo": codigo})


def _miembro(proyecto, nombre, rol):
    u = User.objects.create_user(nombre, password=None)
    Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


def _crear(proyecto, linea, quien, responsable, n, **extra):
    datos = {"tipo": "DEFECTO", "prioridad": "ALTA", **extra}
    return servicios.crear_incidencia(
        proyecto, quien, linea, "FX-L1-S01", datos["tipo"], f"Caso FIXTURE {n}",
        datos["prioridad"], responsable, es_fixture=True,
    )  # fmt: skip


@pytest.fixture
def mundo(proyecto, linea, dv1, coordinador, autor):
    return proyecto, linea, coordinador, autor


def _ver(client, usuario, consulta="", codigo="FX-PROY"):
    client.force_login(usuario)
    return client.get(_url(codigo) + consulta)


def test_el_numero_de_consultas_no_depende_de_las_filas(client, mundo):
    proyecto, linea, co, pr = mundo
    _crear(proyecto, linea, co, pr, 1)
    client.force_login(co)

    def consultas_de_la_pagina() -> int:
        with CaptureQueriesContext(connection) as c:
            r = client.get(_url())
        assert r.status_code == 200
        return len(c.captured_queries)

    con_una = consultas_de_la_pagina()
    for n in range(2, 51):
        _crear(proyecto, linea, co, pr if n % 2 else co, n)
    assert consultas_de_la_pagina() == con_una


def test_paginas_de_50_y_conteo(client, mundo):
    proyecto, linea, co, pr = mundo
    for n in range(1, 53):
        _crear(proyecto, linea, co, pr, n)
    html = _ver(client, co).content.decode()
    assert "52 de 52" in html and "Página 1 de 2" in html and "Caso FIXTURE 51<" not in html
    html = _ver(client, co, "?pagina=2").content.decode()
    assert "Caso FIXTURE 51<" in html and "Caso FIXTURE 1<" not in html
    assert _ver(client, co, "?pagina=no").status_code == 200


def test_filtros(client, mundo):
    proyecto, linea, co, pr = mundo
    _crear(proyecto, linea, co, pr, 1, prioridad="ALTA")
    _crear(proyecto, linea, co, co, 2, prioridad="BAJA")
    r = _ver(client, co, f"?prioridad=BAJA&responsable=U-{co.pk:04d}&q=fixture")
    assert [f["inc"].titulo for f in r.context["filas"]] == ["Caso FIXTURE 2"]
    assert (r.context["n"], r.context["total"]) == (1, 2)


@pytest.mark.parametrize(
    "consulta", ["?estado=NO_EXISTE", "?linea=OTRA&prioridad=BAJA", "?responsable=admin"]
)
def test_un_filtro_invalido_muestra_todo_y_lo_avisa(client, mundo, consulta):
    proyecto, linea, co, pr = mundo
    _crear(proyecto, linea, co, pr, 1)
    r = _ver(client, co, consulta)
    assert r.status_code == 200 and len(r.context["filas"]) == 1
    assert "Un filtro no es válido" in r.content.decode()


def test_una_incidencia_de_otro_proyecto_no_aparece(client, mundo):
    proyecto, linea, co, pr = mundo
    _crear(proyecto, linea, co, pr, 1)
    otro = Project.objects.create(codigo="FX-OTRO", nombre="Otro FIXTURE")
    ajeno = _miembro(otro, "fx-ajeno-co", "COORDINADOR")
    r = _ver(client, ajeno, codigo="FX-OTRO")
    assert r.status_code == 200 and r.context["total"] == 0
    assert "Caso FIXTURE 1" not in r.content.decode()
    assert "Aún no hay incidencias en este proyecto." in r.content.decode()


def test_el_mandante_recibe_el_mismo_404_que_un_proyecto_inexistente(client, mundo):
    proyecto, *_ = mundo
    ma = _miembro(proyecto, "fx-ma", "CLIENTE_OBSERVADOR")
    real, inexistente = (_ver(client, ma, codigo=c) for c in ("FX-PROY", "NO-EXISTE"))
    assert real.status_code == inexistente.status_code == 404
    assert _sin_token(real.content.decode()) == _sin_token(inexistente.content.decode())


def test_el_administrador_lee_la_lista(client, mundo):
    proyecto, linea, co, pr = mundo
    _crear(proyecto, linea, co, pr, 1)
    r = _ver(client, _miembro(proyecto, "fx-admin", "ADMIN"))
    assert r.status_code == 200 and "Caso FIXTURE 1" in r.content.decode()


def test_la_seccion_con_los_enlaces_del_resumen_es_un_panel(client, mundo):
    proyecto, _, co, _ = mundo
    client.force_login(co)
    html = client.get(reverse("portal:resumen", kwargs={"codigo": "FX-PROY"})).content.decode()
    assert re.search(
        r'<section class="seccion seccion--panel" aria-labelledby="h-secciones">', html
    )
    assert f'href="{_url()}"' in html


# --- contraste (§4 de la ficha-delta): tokens existentes, en ambos temas, sobre las superficies de gestión ---
SUPERFICIES = ("gestion-surface", "gestion-zebra", "sel-bg")


@pytest.mark.parametrize("tema", ["claro", "oscuro"])
@pytest.mark.parametrize("superficie", SUPERFICIES)
def test_texto_enlace_e_iconos_de_estado_al_menos_4_5(tema, superficie):
    t = _temas()[tema]
    for color in ("text", "gestion-text-muted", "primary", "aviso-fg", "ok-fg", "info-fg"):
        assert razon(t[color], t[superficie]) >= 4.5, (color, razon(t[color], t[superficie]))


@pytest.mark.parametrize("tema", ["claro", "oscuro"])
@pytest.mark.parametrize("superficie", ["gestion-surface", "sel-bg"])
def test_tramos_y_curva_al_menos_3(tema, superficie):
    t = _temas()[tema]
    for color in ("border-strong", "primary", "ok-fg", "gestion-text-muted"):
        assert razon(t[color], t[superficie]) >= 3, (color, razon(t[color], t[superficie]))


def test_control_negativo_el_borde_suave_no_alcanza_3():
    t = _temas()["claro"]
    assert razon(t["border"], t["gestion-surface"]) < 3


def test_lo_vencido_y_pendiente_se_destaca():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    c = Client()
    c.force_login(User.objects.get(username="fx-coordinador"))
    url = reverse("seg:incidencias", kwargs={"codigo": "FX-P1"})
    r = c.get(url)
    filas = r.context["filas"]
    vencidas = [f for f in filas if f["vencida"]]
    assert vencidas and all("Vencida" in f["vence"] for f in vencidas)
    assert all(f["inc"].estado in ("ABIERTA", "EN_CURSO", "RESUELTA") for f in vencidas)
    html = r.content.decode()
    assert html.count("seg-parte-linea") == 2 * len(vencidas)  # celda y bloque angosto
    assert 'class="col-prio seg-alta">Alta<' in html


def test_el_rotulo_vence_no_se_repite_y_la_fecha_va_aparte():
    from seguimiento import vistas

    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    hoy = servicios.hoy_santiago()
    for inc in Incidencia.objects.filter(project__codigo="FX-P1"):
        f = vistas.fila(inc, hoy)
        assert "(" not in f["vence"]
        assert f["vence_rotulo"] == (not f["vence"].startswith(("Vence", "Vencida")))
        assert not f["vence_fecha"] or f["vence_fecha"].startswith("(")


def test_la_fecha_de_vence_se_ve_y_la_bandeja_lleva_icono_en_el_aviso():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    c = Client()
    c.force_login(User.objects.get(username="fx-modelador"))
    kw = {"codigo": "FX-P1"}
    html = c.get(reverse("seg:incidencias", kwargs=kw)).content.decode()
    assert re.search(
        r'Vence en \d+ días? <span class="sin-corte">\(\d{2}-\d{2}-\d{4}\)</span>', html
    )
    html = c.get(reverse("seg:bandeja", kwargs=kw)).content.decode()
    assert re.search(
        r'estado--advertencia seg-parte-linea"><svg[^>]*>.*?alert-triangle.*?'
        r'<span class="texto">El elemento cambió en la versión de diseño 2',
        html,
        re.S,
    )
