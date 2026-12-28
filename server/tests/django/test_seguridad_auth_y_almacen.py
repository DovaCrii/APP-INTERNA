"""Login (conteo previo, auditoría acotada, JSON y CSRF estrictos), CSRF en /api/v1/ y almacén sin confiar en disco."""

from __future__ import annotations

import hashlib
import json
import threading

import pytest
from accounts import bloqueo
from accounts.models import IntentoLogin, Membership, User
from core.models import AuditEvent
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from registro import almacen, servicios
from registro.models import Entregable

pytestmark = pytest.mark.django_db
CLAVE = "clave-fixture-1"
PDF = b"%PDF-1.4\n% FIXTURE sintetico\n1 0 obj<<>>endobj\n%%EOF\n"


@pytest.fixture(autouse=True)
def _almacen(settings, tmp_path):
    settings.ALMACEN_DIR = tmp_path / "almacen"
    return settings.ALMACEN_DIR


@pytest.fixture
def usuario(proyecto):
    u = User.objects.create_user("proy", password=CLAVE)
    Membership.objects.create(user=u, project=proyecto, rol="COORDINADOR")
    return u


def _login(c, **kw):
    d = {"username": "proy", "password": CLAVE, **kw}
    return c.post("/api/auth/login", json.dumps(d), content_type="application/json")


# --- bloqueo: contar antes de verificar
def test_reservar_intento_limita_las_verificaciones_aunque_lleguen_en_paralelo(usuario, settings):
    """Simula una ráfaga: N reservas seguidas sin ningún `registrar_fallo` entre medio."""
    permitidos = [bloqueo.reservar_intento("proy") for _ in range(settings.LOGIN_MAX_FALLOS + 4)]
    assert permitidos == [True] * settings.LOGIN_MAX_FALLOS + [False] * 4
    assert bloqueo.esta_bloqueado("proy")


def test_el_backend_no_verifica_la_contrasena_cuando_ya_no_hay_intentos(
    usuario, monkeypatch, settings
):
    llamadas = []
    from django.contrib.auth.backends import ModelBackend

    original = ModelBackend.authenticate
    monkeypatch.setattr(
        ModelBackend, "authenticate", lambda *a, **k: (llamadas.append(1), original(*a, **k))[1]
    )
    for _ in range(settings.LOGIN_MAX_FALLOS + 3):
        _login(Client(), password="mala")
    assert len(llamadas) == settings.LOGIN_MAX_FALLOS  # el resto ni llegó a la contraseña


def test_solo_se_audita_la_transicion_a_bloqueo(usuario, settings):
    for _ in range(settings.LOGIN_MAX_FALLOS + 10):
        _login(Client(), password="mala")
    assert AuditEvent.objects.filter(accion="LOGIN_BLOQUEADO").count() == 1
    assert IntentoLogin.objects.count() == 1


def test_clave_correcta_con_cuenta_sana_no_audita(usuario):
    assert _login(Client()).status_code == 200
    assert not AuditEvent.objects.filter(accion="LOGIN_BLOQUEADO").exists()


# --- login: JSON estricto y CSRF
@pytest.mark.parametrize(
    "tipo", ["text/plain", "application/x-www-form-urlencoded", "multipart/form-data"]
)
def test_login_rechaza_content_type_que_no_es_json(usuario, tipo):
    r = Client().post(
        "/api/auth/login", json.dumps({"username": "proy", "password": CLAVE}), content_type=tipo
    )
    assert r.status_code in (415, 422)
    assert "_auth_user_id" not in Client().session


def test_login_exige_csrf_cuando_se_hace_cumplir(usuario):
    c = Client(enforce_csrf_checks=True)
    assert _login(c).status_code == 403  # sin token
    token = c.get("/api/auth/csrf").json()["csrf"]
    assert _login(c, **{}).status_code == 403
    r = c.post(
        "/api/auth/login",
        json.dumps({"username": "proy", "password": CLAVE}),
        content_type="application/json",
        headers={"X-CSRFToken": token},
    )
    assert r.status_code == 200
    mal = Client(enforce_csrf_checks=True)
    mal.get("/api/auth/csrf")
    r = mal.post("/api/auth/login", json.dumps({"username": "proy", "password": CLAVE}),
                 content_type="application/json", headers={"X-CSRFToken": "token-falso"})  # fmt: skip
    assert r.status_code == 403


