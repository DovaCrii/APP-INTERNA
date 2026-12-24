"""Endurecimiento de seguimiento: reasignar sin filtrar existencia, tope de vínculos, notificaciones por
membresía, contador con carrera, bandeja sin N+1 y paginada, avance inmutable, aislamiento entre proyectos."""

from __future__ import annotations

import datetime as dt
import json

import pytest
from accounts.models import Membership, User
from core.models import AuditoriaInmutable
from django.db import IntegrityError, connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from jej_kernel import contratos
from seguimiento import cronograma as cr
from seguimiento import servicios
from seguimiento.models import AvanceElemento, ContadorIncidencia, Incidencia, Notificacion

pytestmark = pytest.mark.django_db
CSV = (contratos.DIR_FIXTURES / "cronograma" / "fx_cronograma.csv").read_text(encoding="utf-8")


def _u(nombre, proyecto, rol):
    u = User.objects.create_user(nombre, password="x")
    if rol:
        Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


def _c(u):
    c = Client()
    c.force_login(u)
    return c


def _post(c, url, d):
    return c.post(url, json.dumps(d), content_type="application/json")


@pytest.fixture
def g(proyecto, autor, revisor, coordinador):
    return {"co": coordinador, "pr": autor, "rv": revisor,
            "pr2": _u("pr2", proyecto, "ESPECIALISTA"), "ma": _u("mand", proyecto, "CLIENTE_OBSERVADOR"),
            "ext": _u("ext", proyecto, None)}  # fmt: skip


@pytest.fixture
def inc(proyecto, linea, dv1, g):
    return servicios.crear_incidencia(
        proyecto, g["pr"], linea, "FX-L1-S04", "DEFECTO", "t (FIXTURE)", "ALTA", g["pr2"]
    )


# --- (7) reasignar y crear no filtran existencia
def test_reasignar_mandante_recibe_el_mismo_error_con_id_existente_e_inexistente(proyecto, inc, g):
    ma = _c(g["ma"])
    url = f"/api/v1/proyectos/{proyecto.codigo}/incidencias/INC-000001"
    # El Mandante solo la alcanza si está compartida.
    _post(_c(g["co"]), f"{url}/acciones/COMPARTIR", {"version": 1, "confirmar": True})
    ok = _post(
        ma, f"{url}/acciones/REASIGNAR", {"version": 2, "responsable": f"U-{g['rv'].pk:04d}"}
    )
    no = _post(ma, f"{url}/acciones/REASIGNAR", {"version": 2, "responsable": "U-9999"})
    assert ok.status_code == no.status_code == 403
    assert ok.json() == no.json()


def test_reasignar_estado_invalido_no_filtra_existencia(proyecto, inc, g):
    co = _c(g["co"])
    url = f"/api/v1/proyectos/{proyecto.codigo}/incidencias/INC-000001"
    _post(co, f"{url}/acciones/DESCARTAR", {"version": 1, "motivo": "dup"})
    a = _post(co, f"{url}/acciones/REASIGNAR", {"version": 2, "responsable": "U-9999"})
    b = _post(co, f"{url}/acciones/REASIGNAR", {"version": 2, "responsable": f"U-{g['rv'].pk:04d}"})
    assert a.status_code == b.status_code == 409 and a.json() == b.json()


def test_reasignar_autorizado_unifica_inexistente_y_no_miembro(proyecto, inc, g):
    co = _c(g["co"])
    url = f"/api/v1/proyectos/{proyecto.codigo}/incidencias/INC-000001/acciones/REASIGNAR"
    inexistente = _post(co, url, {"version": 1, "responsable": "U-9999"})
    no_miembro = _post(co, url, {"version": 1, "responsable": f"U-{g['ext'].pk:04d}"})
    mandante = _post(co, url, {"version": 1, "responsable": f"U-{g['ma'].pk:04d}"})
    assert inexistente.status_code == no_miembro.status_code == mandante.status_code == 422
    assert inexistente.json() == no_miembro.json() == mandante.json()
    assert _post(co, url, {"version": 1, "responsable": f"U-{g['rv'].pk:04d}"}).status_code == 200


def test_crear_incidencia_mandante_mismo_error_con_responsable_existente_e_inexistente(
    proyecto, linea, dv1, g
):
    ma = _c(g["ma"])
    base = {
        "linea": linea.codigo,
        "jej_id": "FX-L1-S04",
        "tipo": "DEFECTO",
        "titulo": "t",
        "prioridad": "ALTA",
    }
    a = _post(
        ma, f"/api/v1/proyectos/{proyecto.codigo}/incidencias", {**base, "responsable": "U-9999"}
    )
    b = _post(
        ma,
        f"/api/v1/proyectos/{proyecto.codigo}/incidencias",
        {**base, "responsable": f"U-{g['pr2'].pk:04d}"},
    )
    assert a.status_code == b.status_code == 403 and a.json() == b.json()


# --- (14) tope total de vínculos
def test_tope_total_de_vinculos_por_cronograma(proyecto, g, settings):
    settings.CRONOGRAMA_MAX_VINCULOS = 10  # FIXTURE: el CSV de prueba vincula 11
    with pytest.raises(cr.CronogramaRechazado, match="CRONOGRAMA_MAX_VINCULOS"):
        cr.importar_cronograma(proyecto, g["co"], CSV, "x.csv")
    from seguimiento.models import Cronograma, VinculoTareaElemento

    assert not Cronograma.objects.exists() and not VinculoTareaElemento.objects.exists()
    settings.CRONOGRAMA_MAX_VINCULOS = 11
    assert cr.importar_cronograma(proyecto, g["co"], CSV, "x.csv").tareas.count() == 2


