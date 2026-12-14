"""Avance físico C3 (plan vs real) con corte emitido. Python puro, sin Django.

Diseño (ficha de seguimiento C4D, D-5, D-6, D-7, D-11; ADR 0018):
- Peso de la tarea = `peso_valor` del CSV (en m, con fuente). Avance dentro de la tarea = longitud 3D de
  eje de los tramos completados / longitud vinculada, derivada de la DesignVersion (route-model).
  Se informan peso declarado y longitud derivada sin juicio entre ellos.
- Global = Σ peso·avance de tarea / Σ peso, solo con tareas evaluadas; si falta alguna, estado PARCIAL.
- Programado: distribución `c3_distribucion_plan` declarada en los parámetros (LINEAL_DIAS: lineal en días
  calendario, inicio y fin inclusive). Sin método declarado -> programado y desviación NO_EVALUADO (null).
- Real «declarado» cuenta lo declarado a la fecha; «verificado» solo lo verificado por alguien distinto del
  declarante (revisor ≠ autor). El día de corte lo declara el usuario (`c3_dia_corte`); no se inventa.
- Sin valores por defecto de ingeniería: unidad ≠ m, peso sin fuente, tarea sin elementos, vínculo huérfano o
  elemento en varias tareas dejan la tarea en NO_EVALUADO y con alerta explícita.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from datetime import UTC, date, datetime

from jej_kernel import canonico, consulta_elementos, contratos, ruta

DISTRIBUCIONES = ("LINEAL_DIAS",)
DECIMALES_PCT = 4
_SIN_REGISTRO = datetime.min.replace(tzinfo=UTC)  # lo anterior al registro por instantes va primero
_CAMPOS_CURVA = ("programado_pct", "real_declarado_pct", "real_verificado_pct")
QUE_NO_DEMUESTRA = [
    "El avance físico es una razón de longitudes de eje de tramos declarados; no mide calidad, costo ni "
    "cumplimiento contractual.",
    "«Declarado» no equivale a verificado en terreno: solo «verificado» fue confirmado por una persona "
    "distinta de quien declaró.",
    "El programado supone la distribución declarada en los parámetros (LINEAL_DIAS) dentro de cada tarea; "
    "no es la curva del cronograma original.",
]


# --------------------------------------------------------------------------- lectura del CSV
def sha256_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def leer_cronograma_csv(texto: str) -> list[dict]:
    """Lee `schedule-csv/1`. TODO O NADA: si alguna fila falla, no carga ninguna y informa TODAS las filas
    con error en `ContratoInvalido.errores`.
    """
    esq = contratos.esquema("schedule-csv-1")["x-jej-csv"]
    texto = texto.removeprefix("﻿")
    filas = [f for f in csv.reader(io.StringIO(texto), delimiter=esq["delimitador"]) if f]
    if not filas or filas[0] != esq["encabezado"]:
        raise contratos.ContratoInvalido("schedule-csv-1", ["encabezado distinto del contrato"])
    out: list[dict] = []
    errores: list[str] = []
    vistos: set[str] = set()
    for n, campos in enumerate(filas[1:], start=2):
        if len(campos) != len(esq["encabezado"]):
            errores.append(f"fila {n}: {len(campos)} columnas en vez de {len(esq['encabezado'])}")
            continue
        fila: dict = dict(zip(esq["encabezado"], campos, strict=True))
        fila["predecesoras"] = [p for p in fila["predecesoras"].split("|") if p]
        errs: list[str] = []
        try:
            fila["peso_valor"] = float(fila["peso_valor"])
            if not math.isfinite(fila["peso_valor"]):
                errs.append("peso_valor no finito")
        except ValueError:
            errs.append("peso_valor no numérico")
        if not errs:
            errs += contratos.errores("schedule-csv-1", fila)
        try:
            ini, fin = date.fromisoformat(fila["inicio_plan"]), date.fromisoformat(fila["fin_plan"])
            if fin < ini:
                errs.append("fin_plan anterior a inicio_plan")
        except ValueError:
            errs.append("fecha inválida")
        try:
            consulta_elementos.parsear(fila["consulta_elementos"])
        except consulta_elementos.ConsultaInvalida as e:
            errs.append(f"consulta_elementos: {e}")
        if fila["id_externo"] in vistos:
            errs.append("id_externo duplicado")
        vistos.add(fila["id_externo"])
        errores += [f"fila {n}: {e}" for e in errs]
        out.append(fila)
    if errores:
        raise contratos.ContratoInvalido("schedule-csv-1", errores)
    return out


# --------------------------------------------------------------------------- utilidades
def _fecha(s) -> date | None:
    try:
        return date.fromisoformat(s) if isinstance(s, str) else None
    except ValueError:
        return None


def _instante(s) -> datetime | None:
    """ISO-8601 con zona (`Z` o desfase) -> datetime con zona; None si falta o no es válido."""
    if not isinstance(s, str):
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo is not None else None


def _dmy(iso: str) -> str:
    """AAAA-MM-DD... -> dd-mm-aaaa (la fecha tal como viene escrita, sin convertir zona)."""
    return f"{iso[8:10]}-{iso[5:7]}-{iso[0:4]}"


def _pct(x: float) -> float:
    return round(100.0 * x, DECIMALES_PCT)


def _alerta(codigo: str, severidad: str, ref: str, detalle: str) -> dict:
    return {"codigo": codigo, "severidad": severidad, "ref": ref, "detalle": detalle}


def dia_corte_invalido(fecha_corte: str, c3_dia_corte: dict | None) -> str | None:
    """Motivo por el que NO se puede emitir un corte en esa fecha, o None si es válida."""
    if not c3_dia_corte or not str(c3_dia_corte.get("fuente", "")).strip():
        return "Sin día de corte declarado en los parámetros del proyecto"
    f = _fecha(fecha_corte)
    if f is None:
        return "Fecha de corte inválida"
    if f.isoweekday() != c3_dia_corte["valor"]:
        return f"La fecha {fecha_corte} no cae en el día de corte declarado (ISO {c3_dia_corte['valor']})"
    return None


def _metodo(parametros: dict) -> str | None:
    p = parametros.get("c3_distribucion_plan")
    if p and str(p.get("fuente", "")).strip() and p.get("valor") in DISTRIBUCIONES:
        return p["valor"]
    return None


def _frac_programada(t: dict, d: date) -> float:
    ini, fin = date.fromisoformat(t["inicio_plan"]), date.fromisoformat(t["fin_plan"])
    if d < ini:
        return 0.0
    if d >= fin:
        return 1.0
    return ((d - ini).days + 1) / ((fin - ini).days + 1)


def _estado_tramo(
    eventos: list[dict], d: date, conocido_a: datetime | None = None
) -> tuple[bool, bool]:
    """(completado, verificado) a la fecha d, según el último evento con fecha <= d.

    Con `conocido_a`, una verificación registrada después de ese instante no cuenta como verificada.
    """
    ultimo = None
    for ev in eventos:  # ordenados por (fecha, orden de entrada)
        if ev["_f"] <= d:
            ultimo = ev
    if ultimo is None or not ultimo["completado"]:
        return False, False
    v, fv = ultimo.get("verificado_por"), ultimo["_fv"]
    ok = bool(v) and v != ultimo["declarado_por"] and fv is not None
    if ok and conocido_a is not None and ultimo["_ve"] is not None and ultimo["_ve"] > conocido_a:
        ok = False  # se verificó (en el registro) después de lo que este corte podía saber
    return True, bool(ok and ultimo["_f"] <= fv <= d)


def _avisos_tardios(alertas, ref, lista, previo) -> None:
    """Registros y verificaciones hechos DESPUÉS de emitir el corte previo sobre hechos con fecha <= ese corte."""
    if previo is None:
        return
    k_fecha, k_en = previo["fecha_corte"], _instante(previo["emitido_en"])
    for e in lista:
        if e["_f"].isoformat() > k_fecha:
            continue  # es avance nuevo, no tardío
        if e["_re"] is not None and e["_re"] > k_en:
            que = "completado" if e["completado"] else "declarado no completado"
            alertas.append(
                _alerta(
                    "AVANCE_REGISTRADO_TRAS_CORTE", "AVISO", ref,
                    f"{que} el {_dmy(e['fecha_declaracion'])}, registrado {_dmy(e['registrado_en'])} "
                    f"después del corte {_dmy(k_fecha)}; ese corte no cambió y este lo incluye. "
                    f"Motivo: {e.get('motivo_registro', '')}",
                )
            )  # fmt: skip
        if (
            e["_ve"] is not None
            and e["_ve"] > k_en
            and e["_fv"] is not None
            and e["_fv"].isoformat() <= k_fecha
        ):
            alertas.append(
                _alerta(
                    "VERIFICACION_TRAS_CORTE", "AVISO", ref,
                    f"verificado el {_dmy(e['fecha_verificacion'])}, registrado {_dmy(e['verificado_en'])} "
                    f"después del corte {_dmy(k_fecha)}; ese corte no cambió. "
                    f"Motivo: {e.get('motivo_verificacion', '')}",
                )
            )  # fmt: skip


def _aviso_anulacion(alertas, dec, f, a_en, previo) -> None:
    k_fecha, k_en = previo["fecha_corte"], _instante(previo["emitido_en"])
    if f.isoformat() > k_fecha or a_en <= k_en:
        return
    alertas.append(
        _alerta(
            "AVANCE_ANULADO_TRAS_CORTE", "AVISO", str(dec["tramo_id"]),
            f"declaración del {_dmy(dec['fecha_declaracion'])} anulada {_dmy(dec['anulada_en'])}; "
            f"el corte {_dmy(k_fecha)} la contó y no cambió. Motivo: {dec.get('motivo_anulacion', '')}",
        )
    )  # fmt: skip


# --------------------------------------------------------------------------- cálculo
def calcular_avance(
    *,
    proyecto: str,
    linea: str,
    design_version_numero: int,
    route: dict,
    cronograma_sha256: str,
    tareas: list[dict],
    parametros: dict,
    declaraciones: list[dict],
    fecha_corte: str,
    fechas_curva: list[str],
    es_fixture: bool,
    conocido_a: str | None = None,
    cortes_emitidos: list[dict] | None = None,
) -> dict:
    """Calcula el corte C3 (salida validable contra `progress-cut/1`).

    Opcionales (ADR 0031; sin ellos el cálculo es el de siempre):
    - `conocido_a`: instante ISO con zona. Una declaración cuenta solo si `registrado_en` <= conocido_a y no
      estaba anulada (`anulada_en` <= conocido_a); una verificación registrada después no cuenta como verificada.
      Sin `conocido_a` cuenta todo lo registrado salvo lo anulado.
    - `cortes_emitidos`: [{"fecha_corte", "emitido_en", "global"}] ya emitidos de la línea. Sus puntos de la
      curva se toman congelados (no se recalculan) y los registros tardíos se informan como alertas AVISO.
    - Claves opcionales de cada declaración: `registrado_en`, `verificado_en`, `anulada_en`,
      `motivo_registro`, `motivo_verificacion`, `motivo_anulacion`.

    - `tareas`: filas de `leer_cronograma_csv`.
    - `parametros`: {"c3_dia_corte": {...}|None, "c3_distribucion_plan": {...}|None} (de project-parameters).
    - `declaraciones`: [{"tramo_id", "completado": bool, "fecha_declaracion", "declarado_por",
      "verificado_por"|None, "fecha_verificacion"|None}].
    """
    corte = _fecha(fecha_corte)
    if corte is None:
        raise ValueError("fecha_corte inválida")
    conocido = _instante(conocido_a) if conocido_a is not None else None
    if conocido_a is not None and conocido is None:
        raise ValueError("conocido_a inválido (ISO-8601 con zona)")
    previos = sorted(cortes_emitidos or [], key=lambda k: k["fecha_corte"])
    if conocido is not None:  # solo los cortes que ya existían en ese instante
        previos = [k for k in previos if _instante(k["emitido_en"]) <= conocido]
    previo = previos[-1] if previos else None
    curva_f = sorted({date.fromisoformat(f) for f in fechas_curva})
    metodo = _metodo(parametros)
    alertas: list[dict] = []
    idx = ruta.indices(route)
    tramos = idx["tramos"]
    otros = {i for col in ("nodos", "componentes", "soportes") for i in idx[col]}
    longitud: dict[str, float] = {}
    for tid, tr in tramos.items():
        g = ruta.geometria_tramo(route, tr, idx)
        if g is not None:
            longitud[tid] = g["l3d_m"]

    # eventos de avance válidos por tramo
    eventos: dict[str, list[dict]] = {}
    anulaciones: list[tuple] = []
    for n, dec in enumerate(declaraciones):
        ref = str(dec.get("tramo_id"))
        f, fv = _fecha(dec.get("fecha_declaracion")), _fecha(dec.get("fecha_verificacion"))
        r_en, v_en, a_en = (
            _instante(dec.get(k)) for k in ("registrado_en", "verificado_en", "anulada_en")
        )
        if (
            (dec.get("registrado_en") is not None and r_en is None)
            or (dec.get("verificado_en") is not None and v_en is None)
            or (dec.get("anulada_en") is not None and a_en is None)
            or not isinstance(dec.get("completado"), bool)
            or f is None
            or not str(dec.get("declarado_por") or "").strip()
            or (dec.get("fecha_verificacion") is not None and fv is None)
            or (dec.get("verificado_por") is None) != (dec.get("fecha_verificacion") is None)
            or (fv is not None and fv < f)
        ):
            alertas.append(
                _alerta(
                    "DECLARACION_INVALIDA", "ERROR", ref, "declaración mal formada; no se cuenta"
                )
            )
            continue
        if ref not in tramos:
            alertas.append(
                _alerta("AVANCE_HUERFANO", "ERROR", ref, "declaración sobre un tramo que no existe")
            )
            continue
        if dec.get("verificado_por") and dec["verificado_por"] == dec["declarado_por"]:
            alertas.append(
                _alerta(
                    "VERIFICADOR_IGUAL_DECLARANTE",
                    "AVISO",
                    ref,
                    "quien verifica es quien declaró: no cuenta como verificado",
                )
            )
        # Lo que este corte NO podía saber se deja fuera (ADR 0031): registro posterior o anulación ya hecha.
        if conocido is not None and r_en is not None and r_en > conocido:
            continue
        if a_en is not None and (conocido is None or a_en <= conocido):
            if previo is not None and r_en is not None and r_en <= _instante(previo["emitido_en"]):
                anulaciones.append((dec, f, a_en))
            continue
        ev = {**dec, "_f": f, "_fv": fv, "_n": n, "_re": r_en, "_ve": v_en}
        eventos.setdefault(ref, []).append(ev)
    for lista in eventos.values():
        lista.sort(
            key=lambda e: (e["_f"], e["_re"] or _SIN_REGISTRO, e["_n"])
        )  # por instante, no por texto
    for ref, lista in sorted(eventos.items()):
        _avisos_tardios(alertas, ref, lista, previo)
    for dec, f, a_en in anulaciones:
        _aviso_anulacion(alertas, dec, f, a_en, previo)

    # resolución de cada tarea
    res: dict[str, dict] = {}
    por_tramo: dict[str, list[str]] = {}
    for t in sorted(tareas, key=lambda x: x["id_externo"]):
        tid = t["id_externo"]
        motivos: list[str] = []
        ids: list[str] = []
        try:
            ids = consulta_elementos.parsear(t["consulta_elementos"])
        except consulta_elementos.ConsultaInvalida as e:
            motivos.append("CONSULTA_INVALIDA")
            alertas.append(_alerta("CONSULTA_INVALIDA", "ERROR", tid, str(e)))
        else:
            if not ids:
                motivos.append("TAREA_SIN_ELEMENTOS")
                alertas.append(
                    _alerta("TAREA_SIN_ELEMENTOS", "ERROR", tid, "la tarea no vincula elementos")
                )
        if t["peso_unidad"] != "m":
            motivos.append("UNIDAD_NO_ADMITIDA")
            alertas.append(
                _alerta(
                    "UNIDAD_NO_ADMITIDA",
                    "ERROR",
                    tid,
                    f"Unidad de peso {t['peso_unidad']} no admitida en MVP-1",
                )
            )
        if not str(t.get("fuente", "")).strip():
            motivos.append("PESO_SIN_FUENTE")
            alertas.append(
                _alerta("PESO_SIN_FUENTE", "ERROR", tid, "el peso de la tarea no tiene fuente")
            )
        if not (
            isinstance(t["peso_valor"], int | float)
            and math.isfinite(t["peso_valor"])
            and t["peso_valor"] > 0
        ):
            motivos.append("PESO_NO_POSITIVO")
            alertas.append(
                _alerta("PESO_NO_POSITIVO", "ERROR", tid, "el peso de la tarea no es positivo")
            )
        for i in ids:
            if i in otros:
                motivos.append("ELEMENTO_NO_TRAMO")
                alertas.append(
                    _alerta(
                        "ELEMENTO_NO_TRAMO", "ERROR", i, f"tarea {tid}: solo se vinculan tramos"
                    )
                )
            elif i not in tramos or i not in longitud:
                motivos.append("ELEMENTO_HUERFANO")
                alertas.append(
                    _alerta(
                        "ELEMENTO_HUERFANO",
                        "ERROR",
                        i,
                        f"tarea {tid}: el tramo no existe en la versión de diseño",
                    )
                )
            por_tramo.setdefault(i, []).append(tid)
        res[tid] = {"t": t, "ids": ids, "motivos": motivos}
    for i, ts in sorted(por_tramo.items()):
        if len(ts) > 1:
            alertas.append(
                _alerta("ELEMENTO_EN_VARIAS_TAREAS", "ERROR", i, "tareas: " + ", ".join(sorted(ts)))
            )
            for tid in ts:
                res[tid]["motivos"].append("ELEMENTO_EN_VARIAS_TAREAS")
    for i in sorted(set(tramos) - set(por_tramo)):
        alertas.append(
            _alerta("ELEMENTO_SIN_TAREA", "AVISO", i, "el tramo no está en ninguna tarea")
        )
    for r in res.values():
        if not r["motivos"] and sum(longitud[i] for i in r["ids"]) <= 0:
            r["motivos"].append("LONGITUD_NULA")
            alertas.append(
                _alerta(
                    "LONGITUD_NULA", "ERROR", r["t"]["id_externo"], "la longitud derivada es cero"
                )
            )

    evaluadas = [tid for tid, r in res.items() if not r["motivos"]]
    no_eval = [tid for tid in res if tid not in evaluadas]

    def tarea_a(tid: str, d: date) -> dict:
        r = res[tid]
        total = sum(longitud[i] for i in r["ids"])
        dec = ver = 0.0
        detalle = []
        for i in r["ids"]:
            c, v = _estado_tramo(eventos.get(i, []), d, conocido)
            dec += longitud[i] if c else 0.0
            ver += longitud[i] if v else 0.0
            detalle.append(
                {"id": i, "longitud_m": round(longitud[i], 6), "completado": c, "verificado": v}
            )
        f = _frac_programada(r["t"], d) if metodo else None
        prog = _pct(f) if f is not None else None
        rd, rv = _pct(dec / total), _pct(ver / total)
        return {
            "programado_pct": prog,
            "real_declarado_pct": rd,
            "real_verificado_pct": rv,
            "desviacion_pct": round(rd - prog, DECIMALES_PCT) if prog is not None else None,
            "_f": f, "_dec": dec / total, "_ver": ver / total, "_elementos": detalle, "_total": total,
        }  # fmt: skip

    def agregado(d: date) -> dict:
        w = prog = dec = ver = 0.0
        for tid in evaluadas:
            a, p = tarea_a(tid, d), res[tid]["t"]["peso_valor"]
            w += p
            dec += p * a["_dec"]
            ver += p * a["_ver"]
            prog += p * a["_f"] if a["_f"] is not None else 0.0
        rd, rv = _pct(dec / w), _pct(ver / w)
        pg = _pct(prog / w) if metodo else None
        return {
            "programado_pct": pg,
            "real_declarado_pct": rd,
            "real_verificado_pct": rv,
            "desviacion_pct": round(rd - pg, DECIMALES_PCT) if pg is not None else None,
            "peso_total_m": round(w, 6),
        }

    out_tareas = []
    for tid, r in res.items():
        t = r["t"]
        base = {
            "id_externo": tid, "wbs": t["wbs"], "nombre": t["nombre"],
            "inicio_plan": t["inicio_plan"], "fin_plan": t["fin_plan"],
            "peso_valor": t["peso_valor"], "peso_unidad": t["peso_unidad"], "fuente": t["fuente"],
        }  # fmt: skip
        conocidas = [i for i in r["ids"] if i in longitud]
        lon = (
            round(sum(longitud[i] for i in conocidas), 6)
            if conocidas and len(conocidas) == len(r["ids"])
            else None
        )
        if tid in evaluadas:
            a = tarea_a(tid, corte)
            out_tareas.append(
                base
                | {"longitud_derivada_m": lon, "estado": "EVALUADO", "motivos": []}
                | {
                    k: a[k]
                    for k in (
                        "programado_pct",
                        "real_declarado_pct",
                        "real_verificado_pct",
                        "desviacion_pct",
                    )
                }
                | {"elementos": a["_elementos"]}
            )
        else:
            out_tareas.append(
                base
                | {
                    "longitud_derivada_m": lon,
                    "estado": "NO_EVALUADO",
                    "motivos": sorted(set(r["motivos"])),
                }
                | {"programado_pct": None, "real_declarado_pct": None, "real_verificado_pct": None}
                | {"desviacion_pct": None, "elementos": []}
            )

    estado = "NO_EVALUADO" if not evaluadas else ("PARCIAL" if no_eval else "COMPLETO")
    glob = None
    if evaluadas:
        glob = agregado(corte) | {
            "tareas_evaluadas": sorted(evaluadas),
            "tareas_no_evaluadas": sorted(no_eval),
        }
    curva = []
    congelados = {k["fecha_corte"]: k for k in previos}
    if evaluadas:
        for d in curva_f:
            k = congelados.get(d.isoformat())
            if k is not None:  # punto de un corte ya emitido: se toma tal cual, sin recalcular
                if k.get("global"):
                    curva.append(
                        {"fecha": d.isoformat()}
                        | {x: k["global"][x] for x in _CAMPOS_CURVA}
                    )  # fmt: skip
                continue
            a = agregado(d)
            curva.append({"fecha": d.isoformat()} | {x: a[x] for x in _CAMPOS_CURVA})

    fechas_ev = [e["_f"] for ls in eventos.values() for e in ls if e["_f"] <= corte]
    ult = max(fechas_ev) if fechas_ev else None
    alertas.sort(key=lambda a: (a["codigo"], a["ref"], a["detalle"]))
    sin = {"valor": None, "procedencia": "NO_APLICA", "fuente": ""}
    return {
        "schema": "jej.progress-cut/1",
        "proyecto": proyecto,
        "es_fixture": es_fixture,
        "fecha_corte": fecha_corte,
        "entradas": {
            "cronograma_sha256": cronograma_sha256,
            "linea": linea,
            "design_version_numero": design_version_numero,
            "route_sha256": canonico.sha256_route(route),
        },
        "parametros": {
            "c3_dia_corte": parametros.get("c3_dia_corte"),
            "c3_distribucion_plan": parametros.get("c3_distribucion_plan"),
        },
        "estado": estado,
        "global": glob,
        "tareas": out_tareas,
        "curva": curva,
        "alertas": alertas,
        "relojes": {
            "diseno": route.get("relojes", {}).get("diseno", sin),
            "captura": sin,
            "planificacion": sin,
            "ejecucion": {
                "valor": f"{ult.isoformat()}T00:00:00Z",
                "procedencia": "FIXTURE" if es_fixture else "DECLARADA",
                "fuente": "declaraciones de avance por tramo",
            }
            if ult
            else sin,
        },
        "que_no_demuestra": QUE_NO_DEMUESTRA,
    }


def hash_resultado(resultado: dict) -> str:
    """SHA-256 de la forma canónica (claves ordenadas, sin NaN/Inf) del resultado."""
    txt = json.dumps(
        resultado, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(txt.encode("utf-8")).hexdigest()
