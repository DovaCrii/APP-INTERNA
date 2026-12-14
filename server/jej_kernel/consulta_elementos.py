"""Gramática de `consulta_elementos` del CSV de cronograma (schedule-csv/1). Python puro.

Formas admitidas (cualquier otra se rechaza; ver `contracts/schemas/schedule-csv-1.schema.json`):
- vacío: la tarea no tiene elementos (se informa como alerta, no es un error de formato);
- `ids:ID1|ID2|…`: ids de elementos separados por `|`;
- `tramo:<prefijo>Snn..Snn`: rango numérico inclusivo y ascendente, mismo ancho de dígitos; el segundo
  extremo repite el sufijo no numérico del primero (`tramo:FX-L1-S01..S04` -> S01, S02, S03, S04).
"""

from __future__ import annotations

import re

ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
#: Guarda contra un rango desmesurado que agote memoria; no es un valor de ingeniería.
MAX_ELEMENTOS_POR_RANGO = 100_000


class ConsultaInvalida(ValueError):
    pass


def _separar(s: str) -> tuple[str, str]:
    i = len(s)
    while i > 0 and s[i - 1].isdigit():
        i -= 1
    return s[:i], s[i:]


def _rango(texto: str) -> list[str]:
    a, sep, b = texto.partition("..")
    if not sep or not a or not b or ".." in b:
        raise ConsultaInvalida(f"rango mal formado «{texto}»")
    if not (ID.match(a) and ID.match(b)):
        raise ConsultaInvalida(f"caracteres no admitidos en «{texto}»")
    pa, na = _separar(a)
    pb, nb = _separar(b)
    if not na or not nb:
        raise ConsultaInvalida(f"los extremos deben terminar en dígitos «{texto}»")
    if len(na) != len(nb):
        raise ConsultaInvalida(f"los extremos deben tener el mismo ancho «{texto}»")
    if not pa.endswith(pb):
        raise ConsultaInvalida(f"el segundo extremo no repite el sufijo del primero «{texto}»")
    ia, ib = int(na), int(nb)
    if ib < ia:
        raise ConsultaInvalida(f"rango descendente «{texto}»")
    if ib - ia + 1 > MAX_ELEMENTOS_POR_RANGO:
        raise ConsultaInvalida(f"rango demasiado grande «{texto}»")
    return [f"{pa}{str(i).zfill(len(na))}" for i in range(ia, ib + 1)]


def parsear(consulta: str) -> list[str]:
    """Ids de elementos que nombra la consulta, sin repetidos y en orden. Lanza ConsultaInvalida."""
    if consulta == "":
        return []
    if consulta.startswith("ids:"):
        ids = consulta[4:].split("|")
        for i in ids:
            if not ID.match(i):
                raise ConsultaInvalida(f"id inválido «{i}»")
    elif consulta.startswith("tramo:"):
        ids = _rango(consulta[6:])
    else:
        raise ConsultaInvalida(f"forma no admitida «{consulta}»")
    return list(dict.fromkeys(ids))
