"""Helpers de las pruebas hidráulicas: rutas de fixtures y modificaciones por puntero."""

from __future__ import annotations

import copy

from jej_kernel import contratos

HFX = contratos.DIR_FIXTURES / "hidraulica"
LFX = contratos.DIR_FIXTURES / "linea_fx"


def cargar(nombre: str):
    return contratos.cargar_json(HFX / nombre)


def rutas_fx() -> list:
    """Rutas de los fixtures (línea individual y red de tres líneas)."""
    return [
        LFX / "linea_fx_v1.route.json",
        HFX / "troncal_fx.route.json",
        HFX / "ramal_a_fx.route.json",
        HFX / "ramal_b_fx.route.json",
    ]


def _recorrer(obj, partes):
    for p in partes:
        obj = obj[int(p)] if isinstance(obj, list) else obj[p]
    return obj


def aplicar(obj, mods: list[dict]):
    """Aplica {set: 'a/b/0/c', valor} o {remove: 'a/b/1'} sobre una copia profunda."""
    o = copy.deepcopy(obj)
    for m in mods:
        if "set" in m:
            partes = m["set"].split("/")
            padre = _recorrer(o, partes[:-1])
            clave = int(partes[-1]) if isinstance(padre, list) else partes[-1]
            padre[clave] = m["valor"]
        elif "remove" in m:
            partes = m["remove"].split("/")
            padre = _recorrer(o, partes[:-1])
            if isinstance(padre, list):
                del padre[int(partes[-1])]
            else:
                del padre[partes[-1]]
        else:
            raise ValueError(m)
    return o


def datos_de(obj, ruta=""):
    """Itera (ruta, dato) para todo dict con valor+unidad (los 'datos' con procedencia)."""
    if isinstance(obj, dict):
        if "valor" in obj and "unidad" in obj and "procedencia" in obj:
            yield ruta, obj
        for k, v in obj.items():
            yield from datos_de(v, f"{ruta}/{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from datos_de(v, f"{ruta}/{i}")
