"""`cuenta clasificar`, `proyecto` y `linea` (encargo 35, T5 y hallazgo de la revisión)."""

from __future__ import annotations

import json
from io import StringIO
from pathlib import Path

import pytest
from accounts.models import User
from core.models import AuditEvent
from design.models import ChangeSet, DesignVersion, Line
from django.core.management import CommandError, call_command
from django.urls import reverse
from projects.models import Project, ProjectParameters

from tests.django.cuentas_ayudas import cuenta

FX = Path(__file__).resolve().parents[3] / "contracts" / "fixtures" / "linea_fx"


def _cmd(*args) -> str:
    salida = StringIO()
    call_command(*args, stdout=salida)
    return salida.getvalue()


# --- cuenta clasificar ------------------------------------------------------------------------------
@pytest.mark.django_db
def test_clasificar_como_externo_levanta_la_obligacion_del_segundo_factor(client, settings):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = True
    client.force_login(cuenta("fx-vieja", tipo=None))
    assert client.get(reverse("portal:inicio"))["Location"].startswith(  # ADR 0049
        reverse("portal:segundo_factor")
    )
    _cmd("cuenta", "clasificar", "fx-vieja", "--tipo", "EXTERNO")
    assert client.get(reverse("portal:inicio")).status_code == 200
    assert AuditEvent.objects.filter(accion="CUENTA_CLASIFICADA").exists()


@pytest.mark.django_db
def test_clasificar_solo_cuentas_sin_tipo_y_externo_solo_observador(proyecto):
    cuenta("fx-ya")
    with pytest.raises(CommandError, match="ya está clasificada"):
        _cmd("cuenta", "clasificar", "fx-ya", "--tipo", "EXTERNO")
    cuenta("fx-rol", tipo=None, proyecto=proyecto, rol="REVISOR")
    with pytest.raises(CommandError, match="CLIENTE_OBSERVADOR"):
        _cmd("cuenta", "clasificar", "fx-rol", "--tipo", "EXTERNO")
    assert User.objects.get(username="fx-rol").tipo is None


# --- proyecto ---------------------------------------------------------------------------------------
def _parametros(tmp_path, proyecto="FX-CMD", nombre="parametros", **cambios) -> str:
    datos = json.loads((FX / "parametros_fx.json").read_text(encoding="utf-8"))
    datos.update(proyecto=proyecto, **cambios)
    ruta = tmp_path / f"{nombre}.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    return str(ruta)


def test_proyecto_crear_parametros_y_cerrar(db, tmp_path):
    _cmd("proyecto", "crear", "FX-CMD", "--nombre", "Proyecto FIXTURE")
    _cmd("proyecto", "cargar-parametros", "FX-CMD", _parametros(tmp_path))
    assert ProjectParameters.objects.get().estado == "VIGENTE"
    _cmd("proyecto", "cerrar", "FX-CMD")
    assert Project.objects.get().estado == "CERRADO"
    with pytest.raises(CommandError, match="cerrado"):
        _cmd("proyecto", "cargar-parametros", "FX-CMD", _parametros(tmp_path, version=2))
    assert AuditEvent.objects.filter(accion__startswith="PROYECTO_").count() == 3


@pytest.mark.parametrize(
    ("args", "texto"),
    [
        (("crear", "codigo malo", "--nombre", "x"), "codigo"),
        (("cerrar", "NO-HAY"), "No existe"),
    ],
)
def test_proyecto_rechaza(db, args, texto):
    with pytest.raises(CommandError, match=texto):
        _cmd("proyecto", *args)


def test_parametros_invalidos_de_otro_proyecto_o_segundo_vigente(db, tmp_path):
    _cmd("proyecto", "crear", "FX-CMD", "--nombre", "F")
    for ruta, texto in (
        (_parametros(tmp_path, proyecto="OTRO", nombre="ajeno"), "OTRO"),
        (_parametros(tmp_path, parametros={}), "datos|parametros"),
        (str(tmp_path / "no-existe.json"), "leer"),
    ):
        with pytest.raises(CommandError, match=texto):
            _cmd("proyecto", "cargar-parametros", "FX-CMD", ruta)
    assert not ProjectParameters.objects.exists()
    _cmd("proyecto", "cargar-parametros", "FX-CMD", _parametros(tmp_path))
    with pytest.raises(CommandError, match="VIGENTE"):
        _cmd("proyecto", "cargar-parametros", "FX-CMD", _parametros(tmp_path, version=2))


