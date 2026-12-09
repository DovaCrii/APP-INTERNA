"""Helpers de prueba: carga de fixtures y aplicación de modificaciones sintéticas."""

from __future__ import annotations

import copy

from jej_kernel import contratos

LFX = contratos.DIR_FIXTURES / "linea_fx"
DFX = contratos.DIR_FIXTURES / "dibujo"


def cargar(nombre: str):
    return contratos.cargar_json(LFX / nombre)


def route_v1() -> dict:
    return cargar("linea_fx_v1.route.json")


def parametros_fx() -> dict:
    return cargar("parametros_fx.json")["parametros"]


def aplicar_mods(route: dict, mods: list[dict]) -> dict:
    """Aplica {op: set|remove|add} sobre una copia profunda del route-model."""
    r = copy.deepcopy(route)
    for m in mods:
        col = r[m["coleccion"]]
        if m["op"] == "set":
            for e in col:
                if e["id"] == m["id"]:
                    e[m["campo"]] = m["valor"]
                    break
            else:
                raise KeyError(m["id"])
        elif m["op"] == "remove":
            n = len(col)
            col[:] = [e for e in col if e["id"] != m["id"]]
            if len(col) == n:
                raise KeyError(m["id"])
        elif m["op"] == "add":
            col.append(copy.deepcopy(m["elemento"]))
        else:
            raise ValueError(m["op"])
    return r
