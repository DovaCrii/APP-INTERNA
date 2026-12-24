"""T-d10: API /api/v1/ de seguimiento (códigos 200/201/403/404/409/422 y validez contra issue/1)."""

from __future__ import annotations

import json

import pytest
from accounts.models import Membership, User
from django.test import Client
from jej_kernel import contratos
from projects.models import ProjectParameters
from seguimiento.models import AvanceElemento

pytestmark = pytest.mark.django_db
B = "/api/v1"


def _u(nombre, proyecto, rol):
    u = User.objects.create_user(nombre, password="x")
    if rol:
        Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


def _c(u):
    c = Client()
    c.force_login(u)
    return c


def _post(c, url, datos):
    return c.post(url, data=json.dumps(datos), content_type="application/json")


@pytest.fixture
def g(proyecto, autor, revisor, coordinador):
    return {
        "co": _c(coordinador), "pr": _c(autor), "rv": _c(revisor),
        "pr2": _u("pr2", proyecto, "ESPECIALISTA"), "ma": _u("mand", proyecto, "CLIENTE_OBSERVADOR"),
        "ext": _u("ext", proyecto, None), "ad": _u("adm", proyecto, "ADMIN"),
    }  # fmt: skip


@pytest.fixture
def P(proyecto):
    return f"{B}/proyectos/{proyecto.codigo}"


@pytest.fixture
def crear(P, g, linea, dv1):
    def _crear(**kw):
        d = {"linea": linea.codigo, "jej_id": "FX-L1-S04", "tipo": "DEFECTO", "titulo": "t (FIXTURE)",
             "prioridad": "ALTA", "responsable": f"U-{g['pr2'].pk:04d}"}  # fmt: skip
        d.update(kw)
        return _post(g["pr"], f"{P}/incidencias", d)

    return _crear


def test_sin_sesion_401(P):
    assert Client().get(f"{P}/incidencias").status_code == 401


def test_crear_devuelve_201_y_valida_issue_1(crear):
    r = crear()
    assert r.status_code == 201
    inc = r.json()["incidencia"]
    assert contratos.errores("issue-1", inc) == [] and inc["id"] == "INC-000001"
    assert r.json()["modo_lectura"] is False


def test_crear_422_y_403(crear, P, g, linea):
    assert crear(jej_id="FX-NO").status_code == 422
    assert crear(tipo="OTRO").status_code == 422
    assert (
        _post(
            g["pr"],
            f"{P}/incidencias",
            {
                "linea": "NO",
                "jej_id": "x",
                "tipo": "DEFECTO",
                "titulo": "t",
                "prioridad": "ALTA",
                "responsable": "U-0001",
            },
        ).status_code
        == 422
    )
    r = _post(
        _c(g["ma"]),
        f"{P}/incidencias",
        {
            "linea": linea.codigo,
            "jej_id": "FX-L1-S04",
            "tipo": "DEFECTO",
            "titulo": "t",
            "prioridad": "ALTA",
            "responsable": f"U-{g['pr2'].pk:04d}",
        },
    )
    assert r.status_code == 403
    assert _c(g["ext"]).get(f"{P}/incidencias").status_code == 404


def test_flujo_por_api_con_409_y_403(crear, P, g):
    crear()
    pr2, rv = _c(g["pr2"]), g["rv"]
    url = f"{P}/incidencias/INC-000001"
    assert _post(pr2, f"{url}/acciones/INICIAR", {"version": 1}).status_code == 200
    assert (
        _post(rv, f"{url}/acciones/DESCARTAR", {"version": 1, "motivo": "dup"}).status_code == 409
    )  # versión vieja
    r = _post(pr2, f"{url}/acciones/RESOLVER", {"version": 2, "resolucion": "ok (FIXTURE)"})
    assert r.status_code == 200 and r.json()["incidencia"]["estado"] == "RESUELTA"
    assert (
        _post(pr2, f"{url}/acciones/VERIFICAR_CERRAR", {"version": 3}).status_code == 403
    )  # resolvió él
    assert (
        _post(rv, f"{url}/acciones/RESOLVER", {"version": 3, "resolucion": "x"}).status_code == 409
    )  # estado
    assert (
        _post(rv, f"{url}/acciones/RECHAZAR_RESOLUCION", {"version": 3, "motivo": " "}).status_code
        == 422
    )
    r = _post(rv, f"{url}/acciones/VERIFICAR_CERRAR", {"version": 3})
    assert r.status_code == 200 and contratos.errores("issue-1", r.json()["incidencia"]) == []
    assert _post(rv, f"{url}/acciones/NO_EXISTE", {"version": 4}).status_code == 404


