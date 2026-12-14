"""Perfil longitudinal derivado del route-model (Python puro, `jej.profile-view/1`, ADR 0036).

Estación = longitud 3D acumulada desde el TIE_IN (`ruta.estaciones`). Pendiente = 100*dEL/L_h (%).
Envolvente exterior en la vertical del eje: EL_eje ± (od_mm/2000)/cos θ, con cos θ = L_h/L_3d.
Un tramo vertical (L_h < 1e-6 m, igual que `ruta.geometria_tramo`) no tiene pendiente ni envolvente calculable.
Cadena rota -> PerfilError y ningún resultado parcial. El terreno no existe aún: terreno=None, motivo SIN_DATOS.
"""

from __future__ import annotations

import json

from . import canonico, ruta

QUE_NO_DEMUESTRA = [
    "Es un perfil derivado del trazado: no incluye terreno ni recubrimiento.",
    "La envolvente es el contorno exterior en la vertical del eje; no es holgura ni cruce con otras instalaciones.",
    "BORRADOR: no es un plano ni una lámina oficial.",
]


class PerfilError(ValueError):
    """El perfil no se puede calcular; `codigo` es CADENA_ROTA o ROUTE_INVALIDO."""

    def __init__(self, codigo: str, detalle: str = ""):
        super().__init__(f"{codigo}: {detalle}" if detalle else codigo)
        self.codigo = codigo


def calcular(route: dict) -> dict:
    if ruta.validar_semantica(route):
        raise PerfilError("ROUTE_INVALIDO", "referencias o IDs inconsistentes")
    orden, completo = ruta.cadena(route)
    if not completo:
        raise PerfilError("CADENA_ROTA", "el trazado no forma una cadena completa TIE_IN a TIE_OUT")
    est = ruta.estaciones(route)
    idx = ruta.indices(route)

    nodos = [_nodo(idx["nodos"][orden[0]["desde"]], est["nodos"])]
    nodos += [_nodo(idx["nodos"][t["hasta"]], est["nodos"]) for t in orden]
    tramos, envolvente = [], []
    for t in orden:
        g = ruta.geometria_tramo(route, t, idx)
        e0, e1, _ = est["tramos"][t["id"]]
        a, b = idx["nodos"][t["desde"]], idx["nodos"][t["hasta"]]
        tramos.append(
            {
                "id": t["id"], "desde": t["desde"], "hasta": t["hasta"],
                "estacion_desde_m": e0, "estacion_hasta_m": e1,
                "el_desde_m": a["el_m"], "el_hasta_m": b["el_m"],
                "pendiente_pct": g["pend_pct"],
                "od_mm": t["od_mm"], "sdr": t["sdr"], "material": t["material"],
            }
        )  # fmt: skip
        env = {"tramo": t["id"], "estacion_desde_m": e0, "estacion_hasta_m": e1}
        if g["pend_pct"] is None:
            env |= {"estado": "TRAMO_VERTICAL"}
            env |= dict.fromkeys(
                ("el_sup_desde_m", "el_sup_hasta_m", "el_inf_desde_m", "el_inf_hasta_m")
            )
        else:
            d = (t["od_mm"] / 2000.0) * g["l3d_m"] / g["l_h_m"]
            env |= {
                "estado": "CALCULADA",
                "el_sup_desde_m": a["el_m"] + d, "el_sup_hasta_m": b["el_m"] + d,
                "el_inf_desde_m": a["el_m"] - d, "el_inf_hasta_m": b["el_m"] - d,
            }  # fmt: skip
        envolvente.append(env)

    componentes = []
    for c in route["componentes"]:
        componentes.append(
            {
                "id": c["id"], "tipo": c["tipo"], "tramo": c["tramo"],
                "estacion_m": ruta.estacion_elemento(route, c, est),
                "el_m": ruta.posicion(route, c["tramo"], c["offset_m"], idx)[2],
                "od_mm": c["od_mm"], "tag": c["tag"],
            }
        )  # fmt: skip
    soportes = []
    for s in route["soportes"]:
        soportes.append(
            {
                "id": s["id"], "tipo": s["tipo"], "tramo": s["tramo"],
                "estacion_m": ruta.estacion_elemento(route, s, est),
                "el_m": ruta.posicion(route, s["tramo"], s["offset_m"], idx)[2],
            }
        )  # fmt: skip
    componentes.sort(key=lambda x: (x["estacion_m"], x["id"]))
    soportes.sort(key=lambda x: (x["estacion_m"], x["id"]))

    return {
        "schema": "jej.profile-view/1",
        "es_fixture": route["es_fixture"],
        "linea": {"id": route["linea"]["id"], "codigo": route["linea"]["codigo"]},
        "route_sha256": canonico.sha256_route(route),
        "georeference_id": route["georeference_id"],
        "nodos": nodos,
        "tramos": tramos,
        "envolvente": envolvente,
        "componentes": componentes,
        "soportes": soportes,
        "terreno": None,
        "terreno_motivo": "SIN_DATOS",
        "relojes": route["relojes"],
        "que_no_demuestra": list(QUE_NO_DEMUESTRA),
    }


def _nodo(n: dict, est_nodos: dict) -> dict:
    return {
        "id": n["id"], "tipo": n["tipo"], "estacion_m": est_nodos[n["id"]],
        "e_m": n["e_m"], "n_m": n["n_m"], "el_m": n["el_m"],
    }  # fmt: skip


def serializar(perfil: dict) -> str:
    """JSON determinista (claves ordenadas, UTF-8, salto final) cuyo SHA-256 identifica el perfil."""
    return json.dumps(perfil, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
