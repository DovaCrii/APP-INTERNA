"""Bandeja en pantalla (encargo 30, T6). Solo datos sintéticos."""

from __future__ import annotations

import datetime as dt
from io import StringIO

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from seguimiento import servicios

pytestmark = pytest.mark.django_db
ORDEN = ["POR_VERIFICAR", "VENCIDAS", "VENCE_HOY", "PROXIMOS_7", "MAS_ADELANTE", "SIN_FECHA"]


def _cliente(usuario) -> Client:
    c = Client()
    c.force_login(usuario)
    return c


def _url() -> str:
    return reverse("seg:bandeja", kwargs={"codigo": "FX-PROY"})


@pytest.fixture
def mundo(proyecto, linea, dv1, coordinador, autor, revisor):
    hoy = servicios.hoy_santiago()

    def crear(titulo, resp, dias=None, quien=None):
        return servicios.crear_incidencia(
            proyecto, quien or coordinador, linea, "FX-L1-S01", "TAREA", titulo, "BAJA", resp,
            vence=None if dias is None else hoy + dt.timedelta(days=dias), es_fixture=True,
        )  # fmt: skip

    def resolver(inc, quien):
        inc = servicios.transicionar(inc, quien, "INICIAR", inc.version)
        return servicios.transicionar(inc, quien, "RESOLVER", inc.version, {"resolucion": "Lista."})

    for n, dias in enumerate((-2, 0, 3, 30, None)):
        crear(f"Mía {n} FIXTURE", coordinador, dias)
    resolver(crear("Resuelta por otra persona FIXTURE", autor), autor)
    resolver(crear("Resuelta por mí FIXTURE", coordinador), coordinador)
    crear("De otra persona FIXTURE", autor, -1)
    return {"co": coordinador, "pr": autor, "p": proyecto}


def test_orden_suma_y_conteos_iguales_a_la_api(mundo):
    c = _cliente(mundo["co"])
    r = c.get(_url())
    tramos = r.context["tramos"]
    assert [t["clave"] for t in tramos] == ORDEN
    assert sum(t["n"] for t in tramos) == r.context["total"] == 6
    assert all(t["n"] == len(t["filas"]) for t in tramos)
    api = c.get("/api/v1/proyectos/FX-PROY/bandeja").json()
    assert api["total"] == r.context["total"]
    assert {t["clave"]: t["n"] for t in tramos} == {k: v["n"] for k, v in api["tramos"].items()}


def test_lo_que_resolvi_yo_no_esta_por_verificar(mundo):
    r = _cliente(mundo["co"]).get(_url())
    por_verificar = r.context["tramos"][0]
    assert [f["inc"].titulo for f in por_verificar["filas"]] == [
        "Resuelta por otra persona FIXTURE"
    ]
    assert "Resuelta por mí FIXTURE" not in r.content.decode()


def test_administrador_403_mandante_404(mundo):
    for rol, codigo in (("ADMIN", 403), ("CLIENTE_OBSERVADOR", 404)):
        u = User.objects.create_user(f"fx-{rol.lower()}", password=None)
        Membership.objects.create(user=u, project=mundo["p"], rol=rol)
        assert _cliente(u).get(_url()).status_code == codigo


def test_franja_con_los_seis_tramos_y_panel_solo_con_filas():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    c = Client()
    c.force_login(User.objects.get(username="fx-coordinador"))
    r = c.get(reverse("seg:bandeja", kwargs={"codigo": "FX-P1"}))
    html = r.content.decode()
    franja = html.split('class="seg-franja"')[1].split("</ul>")[0]
    assert franja.count("<li>") == 6
    con_filas = [t for t in r.context["tramos"] if t["filas"]]
    assert 0 < len(con_filas) < 6
    assert html.count('class="seccion seccion--panel"') == len(con_filas)
    assert "No tiene incidencias por atender." not in html


def test_sin_nada_que_atender_lo_dice_y_no_dibuja_paneles(proyecto):
    u = User.objects.create_user("fx-sin-nada", password=None)
    Membership.objects.create(user=u, project=proyecto, rol="MODELADOR")
    c = Client()
    c.force_login(u)
    html = c.get(reverse("seg:bandeja", kwargs={"codigo": proyecto.codigo})).content.decode()
    assert "No tiene incidencias por atender." in html and "seccion--panel" not in html
    assert html.count('<strong class="mono">0</strong>') == 6


# --- E41b T6 (V-15): las tablas de la bandeja comparten anchos de columna ---------------------------------


def test_las_tablas_de_la_bandeja_llevan_la_clase_de_anchos_fijos_y_la_lista_no(mundo):
    c = _cliente(mundo["co"])
    html = c.get(_url()).content.decode()
    assert html.count("seg-tabla--fija") == html.count("<table") > 1
    lista = c.get(reverse("seg:incidencias", kwargs={"codigo": "FX-PROY"})).content.decode()
    assert "<table" in lista and "seg-tabla--fija" not in lista
