"""Geometría y topología del route-model (Python puro).

Fórmulas (ficha §4.1), para el tramo A -> B:
  L_h = sqrt(dE^2 + dN^2);  L_3d = sqrt(L_h^2 + dEL^2);  pend_pct = 100*dEL/L_h
Estación (m): est(N01)=0; est(hasta_i) = est(desde_i) + L_3d,i  (orden de flujo desde el TIE_IN).
Posición de un componente/soporte: P = A + (B-A) * (offset_m / L_3d).
"""

from __future__ import annotations

import math
from collections import Counter


def indices(route: dict) -> dict:
    return {
        "nodos": {n["id"]: n for n in route["nodos"]},
        "tramos": {t["id"]: t for t in route["tramos"]},
        "componentes": {c["id"]: c for c in route["componentes"]},
        "soportes": {s["id"]: s for s in route["soportes"]},
    }


def geometria_tramo(route: dict, tramo: dict, idx: dict | None = None) -> dict | None:
    """None si algún extremo no existe."""
    idx = idx or indices(route)
    a = idx["nodos"].get(tramo["desde"])
    b = idx["nodos"].get(tramo["hasta"])
    if a is None or b is None:
        return None
    de = b["e_m"] - a["e_m"]
    dn = b["n_m"] - a["n_m"]
    dh = b["el_m"] - a["el_m"]
    l_h = math.hypot(de, dn)
    l3d = math.sqrt(l_h * l_h + dh * dh)
    pend = None if l_h < 1e-6 else 100.0 * dh / l_h
    return {"d_e_m": de, "d_n_m": dn, "d_el_m": dh, "l_h_m": l_h, "l3d_m": l3d, "pend_pct": pend}


def validar_semantica(route: dict) -> list[dict]:
    """Unicidad de IDs e integridad referencial (no expresables en JSON Schema)."""
    hallazgos: list[dict] = []
    cuenta = Counter()
    for col in ("nodos", "tramos", "componentes", "soportes"):
        for e in route[col]:
            cuenta[e["id"]] += 1
    for col in ("nodos", "tramos", "componentes", "soportes"):
        for e in route[col]:
            if cuenta[e["id"]] > 1:
                hallazgos.append({"codigo": "ID_DUPLICADO", "elemento_id": e["id"]})
    idx = indices(route)
    for t in route["tramos"]:
        for extremo in ("desde", "hasta"):
            if t[extremo] not in idx["nodos"]:
                hallazgos.append({"codigo": "REFERENCIA_INEXISTENTE", "elemento_id": t["id"]})
                break
    for col in ("componentes", "soportes"):
        for e in route[col]:
            if e["tramo"] not in idx["tramos"]:
                hallazgos.append({"codigo": "REFERENCIA_INEXISTENTE", "elemento_id": e["id"]})
    return hallazgos


def cadena(route: dict) -> tuple[list[dict], bool]:
    """Tramos en orden de flujo desde el único TIE_IN y si forman un camino simple completo.

    Camino completo = exactamente un TIE_IN y un TIE_OUT, los tramos encadenan
    (hasta_i = desde_{i+1}) y recorren todos los nodos sin repetir.
    """
    ties_in = [n for n in route["nodos"] if n["tipo"] == "TIE_IN"]
    ties_out = [n for n in route["nodos"] if n["tipo"] == "TIE_OUT"]
    por_desde: dict[str, list[dict]] = {}
    for t in route["tramos"]:
        por_desde.setdefault(t["desde"], []).append(t)
    orden: list[dict] = []
    if len(ties_in) == 1:
        actual = ties_in[0]["id"]
        vistos = {actual}
        while actual in por_desde and len(por_desde[actual]) == 1:
            t = por_desde[actual][0]
            if t["hasta"] in vistos:
                break
            orden.append(t)
            actual = t["hasta"]
            vistos.add(actual)
    ids_nodos = {n["id"] for n in route["nodos"]}
    recorridos = {orden[0]["desde"], *[t["hasta"] for t in orden]} if orden else set()
    completo = (
        len(ties_in) == 1
        and len(ties_out) == 1
        and len(orden) == len(route["tramos"])
        and recorridos == ids_nodos
        and bool(orden)
        and orden[-1]["hasta"] == ties_out[0]["id"]
    )
    return orden, completo


def estaciones(route: dict) -> dict | None:
    """{'nodos': {id: est}, 'tramos': {id: (est_desde, est_hasta, l3d)}} o None si la cadena está rota."""
    orden, completo = cadena(route)
    if not completo:
        return None
    idx = indices(route)
    est_n = {orden[0]["desde"]: 0.0}
    est_t = {}
    for t in orden:
        g = geometria_tramo(route, t, idx)
        e0 = est_n[t["desde"]]
        e1 = e0 + g["l3d_m"]
        est_n[t["hasta"]] = e1
        est_t[t["id"]] = (e0, e1, g["l3d_m"])
    return {"nodos": est_n, "tramos": est_t}


def estacion_elemento(route: dict, elem: dict, est: dict) -> float:
    return est["tramos"][elem["tramo"]][0] + elem["offset_m"]


def posicion(
    route: dict, tramo_id: str, offset_m: float, idx: dict | None = None
) -> tuple[float, float, float]:
    idx = idx or indices(route)
    t = idx["tramos"][tramo_id]
    a = idx["nodos"][t["desde"]]
    b = idx["nodos"][t["hasta"]]
    g = geometria_tramo(route, t, idx)
    f = offset_m / g["l3d_m"] if g["l3d_m"] > 0 else 0.0
    return (
        a["e_m"] + (b["e_m"] - a["e_m"]) * f,
        a["n_m"] + (b["n_m"] - a["n_m"]) * f,
        a["el_m"] + (b["el_m"] - a["el_m"]) * f,
    )


def estacion_total_m(est: dict) -> float:
    return max(v[1] for v in est["tramos"].values())