# --- (15) notificaciones y membresía vigente
def test_notificaciones_solo_de_proyectos_donde_sigue_siendo_miembro(proyecto, inc, g):
    c = _c(g["pr2"])
    assert c.get("/api/v1/notificaciones").json()["sin_leer"] == 1
    nid = c.get("/api/v1/notificaciones").json()["items"][0]["id"]
    Membership.objects.filter(user=g["pr2"], project=proyecto).delete()
    assert c.get("/api/v1/notificaciones").json() == {"sin_leer": 0, "items": []}
    assert _post(c, f"/api/v1/notificaciones/{nid}/leer", {}).status_code == 404
    assert _post(c, "/api/v1/notificaciones/leer_todas", {}).json() == {"leidas": 0}
    assert Notificacion.objects.get(pk=nid).leida_en is None


def test_notificacion_interna_no_se_ve_si_ahora_es_mandante(proyecto, inc, g):
    Membership.objects.filter(user=g["pr2"], project=proyecto).update(rol="CLIENTE_OBSERVADOR")
    assert (
        _c(g["pr2"]).get("/api/v1/notificaciones").json()["items"] == []
    )  # incidencia no compartida
    Incidencia.objects.filter(pk=inc.pk).update(visibilidad="COMPARTIDA_MANDANTE")
    # ni compartida: la notificación lleva `INC-` y el Mandante no usa esta API (ADR 0042)
    assert _c(g["pr2"]).get("/api/v1/notificaciones").json()["items"] == []


# --- (17) contador con carrera
def test_contador_tolera_la_carrera_de_creacion(proyecto, linea, dv1, g, monkeypatch):
    original = ContadorIncidencia.objects.get_or_create
    estado = {"n": 0}

    def con_carrera(*a, **k):
        estado["n"] += 1
        if estado["n"] == 1:
            ContadorIncidencia.objects.create(project=proyecto)  # «otra transacción» la creó antes
            raise IntegrityError("carrera simulada")
        return original(*a, **k)

    monkeypatch.setattr(
        type(ContadorIncidencia.objects),
        "get_or_create",
        lambda self, *a, **k: con_carrera(*a, **k),
    )
    i = servicios.crear_incidencia(
        proyecto, g["pr"], linea, "FX-L1-S04", "DEFECTO", "t", "ALTA", g["pr2"]
    )
    assert i.codigo == "INC-000001" and ContadorIncidencia.objects.count() == 1


# --- (18) bandeja: sin N+1 y paginada
def test_bandeja_sin_n_mas_uno_y_paginada(proyecto, linea, dv1, g, settings):
    for n in range(12):
        servicios.crear_incidencia(
            proyecto, g["pr"], linea, "FX-L1-S04", "DEFECTO", f"t{n}", "BAJA", g["pr2"]
        )
    c = _c(g["pr2"])
    url = f"/api/v1/proyectos/{proyecto.codigo}/bandeja"
    c.get(url)  # calienta caches (contenttypes, etc.)
    with CaptureQueriesContext(connection) as q:
        r = c.get(url)
    assert r.status_code == 200 and r.json()["total"] == 12
    # El número de consultas no crece con las incidencias: se compara con 2 incidencias más.
    n12 = len(q)
    for n in range(8):
        servicios.crear_incidencia(
            proyecto, g["pr"], linea, "FX-L1-S04", "DEFECTO", f"u{n}", "BAJA", g["pr2"]
        )
    with CaptureQueriesContext(connection) as q3:
        c.get(url)
    assert len(q3) == n12
    p = c.get(url + "?tramo=SIN_FECHA&desde=5&limite=4").json()
    assert p["tramos"]["SIN_FECHA"]["n"] == 20 and len(p["tramos"]["SIN_FECHA"]["filas"]) == 4
    assert p["tramos"]["VENCIDAS"]["filas"] == []
    settings.BANDEJA_PAGINA_MAX = 3
    assert (
        len(c.get(url + "?tramo=SIN_FECHA&limite=100").json()["tramos"]["SIN_FECHA"]["filas"]) == 3
    )
    assert (
        c.get(url + "?tramo=NO").status_code == 422 and c.get(url + "?limite=0").status_code == 422
    )


# --- (19) AvanceElemento inmutable salvo la verificación
def test_avance_es_inmutable_salvo_el_update_condicional_de_verificacion(proyecto, linea, dv1, g):
    hoy = dt.date(2026, 12, 31)
    av = cr.declarar_avance(proyecto, g["pr"], linea, "FX-L1-S01", True, dt.date(2026, 12, 1), hoy)
    av.completado = False
    with pytest.raises(AuditoriaInmutable):
        av.save()
    with pytest.raises(AuditoriaInmutable):
        av.delete()
    qs = AvanceElemento.objects.filter(pk=av.pk)
    with pytest.raises(AuditoriaInmutable):
        qs.update(completado=False)
    with pytest.raises(AuditoriaInmutable):
        qs.delete()
    with pytest.raises(AuditoriaInmutable):
        qs.update()
    av = cr.verificar_avance(av, g["rv"], dt.date(2026, 12, 2), hoy)  # la verificación sí pasa
    assert av.verificado_por == g["rv"]
    assert AvanceElemento.objects.get(pk=av.pk).completado is True
