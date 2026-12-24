"""Georreferencia en el seguimiento (G1-T9): puntos PROYECTADOS y vista del mandante. Todo FIXTURE."""

from __future__ import annotations

import json

import pytest
from accounts.models import Membership, User
from django.test import Client
from django.urls import reverse
from seguimiento import referencia

pytestmark = pytest.mark.django_db
B = "/api/v1"
COORD = {
    "e_m": 300010.0,
    "n_m": 6000002.0,
    "el_m": 100.0,
    "georeference_id": "FX-GEO-1",
    "georef_validada": False,
}
CAMARA = {
    "tipo": "PERSPECTIVA", "marco": "PROYECTADO_ENEL_M", "pos": [300020.0, 6000010.0, 110.0],
    "objetivo": [300010.0, 6000002.0, 100.0], "arriba": [0.0, 0.0, 1.0], "fov_deg": 50.0,
}  # fmt: skip


def _post(c, url, datos):
    return c.post(url, data=json.dumps(datos), content_type="application/json")


def _c(u):
    c = Client()
    c.force_login(u)
    return c


@pytest.fixture
def P(proyecto):
    return f"{B}/proyectos/{proyecto.codigo}"


@pytest.fixture
def ctx(proyecto, autor, coordinador, linea, dv1):
    pr2 = User.objects.create_user("pr2", password="x")
    Membership.objects.create(user=pr2, project=proyecto, rol="ESPECIALISTA")
    ma = User.objects.create_user("mand", password="x")
    Membership.objects.create(user=ma, project=proyecto, rol="CLIENTE_OBSERVADOR")
    return {
        "pr": _c(autor),
        "co": _c(coordinador),
        "ma": _c(ma),
        "linea": linea,
        "resp": f"U-{pr2.pk:04d}",
    }


def _crear(ctx, P, **kw):
    d = {
        "linea": ctx["linea"].codigo, "jej_id": "FX-L1-S04", "tipo": "DEFECTO", "titulo": "t (FIXTURE)",
        "prioridad": "ALTA", "responsable": ctx["resp"],
    }  # fmt: skip
    d.update(kw)
    return _post(ctx["pr"], f"{P}/incidencias", d)


@pytest.mark.parametrize("estado", ["PENDIENTE_DECLARAR", "SIN_GEOREFERENCIA", "LOCAL_DECLARADO"])
def test_punto_proyectado_en_estado_no_absoluto_da_422(ctx, P, estado):
    punto = {**COORD, "marco": "PROYECTADO_ENEL_M", "estado_georreferencia": estado}
    r = _crear(ctx, P, punto=punto)
    assert r.status_code == 422 and "georreferencia absoluta" in r.json()["detalle"]
    # el marco implícito (solo estado) tampoco pasa
    assert _crear(ctx, P, punto={**COORD, "estado_georreferencia": estado}).status_code == 422
    assert _crear(ctx, P, punto={**COORD, "marco": "PROYECTADO_ENEL_M"}).status_code == 422


@pytest.mark.parametrize("estado", ["VINCULADO", "EPSG_DECLARADO", "EPSG_VALIDADO"])
def test_punto_proyectado_en_estado_absoluto_se_acepta(ctx, P, estado):
    punto = {**COORD, "marco": "PROYECTADO_ENEL_M", "estado_georreferencia": estado}
    assert _crear(ctx, P, punto=punto).status_code == 201


def test_punto_local_y_punto_anterior_a_g1_se_aceptan(ctx, P):
    assert (
        _crear(
            ctx,
            P,
            punto={**COORD, "marco": "LOCAL_M", "estado_georreferencia": "SIN_GEOREFERENCIA"},
        ).status_code
        == 201
    )
    assert _crear(ctx, P, punto=COORD).status_code == 201
    assert _crear(ctx, P).status_code == 201


def _compartir(ctx, P, n):
    return _post(
        ctx["co"],
        f"{P}/incidencias/INC-{n:06d}/acciones/COMPARTIR",
        {"version": 1, "confirmar": True},
    )


@pytest.mark.parametrize("estado", ["VINCULADO", "EPSG_DECLARADO", None, "EPSG_VALIDADO"])
def test_mandante_no_ve_coordenadas_aunque_el_cliente_declare_estado(ctx, P, estado):
    """H1: el estado enviado por el cliente NO desbloquea coordenadas para el Mandante (control negativo,
    incluido EPSG_VALIDADO). Mientras no haya marco persistido del que derivar el estado (Topografia,
    encargo-12), el Mandante nunca ve coordenadas; los roles internos siguen viendo lo que veian."""
    punto = {
        **COORD,
        **({"marco": "PROYECTADO_ENEL_M", "estado_georreferencia": estado} if estado else {}),
    }
    assert _crear(ctx, P, punto=punto, camara=CAMARA).status_code == 201
    assert _compartir(ctx, P, 1).status_code == 200
    # positivo: el equipo interno sí conserva las coordenadas (control del recorte)
    interno = ctx["co"].get(f"{P}/incidencias/INC-000001").json()["incidencia"]["ancla"]
    assert interno["punto"]["e_m"] == 300010.0 and "camara" in interno
    assert ctx["ma"].get(f"{P}/incidencias/INC-000001").status_code == 403
    proyecto = ctx["linea"].project
    inc = proyecto.incidencias.get(numero=1)
    urls = [
        reverse("seg:compartidas", kwargs={"codigo": proyecto.codigo}),
        reverse("seg:compartida", kwargs={"codigo": proyecto.codigo, "ref": referencia.de(inc)}),
    ]
    for url in urls:
        r = ctx["ma"].get(url)
        texto = r.content.decode()
        assert r.status_code == 200 and "Modo lectura · Mandante" in texto
        for prohibido in ("300010", "300.010", "6000002", "6.000.002", "e_m", "camara"):
            assert prohibido not in texto
