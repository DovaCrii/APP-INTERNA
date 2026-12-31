"""Servicios de cuentas y membresías (encargo 35, T2 y T3; ADR 0043 D2 y D3)."""

from __future__ import annotations

import ast
import json
import threading
from pathlib import Path

import pytest
from accounts import servicios
from accounts.models import Membership, User
from core.models import AuditEvent
from django.core.exceptions import ValidationError
from django.db import connection, connections
from django.test import Client
from projects.models import Project
from seguimiento import servicios as seguimiento

from tests.django.cuentas_ayudas import cuenta

SERVER = Path(__file__).resolve().parents[2]
SO = {"usuario_so": "fx-operador"}


@pytest.fixture
def jefe(proyecto):
    return cuenta("fx-jefe", proyecto=proyecto, rol="ADMIN")


@pytest.fixture
def direccion(proyecto):
    """«Dirección global»: superusuario, además ADMIN del proyecto para usar la API."""
    return cuenta("fx-global", proyecto=proyecto, rol="ADMIN", is_superuser=True)


def _cliente(u) -> Client:
    c = Client()
    c.force_login(u)
    return c


def _url(p, usuario=None):
    base = f"/api/proyectos/{p.codigo}/membresias"
    return f"{base}/{usuario}" if usuario else base


def _asignar_api(c, p, usuario, rol):
    return c.post(_url(p), {"usuario": usuario, "rol": rol}, content_type="application/json")


# --- cuentas --------------------------------------------------------------------------------------
def test_crear_entrega_una_clave_temporal_que_no_queda_en_la_auditoria(db):
    u, clave = servicios.crear("fx-nueva", "INTERNO", **SO)
    assert u.check_password(clave) and len(clave) >= 15
    assert u.debe_cambiar_clave and u.clave_temporal_vence is not None
    ev = AuditEvent.objects.get(accion="CUENTA_CREADA")
    assert ev.origen == "SISTEMA" and ev.despues["usuario_so"] == "fx-operador"
    assert clave not in json.dumps([ev.antes, ev.despues])
    assert u.password not in json.dumps([ev.antes, ev.despues])


@pytest.mark.parametrize("nombre", ["FX-JEFE", "con espacio", "", "x" * 151])
def test_crear_rechaza_usuarios_repetidos_o_invalidos(jefe, nombre):
    with pytest.raises(ValidationError):
        servicios.crear(nombre, "INTERNO", **SO)


def test_crear_rechaza_un_tipo_desconocido(db):
    with pytest.raises(ValidationError):
        servicios.crear("fx-x", "", **SO)


def test_todo_cambio_exige_decir_quien_actua(db):
    with pytest.raises(TypeError):
        servicios.crear("fx-x", "INTERNO")


# --- roles según el tipo --------------------------------------------------------------------------
def test_externo_solo_recibe_cliente_observador(proyecto):
    u = cuenta("fx-cliente", tipo="EXTERNO")
    with pytest.raises(ValidationError):
        servicios.asignar(u, proyecto, "REVISOR", **SO)
    servicios.asignar(u, proyecto, "CLIENTE_OBSERVADOR", **SO)
    assert Membership.objects.get(user=u).rol == "CLIENTE_OBSERVADOR"


def test_sin_clasificar_no_recibe_nada(proyecto):
    u = cuenta("fx-antigua", tipo=None)
    for rol in ("CLIENTE_OBSERVADOR", "REVISOR"):
        with pytest.raises(ValidationError):
            servicios.asignar(u, proyecto, rol, **SO)
    assert not Membership.objects.filter(user=u).exists()


def test_la_auditoria_guarda_antes_y_despues(proyecto):
    u = cuenta("fx-p")
    servicios.asignar(u, proyecto, "REVISOR", **SO)
    servicios.asignar(u, proyecto, "MODELADOR", **SO)
    servicios.revocar(u, proyecto, **SO)
    filas = AuditEvent.objects.filter(accion__startswith="MEMBRESIA").order_by("pk")
    assert [(f.antes and f.antes["rol"], f.despues["rol"]) for f in filas] == [
        (None, "REVISOR"),
        ("REVISOR", "MODELADOR"),
        ("MODELADOR", None),
    ]


