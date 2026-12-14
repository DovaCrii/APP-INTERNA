"""Comparación C1 (diseño vs diseño) entre dos route-model. Python puro. Salida: comparison/1.

Algoritmo (ficha §4.5): se empareja por `id`.
- Desplazamiento (mm): nodo |dP|; tramo max(|d desde|, |d hasta|); componente/soporte |dP| con la
  geometría de SU versión (posición = A + (B-A)*offset/L3d).
- Categoría: solo en A -> QUITADO; solo en B -> AGREGADO; desplazamiento > tol -> DESPLAZADO;
  si no, atributos distintos -> MODIFICADO; si no, SIN_CAMBIO.
"""

from __future__ import annotations

import copy
import math

from jej_kernel import canonico, ruta
from jej_kernel import vinculo as _vinculo

CLASES = {"nodos": "NODO", "tramos": "TRAMO", "componentes": "COMPONENTE", "soportes": "SOPORTE"}
ATRIBUTOS = {
    "nodos": ["tipo", "ancla"],
    "tramos": ["desde", "hasta", "od_mm", "sdr", "material", "spec_ref"],
    "componentes": ["tipo", "catalog_item", "od_mm", "tag"],
    "soportes": ["tipo", "catalog_item"],
}
QUE_NO_DEMUESTRA = [
    "C1 compara dos versiones de diseño entre sí; no dice nada sobre lo construido "
    "ni sobre la exactitud del levantamiento."
]


def _dist_mm(p, q) -> float:
    return 1000.0 * math.sqrt(sum((a - b) ** 2 for a, b in zip(p, q, strict=True)))


def _pos_nodo(n):
    return (n["e_m"], n["n_m"], n["el_m"])


def _desplazamiento_mm(
    col: str, ea: dict, eb: dict, ra: dict, rb: dict, ia: dict, ib: dict
) -> float:
    """ia/ib son los índices precalculados de ra/rb (evita O(n^2))."""
    if col == "nodos":
        return _dist_mm(_pos_nodo(ea), _pos_nodo(eb))
    if col == "tramos":
        d1 = _dist_mm(_pos_nodo(ia["nodos"][ea["desde"]]), _pos_nodo(ib["nodos"][eb["desde"]]))
        d2 = _dist_mm(_pos_nodo(ia["nodos"][ea["hasta"]]), _pos_nodo(ib["nodos"][eb["hasta"]]))
        return max(d1, d2)
    pa = ruta.posicion(ra, ea["tramo"], ea["offset_m"], ia)
    pb = ruta.posicion(rb, eb["tramo"], eb["offset_m"], ib)
    return _dist_mm(pa, pb)


def comparar_c1(
    route_a: dict,
    route_b: dict,
    tol_pos_mm: float,
    fuente_tol: str,
    etiqueta_a: str = "A",
    etiqueta_b: str = "B",
) -> dict:
    resultados = []
    idx_a, idx_b = ruta.indices(route_a), ruta.indices(route_b)
    for col, clase in CLASES.items():
        a = {e["id"]: e for e in route_a[col]}
        b = {e["id"]: e for e in route_b[col]}
        for id_ in sorted(set(a) | set(b)):
            if id_ not in b:
                resultados.append(_fila(id_, clase, "QUITADO", None, []))
            elif id_ not in a:
                resultados.append(_fila(id_, clase, "AGREGADO", None, []))
            else:
                desp = _desplazamiento_mm(col, a[id_], b[id_], route_a, route_b, idx_a, idx_b)
                cambios = [k for k in ATRIBUTOS[col] if a[id_].get(k) != b[id_].get(k)]
                if desp > tol_pos_mm:
                    cat = "DESPLAZADO"
                elif cambios:
                    cat = "MODIFICADO"
                else:
                    cat = "SIN_CAMBIO"
                resultados.append(_fila(id_, clase, cat, desp, cambios))
    resultados.sort(key=lambda r: r["elemento_id"])
    resumen = {k: 0 for k in ("agregado", "quitado", "desplazado", "modificado", "sin_cambio")}
    for r in resultados:
        resumen[r["categoria"].lower()] += 1
    return {
        "schema": "jej.comparison/1",
        "tipo": "C1",
        "entradas": {
            "a": {"etiqueta": etiqueta_a, "route_sha256": canonico.sha256_route(route_a)},
            "b": {"etiqueta": etiqueta_b, "route_sha256": canonico.sha256_route(route_b)},
        },
        "tolerancias": {
            "c1_tol_pos_mm": {"valor": tol_pos_mm, "unidad": "mm", "fuente": fuente_tol}
        },
        "resultados": resultados,
        "resumen": resumen,
        "que_no_demuestra": list(QUE_NO_DEMUESTRA),
        "relojes": route_b["relojes"],
    }


