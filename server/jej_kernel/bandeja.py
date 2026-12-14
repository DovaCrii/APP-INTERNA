"""Bandeja de incidencias: clasificación por vencimiento. Python puro; «hoy» siempre se INYECTA.

Alcance (ficha de seguimiento C4D, «Bandeja»): se consideran las incidencias pendientes (ABIERTA, EN_CURSO,
RESUELTA); CERRADA y DESCARTADA no entran. Tramos EXCLUYENTES, de modo que su suma es el total:
- POR_VERIFICAR: estado RESUELTA (sea cual sea su `vence`);
- el resto por `vence`: VENCIDAS (< hoy), VENCE_HOY, PROXIMOS_7 (1 a 7 días después de hoy),
  MAS_ADELANTE (más de 7 días, SIN techo) y SIN_FECHA.
La ventana de 7 días viene de la ficha. La fecha de «hoy» (America/Santiago) la calcula quien llama.
"""

from __future__ import annotations

from datetime import date

DIAS_PROXIMOS = 7  # ficha: «Próximos 7 días»
PENDIENTES = ("ABIERTA", "EN_CURSO", "RESUELTA")
TRAMOS = ("VENCIDAS", "VENCE_HOY", "PROXIMOS_7", "MAS_ADELANTE", "SIN_FECHA", "POR_VERIFICAR")
ETIQUETAS = {
    "VENCIDAS": "Vencidas",
    "VENCE_HOY": "Vence hoy",
    "PROXIMOS_7": "Próximos 7 días",
    "MAS_ADELANTE": "Más adelante",
    "SIN_FECHA": "Sin fecha",
    "POR_VERIFICAR": "Por verificar",
}


def _fecha(v) -> date | None:
    if v is None:
        return None
    if isinstance(v, date):
        return v
    return date.fromisoformat(v)


def tramo_de(incidencia: dict, hoy: date) -> str | None:
    """Tramo de la bandeja, o None si la incidencia no es pendiente."""
    if incidencia["estado"] not in PENDIENTES:
        return None
    if incidencia["estado"] == "RESUELTA":
        return "POR_VERIFICAR"
    v = _fecha(incidencia.get("vence"))
    if v is None:
        return "SIN_FECHA"
    d = (v - hoy).days
    if d < 0:
        return "VENCIDAS"
    if d == 0:
        return "VENCE_HOY"
    return "PROXIMOS_7" if d <= DIAS_PROXIMOS else "MAS_ADELANTE"


def _dias(n: int) -> str:
    return f"{n} día" if n == 1 else f"{n} días"


def texto_vencimiento(vence, hoy: date) -> str:
    """Siempre en texto (nunca solo color): «Vencida hace 3 días», «Vence hoy», «Vence en 5 días (12-12-2026)»."""
    v = _fecha(vence)
    if v is None:
        return "Sin fecha"
    d = (v - hoy).days
    if d < 0:
        return f"Vencida hace {_dias(-d)}"
    if d == 0:
        return "Vence hoy"
    return f"Vence en {_dias(d)} ({v.strftime('%d-%m-%Y')})"


def clasificar(incidencias: list[dict], hoy: date) -> dict:
    """{'total', 'tramos': {tramo: {'n', 'ids'}}, 'excluidas'}; ids ordenados por (vence, id)."""
    cubos: dict[str, list[tuple]] = {t: [] for t in TRAMOS}
    excluidas = 0
    for inc in incidencias:
        t = tramo_de(inc, hoy)
        if t is None:
            excluidas += 1
            continue
        v = _fecha(inc.get("vence"))
        cubos[t].append((v or date.max, inc["id"]))
    tramos = {t: {"n": len(xs), "ids": [i for _, i in sorted(xs)]} for t, xs in cubos.items()}
    total = sum(t["n"] for t in tramos.values())
    assert total + excluidas == len(incidencias)
    return {"total": total, "tramos": tramos, "excluidas": excluidas}
