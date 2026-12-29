"""Registro de documentos (Entregable -> Revision), roles por API, bloqueo y subida validada.

Todo FIXTURE: contenidos sintéticos marcados, sin datos reales.
"""

from __future__ import annotations

import hashlib
import importlib
from datetime import timedelta

import config.urls
import pytest
from accounts import bloqueo
from accounts.models import IntentoLogin, Membership, User
from core.models import AuditEvent, AuditoriaInmutable, SourceFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import clear_url_caches
from registro import servicios as registro
from registro.models import Entregable, Revision

PDF = b"%PDF-1.4\n% FIXTURE sintetico, sin datos reales\n1 0 obj<<>>endobj\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"FIXTURE" * 10
EXE = b"MZ\x90\x00FIXTURE-ejecutable-sintetico" + b"\x00" * 40
CLAVE = "clave-fixture-1"  # contraseña de PRUEBA; el backend de test usa un hasher débil


@pytest.fixture(autouse=True)
def _almacen(settings, tmp_path):
    settings.ALMACEN_DIR = tmp_path / "almacen"
    return settings.ALMACEN_DIR


def _usuario(nombre, proyecto, rol):
    u = User.objects.create_user(nombre, password=CLAVE)
    if rol:
        Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


def _cliente(usuario):
    c = Client()
    c.force_login(usuario)
    return c


@pytest.fixture
def admin(proyecto):
    return _usuario("adm", proyecto, "ADMIN")


@pytest.fixture
def coord(proyecto):
    return _usuario("coord", proyecto, "COORDINADOR")


@pytest.fixture
def proyectista(proyecto):
    return _usuario("proy", proyecto, "MODELADOR")


@pytest.fixture
def mandante(proyecto):
    return _usuario("mand", proyecto, "CLIENTE_OBSERVADOR")


@pytest.fixture
def entregable(proyecto, coord):
    return Entregable.objects.create(
        project=proyecto, codigo="FX-ENT-1", titulo="Entregable fixture", creado_por=coord
    )


BASE = "/api/proyectos/FX-PROY"
URL_REV = BASE + "/entregables/FX-ENT-1/revisiones"


def _subir(cliente, nombre="plano.pdf", datos=PDF, correlativo="P01", ctype="application/pdf"):
    return cliente.post(
        URL_REV,
        {"correlativo": correlativo, "archivo": SimpleUploadedFile(nombre, datos, ctype)},
    )


# --- sesión y bloqueo -------------------------------------------------------------------------
def test_login_correcto_y_error_generico(proyectista):
    c = Client()
    assert (
        c.post(
            "/api/auth/login",
            {"username": "proy", "password": CLAVE},
            content_type="application/json",
        ).status_code
        == 200
    )
    malo = Client().post(
        "/api/auth/login", {"username": "proy", "password": "x"}, content_type="application/json"
    )
    inexistente = Client().post(
        "/api/auth/login", {"username": "nadie", "password": "x"}, content_type="application/json"
    )
    assert malo.status_code == inexistente.status_code == 401
    assert malo.json() == inexistente.json()  # no se puede enumerar cuentas


def _login(username, password):
    return Client().post(
        "/api/auth/login",
        {"username": username, "password": password},
        content_type="application/json",
    )


def test_cinco_intentos_bloquean_incluso_con_clave_correcta(proyectista):
    for _ in range(5):
        assert _login("proy", "mala").status_code == 401
    r = _login("proy", CLAVE)
    assert r.status_code == 429
    assert AuditEvent.objects.filter(accion="LOGIN_BLOQUEADO").exists()
    # Control negativo: la misma cuenta, con la clave buena y sin fallos previos, sí entra.
    otro = _usuario("proy2", proyectista.membresias.first().project, "REVISOR")
    assert _login(otro.username, CLAVE).status_code == 200


def test_cuatro_fallos_no_bloquean_y_el_exito_reinicia(proyectista):
    for _ in range(4):
        _login("proy", "mala")
    assert _login("proy", CLAVE).status_code == 200  # el 5º intento es correcto: entra
    assert not IntentoLogin.objects.filter(clave="proy").exists()
    for _ in range(4):
        _login("proy", "mala")
    assert (
        _login("proy", CLAVE).status_code == 200
    )  # contador reiniciado: otros 4 fallos no bloquean