# --- ADMIN ----------------------------------------------------------------------------------------
def test_otorgar_o_quitar_admin_sin_ser_superusuario_da_403(proyecto, jefe):
    otro = cuenta("fx-otro", proyecto=proyecto, rol="REVISOR")
    segundo = cuenta("fx-segundo", proyecto=proyecto, rol="ADMIN")
    c = _cliente(jefe)
    assert _asignar_api(c, proyecto, otro.username, "ADMIN").status_code == 403
    assert _asignar_api(c, proyecto, segundo.username, "REVISOR").status_code == 403
    assert c.delete(_url(proyecto, segundo.username)).status_code == 403
    assert Membership.objects.get(user=otro).rol == "REVISOR"
    assert Membership.objects.get(user=segundo).rol == "ADMIN"


def test_el_superusuario_otorga_y_quita_admin(proyecto, direccion):
    u = cuenta("fx-nuevo-admin")
    c = _cliente(direccion)
    assert _asignar_api(c, proyecto, u.username, "ADMIN").status_code == 200
    assert c.delete(_url(proyecto, u.username)).status_code == 200


def test_externo_con_rol_interno_da_422(proyecto, jefe):
    u = cuenta("fx-cliente", tipo="EXTERNO")
    assert _asignar_api(_cliente(jefe), proyecto, u.username, "REVISOR").status_code == 422


def test_el_ultimo_admin_no_se_quita_ni_se_desactiva(proyecto, direccion):
    c = _cliente(direccion)
    assert c.delete(_url(proyecto, direccion.username)).status_code == 409
    assert _asignar_api(c, proyecto, direccion.username, "REVISOR").status_code == 409
    with pytest.raises(servicios.UltimoAdmin):
        servicios.desactivar(direccion, **SO)
    direccion.refresh_from_db()
    assert direccion.is_active and Membership.objects.get(user=direccion).rol == "ADMIN"


@pytest.mark.parametrize("otro_activo", [None, False, True])
def test_no_se_desactiva_al_unico_administrador_general_activo(db, otro_activo):
    """Sin proyectos a su cargo: lo único que lo impide es ser el último administrador general."""
    unico = cuenta("fx-general", administra_viewer=True)
    if otro_activo is not None:
        cuenta("fx-general-2", administra_viewer=True, is_active=otro_activo)
    if otro_activo:
        servicios.desactivar(unico, **SO)
    else:
        with pytest.raises(servicios.UltimoAdmin, match="administrador general"):
            servicios.desactivar(unico, **SO)
    unico.refresh_from_db()
    assert unico.is_active is not bool(otro_activo)


def test_un_admin_desactivado_no_cuenta_como_admin(proyecto, jefe):
    otro = cuenta("fx-apagado", proyecto=proyecto, rol="ADMIN", is_active=False)
    with pytest.raises(servicios.UltimoAdmin):
        servicios.revocar(jefe, proyecto, **SO)
    servicios.revocar(otro, proyecto, **SO)  # quitar al apagado sí se puede


# --- revocar y desactivar -------------------------------------------------------------------------
def test_revocar_con_sesion_abierta_corta_en_la_peticion_siguiente(proyecto, jefe):
    u = cuenta("fx-rev", proyecto=proyecto, rol="REVISOR")
    c = _cliente(u)
    url = f"/api/proyectos/{proyecto.codigo}/entregables"
    assert c.get(url).status_code == 200
    r = _cliente(jefe).delete(_url(proyecto, u.username))
    assert r.json() == {"usuario": "fx-rev", "incidencias_abiertas": 0}
    assert c.get(url).status_code == 404


def test_desactivar_con_sesion_abierta_corta_en_la_peticion_siguiente(proyecto):
    u = cuenta("fx-des", proyecto=proyecto, rol="REVISOR")
    c = _cliente(u)
    url = f"/api/proyectos/{proyecto.codigo}/entregables"
    assert c.get(url).status_code == 200
    servicios.desactivar(u, **SO)
    assert c.get(url).status_code == 401
    servicios.reactivar(u, **SO)
    assert _cliente(User.objects.get(pk=u.pk)).get(url).status_code == 200


def test_revocar_informa_las_incidencias_abiertas_y_no_las_reasigna(proyecto, linea, dv1, autor):
    autor.tipo = "INTERNO"
    autor.save()
    inc = seguimiento.crear_incidencia(
        proyecto, autor, linea, "FX-L1-S04", "DEFECTO", "t (FIXTURE)", "ALTA", autor
    )
    assert servicios.revocar(autor, proyecto, **SO) == 1
    inc.refresh_from_db()
    assert inc.responsable_id == autor.pk


