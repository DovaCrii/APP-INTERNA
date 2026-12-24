"""Clave y referencia `R-` del Mandante (encargo 33, T1; ADR 0042 §1)."""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import subprocess
import sys
from pathlib import Path

import pytest
from projects.models import Project
from seguimiento import referencia, servicios

SERVER = Path(__file__).resolve().parents[2]
CLAVE = "FIXTURE-clave-de-referencia-numero-uno-0"
OTRA = "FIXTURE-clave-de-referencia-numero-dos-0"


def _a_mano(clave: str, pk: int, numero: int) -> str:
    """Oráculo independiente: el mensaje exacto de la ficha, escrito aquí."""
    mensaje = f"jej.ref-mandante/1\n{pk}\n{numero}".encode()
    return "R-" + hmac.new(clave.encode(), mensaje, hashlib.sha256).hexdigest()[:10]


def test_misma_entrada_misma_referencia_y_formato(settings):
    settings.CLAVE_SEUDONIMO = CLAVE
    ref = referencia.calcular(7, 3)
    assert ref == referencia.calcular(7, 3) == _a_mano(CLAVE, 7, 3)
    assert len(ref) == 12 and ref.startswith("R-") and all(c in "0123456789abcdef" for c in ref[2:])


def test_otro_proyecto_numero_o_clave_la_cambia(settings):
    settings.CLAVE_SEUDONIMO = CLAVE
    base = referencia.calcular(7, 3)
    assert referencia.calcular(8, 3) != base
    assert referencia.calcular(7, 4) != base
    settings.CLAVE_SEUDONIMO = OTRA
    assert referencia.calcular(7, 3) != base


@pytest.mark.parametrize("vacia", [None, ""])
def test_sin_clave_no_hay_referencia_y_no_se_usa_la_secret_key(settings, vacia):
    settings.CLAVE_SEUDONIMO = vacia
    assert settings.SECRET_KEY  # existe, pero no sirve de reemplazo
    assert referencia.disponible() is False
    assert referencia.calcular(7, 3) is None


def _check(clave: str | None) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JEJ_", "DJANGO_"))}
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.base"
    env["PYTHONPATH"] = os.pathsep.join([str(SERVER), str(SERVER.parent / "worker")])
    if clave is not None:
        env["JEJ_CLAVE_SEUDONIMO"] = clave
    codigo = "import django; django.setup(); from django.conf import settings; print(bool(settings.CLAVE_SEUDONIMO))"
    return subprocess.run(
        [sys.executable, "-c", codigo], cwd=SERVER, env=env, capture_output=True, text=True,
        timeout=120,
    )  # fmt: skip


def test_una_clave_de_31_caracteres_impide_iniciar_sin_mostrarla():
    r = _check("z" * 31)
    assert r.returncode != 0 and "JEJ_CLAVE_SEUDONIMO" in r.stderr
    assert "z" * 31 not in r.stderr


def test_sin_variable_no_hay_clave_y_con_32_inicia():
    assert _check(None).stdout.strip() == "False"
    assert _check("z" * 32).stdout.strip() == "True"


@pytest.fixture
def tres(proyecto, linea, dv1, coordinador):
    return [
        servicios.crear_incidencia(
            proyecto,
            coordinador,
            linea,
            "FX-L1-S01",
            "TAREA",
            f"centinela {n}",
            "BAJA",
            coordinador,
        )
        for n in range(3)
    ]


def test_mapa_del_proyecto(tres, proyecto, settings):
    settings.CLAVE_SEUDONIMO = CLAVE
    m = referencia.mapa(proyecto)
    assert m == {i.numero: _a_mano(CLAVE, proyecto.pk, i.numero) for i in tres}
    assert referencia.de(tres[0]) == m[tres[0].numero]
    assert referencia.mapa(Project.objects.create(codigo="FX-OTRO", nombre="Otro")) == {}


def test_colision_retira_ambas_y_deja_registro(tres, proyecto, monkeypatch, caplog):
    reales = referencia.calcular
    monkeypatch.setattr(
        referencia,
        "calcular",
        lambda pk, n: "R-0000000000" if n in (tres[0].numero, tres[1].numero) else reales(pk, n),
    )
    with caplog.at_level(logging.ERROR, logger="seguimiento.referencia"):
        m = referencia.mapa(proyecto)
    assert set(m) == {tres[2].numero}
    assert referencia.de(tres[0]) is None and referencia.de(tres[1]) is None
    assert "R-0000000000" in caplog.text and "centinela" not in caplog.text
