"""Siembra FIXTURE de Topografía (T5, ADR 0035): solo por servicios, idempotente y sin tolerancias propias."""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest
from accounts.models import User
from core.models import AuditEvent
from django.core.management import call_command
from django.core.management.base import CommandError
from projects.models import Project
from topografia import servicios as svc
from topografia.management.commands import sembrar_topo_fx as cmd
from topografia.models import DerivadoTopo, Levantamiento, MarcoLevantamiento, VinculoMarcos

FUENTE_CMD = Path(cmd.__file__)
SERVER = Path(__file__).resolve().parents[2]


def _sembrar():
    call_command("sembrar_topo_fx", verbosity=0)


def _foto():
    return (
        Levantamiento.objects.count(),
        MarcoLevantamiento.objects.count(),
        VinculoMarcos.objects.count(),
        DerivadoTopo.objects.count(),
        AuditEvent.objects.count(),
    )


@pytest.mark.django_db
def test_siembra_dos_levantamientos_un_vinculo_de_cuatro_puntos_y_derivados_en_cuatro_estados():
    _sembrar()
    assert Levantamiento.objects.count() == 2
    assert all(lev.es_fixture for lev in Levantamiento.objects.all())
    origen = Levantamiento.objects.get(nombre="Nube FX patio norte")
    destino = Levantamiento.objects.get(nombre="Ortomosaico FX acceso")
    assert (svc.estado_de(origen), svc.estado_de(destino)) == ("VINCULADO", "EPSG_DECLARADO")
    assert VinculoMarcos.objects.count() == 1
    v = svc.vigente(origen).vinculo.datos
    assert [p["uso"] for p in v["puntos"]].count("AJUSTE") == 3
    assert [p["uso"] for p in v["puntos"]].count("COMPROBACION") == 1 and len(v["puntos"]) == 4
    assert sorted(d.estado for d in origen.derivados.all()) == [
        "EN_CURSO", "FALLIDO", "PENDIENTE", "TERMINADO",
    ]  # fmt: skip
    assert next(d for d in origen.derivados.all() if d.estado == "FALLIDO").detalle
    assert all(svc.verificar_integridad(lev) for lev in Levantamiento.objects.all())


@pytest.mark.django_db
def test_es_idempotente_la_segunda_corrida_no_escribe_nada():
    _sembrar()
    antes = _foto()
    _sembrar()
    assert _foto() == antes


@pytest.mark.django_db
def test_todo_es_fixture_y_las_tolerancias_traen_fuente_fixture():
    _sembrar()
    for m in MarcoLevantamiento.objects.all():
        assert m.datos["es_fixture"] is True
    v = svc.vigente(Levantamiento.objects.get(nombre="Nube FX patio norte")).vinculo
    assert v.datos["es_fixture"] is True
    for t in v.datos["tolerancias"].values():
        assert t["fuente"].startswith("FIXTURE")
    for p in v.datos["puntos"]:
        assert p["fuente"].startswith("FIXTURE")


@pytest.mark.django_db
def test_la_cabecera_del_destino_no_cambia_su_estado_declarado():
    _sembrar()
    destino = Levantamiento.objects.get(nombre="Ortomosaico FX acceso")
    assert (
        svc.vigente(destino).datos["crs_horizontal"]["epsg"] == cmd.EPSG_FX != cmd.EPSG_CABECERA_FX
    )


def test_el_comando_no_escribe_estado_a_mano():
    """Control estático: no toca los modelos de marco o vínculo ni asigna `estado`; usa solo los servicios."""
    arbol = ast.parse(FUENTE_CMD.read_text(encoding="utf-8"))
    nombres = {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}
    assert not nombres & {"MarcoLevantamiento", "VinculoMarcos", "DerivadoTopo", "AuditEvent"}
    asignaciones = [
        n
        for n in ast.walk(arbol)
        if isinstance(n, ast.Attribute) and n.attr == "estado" and isinstance(n.ctx, ast.Store)
    ]
    claves = [k.arg for n in ast.walk(arbol) if isinstance(n, ast.Call) for k in n.keywords]
    assert asignaciones == [] and "estado" not in claves
    llamadas = {
        n.func.attr
        for n in ast.walk(arbol)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
    }
    assert {"declarar", "vincular", "solicitar_derivado", "registrar_resultado_job"} <= llamadas


@pytest.mark.django_db
def test_control_negativo_sin_fuente_en_la_tolerancia_no_siembra_nada(monkeypatch):
    doc = cmd._vinculo_fx()
    doc["tolerancias"]["residuo_2d_mm"]["fuente"] = ""
    monkeypatch.setattr(cmd, "_vinculo_fx", lambda: doc)
    with pytest.raises(CommandError, match="valor y fuente"):
        _sembrar()
    assert _foto() == (0, 0, 0, 0, 0)


@pytest.mark.django_db
def test_sin_permiso_de_siembra_falla_y_no_crea_nada(settings):
    settings.SIEMBRA_FX = False
    with pytest.raises(CommandError, match="SIEMBRA_FX"):
        _sembrar()
    assert not Project.objects.exists() and not User.objects.exists()
    assert _foto() == (0, 0, 0, 0, 0)


@pytest.mark.parametrize(
    "extra,esperado",
    [
        ({}, "True"),
        (
            {
                "JEJ_DB_ENGINE": "postgresql", "JEJ_DB_NAME": "fx", "JEJ_DB_USER": "fx",
                "JEJ_DB_HOST": "db.fixture.invalid", "JEJ_DB_PASSWORD": "x-de-prueba",
                "JEJ_DB_SSLMODE": "require", "JEJ_DB_POOL_MIN": "1", "JEJ_DB_POOL_MAX": "2",
            },
            "False",
        ),
    ],
    ids=["sqlite", "postgresql"],
)  # fmt: skip
def test_en_local_la_siembra_solo_esta_activa_con_sqlite(extra, esperado):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JEJ_", "DJANGO_"))}
    env.update({"JEJ_SECRET_KEY": "solo-para-pruebas", **extra})
    r = subprocess.run(
        [sys.executable, "-c", "import config.settings.local as s; print(s.SIEMBRA_FX)"],
        cwd=SERVER, env=env, capture_output=True, text=True, timeout=60,
    )  # fmt: skip
    assert r.stdout.strip() == esperado, r.stderr


def test_la_siembra_esta_apagada_en_base():
    from config.settings import base

    assert base.SIEMBRA_FX is False