def test_detalle_lista_acciones_y_filtros(crear, P, g):
    crear()
    d = g["co"].get(f"{P}/incidencias/INC-000001").json()
    assert {a["accion"] for a in d["acciones"]} >= {"INICIAR", "DESCARTAR"} and d[
        "ancla_obsoleta"
    ] is None
    assert len(g["co"].get(f"{P}/incidencias?estado=ABIERTA").json()) == 1
    assert g["co"].get(f"{P}/incidencias?estado=CERRADA").json() == []
    assert len(g["co"].get(f"{P}/incidencias?q=FIXTURE").json()) == 1


def test_mandante_solo_ve_compartidas_y_el_resto_404(crear, P, g):
    crear()
    ma = _c(g["ma"])
    assert ma.get(f"{P}/incidencias").json() == []
    assert ma.get(f"{P}/incidencias/INC-000001").status_code == 404
    assert _post(ma, f"{P}/incidencias/INC-000001/comentarios", {"texto": "x"}).status_code == 404
    assert (
        _post(
            g["co"],
            f"{P}/incidencias/INC-000001/acciones/COMPARTIR",
            {"version": 1, "confirmar": True},
        ).status_code
        == 200
    )
    d = ma.get(f"{P}/incidencias/INC-000001").json()
    assert d["modo_lectura"] is True and d["acciones"] == []
    assert len(ma.get(f"{P}/incidencias").json()) == 1
    assert (
        _post(ma, f"{P}/incidencias/INC-000001/comentarios", {"texto": "Gracias"}).status_code
        == 201
    )
    assert (
        _post(
            ma, f"{P}/incidencias/INC-000001/acciones/DESCARTAR", {"version": 2, "motivo": "x"}
        ).status_code
        == 403
    )
    assert ma.get(f"{P}/bandeja").status_code == 403


def test_bandeja_notificaciones(crear, P, g):
    crear()
    b = _c(g["pr2"]).get(f"{P}/bandeja").json()
    assert b["total"] == 1 and b["tramos"]["SIN_FECHA"]["filas"][0]["id"] == "INC-000001"
    n = _c(g["pr2"]).get(f"{B}/notificaciones").json()
    assert n["sin_leer"] == 1 and n["items"][0]["incidencia"] == "INC-000001"
    c = _c(g["pr2"])
    assert _post(c, f"{B}/notificaciones/{n['items'][0]['id']}/leer", {}).status_code == 200
    assert c.get(f"{B}/notificaciones").json()["sin_leer"] == 0
    assert _post(c, f"{B}/notificaciones/99999/leer", {}).status_code == 404
    assert (
        _post(g["co"], f"{B}/notificaciones/{n['items'][0]['id']}/leer", {}).status_code == 404
    )  # ajena


def test_cronograma_avance_y_corte_por_api(P, g, proyecto, linea, dv1, monkeypatch):
    import datetime as dt

    monkeypatch.setattr("seguimiento.cronograma.hoy_santiago", lambda: dt.date(2026, 12, 31))
    csv = (contratos.DIR_FIXTURES / "cronograma" / "fx_cronograma.csv").read_text(encoding="utf-8")
    ora = contratos.cargar_json(contratos.DIR_FIXTURES / "cronograma" / "avance_esperado_fx.json")
    par = ProjectParameters.objects.get(project=proyecto, estado="VIGENTE")
    par.datos["parametros"].update(ora["entradas"]["parametros"])
    par.save()
    co = g["co"]
    assert (
        _post(
            g["pr"], f"{P}/cronogramas", {"nombre_original": "x.csv", "contenido": csv}
        ).status_code
        == 403
    )
    assert (
        _post(co, f"{P}/cronogramas", {"nombre_original": "x.csv", "contenido": "mal"}).status_code
        == 422
    )
    ok = _post(co, f"{P}/cronogramas", {"nombre_original": "x.csv", "contenido": csv})
    assert ok.status_code == 201, ok.content
    dup = _post(co, f"{P}/cronogramas", {"nombre_original": "x.csv", "contenido": csv})
    assert dup.status_code == 409
    r = _post(
        g["pr"],
        f"{P}/avance",
        {"linea": linea.codigo, "jej_id": "FX-L1-S01", "completado": True, "fecha": "2026-12-15"},
    )
    assert r.status_code == 201
    v = _post(g["rv"], f"{P}/avance/{r.json()['id']}/verificar", {"fecha": "2026-12-16"})
    assert v.status_code == 200
    body = {"linea": linea.codigo, "cronograma_version": 1, "fecha_corte": "2026-12-17"}
    assert _post(co, f"{P}/cortes", body).status_code == 409  # día no coincide con c3_dia_corte
    prev = co.get(
        f"{P}/cortes/vista-previa?linea={linea.codigo}&cronograma_version=1&fecha_corte=2026-12-18"
    )
    assert prev.status_code == 200 and prev.json()["schema"] == "jej.progress-cut/1"
    body["fecha_corte"] = "2026-12-18"
    e = _post(co, f"{P}/cortes", body)
    assert e.status_code == 201 and contratos.errores("progress-cut-1", e.json()) == []
    assert _post(co, f"{P}/cortes", body).status_code == 409  # duplicado
    assert co.get(f"{P}/cortes/{linea.codigo}/2026-12-18").json() == e.json()
    assert co.get(f"{P}/cortes/{linea.codigo}/2026-01-01").status_code == 404
    ma = _c(g["ma"])
    assert (
        ma.get(f"{P}/cortes").status_code == 403
        and _post(ma, f"{P}/cortes", body).status_code == 403
    )


