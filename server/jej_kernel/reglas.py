"""Reglas QA del trazado (versión jej.reglas/1): R-PEND, R-COTA, R-VANO, R-CONT.

Comparaciones en float64 con margen 1e-9 a favor de OK. Resultados ordenados por (regla, elemento_id).
Parámetros: el dict `parametros` de project-parameters/1 (sin valores por defecto en código).

Decisiones de implementación no fijadas por la ficha (se informan en el informe del encargo):
 - CADENA_ROTA se asigna a los tramos fuera del camino principal desde el único TIE_IN
   (o a todos los tramos si no hay exactamente un TIE_IN/TIE_OUT).
 - NODO_HUERFANO: nodo que ningún tramo referencia.
"""

from __future__ import annotations

from jej_kernel import canonico, ruta

EPS = 1e-9
REGLAS_VERSION = "jej.reglas/2"
ORDEN_CODIGOS = [
    "ID_DUPLICADO",
    "REFERENCIA_INEXISTENTE",
    "CADENA_ROTA",
    "NODO_HUERFANO",
    "TRAMO_LARGO_CERO",
    "DN_SIN_REDUCCION",
    "COMPONENTE_FUERA_DE_TRAMO",
    "DN_COMPONENTE_DISTINTO",
]


class ParametrosInconsistentes(ValueError):
    """pend_min_pct > pend_max_pct u otra inconsistencia semántica."""


def _v(parametros: dict, clave: str) -> float:
    return float(parametros[clave]["valor"])


def verificar_parametros(parametros: dict) -> None:
    if _v(parametros, "pend_min_pct") > _v(parametros, "pend_max_pct"):
        raise ParametrosInconsistentes("PARAMETROS_INCONSISTENTES: pend_min_pct > pend_max_pct")


def _res(regla, elem, veredicto, valor, unidad, limite, codigo=None):
    return {
        "regla": regla,
        "elemento_id": elem,
        "veredicto": veredicto,
        "valor": valor,
        "unidad": unidad,
        "limite": limite,
        "codigo": codigo,
    }


def r_pend(route: dict, parametros: dict) -> list[dict]:
    pmin = _v(parametros, "pend_min_pct")
    pmax = _v(parametros, "pend_max_pct")
    idx = ruta.indices(route)
    out = []
    for t in route["tramos"]:
        g = ruta.geometria_tramo(route, t, idx)
        if g is None:
            out.append(
                _res("R-PEND", t["id"], "NO_EVALUADO", None, "pct", None, "REFERENCIA_INEXISTENTE")
            )
            continue
        if g["pend_pct"] is None:
            out.append(_res("R-PEND", t["id"], "NO_EVALUADO", None, "pct", None, "TRAMO_VERTICAL"))
            continue
        p = g["pend_pct"]
        if p < pmin - EPS:
            out.append(_res("R-PEND", t["id"], "FALLA", p, "pct", pmin))
        elif p > pmax + EPS:
            out.append(_res("R-PEND", t["id"], "FALLA", p, "pct", pmax))
        else:
            out.append(_res("R-PEND", t["id"], "OK", p, "pct", None))
    return out


def r_cota(route: dict, parametros: dict) -> list[dict]:
    tol_pos = _v(parametros, "cota_tol_pos_mm")
    tol_el = _v(parametros, "cota_tol_el_mm")
    out = []
    for n in route["nodos"]:
        a = n.get("ancla")
        if not a:
            continue
        dh = 1000.0 * ((n["e_m"] - a["e_m"]) ** 2 + (n["n_m"] - a["n_m"]) ** 2) ** 0.5
        de = 1000.0 * abs(n["el_m"] - a["el_m"])
        for sufijo, valor, lim in (("POS", dh, tol_pos), ("EL", de, tol_el)):
            ok = valor <= lim + EPS
            out.append(
                _res(
                    "R-COTA",
                    f"{n['id']}#{sufijo}",
                    "OK" if ok else "FALLA",
                    valor,
                    "mm",
                    None if ok else lim,
                )
            )
    return out


def r_vano(route: dict, parametros: dict) -> list[dict]:
    vmax = _v(parametros, "vano_max_m")
    est = ruta.estaciones(route)
    if est is None:
        return [_res("R-VANO", "VANO:*", "NO_EVALUADO", None, "m", None, "CADENA_ROTA")]
    apoyos = []
    for n in route["nodos"]:
        if n["tipo"] in ("TIE_IN", "TIE_OUT", "PUNTO_FIJO"):
            apoyos.append((est["nodos"][n["id"]], 0, n["id"]))
    for s in route["soportes"]:
        if s["tramo"] not in est["tramos"]:
            continue  # referencia inexistente: se reporta en R-CONT
        apoyos.append((ruta.estacion_elemento(route, s, est), 1, s["id"]))
    apoyos.sort()
    out = []
    for (e0, _, a), (e1, _, b) in zip(apoyos, apoyos[1:], strict=False):
        vano = e1 - e0
        ok = vano <= vmax + EPS
        out.append(
            _res(
                "R-VANO", f"VANO:{a}->{b}", "OK" if ok else "FALLA", vano, "m", None if ok else vmax
            )
        )
    return out