def test_bloqueo_no_distingue_mayusculas_ni_cuentas_inexistentes(proyectista):
    for _ in range(5):
        _login("PROY", "mala")
    assert _login("proy", CLAVE).status_code == 429
    for _ in range(5):
        _login("fantasma", "mala")
    assert bloqueo.esta_bloqueado("fantasma")  # igual que una cuenta real


def test_bloqueo_expira(proyectista, monkeypatch):
    for _ in range(5):
        _login("proy", "mala")
    assert _login("proy", CLAVE).status_code == 429
    futuro = bloqueo._ahora() + timedelta(seconds=10_000)
    monkeypatch.setattr(bloqueo, "_ahora", lambda: futuro)
    assert _login("proy", CLAVE).status_code == 200


@pytest.fixture
def admin_publicado():
    """`admin/` no se publica sin DEBUG ni `JEJ_ADMIN_DJANGO` (ADR 0040 §3): aquí se activa de forma explícita."""
    with override_settings(ADMIN_DJANGO=True):
        _recargar_urls()
        yield
    _recargar_urls()


def _recargar_urls():
    importlib.reload(config.urls)
    clear_url_caches()


def test_admin_apagado_responde_404(db):
    assert Client().get("/admin/").status_code == 404
    assert Client().post("/admin/login/", {"username": "x", "password": "y"}).status_code == 404


def test_el_bloqueo_tambien_protege_el_login_de_admin(db, admin_publicado):
    User.objects.create_superuser("super", password=CLAVE)
    c = Client()
    for _ in range(5):
        c.post("/admin/login/", {"username": "super", "password": "mala"})
    c.post("/admin/login/", {"username": "super", "password": CLAVE})
    assert c.get("/admin/").status_code == 302  # no inició sesión


def test_sin_autoregistro(db):
    for url in ("/api/auth/registro", "/api/auth/register", "/api/registro", "/accounts/signup/"):
        assert Client().post(url, {"username": "x", "password": "y"}).status_code == 404
    assert User.objects.count() == 0


def test_rutas_autenticadas_exigen_sesion_y_csrf(proyecto, entregable, coord):
    assert Client().get(BASE + "/entregables").status_code == 401
    c = Client(enforce_csrf_checks=True)
    c.force_login(coord)
    r = c.post(
        BASE + "/entregables", {"codigo": "X1", "titulo": "t"}, content_type="application/json"
    )
    assert r.status_code == 403  # sin token CSRF


# --- roles ------------------------------------------------------------------------------------
def test_mandante_recibe_403_en_administracion(proyecto, mandante):
    c = _cliente(mandante)
    assert c.get(BASE + "/membresias").status_code == 403
    r = c.post(
        BASE + "/membresias", {"usuario": "mand", "rol": "ADMIN"}, content_type="application/json"
    )
    assert r.status_code == 403
    assert Membership.objects.get(user=mandante).rol == "CLIENTE_OBSERVADOR"  # no se elevó


def test_mandante_sin_acceso_al_registro(proyecto, entregable, mandante):
    c = _cliente(mandante)
    assert c.get(BASE + "/entregables").status_code == 403
    assert c.get(URL_REV).status_code == 403
    assert _subir(c).status_code == 403
    assert not Revision.objects.exists()


@pytest.mark.parametrize("fixture", ["proyectista", "coord"])
def test_solo_el_administrador_administra(proyecto, request, fixture):
    c = _cliente(request.getfixturevalue(fixture))
    assert c.get(BASE + "/membresias").status_code == 403


def test_administrador_lista_y_asigna_sin_crear_cuentas(proyecto, admin, mandante):
    User.objects.filter(pk=mandante.pk).update(tipo="INTERNO")  # sin clasificar no recibe roles
    c = _cliente(admin)
    assert {m["usuario"] for m in c.get(BASE + "/membresias").json()} == {"adm", "mand"}
    r = c.post(
        BASE + "/membresias", {"usuario": "mand", "rol": "REVISOR"}, content_type="application/json"
    )
    assert r.status_code == 200 and r.json()["rol"] == "REVISOR"
    assert (
        c.post(
            BASE + "/membresias",
            {"usuario": "nuevo", "rol": "REVISOR"},
            content_type="application/json",
        ).status_code
        == 404
    )
    assert (
        c.post(
            BASE + "/membresias",
            {"usuario": "mand", "rol": "SUPERHEROE"},
            content_type="application/json",
        ).status_code
        == 422
    )
    assert not User.objects.filter(username="nuevo").exists()