# --- ADR 0030: qué ve el Mandante
def test_el_mandante_no_ve_historial_ni_comentarios_internos(crear, P, g):
    crear()
    url = f"{P}/incidencias/INC-000001"
    pr2, co, rv, ma = _c(g["pr2"]), g["co"], g["rv"], _c(g["ma"])
    _post(pr2, f"{url}/acciones/INICIAR", {"version": 1})
    _post(pr2, f"{url}/acciones/RESOLVER", {"version": 2, "resolucion": "ok (FIXTURE)"})
    # nota interna anterior a compartir (rechazo) y comentario interno
    _post(rv, f"{url}/acciones/RECHAZAR_RESOLUCION", {"version": 3, "motivo": "secreto-1"})
    assert (
        _post(rv, f"{url}/comentarios", {"texto": "secreto-2"}).json()["visibilidad"] == "INTERNO"
    )
    assert ma.get(url).status_code == 404 and ma.get(f"{P}/incidencias").json() == []
    # compartir exige confirmar
    assert _post(co, f"{url}/acciones/COMPARTIR", {"version": 4}).status_code == 422
    assert (
        _post(co, f"{url}/acciones/COMPARTIR", {"version": 4, "confirmar": True}).status_code == 200
    )
    assert (
        _post(
            rv, f"{url}/comentarios", {"texto": "visible-3", "visible_mandante": True}
        ).status_code
        == 201
    )
    r = ma.get(url)
    detalle, lista = r.json(), ma.get(f"{P}/incidencias").json()
    for cuerpo in (r.content.decode(), json.dumps(lista, ensure_ascii=False)):
        assert "secreto-1" not in cuerpo and "secreto-2" not in cuerpo
    assert [e["accion"] for e in detalle["incidencia"]["historial"]] == ["COMPARTIR"]
    assert [e["accion"] for e in lista[0]["historial"]] == ["COMPARTIR"]
    assert [c["texto"] for c in detalle["comentarios"]] == ["visible-3"]
    assert contratos.errores("issue-1", detalle["incidencia"]) == []
    # el Mandante comenta y queda COMPARTIDO aunque pida lo contrario
    c = _post(ma, f"{url}/comentarios", {"texto": "del mandante", "visible_mandante": False})
    assert c.status_code == 201 and c.json()["visibilidad"] == "COMPARTIDO"
    assert "secreto-2" not in json.dumps(ma.get(url).json())
    # el equipo sí ve todo
    assert {x["texto"] for x in g["co"].get(url).json()["comentarios"]} >= {
        "secreto-2",
        "visible-3",
    }


def test_dejar_de_compartir_da_404_al_mandante_y_solo_el_coordinador(crear, P, g):
    crear()
    url = f"{P}/incidencias/INC-000001"
    ma = _c(g["ma"])
    _post(g["co"], f"{url}/acciones/COMPARTIR", {"version": 1, "confirmar": True})
    assert ma.get(url).status_code == 200
    for quien in (g["rv"], g["pr"], _c(g["pr2"])):
        assert (
            _post(
                quien, f"{url}/acciones/DEJAR_DE_COMPARTIR", {"version": 2, "motivo": "x"}
            ).status_code
            == 403
        )
    assert _post(g["co"], f"{url}/acciones/DEJAR_DE_COMPARTIR", {"version": 2}).status_code == 422
    r = _post(
        g["co"],
        f"{url}/acciones/DEJAR_DE_COMPARTIR",
        {"version": 2, "motivo": "por error (FIXTURE)"},
    )
    assert r.status_code == 200 and r.json()["incidencia"]["visibilidad"] == "INTERNA"
    assert ma.get(url).status_code == 404 and ma.get(f"{P}/incidencias").json() == []
    assert _post(ma, f"{url}/comentarios", {"texto": "x"}).status_code == 404
    # volver a compartir: ve cada periodo compartido, no el interno ni la nota del motivo
    _post(g["co"], f"{url}/acciones/COMPARTIR", {"version": 3, "confirmar": True})
    cuerpo = ma.get(url).content.decode()
    assert "por error" not in cuerpo
    assert [e["accion"] for e in json.loads(cuerpo)["incidencia"]["historial"]] == [
        "COMPARTIR",
        "COMPARTIR",
    ]


