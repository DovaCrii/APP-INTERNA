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


def red_sint(n: int, semilla: int, q_min: float, q_max: float) -> dict:
    """Red sintética 1D de agua (árbol + cuerdas, nodo 0 de carga fija). Todo valor es FIXTURE.

    Misma construcción que `bench/run.py::red_hidraulica_sintetica`, pero con el rango de demanda por
    nodo (m3/s) como parámetro. Un nodo de cada dos tiene demanda uniforme en [q_min, q_max].
    """
    import numpy as np

    rng = np.random.default_rng(semilla)
    n_nodos = int(n * 0.7)
    desde = list(rng.integers(0, np.arange(1, n_nodos)))
    hasta = list(range(1, n_nodos))
    pares = set(zip(desde, hasta, strict=True))
    while len(desde) < n:
        a, b = sorted(rng.choice(n_nodos, size=2, replace=False))
        if (a, b) not in pares:
            pares.add((a, b))
            desde.append(int(a))
            hasta.append(int(b))
    m = len(desde)
    demanda = np.where(rng.random(n_nodos) < 0.5, rng.uniform(q_min, q_max, n_nodos), 0.0)
    demanda[0] = 0.0
    return {
        "desde": np.array(desde, dtype=int),
        "hasta": np.array(hasta, dtype=int),
        "n_nodos": n_nodos,
        "L": rng.uniform(20.0, 200.0, m),
        "D": rng.choice([0.063, 0.08, 0.1, 0.15], m),
        "eps": np.full(m, 1.5e-6),
        "K": rng.uniform(0.0, 1.0, m),
        "demanda": demanda,
    }


def malla_banda() -> dict:
    """Malla de 6 nodos y 8 tubos (3 lazos), D = 80 mm, con Re en la banda 2000-4000. FIXTURE sintético.

    Nodo 0 = depósito (carga fija 100 m). Demandas en m3/s por nodo.
    """
    import numpy as np

    n = 8
    return {
        "desde": [0, 1, 2, 0, 1, 3, 4, 2],
        "hasta": [1, 2, 3, 3, 4, 4, 5, 5],
        "n_nodos": 6,
        "L": np.array([80.0, 120.0, 60.0, 150.0, 90.0, 70.0, 110.0, 130.0]),
        "D": np.full(n, 0.08),
        "eps": np.full(n, 1.5e-6),
        "K": np.array([0.5, 0.0, 0.9, 0.2, 0.0, 0.5, 0.0, 0.3]),
        "demanda": np.array([0.0, 0.0, 2.0e-4, 1.5e-4, 1.0e-4, 2.5e-4]),
        "h_fija_m": 100.0,
    }