def test_no_miembro_proyecto_y_entregable_inexistentes_404(proyecto, entregable, db):
    externo = _usuario("externo", proyecto, None)
    c = _cliente(externo)
    assert c.get(BASE + "/entregables").status_code == 404
    assert c.get("/api/proyectos/NO-EXISTE/entregables").status_code == 404
    coord = _usuario("c2", proyecto, "COORDINADOR")
    assert _cliente(coord).get(BASE + "/entregables/NO-EXISTE/revisiones").status_code == 404


def _las_tres_rutas(cliente, ecodigo):
    base = f"{BASE}/entregables/{ecodigo}/revisiones"
    archivo = SimpleUploadedFile("plano.pdf", PDF, "application/pdf")
    return [
        cliente.get(base),
        cliente.post(base, {"correlativo": "P09", "archivo": archivo}),
        cliente.get(base + "/P01/archivo"),
    ]


# ADR 0043 D1 (decisión de E41c C1): el 403 es del miembro sin permiso y se decide antes de buscar el entregable
def test_entregable_inexistente_404_a_quien_tiene_permiso_en_las_tres_rutas(entregable, coord):
    assert [r.status_code for r in _las_tres_rutas(_cliente(coord), "NO-EXISTE")] == [404] * 3


def test_sin_permiso_403_identico_exista_o_no_el_entregable(entregable, mandante):
    c = _cliente(mandante)
    existe = _las_tres_rutas(c, "FX-ENT-1")
    no_existe = _las_tres_rutas(c, "NO-EXISTE")
    assert [r.status_code for r in existe + no_existe] == [403] * 6
    assert [r.content for r in existe] == [r.content for r in no_existe]


def test_crear_entregable_por_rol(proyecto, coord, proyectista):
    r = _cliente(coord).post(
        BASE + "/entregables", {"codigo": "FX-E2", "titulo": "t"}, content_type="application/json"
    )
    assert r.status_code == 201
    r = _cliente(proyectista).post(
        BASE + "/entregables", {"codigo": "FX-E3", "titulo": "t"}, content_type="application/json"
    )
    assert r.status_code == 403
    r = _cliente(coord).post(
        BASE + "/entregables", {"codigo": "FX-E2", "titulo": "t"}, content_type="application/json"
    )
    assert r.status_code == 409
    r = _cliente(coord).post(
        BASE + "/entregables", {"codigo": "../x", "titulo": "t"}, content_type="application/json"
    )
    assert r.status_code == 422
    assert not Entregable.objects.filter(codigo="../x").exists()


# --- subida, descarga y SHA ---------------------------------------------------------------------
def test_subida_y_descarga_conservan_el_sha(proyecto, entregable, proyectista, _almacen):
    c = _cliente(proyectista)
    r = _subir(c, nombre="../../etc/mi plano.pdf")
    assert r.status_code == 201, r.content
    sha = hashlib.sha256(PDF).hexdigest()
    assert r.json()["sha256"] == sha
    rev = Revision.objects.get()
    assert rev.sha256 == sha and SourceFile.objects.get().pk == sha
    d = c.get(URL_REV + "/P01/archivo")
    assert d.status_code == 200
    cuerpo = b"".join(d.streaming_content)
    assert hashlib.sha256(cuerpo).hexdigest() == sha == d["X-JEJ-SHA256"]
    assert cuerpo == PDF
    assert "mi plano" not in d["Content-Disposition"] and "etc" not in d["Content-Disposition"]
    assert d["X-Content-Type-Options"] == "nosniff"
    # El nombre del cliente nunca llegó al disco: solo fuentes/<sha[:2]>/<sha>.pdf
    archivos = [p.relative_to(_almacen).as_posix() for p in _almacen.rglob("*") if p.is_file()]
    assert archivos == [f"fuentes/{sha[:2]}/{sha}.pdf"]
    assert rev.nombre_original.endswith("mi plano.pdf")  # solo metadato


