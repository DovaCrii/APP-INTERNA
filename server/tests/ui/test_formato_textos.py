"""`core.formato` no importa Topografía (ADR 0054) y sus dos mensajes son los del glosario."""

from __future__ import annotations

from pathlib import Path

from core import formato
from topografia import textos


def test_mensajes_iguales_a_los_del_glosario():
    assert formato.MSJ_SEPARADOR == textos.MSJ_SEPARADOR
    assert formato.MSJ_NUMERO_INVALIDO == textos.MSJ_NUMERO_INVALIDO
    assert textos.leer_decimal is formato.leer_decimal


def test_core_formato_no_importa_topografia():
    assert "from topografia" not in Path(formato.__file__).read_text(encoding="utf-8")
