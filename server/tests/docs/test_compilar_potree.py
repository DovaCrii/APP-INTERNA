"""E66 T0: controles de `compilar-potree` (commit fijo y parche de 4 líneas), con sus controles negativos.

El control del parche alterado corre siempre que haya `sh`. Los que necesitan el código de PotreeConverter
solo corren si `JEJ_POTREE_FUENTE` apunta a la carpeta `fuente` que dejó el guion (la CI de Linux).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.docs.test_instalacion_viewer import INSTALACION, SH

GUION, PARCHE = "compilar-potree", "potree-2.1.5-linux.patch"
ARCHIVO = "Converter/src/indexer.cpp"
FUENTE = os.environ.get("JEJ_POTREE_FUENTE")
con_sh = pytest.mark.skipif(SH is None, reason="sin sh")
con_fuente = pytest.mark.skipif(not FUENTE, reason="sin código compilado (JEJ_POTREE_FUENTE)")


def _correr(carpeta_guion: Path, *args: str):
    return subprocess.run(
        [SH, (carpeta_guion / GUION).as_posix(), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )


def test_el_parche_conserva_crlf_y_solo_cambia_4_lineas_de_un_archivo():
    lineas = (INSTALACION / PARCHE).read_bytes().split(b"\n")
    cambios = [x for x in lineas if x[:1] in (b"+", b"-") and x[:3] not in (b"+++", b"---")]
    assert [x[:1] for x in cambios].count(b"+") == [x[:1] for x in cambios].count(b"-") == 4
    assert all(x.endswith(b"\r") for x in cambios)  # la fuente usa CRLF: sin esto no aplica
    assert [x for x in lineas if x.startswith(b"diff --git")] == [
        f"diff --git a/{ARCHIVO} b/{ARCHIVO}".encode()
    ]


@con_sh
def test_control_parche_alterado_no_llega_a_obtener_codigo(tmp_path):
    for nombre in (GUION, PARCHE):
        shutil.copy(INSTALACION / nombre, tmp_path / nombre)
    with open(tmp_path / PARCHE, "ab") as f:
        f.write(b"\n")
    r = _correr(tmp_path, (tmp_path / "compilacion").as_posix())
    assert r.returncode != 0 and "SHA-256" in r.stderr
    assert not (tmp_path / "compilacion").exists()


def _copia(tmp_path: Path) -> Path:
    destino = tmp_path / "fuente"
    shutil.copytree(FUENTE, destino)
    return destino


def _git(carpeta: Path, *args: str) -> None:
    identidad = ["-c", "user.name=fx", "-c", "user.email=fx@oficina.invalid"]
    subprocess.run(["git", "-C", str(carpeta), *identidad, *args], check=True)


def _comprobar(fuente: Path):
    return _correr(INSTALACION, "--comprobar", fuente.as_posix())


@con_fuente
def test_la_fuente_compilada_pasa(tmp_path):
    r = _comprobar(_copia(tmp_path))
    assert r.returncode == 0, r.stderr


@con_fuente
def test_control_otro_commit(tmp_path):
    fuente = _copia(tmp_path)
    _git(fuente, "commit", "-q", "--allow-empty", "-m", "FIXTURE")
    r = _comprobar(fuente)
    assert r.returncode != 0 and "no es el commit" in r.stderr


@con_fuente
def test_control_quinta_linea(tmp_path):
    fuente = _copia(tmp_path)
    texto = (fuente / ARCHIVO).read_bytes().split(b"\n")
    texto[0] += b" // FIXTURE"
    (fuente / ARCHIVO).write_bytes(b"\n".join(texto))
    r = _comprobar(fuente)
    assert r.returncode != 0 and "exactamente 4" in r.stderr


@con_fuente
def test_control_otro_archivo_cambiado(tmp_path):
    fuente = _copia(tmp_path)
    (fuente / "nuevo.txt").write_text("FIXTURE")
    r = _comprobar(fuente)
    assert r.returncode != 0 and "solo puede cambiar" in r.stderr