def test_mismo_contenido_en_otra_revision_reutiliza_la_fuente(proyecto, entregable, proyectista):
    c = _cliente(proyectista)
    assert _subir(c, correlativo="P01").status_code == 201
    assert _subir(c, correlativo="P02").status_code == 201
    assert SourceFile.objects.count() == 1 and Revision.objects.count() == 2
    assert _subir(c, correlativo="P02").status_code == 409  # correlativo repetido


@pytest.mark.parametrize(
    ("nombre", "datos", "ctype", "codigo"),
    [
        ("plano.pdf", EXE, "application/pdf", "firma-no-coincide"),  # ejecutable renombrado a .pdf
        ("plano.pdf", EXE, "application/x-msdownload", "mime-no-coincide"),
        ("plano.pdf", PDF, "application/x-msdownload", "mime-no-coincide"),  # MIME mentiroso
        ("virus.exe", EXE, "application/octet-stream", "extension-no-aceptada"),
        ("plano.png", PDF, "image/png", "firma-no-coincide"),
        ("datos.csv", b"a;b\x00\x01\x02" * 50, "text/csv", "no-es-texto"),
        ("plano.pdf", b"", "application/pdf", "vacio"),
        ("sin_extension", PDF, "application/pdf", "extension-no-aceptada"),
    ],
)
def test_subidas_hostiles_se_rechazan_sin_efectos(
    proyecto, entregable, proyectista, _almacen, nombre, datos, ctype, codigo
):
    r = _subir(_cliente(proyectista), nombre=nombre, datos=datos, ctype=ctype)
    assert r.status_code in (400, 415), r.content
    assert r.json()["codigo"] == codigo
    assert not Revision.objects.exists() and not SourceFile.objects.exists()
    assert not _almacen.exists() or not [p for p in _almacen.rglob("*") if p.is_file()]


def test_tamano_maximo_se_rechaza(proyecto, entregable, proyectista, settings):
    settings.REGISTRO_TAMANO_MAX_BYTES = len(PDF) - 1
    r = _subir(_cliente(proyectista))
    assert r.status_code == 413 and r.json()["codigo"] == "demasiado-grande"
    settings.REGISTRO_TAMANO_MAX_BYTES = len(PDF)  # control negativo: justo en el tope sí pasa
    assert _subir(_cliente(proyectista)).status_code == 201


def test_png_valido_y_firma_de_texto(proyecto, entregable, proyectista):
    c = _cliente(proyectista)
    r = c.post(
        URL_REV,
        {"correlativo": "F1", "archivo": SimpleUploadedFile("foto.png", PNG, "image/png")},
    )
    assert r.status_code == 201
    r = c.post(
        URL_REV,
        {
            "correlativo": "T1",
            "archivo": SimpleUploadedFile("notas.txt", b"FIXTURE texto\n", "text/plain"),
        },
    )
    assert r.status_code == 201


def test_integridad_rota_si_el_archivo_en_disco_cambia(proyecto, entregable, proyectista, _almacen):
    c = _cliente(proyectista)
    _subir(c)
    archivo = next(p for p in _almacen.rglob("*.pdf"))
    archivo.write_bytes(PDF + b"manipulado")
    d = c.get(URL_REV + "/P01/archivo")
    assert d.status_code == 409 and d.json()["codigo"] == "integridad"
    assert AuditEvent.objects.filter(accion="INTEGRIDAD_ROTA").exists()
    archivo.unlink()  # archivo ausente tampoco se sirve
    assert c.get(URL_REV + "/P01/archivo").status_code == 409


def test_correlativo_invalido_se_rechaza(proyecto, entregable, proyectista, _almacen):
    r = _subir(_cliente(proyectista), correlativo="../../x")
    assert r.status_code == 422 and not Revision.objects.exists()
    assert not _almacen.exists()  # no quedó nada a medias en disco


def test_subida_sin_rol_no_lee_ni_guarda(proyecto, entregable, mandante, _almacen):
    assert _subir(_cliente(mandante)).status_code == 403
    assert not _almacen.exists()