def _fila(id_, clase, categoria, desp, cambios):
    return {
        "elemento_id": id_,
        "clase_elemento": clase,
        "categoria": categoria,
        "desplazamiento_mm": desp,
        "cambios_atributos": cambios,
    }


MOTIVO_MARCOS_DISTINTOS = "marcos distintos"


def guardia_marcos(georef_a: str, georef_b: str, vinculos: list[dict] | None = None) -> dict:
    """Guardia de marcos (ADR 0032, R4) para C1 y C2: mismo `georeference_id`, o un vínculo CONFIRMADO entre ambos.
    Devuelve {comparable, via, motivo, vinculo}. Sin ninguna de las dos, NO_EVALUADO «marcos distintos»."""
    if georef_a == georef_b:
        return {"comparable": True, "via": "MISMO_MARCO", "motivo": "", "vinculo": None}
    for v in vinculos or []:
        if v.get("estado") == "CONFIRMADO" and {v["marco_origen_id"], v["marco_destino_id"]} == {
            georef_a,
            georef_b,
        }:
            return {"comparable": True, "via": "VINCULO", "motivo": "", "vinculo": v}
    return {"comparable": False, "via": None, "motivo": MOTIVO_MARCOS_DISTINTOS, "vinculo": None}


def _route_en_marco_de_a(route_b: dict, georef_a: str, v: dict) -> dict:
    """Lleva los nodos de B al marco de A con el vínculo (en su sentido o invertido)."""
    par = (
        v["parametros"] if v["marco_destino_id"] == georef_a else _vinculo.invertir(v["parametros"])
    )
    out = copy.deepcopy(route_b)
    for n in out["nodos"]:
        n["e_m"], n["n_m"], n["el_m"] = _vinculo.aplicar(par, (n["e_m"], n["n_m"], n["el_m"]))
    return out


def comparar_c1_con_marcos(
    route_a: dict, route_b: dict, georef_a: str, georef_b: str, tol_pos_mm: float, fuente_tol: str,
    etiqueta_a: str = "A", etiqueta_b: str = "B", vinculos: list[dict] | None = None,
) -> dict:  # fmt: skip
    """C1 con guardia de marcos. Mismo marco: resultado IDÉNTICO a `comparar_c1` (sin campos nuevos).
    Con vínculo: B se lleva al marco de A y las entradas registran su `georeference_id`. Si no: NO_EVALUADO."""
    g = guardia_marcos(georef_a, georef_b, vinculos)
    if not g["comparable"]:
        return {
            "estado": "NO_EVALUADO",
            "motivo": g["motivo"],
            "entradas": {
                "a": {"etiqueta": etiqueta_a, "georeference_id": georef_a},
                "b": {"etiqueta": etiqueta_b, "georeference_id": georef_b},
            },
            "que_no_demuestra": [
                "Comparación no disponible: los levantamientos están en marcos distintos"
            ],
        }
    if g["via"] == "MISMO_MARCO":
        return comparar_c1(route_a, route_b, tol_pos_mm, fuente_tol, etiqueta_a, etiqueta_b)
    c = comparar_c1(route_a, _route_en_marco_de_a(route_b, georef_a, g["vinculo"]), tol_pos_mm, fuente_tol,
                    etiqueta_a, etiqueta_b)  # fmt: skip
    c["entradas"]["a"]["georeference_id"] = georef_a
    c["entradas"]["b"]["georeference_id"] = georef_b
    c["entradas"]["b"]["route_sha256"] = canonico.sha256_route(
        route_b
    )  # la huella es la de B original
    c["que_no_demuestra"].append(
        f"B se llevó al marco de A con el vínculo {g['vinculo']['id']} (similitud 2D + Δh): no es una "
        "transformación geodésica rigurosa"
    )
    return c
