# Portado de AeroBim b7ded835434255c1bff86dbffa71ec873d92495e services/api/apps/documents/ifc.py — MIT © 2026 Cristóbal Muñoz — DovaCrii
# Adaptado: Python puro (sin ifcopenshell); `_grados` corregido (el signo vale para todos los componentes, no solo el primero);
# valores ausentes son None (nunca 1 ni 0); rechaza NaN/inf; EPSG solo con el patrón exacto; parámetros del vínculo (T5).
"""Georreferencia leída de un IFC, como SUGERENCIA (ADR 0033, ADR 0032 R1 y R5). Python puro.

Este módulo NO importa ifcopenshell: recibe diccionarios que arma `worker/jej_worker/ifc_cabecera.py`.
Nada de lo que sale de aquí es un estado de georreferencia ni valida un vínculo: el archivo solo dice lo que dice.
Sin valores por defecto: lo que el archivo no declara es None. Que la semántica de `Scale` en IFC4.3 esté
resuelta es NV (no verificado).
"""

from __future__ import annotations

import math
import re

_EPSG = re.compile(r"EPSG:(\d+)")


def _numero(valor) -> float | None:
    """float finito o None. Rechaza NaN e infinitos (un exportador roto no debe pasar por medida)."""
    if valor is None or isinstance(valor, bool):
        return None
    try:
        x = float(valor)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def grados_compuestos(partes) -> float | None:
    """Grados decimales de una medida IFC compuesta (grados, minutos, segundos, millonésimas).

    IFC exige el MISMO signo en todos los componentes distintos de cero. El original tomaba el signo solo del
    primero: (0, -30, 0) daba +0,5 en vez de −0,5. Aquí el signo es el de los componentes no nulos; si se mezclan
    signos, o algo no es entero, o el rango no es válido, se devuelve None («no lo declara»), no se adivina.
    """
    if not partes or isinstance(partes, str | bytes):
        return None
    try:
        v = list(partes)
    except TypeError:
        return None
    if not 1 <= len(v) <= 4 or any(isinstance(p, bool) or not isinstance(p, int) for p in v):
        return None
    no_nulos = [p for p in v if p != 0]
    if any(p < 0 for p in no_nulos) and any(p > 0 for p in no_nulos):
        return None
    signo = -1 if any(p < 0 for p in no_nulos) else 1
    g, m, s, mm = (abs(v[i]) if i < len(v) else 0 for i in range(4))
    if m >= 60 or s >= 60 or mm >= 1_000_000:
        return None
    return signo * (g + m / 60 + (s + mm / 1_000_000) / 3600)


def situa(sitio: dict) -> bool:
    """¿Las coordenadas del sitio dicen algo? Latitud y longitud exactamente 0 son el marcador de posición."""
    lat, lon = _numero(sitio.get("latitud")), _numero(sitio.get("longitud"))
    if lat is None or lon is None:
        return False
    return not (lat == 0 and lon == 0)


def epsg_de_nombre(nombre) -> int | None:
    """Código EPSG solo con el patrón exacto `EPSG:<dígitos>`. «UTM 19S» u otra cosa: None (no se infiere)."""
    if not isinstance(nombre, str):
        return None
    m = _EPSG.fullmatch(nombre)
    return int(m.group(1)) if m else None


def normalizar_map_conversion(mc: dict) -> dict:
    """Normaliza un `IfcMapConversion` leído (claves: este, norte, altura, escala, abscisaEjeX, ordenadaEjeX, sistema).

    Devuelve este, norte, altura, escala (None si falta), eje_x [abscisa, ordenada] o None, giro_deg (atan2; None si
    falta el eje o es el vector nulo, que es «no lo declara» y no cero grados), sistema y epsg. Lanza ValueError
    ante NaN o infinitos.
    """
    for clave in ("este", "norte", "altura", "escala", "abscisaEjeX", "ordenadaEjeX"):
        v = mc.get(clave)
        if v is not None and not isinstance(v, bool):
            try:
                finito = math.isfinite(float(v))
            except (TypeError, ValueError):
                finito = False
            if not finito:
                raise ValueError(f"IfcMapConversion.{clave} no es un número finito: {v!r}")
    a, o = _numero(mc.get("abscisaEjeX")), _numero(mc.get("ordenadaEjeX"))
    eje = [a, o] if a is not None and o is not None else None
    giro = None if eje is None or (a == 0 and o == 0) else math.degrees(math.atan2(o, a))
    sistema = mc.get("sistema") if isinstance(mc.get("sistema"), str) else ""
    return {
        "este": _numero(mc.get("este")),
        "norte": _numero(mc.get("norte")),
        "altura": _numero(mc.get("altura")),
        "escala": _numero(mc.get("escala")),
        "eje_x": eje,
        "giro_deg": giro,
        "sistema": sistema,
        "epsg": epsg_de_nombre(sistema),
    }


def _unidad(valor, nombre: str) -> float:
    x = _numero(valor)
    if x is None or x <= 0:
        raise ValueError(
            f"{nombre} es obligatoria y debe ser un número positivo (no se suponen metros)"
        )
    return x


def parametros_desde_map_conversion(
    mc: dict, metros_por_unidad_local: float, metros_por_unidad_mapa: float
) -> dict:
    """Parámetros con la forma de `vinculo.aplicar` (metros) desde un `IfcMapConversion` normalizado.

    Fórmula IFC: E = E0 + s·(a·x − o·y), N = N0 + s·(o·x + a·y), H = Oh + z, con x, y, z en unidades locales y
    E, N, H en unidades del mapa (a, o = eje X local; se normaliza a vector unitario). En metros:
    k = s·Um/Ul, θ = atan2(o, a), t = (E0, N0)·Um, Δh = Oh·Um. `Scale` ausente es un error hasta resolver C-15:
    no se supone 1. Es una SUGERENCIA de vínculo: no valida nada; exige puntos de comprobación (ADR 0032).
    """
    ul = _unidad(metros_por_unidad_local, "metros_por_unidad_local")
    um = _unidad(metros_por_unidad_mapa, "metros_por_unidad_mapa")
    n = normalizar_map_conversion(mc)
    for clave in ("este", "norte", "altura"):
        if n[clave] is None:
            raise ValueError(f"IfcMapConversion sin {clave}: no se puede construir el vínculo")
    if n["escala"] is None:
        raise ValueError(
            "IfcMapConversion sin Scale: no se supone 1 (C-15 abierta, semántica de Scale NV)"
        )
    if n["giro_deg"] is None:
        raise ValueError("IfcMapConversion sin orientación (eje X ausente o nulo): no se supone 0°")
    return {
        "traslacion_e_m": n["este"] * um,
        "traslacion_n_m": n["norte"] * um,
        "delta_h_m": n["altura"] * um,
        "rotacion_deg": n["giro_deg"],
        "factor_escala": n["escala"] * um / ul,
    }
