"""Normalización exchange/1 -> route-model/1 (Python puro)."""

from __future__ import annotations

import copy


class IdAsignadoColisiona(ValueError):
    pass


def a_route_model(
    exchange: dict,
    linea_id: str,
    dueno: str,
    anclas: dict | None = None,
    relojes: dict | None = None,
) -> tuple[dict, list[dict]]:
    """Devuelve (route_model, refs). `refs` = [{jej_id, tipo, valor}] de ref_herramienta (ToolElementRef).

    Los nodos con id null reciben f"{codigo}-N{indice+1:02d}" por orden de flujo.
    `anclas` se fusiona por id de nodo.
    """
    ex = copy.deepcopy(exchange)
    anclas = anclas or {}
    codigo = ex["linea"]["codigo"]
    existentes = {n["id"] for n in ex["nodos"] if n["id"] is not None}
    refs: list[dict] = []
    nodos = []
    for i, n in enumerate(ex["nodos"]):
        nid = n["id"]
        if nid is None:
            nid = f"{codigo}-N{i + 1:02d}"
            if nid in existentes:
                raise IdAsignadoColisiona(nid)
            existentes.add(nid)
        ref = n.pop("ref_herramienta", None)
        if ref:
            refs.append({"jej_id": nid, **ref})
        nuevo = {"id": nid, "tipo": n["tipo"], "e_m": n["e_m"], "n_m": n["n_m"], "el_m": n["el_m"]}
        if nid in anclas:
            nuevo["ancla"] = dict(anclas[nid])
        nodos.append(nuevo)

    def limpio(e: dict) -> dict:
        ref = e.pop("ref_herramienta", None)
        if ref:
            refs.append({"jej_id": e["id"], **ref})
        return e

    route = {
        "schema": "jej.route-model/1",
        "es_fixture": ex["es_fixture"],
        "linea": {"id": linea_id, "codigo": codigo, "dueno": dueno},
        "georeference_id": ex["georeference_id"],
        "nodos": nodos,
        "tramos": [limpio(t) for t in ex["tramos"]],
        "componentes": [limpio(c) for c in ex["componentes"]],
        "soportes": [limpio(s) for s in ex["soportes"]],
        "relojes": relojes if relojes is not None else ex["relojes"],
    }
    return route, refs