def test_revocar_a_quien_no_es_miembro_da_404(proyecto, jefe):
    cuenta("fx-ajeno")
    c = _cliente(jefe)
    assert c.delete(_url(proyecto, "fx-ajeno")).status_code == 404
    assert c.delete(_url(proyecto, "nadie")).status_code == 404


# --- control estático -----------------------------------------------------------------------------
_ESCRITURAS = {
    "create", "get_or_create", "update_or_create", "bulk_create", "bulk_update", "update",
    "delete", "add", "remove", "clear", "set",
}  # fmt: skip
_PERMITIDOS = {
    "accounts/servicios.py",
    "portal/management/commands/sembrar_acceso_fx.py",
    "seguimiento/management/commands/sembrar_seguimiento_fx.py",
    "topografia/management/commands/sembrar_topo_fx.py",
}


def _nombres(nodo) -> set[str]:
    return {getattr(n, "id", getattr(n, "attr", None)) for n in ast.walk(nodo)}


def _escribe_membresias(fuente: str) -> bool:
    for nodo in ast.walk(ast.parse(fuente)):
        if not isinstance(nodo, ast.Call):
            continue
        f = nodo.func
        if isinstance(f, ast.Name) and f.id == "Membership":
            return True
        if (
            isinstance(f, ast.Attribute)
            and f.attr in _ESCRITURAS
            and _nombres(f.value) & {"Membership", "membresias"}
        ):
            return True
    return False


def test_solo_el_servicio_y_las_siembras_escriben_membresias():
    escriben = {
        p.relative_to(SERVER).as_posix()
        for p in SERVER.rglob("*.py")
        if not {"tests", "migrations"} & set(p.parts)
        and _escribe_membresias(p.read_text(encoding="utf-8"))
    }
    assert escriben == _PERMITIDOS


@pytest.mark.parametrize(
    "fuente",
    [
        "Membership(user=u)",
        "Membership.objects.create(user=u)",
        "Membership.objects.filter(pk=1).update(rol='ADMIN')",
        "proyecto.membresias.create(user=u)",
    ],
)
def test_control_negativo_el_detector_ve_las_escrituras(fuente):
    assert _escribe_membresias(fuente)


# --- concurrencia (solo PostgreSQL) ---------------------------------------------------------------
pg = pytest.mark.skipif(
    connection.vendor != "postgresql", reason="requiere PostgreSQL (JEJ_DB_ENGINE=postgresql)"
)


def _quitar_en_paralelo(project, usuarios):
    resultados = [None, None]

    def hilo(i):
        try:
            servicios.revocar(usuarios[i], project, **SO)
        except Exception as e:  # noqa: BLE001
            resultados[i] = e
        finally:
            connections.close_all()

    ts = [threading.Thread(target=hilo, args=(i,)) for i in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(timeout=60)
        assert not t.is_alive(), "un hilo quedó colgado"
    return resultados


def _dos_admin():
    p = Project.objects.create(codigo="FX-PG", nombre="FIXTURE")
    return p, [cuenta(f"fx-a{i}", proyecto=p, rol="ADMIN") for i in (1, 2)]


@pg
@pytest.mark.pg
@pytest.mark.django_db(transaction=True)
def test_quitar_a_la_vez_a_los_dos_ultimos_admin_deja_uno():
    p, us = _dos_admin()
    r = _quitar_en_paralelo(p, us)
    assert [type(x) for x in r if x] == [servicios.UltimoAdmin], r
    assert Membership.objects.filter(project=p, rol="ADMIN").count() == 1


@pg
@pytest.mark.pg
@pytest.mark.django_db(transaction=True)
def test_control_negativo_sin_el_bloqueo_no_queda_ninguno(monkeypatch):
    p, us = _dos_admin()
    barrera = threading.Barrier(2)
    real = servicios._hay_otro_admin

    def mirar_a_la_vez(project, user):
        hay = real(project, user)
        barrera.wait(timeout=30)
        return hay

    monkeypatch.setattr(servicios, "_bloquear_proyectos", lambda ids: None)
    monkeypatch.setattr(servicios, "_hay_otro_admin", mirar_a_la_vez)
    _quitar_en_paralelo(p, us)
    assert not Membership.objects.filter(project=p, rol="ADMIN").exists()
