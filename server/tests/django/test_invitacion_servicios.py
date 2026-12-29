"""Servicio de invitaciones (encargo 35-ext, X2)."""

from __future__ import annotations

import json
import logging
import threading
from datetime import timedelta

import pytest
from accounts import acceso, invitaciones, servicios
from accounts.models import Invitacion, Membership, User
from core.models import AuditEvent
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, connections
from django.utils import timezone
from projects.models import Project

from tests.django.cuentas_ayudas import cuenta

CLAVE = "frase elegida por la persona 58"  # FIXTURE


@pytest.fixture
def jefe(proyecto):
    return cuenta("fx-jefe", proyecto=proyecto, rol="ADMIN")


def _crear(proyecto, jefe, usuario="fx-nueva", rol="TOPOGRAFO"):
    return invitaciones.crear(proyecto, jefe, nombre="Persona FIXTURE", usuario=usuario, rol=rol)


def test_el_enlace_no_queda_en_la_base_ni_en_la_auditoria(proyecto, jefe, caplog):
    caplog.set_level(logging.DEBUG)
    inv, token = _crear(proyecto, jefe)
    assert len(token) >= 43 and inv.huella == invitaciones.huella(token)
    guardado = json.dumps(list(Invitacion.objects.values()), default=str)
    auditado = json.dumps(list(AuditEvent.objects.values("antes", "despues", "objeto_id")))
    assert token not in guardado and token not in auditado and inv.huella not in auditado
    assert token not in caplog.text and inv.huella not in caplog.text
    assert inv.vence - timezone.now() > timedelta(hours=71)


def test_abrirlo_no_lo_consume_y_aceptar_lo_gasta(proyecto, jefe):
    inv, token = _crear(proyecto, jefe)
    h = invitaciones.huella(token)
    for _ in range(3):
        assert invitaciones.vigente(h) == inv
    user = invitaciones.aceptar(h, CLAVE)
    assert user.tipo == "INTERNO" and not user.debe_cambiar_clave and user.check_password(CLAVE)
    assert Membership.objects.get(user=user, project=proyecto).rol == "TOPOGRAFO"
    inv.refresh_from_db()
    assert inv.cuenta == user and inv.aceptada_en is not None
    assert invitaciones.vigente(h) is None
    with pytest.raises(invitaciones.EnlaceInvalido):
        invitaciones.aceptar(h, CLAVE)


def _vencer(inv, jefe, proyecto):
    Invitacion.objects.filter(pk=inv.pk).update(vence=timezone.now() - timedelta(seconds=1))


def _anular(inv, jefe, proyecto):
    invitaciones.anular(inv, jefe)


def _otro(inv, jefe, proyecto):
    invitaciones.rehacer(inv, jefe)


def _cerrar(inv, jefe, proyecto):
    Project.objects.filter(pk=proyecto.pk).update(estado="CERRADO")


def _sin_permiso(inv, jefe, proyecto):
    Membership.objects.filter(user=jefe).update(rol="REVISOR")


def _desactivado(inv, jefe, proyecto):
    User.objects.filter(pk=jefe.pk).update(is_active=False)


@pytest.mark.parametrize("romper", [_vencer, _anular, _otro, _cerrar, _sin_permiso, _desactivado])
def test_deja_de_servir(proyecto, jefe, romper):
    inv, token = _crear(proyecto, jefe)
    romper(inv, jefe, proyecto)
    h = invitaciones.huella(token)
    assert invitaciones.vigente(h) is None
    with pytest.raises(invitaciones.EnlaceInvalido):
        invitaciones.aceptar(h, CLAVE)
    assert not User.objects.filter(username="fx-nueva").exists()


def test_una_clave_debil_no_gasta_la_invitacion(proyecto, jefe):
    _, token = _crear(proyecto, jefe)
    h = invitaciones.huella(token)
    with pytest.raises(ValidationError):
        invitaciones.aceptar(h, "corta")
    assert invitaciones.vigente(h) is not None


@pytest.mark.parametrize(
    ("usuario", "rol"),
    [
        ("fx-nueva", "ADMIN"),
        ("fx-nueva", "CLIENTE_OBSERVADOR"),
        ("fx-nueva", "INVENTADO"),
        ("con espacio", "REVISOR"),
        ("fx@correo", "REVISOR"),
        ("FX-JEFE", "REVISOR"),
    ],
)
def test_rechazos_al_crear(proyecto, jefe, usuario, rol):
    with pytest.raises(ValidationError):
        _crear(proyecto, jefe, usuario, rol)
    assert not Invitacion.objects.exists()