# --- linea ------------------------------------------------------------------------------------------
@pytest.fixture
def mundo(db, tmp_path):
    _cmd("proyecto", "crear", "FX-CMD", "--nombre", "F")
    _cmd("proyecto", "cargar-parametros", "FX-CMD", _parametros(tmp_path))
    project = Project.objects.get()
    for nombre, rol in (("fx-autor", "MODELADOR"), ("fx-rev", "REVISOR")):
        cuenta(nombre, proyecto=project, rol=rol)
    _cmd("linea", "crear", "FX-CMD", "FX-L1", "--dueno", "PLATAFORMA")
    return project


def _importar(archivo="linea_fx_v1.exchange.json") -> str:
    _cmd("linea", "importar", "FX-CMD", "FX-L1", str(FX / archivo), "--autor", "fx-autor")
    return ChangeSet.objects.latest("pk").cid


@pytest.mark.parametrize("archivo", ["linea_fx_v1.exchange.json", "linea_fx_v1.route.json"])
def test_linea_importar_aprobar_y_publicar(mundo, django_capture_on_commit_callbacks, archivo):
    with django_capture_on_commit_callbacks(execute=True):
        cid = _importar(archivo)
    from jej_worker.tasks import qa_changeset

    qa_changeset.call(ChangeSet.objects.get(cid=cid).pk)
    with pytest.raises(CommandError, match="autor"):
        _cmd("linea", "aprobar", cid, "--revisor", "fx-autor")
    _cmd("linea", "aprobar", cid, "--revisor", "fx-rev")
    _cmd("linea", "publicar", cid, "--usuario", "fx-rev")
    assert DesignVersion.objects.get().estado == "VIGENTE"


def test_el_autor_con_rol_de_revisor_no_aprueba_lo_suyo(mundo):
    project = mundo
    u = User.objects.get(username="fx-autor")
    cid = _importar()
    from jej_worker.tasks import qa_changeset

    qa_changeset.call(ChangeSet.objects.get(cid=cid).pk)
    from accounts import servicios

    servicios.asignar(u, project, "COORDINADOR", usuario_so="fx-so")
    with pytest.raises(CommandError, match="autor"):
        _cmd("linea", "aprobar", cid, "--revisor", "fx-autor")


def test_linea_crear_queda_auditada(mundo):
    ev = AuditEvent.objects.get(accion="LINEA_CREADA")
    assert ev.origen == "SISTEMA" and ev.despues["usuario_so"] and ev.despues["codigo"] == "FX-L1"


def test_linea_rechaza_sin_cambiar_nada(mundo, tmp_path):
    with pytest.raises(CommandError, match="Ya existe"):
        _cmd("linea", "crear", "FX-CMD", "FX-L1", "--dueno", "PLATAFORMA")
    _cmd("linea", "crear", "FX-CMD", "FX-L2", "--dueno", "PLATAFORMA")
    malo = tmp_path / "malo.json"
    malo.write_text('{"schema": "otro"}', encoding="utf-8")
    ruta = str(FX / "linea_fx_v1.exchange.json")
    for args, texto in (
        (("FX-CMD", "FX-L2", ruta, "--autor", "fx-autor"), "FX-L1"),
        (("FX-CMD", "FX-L1", str(malo), "--autor", "fx-autor"), "esquema"),
        (("FX-CMD", "FX-L1", ruta, "--autor", "fx-rev"), "no puede"),
        (("FX-CMD", "FX-L1", ruta, "--autor", "nadie"), "No existe la cuenta"),
    ):
        with pytest.raises(CommandError, match=texto):
            _cmd("linea", "importar", *args)
    assert not ChangeSet.objects.exists() and Line.objects.count() == 2