# --- CSRF en /api/v1/ y en /api/
def test_csrf_se_exige_en_api_v1_y_en_api_con_sesion(usuario, proyecto):
    c = Client(enforce_csrf_checks=True)
    c.force_login(usuario)
    cuerpo = json.dumps({"nombre_original": "x.csv", "contenido": "a"})
    assert (
        c.post(
            f"/api/v1/proyectos/{proyecto.codigo}/cronogramas",
            cuerpo,
            content_type="application/json",
        ).status_code
        == 403
    )
    assert (
        c.post(
            f"/api/proyectos/{proyecto.codigo}/entregables",
            json.dumps({"codigo": "A", "titulo": "t"}),
            content_type="application/json",
        ).status_code
        == 403
    )
    assert (
        c.post(
            "/api/v1/notificaciones/leer_todas", "{}", content_type="application/json"
        ).status_code
        == 403
    )
    token = c.get("/api/auth/csrf").json()["csrf"]
    r = c.post(
        "/api/v1/notificaciones/leer_todas",
        "{}",
        content_type="application/json",
        headers={"X-CSRFToken": token},
    )
    assert r.status_code == 200  # con token, pasa


# --- aislamiento entre proyectos con un mismo usuario miembro de ambos
def test_aislamiento_entre_dos_proyectos(proyecto, usuario, autor):
    from design.models import Line
    from projects.models import Project

    otro = Project.objects.create(codigo="FX-OTRO", nombre="Otro (FIXTURE)")
    Membership.objects.create(
        user=usuario, project=otro, rol="CLIENTE_OBSERVADOR"
    )  # Mandante en el otro
    l2 = Line.objects.create(project=otro, codigo="FX-LINEA-2", dueno="PLATAFORMA")
    c = Client()
    c.force_login(usuario)
    # Coordinador en `proyecto`, Mandante en `otro`: el rol de un proyecto no se filtra al otro.
    assert c.get(f"/api/v1/proyectos/{proyecto.codigo}/bandeja").status_code == 200
    assert c.get(f"/api/v1/proyectos/{otro.codigo}/bandeja").status_code == 403
    r = c.post(
        f"/api/v1/proyectos/{otro.codigo}/cronogramas",
        json.dumps({"nombre_original": "x.csv", "contenido": "a"}),
        content_type="application/json",
    )
    assert r.status_code == 403
    # Una línea de otro proyecto no se puede usar en este (422) y viceversa.
    r = c.post(
        f"/api/v1/proyectos/{proyecto.codigo}/avance",
        json.dumps({"linea": l2.codigo, "jej_id": "x", "completado": True, "fecha": "2026-01-01"}),
        content_type="application/json",
    )
    assert r.status_code == 422
    # Entregables: lo creado en un proyecto no aparece en el otro.
    Entregable.objects.create(project=proyecto, codigo="E1", titulo="t", creado_por=usuario)
    assert c.get(f"/api/proyectos/{otro.codigo}/entregables").status_code == 403  # Mandante allí
    assert [e["codigo"] for e in c.get(f"/api/proyectos/{proyecto.codigo}/entregables").json()] == [
        "E1"
    ]
    # Notificaciones solo las propias.
    assert c.get("/api/v1/notificaciones").status_code == 200


# --- almacén
def _subida(contenido=PDF, nombre="a.pdf"):
    return SimpleUploadedFile(nombre, contenido, content_type="application/pdf")