def test_comentario_compartido_en_incidencia_interna_da_422(crear, P, g):
    crear()
    r = _post(
        g["rv"], f"{P}/incidencias/INC-000001/comentarios", {"texto": "x", "visible_mandante": True}
    )
    assert r.status_code == 422 and "solo puede ser interno" in r.json()["detalle"]


# --- ADR 0031 por API
def test_avance_tardio_anulacion_y_corte_fuera_de_orden_por_api(
    P, g, proyecto, linea, dv1, monkeypatch
):
    import datetime as dt

    monkeypatch.setattr("seguimiento.cronograma.hoy_santiago", lambda: dt.date(2026, 12, 31))
    csv = (contratos.DIR_FIXTURES / "cronograma" / "fx_cronograma.csv").read_text(encoding="utf-8")
    ora = contratos.cargar_json(contratos.DIR_FIXTURES / "cronograma" / "avance_esperado_fx.json")
    par = ProjectParameters.objects.get(project=proyecto, estado="VIGENTE")
    par.datos["parametros"].update(ora["entradas"]["parametros"])
    par.save()
    co, pr, rv, ma = g["co"], g["pr"], g["rv"], _c(g["ma"])
    assert (
        _post(co, f"{P}/cronogramas", {"nombre_original": "x.csv", "contenido": csv}).status_code
        == 201
    )
    base = {"linea": linea.codigo, "jej_id": "FX-L1-S01", "completado": True, "fecha": "2026-12-15"}
    av = _post(pr, f"{P}/avance", base).json()["id"]
    corte = {"linea": linea.codigo, "cronograma_version": 1, "fecha_corte": "2026-12-25"}
    assert _post(co, f"{P}/cortes", corte).status_code == 201
    # corte con fecha anterior al último emitido -> 409
    assert _post(co, f"{P}/cortes", {**corte, "fecha_corte": "2026-12-18"}).status_code == 409
    # declaración con fecha <= último corte: 422 sin motivo, 201 con motivo
    tarde = {**base, "jej_id": "FX-L1-S02", "fecha": "2026-12-20"}
    r = _post(pr, f"{P}/avance", tarde)
    assert r.status_code == 422 and "Indica el motivo" in r.json()["detalle"]
    assert _post(pr, f"{P}/avance", {**tarde, "motivo": "faltó cargarla"}).status_code == 201
    # verificación tardía igual
    assert _post(rv, f"{P}/avance/{av}/verificar", {"fecha": "2026-12-16"}).status_code == 422
    assert (
        _post(
            rv, f"{P}/avance/{av}/verificar", {"fecha": "2026-12-16", "motivo": "tarde"}
        ).status_code
        == 200
    )
    # anular: Proyectista y Mandante 403; sin motivo 422; Coordinador 200; otra vez 409
    for quien in (pr, rv, ma):
        assert _post(quien, f"{P}/avance/{av}/anular", {"motivo": "x"}).status_code == 403
    assert _post(co, f"{P}/avance/{av}/anular", {"motivo": " "}).status_code == 422
    assert _post(co, f"{P}/avance/{av}/anular", {"motivo": "duplicada"}).status_code == 200
    assert _post(co, f"{P}/avance/{av}/anular", {"motivo": "otra vez"}).status_code == 409
    assert _post(co, f"{P}/avance/99999/anular", {"motivo": "x"}).status_code == 404
    # el Mandante no accede a nada de esto
    assert _post(ma, f"{P}/avance", base).status_code == 403


# --- encargo 32: una declaración que no cambia nada es 409
def test_declarar_sin_cambio_da_409_y_no_crea_filas(P, g, proyecto, linea, dv1, monkeypatch):
    import datetime as dt

    monkeypatch.setattr("seguimiento.cronograma.hoy_santiago", lambda: dt.date(2026, 12, 31))
    pr = g["pr"]
    base = {"linea": linea.codigo, "jej_id": "FX-L1-S01", "completado": True, "fecha": "2026-12-15"}
    revertir = {**base, "completado": False}
    assert _post(pr, f"{P}/avance", revertir).status_code == 409  # nada que revertir
    r = _post(pr, f"{P}/avance", base)
    assert r.status_code == 201
    assert r.json() == {"id": r.json()["id"], "jej_id": "FX-L1-S01", "completado": True}
    repetida = _post(pr, f"{P}/avance", base)
    assert repetida.status_code == 409 and "sin cambio" in repetida.json()["detalle"]
    assert AvanceElemento.objects.count() == 1
    assert _post(pr, f"{P}/avance", revertir).status_code == 201
    # un tramo inexistente sigue siendo 422, no 409
    assert _post(pr, f"{P}/avance", {**revertir, "jej_id": "FX-L1-S99"}).status_code == 422