def test_solo_invita_quien_administra_el_proyecto(proyecto):
    revisor = cuenta("fx-rev", proyecto=proyecto, rol="REVISOR")
    with pytest.raises(acceso.SinPermiso):
        _crear(proyecto, revisor)


def test_otro_proyecto_no_pisa_una_pendiente_viva(proyecto, jefe):
    otro = Project.objects.create(codigo="FX-OTRO", nombre="FIXTURE")
    jefe2 = cuenta("fx-jefe2", proyecto=otro, rol="ADMIN")
    inv, token = _crear(proyecto, jefe)
    with pytest.raises(ValidationError):
        _crear(otro, jefe2, "FX-NUEVA")
    assert invitaciones.vigente(invitaciones.huella(token)) == inv
    _vencer(inv, jefe, proyecto)
    _crear(otro, jefe2)  # ya muerta: se anula y se crea


def test_agregar_una_cuenta_existente(proyecto, jefe):
    u = cuenta("fx-ya")
    m = invitaciones.agregar_existente(proyecto, jefe, usuario="fx-ya", rol="REVISOR")
    assert (m.user, m.rol) == (u, "REVISOR")


@pytest.mark.parametrize(
    ("usuario", "rol"),
    [("fx-ext", "REVISOR"), ("fx-nulo", "REVISOR"), ("nadie", "REVISOR"),
     ("fx-jefe", "REVISOR"), ("fx-ya", "ADMIN"), ("fx-ya", "CLIENTE_OBSERVADOR")],
)  # fmt: skip
def test_rechazos_al_agregar(proyecto, jefe, usuario, rol):
    cuenta("fx-ext", tipo="EXTERNO")
    cuenta("fx-nulo", tipo=None)
    cuenta("fx-ya")
    with pytest.raises(ValidationError):
        invitaciones.agregar_existente(proyecto, jefe, usuario=usuario, rol=rol)
    assert Membership.objects.filter(project=proyecto).count() == 1


@pytest.mark.pg
@pytest.mark.skipif(
    connection.vendor != "postgresql", reason="requiere PostgreSQL (JEJ_DB_ENGINE=postgresql)"
)
@pytest.mark.django_db(transaction=True)
def test_dos_aceptaciones_simultaneas_crean_una_cuenta():
    resultados = _aceptar_en_paralelo()
    assert sum(isinstance(r, User) for r in resultados) == 1, resultados
    assert sum(isinstance(r, invitaciones.EnlaceInvalido) for r in resultados) == 1, resultados
    assert User.objects.filter(username="fx-nueva").count() == 1


@pytest.mark.pg
@pytest.mark.skipif(
    connection.vendor != "postgresql", reason="requiere PostgreSQL (JEJ_DB_ENGINE=postgresql)"
)
@pytest.mark.django_db(transaction=True)
def test_control_negativo_sin_el_bloqueo_ambas_ven_la_invitacion_viva(monkeypatch):
    barrera = threading.Barrier(2)
    real = servicios.validar_usuario_nuevo

    def comprobar_a_la_vez(username):
        real(username)
        barrera.wait(timeout=30)  # ambas ya vieron el nombre libre: nadie recibe «ya existe»

    def preparar():
        monkeypatch.setattr(invitaciones, "_bloquear", lambda huella_: None)
        monkeypatch.setattr(servicios, "validar_usuario_nuevo", comprobar_a_la_vez)

    resultados = _aceptar_en_paralelo(preparar)
    # sin el bloqueo la segunda no recibe «el enlace no sirve»: llega a escribir y choca en la base
    assert sum(isinstance(r, IntegrityError) for r in resultados) == 1, resultados


def _aceptar_en_paralelo(preparar=lambda: None) -> list:
    proyecto = Project.objects.create(codigo="FX-PG", nombre="FIXTURE")
    jefe = cuenta("fx-jefe", proyecto=proyecto, rol="ADMIN")
    _, token = _crear(proyecto, jefe)
    preparar()  # después de invitar: invitar también comprueba el usuario
    resultados = [None, None]

    def hilo(i):
        try:
            resultados[i] = invitaciones.aceptar(invitaciones.huella(token), CLAVE)
        except Exception as e:  # noqa: BLE001
            resultados[i] = e
        finally:
            connections.close_all()

    ts = [threading.Thread(target=hilo, args=(i,)) for i in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(timeout=60)
        assert not t.is_alive()
    return resultados