def r_cont(route: dict, parametros: dict) -> list[dict]:
    largo_min = _v(parametros, "cont_largo_min_m")
    hallazgos: dict[str, list[str]] = {}

    def marcar(elem: str, codigo: str) -> None:
        hallazgos.setdefault(elem, []).append(codigo)

    for h in ruta.validar_semantica(route):
        marcar(h["elemento_id"], h["codigo"])
    idx = ruta.indices(route)
    orden, completo = ruta.cadena(route)
    if not completo:
        ties_in = [n for n in route["nodos"] if n["tipo"] == "TIE_IN"]
        ties_out = [n for n in route["nodos"] if n["tipo"] == "TIE_OUT"]
        if len(ties_in) != 1 or len(ties_out) != 1:
            # Sin exactamente un TIE_IN y un TIE_OUT: se marcan los nodos TIE_* (o el primero por id).
            marcados = [n["id"] for n in route["nodos"] if n["tipo"] in ("TIE_IN", "TIE_OUT")]
            for nid in marcados or [min(n["id"] for n in route["nodos"])]:
                marcar(nid, "CADENA_ROTA")
        else:
            en_cadena = {t["id"] for t in orden}
            fuera = [t for t in route["tramos"] if t["id"] not in en_cadena]
            ultimo = orden[-1]["hasta"] if orden else ties_in[0]["id"]
            if fuera:
                # Camino cortado: solo los tramos fuera del camino y el último nodo alcanzado.
                for t in fuera:
                    marcar(t["id"], "CADENA_ROTA")
                marcar(ultimo, "CADENA_ROTA")
            elif ultimo != ties_out[0]["id"]:
                # Cubre todos los tramos pero termina en un nodo que no es el TIE_OUT.
                marcar(ultimo, "CADENA_ROTA")
    referenciados = {t["desde"] for t in route["tramos"]} | {t["hasta"] for t in route["tramos"]}
    for n in route["nodos"]:
        if n["id"] not in referenciados:
            marcar(n["id"], "NODO_HUERFANO")
    for t in route["tramos"]:
        g = ruta.geometria_tramo(route, t, idx)
        if g is not None and g["l3d_m"] < largo_min - EPS:
            marcar(t["id"], "TRAMO_LARGO_CERO")
    # DN sin reducción entre tramos consecutivos (orden de flujo)
    for t0, t1 in zip(orden, orden[1:], strict=False):
        if t0["od_mm"] != t1["od_mm"] or t0["sdr"] != t1["sdr"]:
            tiene = any(
                c["tipo"] == "REDUCCION" and c["tramo"] == t1["id"] and abs(c["offset_m"]) <= EPS
                for c in route["componentes"]
            )
            if not tiene:
                marcar(t0["hasta"], "DN_SIN_REDUCCION")
    for col in ("componentes", "soportes"):
        for e in route[col]:
            t = idx["tramos"].get(e["tramo"])
            if t is None:
                continue
            g = ruta.geometria_tramo(route, t, idx)
            if g is not None and e["offset_m"] > g["l3d_m"] + EPS:
                marcar(e["id"], "COMPONENTE_FUERA_DE_TRAMO")
            if col == "componentes" and e["od_mm"] != t["od_mm"]:
                marcar(e["id"], "DN_COMPONENTE_DISTINTO")
    out = []
    for col in ("nodos", "tramos", "componentes", "soportes"):
        for e in route[col]:
            codigos = hallazgos.get(e["id"], [])
            if codigos:
                primero = min(codigos, key=ORDEN_CODIGOS.index)
                out.append(_res("R-CONT", e["id"], "FALLA", None, "NA", None, primero))
            else:
                out.append(_res("R-CONT", e["id"], "OK", None, "NA", None))
    return out


def evaluar(route: dict, parametros: dict, parametros_ref: dict) -> dict:
    """Devuelve un qa_informe (changeset-1) ordenado por (regla, elemento_id)."""
    verificar_parametros(parametros)
    resultados = (
        r_pend(route, parametros)
        + r_cota(route, parametros)
        + r_vano(route, parametros)
        + r_cont(route, parametros)
    )
    resultados.sort(key=lambda r: (r["regla"], r["elemento_id"]))
    resumen = {"ok": 0, "falla": 0, "no_evaluado": 0}
    for r in resultados:
        resumen[{"OK": "ok", "FALLA": "falla", "NO_EVALUADO": "no_evaluado"}[r["veredicto"]]] += 1
    return {
        "reglas_version": REGLAS_VERSION,
        "route_sha256": canonico.sha256_route(route),  # ata el informe al modelo evaluado
        "parametros_ref": parametros_ref,
        "resultados": resultados,
        "resumen": resumen,
        # jej.reglas/2: un NO_EVALUADO (p. ej. cadena rota o tramo vertical) también bloquea publicar.
        "publicable": resumen["falla"] == 0 and resumen["no_evaluado"] == 0,
    }