def test_revision_es_inmutable_y_se_audita(proyecto, entregable, proyectista):
    _subir(_cliente(proyectista))
    rev = Revision.objects.get()
    rev.correlativo = "ZZ"
    with pytest.raises(AuditoriaInmutable):
        rev.save()
    with pytest.raises(AuditoriaInmutable):
        rev.delete()
    with pytest.raises(AuditoriaInmutable):
        Revision.objects.all().delete()
    ev = AuditEvent.objects.get(accion="REVISION_SUBIDA")
    assert ev.despues["sha256"] == hashlib.sha256(PDF).hexdigest()


def test_descarga_registra_auditoria_y_revision_inexistente_404(proyecto, entregable, coord):
    c = _cliente(coord)
    _subir(c)
    assert c.get(URL_REV + "/P01/archivo").status_code == 200
    assert AuditEvent.objects.filter(accion="REVISION_DESCARGADA").exists()
    assert c.get(URL_REV + "/NOPE/archivo").status_code == 404


def test_listados(proyecto, entregable, proyectista):
    c = _cliente(proyectista)
    _subir(c)
    assert c.get(BASE + "/entregables").json() == [
        {"codigo": "FX-ENT-1", "titulo": "Entregable fixture", "revision_vigente": "P01"}
    ]
    assert c.get(URL_REV).json()[0]["sha256"] == hashlib.sha256(PDF).hexdigest()


# --- consultas del listado (E41 T6, hallazgo A-07) ------------------------------------------------


def _entregables_con_revisiones(proyecto, usuario, desde, hasta):
    for i in range(desde, hasta):
        e = registro.crear_entregable(proyecto, usuario, f"FX-N{i:02d}", "FIXTURE")
        if i % 2:  # la mitad sin revisión
            for c in ("P02", "P01"):  # la vigente es la última emitida, no la de mayor correlativo
                datos = SimpleUploadedFile("a.pdf", PDF + f"{i}{c}".encode(), "application/pdf")
                registro.subir_revision(e, usuario, c, datos)


def test_el_listado_no_consulta_por_entregable(proyecto, coord):
    c = _cliente(coord)
    _entregables_con_revisiones(proyecto, coord, 0, 1)
    with CaptureQueriesContext(connection) as con_uno:
        assert len(c.get(BASE + "/entregables").json()) == 1
    _entregables_con_revisiones(proyecto, coord, 1, 20)
    with CaptureQueriesContext(connection) as con_veinte:
        filas = c.get(BASE + "/entregables").json()
    assert len(filas) == 20 and len(con_veinte) == len(con_uno)
    esperado = {e.codigo: e.revision_vigente for e in Entregable.objects.filter(project=proyecto)}
    assert {f["codigo"]: f["revision_vigente"] for f in filas} == {
        k: (v.correlativo if v else None) for k, v in esperado.items()
    }
    assert [f["codigo"] for f in filas] == [
        e.codigo for e in Entregable.objects.filter(project=proyecto)
    ]


# --- Documentos cerrados en producción (auditoría T2) --------------------------------------------
def _las_cinco(c):
    json = "application/json"
    return [
        c.get(BASE + "/entregables"),
        c.post(BASE + "/entregables", {"codigo": "FX-E9", "titulo": "t"}, content_type=json),
        c.get(URL_REV),
        _subir(c),
        c.get(URL_REV + "/P01/archivo"),
    ]


def test_cerrados_dan_404_incluso_a_admin_y_no_escriben(admin, entregable, settings, tmp_path):
    settings.REGISTRO_DOCUMENTOS_ABIERTO = False
    assert [r.status_code for r in _las_cinco(_cliente(admin))] == [404] * 5
    assert Entregable.objects.count() == 1 and Revision.objects.count() == 0
    assert not [p for p in (tmp_path / "almacen").rglob("*") if p.is_file()]


def test_control_negativo_abiertos_responden(admin, entregable, settings):
    assert settings.REGISTRO_DOCUMENTOS_ABIERTO
    assert [r.status_code for r in _las_cinco(_cliente(admin))] == [200, 201, 200, 201, 200]
