"""Avance físico C3 (plan vs real). Python puro, sin Django ni I/O de red.

Definición (plan v2 §4.5 C3, C-19): avance = Σ peso·completado / Σ peso, con peso = longitud en m
declarada POR ELEMENTO con su fuente. Un elemento sin peso con fuente es NO_EVALUADO: no se
estima ni se completa con un valor por defecto. Cada tarea del cronograma CSV (`schedule-csv/1`)
se vincula a elementos por `jej_id` mediante `consulta_elementos`.

Reglas explícitas (decisiones de implementación; ver el informe):
- Tarea NO_EVALUADO si alguno de sus elementos no tiene peso con fuente, no existe en el route-model
  (huérfano), pertenece a otra tarea más, o si la consulta es inválida o vacía. El global se calcula
  solo con tareas evaluadas y se marca PARCIAL; no se rellena lo que falta.
- Curva programada: distribución LINEAL_DIAS entre `inicio_plan` y `fin_plan` (ambos inclusive).
  Es una suposición del cálculo, no un dato del proyecto: se exige declararla en cada llamada.
- Real: última declaración con fecha <= fecha de la curva. «Con evidencia» exige evidencia con fecha
  <= esa fecha y referencia no vacía; una declaración «completado» sin eso es
  «declarado, sin evidencia» y se informa aparte (ADR 0018, cuatro relojes con procedencia).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from datetime import date, timedelta

from jej_kernel import contratos

DISTRIBUCIONES = ("LINEAL_DIAS",)
COLECCIONES = {
    "tramo": "tramos",
    "nodo": "nodos",
    "componente": "componentes",
    "soporte": "soportes",
}
QUE_NO_DEMUESTRA = [
    "El avance físico es una razón de longitudes declaradas; no mide calidad, costo ni "
    "cumplimiento contractual.",
    "«Declarado, sin evidencia» no está respaldado por una evidencia con fecha: no se debe "
    "usar como prueba de ejecución.",
    "La curva programada supone distribución lineal por días dentro de cada tarea; no es el "
    "reparto real del cronograma.",
]
DECIMALES_PCT = 4


# --------------------------------------------------------------------------- lectura del CSV
def leer_cronograma_csv(texto: str) -> list[dict]:
    """Lee `schedule-csv/1` (delimitador `;`, decimal `.`, predecesoras separadas por `|`).

    Valida cada fila contra el esquema, fechas coherentes (fin >= inicio) e `id_externo` único.
    """
    esq = contratos.esquema("schedule-csv-1")["x-jej-csv"]
    texto = texto.removeprefix("﻿")
    lector = csv.reader(io.StringIO(texto), delimiter=esq["delimitador"])
    filas = [f for f in lector if f]
    if not filas or filas[0] != esq["encabezado"]:
        raise contratos.ContratoInvalido("schedule-csv-1", ["encabezado distinto del contrato"])
    out: list[dict] = []
    vistos: set[str] = set()
    for n, campos in enumerate(filas[1:], start=2):
        errs: list[str] = []
        if len(campos) != len(esq["encabezado"]):
            raise contratos.ContratoInvalido(
                "schedule-csv-1", [f"fila {n}: {len(campos)} columnas"]
            )
        fila: dict = dict(zip(esq["encabezado"], campos, strict=True))
        fila["predecesoras"] = [p for p in fila["predecesoras"].split("|") if p]
        try:
            fila["peso_valor"] = float(fila["peso_valor"])
        except ValueError:
            raise contratos.ContratoInvalido(
                "schedule-csv-1", [f"fila {n}: peso_valor no numérico"]
            ) from None
        if not math.isfinite(fila["peso_valor"]):
            errs.append("peso_valor no finito")
        errs += contratos.errores("schedule-csv-1", fila)
        try:
            ini, fin = date.fromisoformat(fila["inicio_plan"]), date.fromisoformat(fila["fin_plan"])
            if fin < ini:
                errs.append("fin_plan anterior a inicio_plan")
        except ValueError:
            errs.append("fecha inválida")
        if fila["id_externo"] in vistos:
            errs.append("id_externo duplicado")
        vistos.add(fila["id_externo"])
        if errs:
            raise contratos.ContratoInvalido("schedule-csv-1", [f"fila {n}: {e}" for e in errs])
        out.append(fila)
    return out


# --------------------------------------------------------------------------- consulta de elementos
def _digitos_finales(s: str) -> tuple[str, str]:
    i = len(s)
    while i > 0 and s[i - 1].isdigit():
        i -= 1
    return s[:i], s[i:]


def _expandir_rango(a: str, b: str) -> list[str] | None:
    pa, na = _digitos_finales(a)
    pb, nb = _digitos_finales(b)
    if not na or not nb or not (pb == "" or pa.endswith(pb)):
        return None
    ia, ib = int(na), int(nb)
    if ib < ia:
        return None
    return [f"{pa}{str(i).zfill(len(na))}" for i in range(ia, ib + 1)]


def expandir_consulta(consulta: str) -> tuple[list[tuple[str, str]], list[str]]:
    """«tramo:A01..A04,A07|soporte:X1» -> ([(tipo, id), ...], errores). Vacío -> ([], [])."""
    elementos: list[tuple[str, str]] = []
    errores: list[str] = []
    for cl in (c.strip() for c in consulta.split("|")):
        if not cl:
            continue
        tipo, sep, resto = cl.partition(":")
        if not sep or tipo not in COLECCIONES:
            errores.append(f"cláusula inválida «{cl}»")
            continue
        for item in (i.strip() for i in resto.split(",")):
            if not item:
                continue
            if ".." in item:
                a, _, b = item.partition("..")
                ids = _expandir_rango(a, b)
                if ids is None:
                    errores.append(f"rango inválido «{item}»")
                    continue
                elementos += [(tipo, i) for i in ids]
            else:
                elementos.append((tipo, item))
    return elementos, errores


# --------------------------------------------------------------------------- utilidades
def _fecha(s) -> date | None:
    try:
        return date.fromisoformat(s) if isinstance(s, str) else None
    except ValueError:
        return None


def _pct(x: float) -> float:
    return round(100.0 * x, DECIMALES_PCT)


def _peso_valido(p) -> tuple[float | None, str]:
    """(valor_m, motivo) — motivo vacío si el peso es válido y tiene fuente."""
    if not isinstance(p, dict):
        return None, "PESO_SIN_DECLARAR"
    fuente = p.get("fuente")
    if not isinstance(fuente, str) or not fuente.strip():
        return None, "PESO_SIN_FUENTE"
    if p.get("unidad") != "m":
        return None, "PESO_UNIDAD_NO_M"
    v = p.get("valor")
    if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v) or v <= 0:
        return None, "PESO_NO_POSITIVO"
    return float(v), ""


def _alerta(codigo: str, severidad: str, ref: str, detalle: str) -> dict:
    return {"codigo": codigo, "severidad": severidad, "ref": ref, "detalle": detalle}


def _estado_a_fecha(decls: list[dict], d: date) -> tuple[float, str]:
    """(completado, estado_evidencia) con la última declaración válida de fecha <= d."""
    ultima = None
    for dec in decls:  # ya ordenadas por (fecha, orden de entrada)
        if dec["_fecha"] <= d:
            ultima = dec
    if ultima is None:
        return 0.0, "SIN_DECLARACION"
    c = ultima["completado"]
    if c <= 0:
        return 0.0, "SIN_AVANCE"
    ev = ultima.get("evidencia")
    fe = _fecha(ev.get("fecha")) if isinstance(ev, dict) else None
    ref = ev.get("ref") if isinstance(ev, dict) else None
    if fe is not None and fe <= d and isinstance(ref, str) and ref.strip():
        return c, "CON_EVIDENCIA"
    return c, "DECLARADO_SIN_EVIDENCIA"


def _frac_programada(t: dict, d: date) -> float:
    ini, fin = date.fromisoformat(t["inicio_plan"]), date.fromisoformat(t["fin_plan"])
    if d < ini:
        return 0.0
    if d >= fin:
        return 1.0
    return ((d - ini).days + 1) / ((fin - ini).days + 1)


def fechas_semanales(inicio: str, fin: str, dia_semana: int) -> list[str]:
    """Fechas de corte semanales entre inicio y fin (inclusive). `dia_semana`: 0=lunes..6=domingo.

    El día de corte es parámetro del proyecto: no hay valor por defecto.
    """
    if not isinstance(dia_semana, int) or isinstance(dia_semana, bool) or not 0 <= dia_semana <= 6:
        raise ValueError("dia_semana debe ser entero 0..6")
    d, f = date.fromisoformat(inicio), date.fromisoformat(fin)
    d += timedelta(days=(dia_semana - d.weekday()) % 7)
    out = []
    while d <= f:
        out.append(d.isoformat())
        d += timedelta(days=7)
    return out


# --------------------------------------------------------------------------- cálculo
def calcular_avance(
    *,
    tareas: list[dict],
    route: dict,
    pesos: dict[str, dict],
    declaraciones: list[dict],
    fecha_corte: str,
    fechas_curva: list[str],
    distribucion: str,
    fuente_avance: str,
    es_fixture: bool,
) -> dict:
    """Calcula el avance C3 a `fecha_corte` y la curva en `fechas_curva`.

    - `tareas`: filas de `leer_cronograma_csv`.
    - `pesos`: {jej_id: {"valor": m, "unidad": "m", "fuente": str}}.
    - `declaraciones`: [{"id", "completado" (0..1), "fecha_declaracion" (YYYY-MM-DD),
      "evidencia": {"fecha", "ref"} | None}].
    """
    if distribucion not in DISTRIBUCIONES:
        raise ValueError(f"distribucion no soportada: {distribucion!r} (válidas: {DISTRIBUCIONES})")
    corte = _fecha(fecha_corte)
    if corte is None:
        raise ValueError("fecha_corte inválida")
    curva_f = sorted({date.fromisoformat(f) for f in fechas_curva})
    if not isinstance(fuente_avance, str) or not fuente_avance.strip():
        raise ValueError("fuente_avance obligatoria")

    alertas: list[dict] = []
    ids_route = {e["id"]: tipo for tipo, col in COLECCIONES.items() for e in route.get(col, [])}

    # declaraciones válidas por elemento, ordenadas por (fecha, orden de entrada)
    decls: dict[str, list[dict]] = {}
    for n, dec in enumerate(declaraciones):
        c, f = dec.get("completado"), _fecha(dec.get("fecha_declaracion"))
        ref = str(dec.get("id"))
        if (
            isinstance(c, bool)
            or not isinstance(c, int | float)
            or not math.isfinite(c)
            or not 0 <= c <= 1
        ):
            alertas.append(
                _alerta("DECLARACION_INVALIDA", "ERROR", ref, "completado fuera de 0..1")
            )
            continue
        if f is None:
            alertas.append(
                _alerta(
                    "DECLARACION_SIN_FECHA", "ERROR", ref, "sin fecha_declaracion; no se cuenta"
                )
            )
            continue
        decls.setdefault(ref, []).append(
            {"completado": float(c), "evidencia": dec.get("evidencia"), "_fecha": f, "_n": n}
        )
    for lista in decls.values():
        lista.sort(key=lambda x: (x["_fecha"], x["_n"]))
    for ref in sorted(set(decls) - set(ids_route)):
        alertas.append(
            _alerta("AVANCE_HUERFANO", "ERROR", ref, "declaración sobre un elemento que no existe")
        )

    # resolución de cada tarea
    resueltas: dict[str, dict] = {}
    por_elemento: dict[str, list[str]] = {}
    for t in sorted(tareas, key=lambda x: x["id_externo"]):
        elems, errs = expandir_consulta(t["consulta_elementos"])
        ids = sorted({i for _, i in elems})
        motivos: list[str] = []
        if errs:
            motivos.append("CONSULTA_INVALIDA")
            for e in errs:
                alertas.append(_alerta("CONSULTA_INVALIDA", "ERROR", t["id_externo"], e))
        if not ids and not errs:
            motivos.append("TAREA_SIN_ELEMENTOS")
            alertas.append(
                _alerta(
                    "TAREA_SIN_ELEMENTOS",
                    "ERROR",
                    t["id_externo"],
                    "la consulta no resuelve elementos",
                )
            )
        for tipo, i in sorted(set(elems)):
            if i not in ids_route:
                motivos.append("ELEMENTO_HUERFANO")
                alertas.append(
                    _alerta(
                        "ELEMENTO_HUERFANO",
                        "ERROR",
                        i,
                        f"tarea {t['id_externo']}: no existe en el route-model",
                    )
                )
            elif ids_route[i] != tipo:
                motivos.append("ELEMENTO_TIPO_DISTINTO")
                alertas.append(
                    _alerta(
                        "ELEMENTO_TIPO_DISTINTO",
                        "ERROR",
                        i,
                        f"tarea {t['id_externo']}: es {ids_route[i]}, no {tipo}",
                    )
                )
        for i in ids:
            por_elemento.setdefault(i, []).append(t["id_externo"])
        resueltas[t["id_externo"]] = {"tarea": t, "ids": ids, "motivos": motivos}

    for i, ts in sorted(por_elemento.items()):
        if len(ts) > 1:
            alertas.append(
                _alerta("ELEMENTO_EN_VARIAS_TAREAS", "ERROR", i, "tareas: " + ", ".join(sorted(ts)))
            )
            for tid in ts:
                resueltas[tid]["motivos"].append("ELEMENTO_EN_VARIAS_TAREAS")

    for i in sorted(set(ids_route) - set(por_elemento)):
        alertas.append(_alerta("ELEMENTO_SIN_TAREA", "AVISO", i, "no está en ninguna tarea"))

    # pesos
    pesos_ok: dict[str, tuple[float, str]] = {}
    for tid, r in resueltas.items():
        for i in r["ids"]:
            if i not in ids_route:
                continue
            v, mot = _peso_valido(pesos.get(i))
            if v is None:
                r["motivos"].append(mot)
                alertas.append(_alerta(mot, "ERROR", i, f"tarea {tid}: sin peso en m con fuente"))
            else:
                pesos_ok[i] = (v, pesos[i]["fuente"].strip())

    # discrepancia con el peso agregado de la tarea (solo informativa, sin umbral)
    for tid, r in resueltas.items():
        t = r["tarea"]
        if not r["motivos"] and t["peso_unidad"] == "m":
            suma = sum(pesos_ok[i][0] for i in r["ids"])
            if round(suma, 6) != round(t["peso_valor"], 6):
                alertas.append(
                    _alerta(
                        "PESO_TAREA_DISCREPA",
                        "AVISO",
                        tid,
                        f"suma de elementos {suma:g} m; CSV {t['peso_valor']:g} m",
                    )
                )
        elif not r["motivos"]:
            alertas.append(
                _alerta(
                    "PESO_TAREA_NO_EN_M",
                    "AVISO",
                    tid,
                    f"el CSV declara el peso en {t['peso_unidad']}; se usa el de cada elemento",
                )
            )

    evaluadas = [tid for tid, r in resueltas.items() if not r["motivos"]]

    def agregado(d: date, tids: list[str]) -> dict:
        w = prog = decl = evid = 0.0
        for tid in tids:
            r = resueltas[tid]
            f = _frac_programada(r["tarea"], d)
            for i in r["ids"]:
                wi = pesos_ok[i][0]
                c, est = _estado_a_fecha(decls.get(i, []), d)
                w += wi
                prog += wi * f
                decl += wi * c
                if est == "CON_EVIDENCIA":
                    evid += wi * c
        if w == 0:
            return {
                "peso_m": 0.0,
                "programado_pct": None,
                "real_declarado_pct": None,
                "real_con_evidencia_pct": None,
                "desviacion_pts": None,
            }
        return {
            "peso_m": round(w, 6),
            "programado_pct": _pct(prog / w),
            "real_declarado_pct": _pct(decl / w),
            "real_con_evidencia_pct": _pct(evid / w),
            "desviacion_pts": round(_pct(decl / w) - _pct(prog / w), DECIMALES_PCT),
        }

    # detalle por tarea
    out_tareas = []
    for tid, r in resueltas.items():
        t = r["tarea"]
        base = {
            "id_externo": tid,
            "wbs": t["wbs"],
            "nombre": t["nombre"],
            "inicio_plan": t["inicio_plan"],
            "fin_plan": t["fin_plan"],
            "estado": "EVALUADO" if tid in evaluadas else "NO_EVALUADO",
            "motivos": sorted(set(r["motivos"])),
        }
        if tid in evaluadas:
            agg = agregado(corte, [tid])
            elems = []
            for i in r["ids"]:
                c, est = _estado_a_fecha(decls.get(i, []), corte)
                if est == "DECLARADO_SIN_EVIDENCIA":
                    alertas.append(
                        _alerta(
                            "DECLARADO_SIN_EVIDENCIA",
                            "AVISO",
                            i,
                            f"tarea {tid}: completado {c:g} sin evidencia con fecha",
                        )
                    )
                elems.append(
                    {
                        "id": i,
                        "peso_m": pesos_ok[i][0],
                        "fuente_peso": pesos_ok[i][1],
                        "completado": c,
                        "estado_evidencia": est,
                    }
                )
            retraso = 0
            if agg["real_declarado_pct"] < 100.0 and date.fromisoformat(t["fin_plan"]) < corte:
                retraso = (corte - date.fromisoformat(t["fin_plan"])).days
            base |= agg | {"retraso_dias": retraso, "elementos": elems}
        out_tareas.append(base)

    fechas_ev = sorted(
        d["_fecha"] for ds in decls.values() for d in ds if d["_fecha"] <= corte and ds
    )
    ult = fechas_ev[-1] if fechas_ev else None
    no_eval = [tid for tid in resueltas if tid not in evaluadas]
    estado = "NO_EVALUADO" if not evaluadas else ("PARCIAL" if no_eval else "COMPLETO")
    global_corte = agregado(corte, evaluadas) if evaluadas else None
    curva = (
        [{"fecha": d.isoformat()} | agregado(d, evaluadas) for d in curva_f] if evaluadas else []
    )

    alertas.sort(key=lambda a: (a["codigo"], a["ref"], a["detalle"]))
    return {
        "schema": "jej.avance_c3/1",
        "es_fixture": es_fixture,
        "fecha_corte": fecha_corte,
        "distribucion_programada": distribucion,
        "estado": estado,
        "global": global_corte,
        "tareas_no_evaluadas": sorted(no_eval),
        "tareas": out_tareas,
        "curva": curva,
        "alertas": alertas,
        "relojes": {
            "diseno": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
            "captura": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
            "planificacion": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
            "ejecucion": {
                "valor": f"{ult.isoformat()}T00:00:00Z" if ult else None,
                "procedencia": ("FIXTURE" if es_fixture else "DECLARADA") if ult else "NO_APLICA",
                "fuente": fuente_avance if ult else "",
            },
        },
        "que_no_demuestra": QUE_NO_DEMUESTRA,
    }


def hash_resultado(resultado: dict) -> str:
    """SHA-256 de la forma canónica (claves ordenadas, sin NaN/Inf) del resultado."""
    txt = json.dumps(
        resultado, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()
