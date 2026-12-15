"""Hook PreToolUse del subagente reviewer: lista cerrada de comandos Bash, fail-closed.

Invoca `.claude/hooks/reviewer-solo-lectura.ps1` con `pwsh -NoProfile -File` y JSON por stdin.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
SCRIPT = RAIZ / ".claude" / "hooks" / "reviewer-solo-lectura.ps1"

pytestmark = pytest.mark.skipif(
    shutil.which("pwsh") is None,
    reason="pwsh no está en PATH; el hook se prueba en el job Windows (verificar)",
)


def _ejecutar(entrada: str, script: Path = SCRIPT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["pwsh", "-NoProfile", "-File", str(script)],
        input=entrada,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )


def _con_comando(comando: str) -> str:
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": comando}})


PERMITIDOS = [
    "git diff origin/main --name-only",
    "git log --oneline -5",
    "git status -sb",
    "git show HEAD --stat",
    "pixi run lint",
    "pixi run test",
    "pixi run e2e-visor",
    "  git status  ",
]

DENEGADOS_COMANDO = [
    "git commit -m x",
    "git checkout main",
    "git reset --hard",
    "git stash",
    "git diff > a.txt",
    "git diff --output=a.txt",
    "git status; rm x",
    "git log && echo",
    "git diff | cat",
    "pixi run lint; id",
    "pixi run dev",
    "pixi run $(whoami)",
    "",
    "git status\nrm x",
    "git diff -o a.txt",
    "git show --ext-diff",
    "git log --textconv",
    "git diff -c core.pager=x",
    "git diff --exec-path",
    "git status `id`",
]


@pytest.mark.parametrize("comando", PERMITIDOS)
def test_permite(comando: str) -> None:
    r = _ejecutar(_con_comando(comando))
    assert r.returncode == 0, r.stderr
    assert r.stdout == ""


@pytest.mark.parametrize("comando", DENEGADOS_COMANDO)
def test_deniega_comando(comando: str) -> None:
    r = _ejecutar(_con_comando(comando))
    assert r.returncode == 2, (r.returncode, r.stderr)
    assert "denegado" in r.stderr


@pytest.mark.parametrize(
    "entrada",
    [
        "{no es json",
        "",
        "{}",
        json.dumps({"tool_input": {}}),
        json.dumps({"tool_input": {"command": 5}}),
    ],
    ids=["json_invalido", "stdin_vacio", "sin_tool_input", "sin_command", "command_no_texto"],
)
def test_fail_closed_entrada_mala(entrada: str) -> None:
    assert _ejecutar(entrada).returncode == 2


def test_no_ecoa_comando_largo() -> None:
    largo = "git diff " + "x" * 300 + "; rm"
    r = _ejecutar(_con_comando(largo))
    assert r.returncode == 2
    assert "x" * 50 not in r.stderr


def test_mutacion_quitar_punto_y_coma_se_detecta(tmp_path: Path) -> None:
    """Control negativo: sin `;` en la lista prohibida, `git status ; rm x` deja de denegarse.

    `git status; rm x` (sin espacio) sigue denegado por la lista cerrada: defensa en profundidad.
    """
    texto = SCRIPT.read_text(encoding="utf-8")
    original = "'[;&|><`\\r\\n]'"
    assert original in texto
    mutado = tmp_path / "mutado.ps1"
    mutado.write_text(texto.replace(original, "'[&|><`\\r\\n]'"), encoding="utf-8")
    assert _ejecutar(_con_comando("git status; rm x"), mutado).returncode == 2
    entrada = _con_comando("git status ; rm x")
    assert _ejecutar(entrada).returncode == 2
    assert _ejecutar(entrada, mutado).returncode == 0