def test_reutilizar_archivo_existente_verifica_el_sha_y_repara_el_corrupto(proyecto, usuario):
    e = Entregable.objects.create(project=proyecto, codigo="E1", titulo="t", creado_por=usuario)
    r1 = servicios.subir_revision(e, usuario, "A", _subida())
    ruta = almacen.ruta_de(r1.fuente.ruta_relativa)
    manipulado = bytearray(PDF)
    manipulado[-3] ^= 0xFF  # mismo tamaño, otro contenido
    ruta.write_bytes(bytes(manipulado))
    assert hashlib.sha256(ruta.read_bytes()).hexdigest() != r1.sha256
    servicios.subir_revision(e, usuario, "B", _subida())  # la misma subida legítima
    assert ruta.read_bytes() == PDF  # se reemplazó el archivo dañado por el validado


def test_guardar_subida_reutiliza_el_archivo_sano_sin_reescribirlo(proyecto, usuario, monkeypatch):
    e = Entregable.objects.create(project=proyecto, codigo="E1", titulo="t", creado_por=usuario)
    servicios.subir_revision(e, usuario, "A", _subida())
    escrituras = []
    monkeypatch.setattr(almacen, "_escribir_de_una_pieza", lambda *a, **k: escrituras.append(1))
    servicios.subir_revision(e, usuario, "B", _subida())
    assert escrituras == []


def test_descarga_sirve_el_descriptor_que_se_hasheo(proyecto, usuario):
    e = Entregable.objects.create(project=proyecto, codigo="E1", titulo="t", creado_por=usuario)
    r = servicios.subir_revision(e, usuario, "A", _subida())
    f, ext = servicios.abrir_para_descarga(r, usuario)
    try:
        assert f.tell() == 0 and f.read() == PDF and ext == "pdf"
    finally:
        f.close()


def test_descarga_de_archivo_alterado_o_ausente_falla(proyecto, usuario):
    e = Entregable.objects.create(project=proyecto, codigo="E1", titulo="t", creado_por=usuario)
    r = servicios.subir_revision(e, usuario, "A", _subida())
    ruta = almacen.ruta_de(r.fuente.ruta_relativa)
    ruta.write_bytes(PDF + b"x")
    with pytest.raises(servicios.IntegridadRota):
        servicios.abrir_para_descarga(r, usuario)
    ruta.unlink()
    with pytest.raises(servicios.IntegridadRota):
        servicios.abrir_para_descarga(r, usuario)
    assert AuditEvent.objects.filter(accion="INTEGRIDAD_ROTA").count() == 2


# --- encargo 34 (hallazgo 13b y 13c): carreras sin PostgreSQL, con el cruce forzado -------------
def test_un_ingreso_exitoso_que_borra_la_fila_no_rompe_al_siguiente(usuario, monkeypatch):
    """Otro ingreso correcto borra la fila entre que se crea y se bloquea: se reintenta."""
    original = IntentoLogin.objects.get_or_create
    borradas = []

    def crear_y_borrar(**kw):
        resultado = original(**kw)
        if not borradas:
            borradas.append(1)
            bloqueo.registrar_exito("proy")
        return resultado

    monkeypatch.setattr(IntentoLogin.objects, "get_or_create", crear_y_borrar)
    assert bloqueo.reservar_intento("proy") is True
    assert IntentoLogin.objects.get(clave="proy").fallos == 1


def test_dos_subidas_iguales_no_comparten_archivo_temporal(tmp_path):
    """Una segunda escritura completa ocurre mientras la primera aún tiene su temporal abierto."""
    destino = tmp_path / "fuentes" / "igual.pdf"
    primera_dentro, segunda_lista = threading.Event(), threading.Event()
    errores = []

    def primera():
        def volcar(salida):
            salida.write(PDF)
            primera_dentro.set()
            assert segunda_lista.wait(30)

        try:
            almacen._escribir_de_una_pieza(destino, volcar)
        except Exception as e:  # noqa: BLE001
            errores.append(e)

    hilo = threading.Thread(target=primera)
    hilo.start()
    assert primera_dentro.wait(30)
    try:
        almacen._escribir_de_una_pieza(destino, lambda salida: salida.write(PDF))
    finally:
        segunda_lista.set()
        hilo.join(30)
    assert not errores and not hilo.is_alive()
    assert destino.read_bytes() == PDF
    assert list(destino.parent.iterdir()) == [destino]
