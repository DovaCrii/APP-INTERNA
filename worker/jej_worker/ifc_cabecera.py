# Portado de AeroBim b7ded835434255c1bff86dbffa71ec873d92495e services/api/apps/documents/ifc.py (lectura de IfcMapConversion, IfcSite y _del_tipo tolerante a IFC2X3) — MIT © 2026 Cristóbal Muñoz — DovaCrii
"""Adaptador ifcopenshell: lee SOLO la georreferencia de un IFC (ADR 0033). Solo lectura de cabecera.

ifcopenshell (LGPL) se importa aquí, en el worker, enlazado dinámicamente y nunca copiado (ADR 0010);
`jej_topo` no lo importa. Lee `IfcMapConversion`, `IfcProjectedCRS`, `IfcSite` y `TrueNorth`; tolera IFC2X3, donde
`IfcMapConversion` no existe y pedirlo levanta (vía vacía, sin excepción). Nada de lo leído es un estado de
georreferencia: el resultado alimenta `jej_topo.ingreso.sugerir_declaracion_ifc`.
Lectura adaptada de AeroBim (ver `server/jej_topo/ifc_georef.py` y `docs/PROCEDENCIA.md`).
"""

from __future__ import annotations

from pathlib import Path

from jej_topo import ifc_georef
from jej_topo.cabecera import sha256_archivo


def _del_tipo(archivo, clase: str) -> list:
    """Entidades de una clase, o lista vacía si el esquema no la conoce (IFC2X3 no tiene IfcMapConversion)."""
    try:
        return list(archivo.by_type(clase))
    except Exception:  # noqa: BLE001 - ifcopenshell levanta RuntimeError por clase desconocida
        return []


def _metros_por_unidad_mapa(crs) -> float | None:
    """Metros por unidad del mapa si `MapUnit` es una unidad SI de longitud en metros (con prefijo); si no, None."""
    unidad = getattr(crs, "MapUnit", None)
    if (
        unidad is None
        or unidad.is_a() != "IfcSIUnit"
        or unidad.UnitType != "LENGTHUNIT"
        or unidad.Name != "METRE"
    ):
        return None
    import ifcopenshell.util.unit as u

    return float(u.get_prefix_multiplier(unidad.Prefix)) if unidad.Prefix else 1.0


def _crs(crs) -> dict:
    nombre = str(getattr(crs, "Name", None) or "")
    return {
        "nombre": nombre,
        "descripcion": str(getattr(crs, "Description", None) or ""),
        "epsg": ifc_georef.epsg_de_nombre(nombre),
        "metros_por_unidad_mapa": _metros_por_unidad_mapa(crs),
    }


def leer_georreferencia(ruta: Path | str) -> dict:
    """Georreferencia declarada por el archivo. Nunca levanta por un IFC ilegible: devuelve {"error": ...}."""
    ruta = Path(ruta)
    try:
        import ifcopenshell
        import ifcopenshell.util.unit as unidades
    except ImportError as falta:  # pragma: no cover - entorno sin la dependencia
        return {"error": f"ifcopenshell no está instalado: {falta}"}
    try:
        archivo = ifcopenshell.open(str(ruta))
    except Exception as fallo:  # noqa: BLE001
        return {"error": f"no se pudo abrir el IFC: {fallo}"}

    conversiones = []
    for c in _del_tipo(archivo, "IfcMapConversion"):
        crs = getattr(c, "TargetCRS", None)
        crudo = {
            "este": getattr(c, "Eastings", None),
            "norte": getattr(c, "Northings", None),
            "altura": getattr(c, "OrthogonalHeight", None),
            "escala": getattr(c, "Scale", None),
            "abscisaEjeX": getattr(c, "XAxisAbscissa", None),
            "ordenadaEjeX": getattr(c, "XAxisOrdinate", None),
            "sistema": str(getattr(crs, "Name", None) or "") if crs is not None else "",
        }
        try:
            normal = ifc_georef.normalizar_map_conversion(crudo)
        except ValueError as e:
            conversiones.append({"error": str(e)})
            continue
        conversiones.append({**normal, "crs": _crs(crs) if crs is not None else None})

    sitios = []
    for s in _del_tipo(archivo, "IfcSite"):
        sitio = {
            "nombre": str(s.Name or ""),
            "latitud": ifc_georef.grados_compuestos(getattr(s, "RefLatitude", None)),
            "longitud": ifc_georef.grados_compuestos(getattr(s, "RefLongitude", None)),
            "elevacion": ifc_georef._numero(getattr(s, "RefElevation", None)),
        }
        sitios.append({**sitio, "situa": ifc_georef.situa(sitio)})

    norte = []
    for ctx in _del_tipo(archivo, "IfcGeometricRepresentationContext"):
        tn = getattr(ctx, "TrueNorth", None)
        if tn is not None:
            norte.append([float(x) for x in tn.DirectionRatios])

    try:
        metros_local = float(unidades.calculate_unit_scale(archivo))
    except Exception:  # noqa: BLE001
        metros_local = None
    validas = [c for c in conversiones if "error" not in c]
    via = "IfcMapConversion" if validas else ("IfcSite" if any(s["situa"] for s in sitios) else "")
    return {
        "esquema": str(archivo.schema),
        "sha256": sha256_archivo(ruta),
        "tamano_bytes": ruta.stat().st_size,
        "metros_por_unidad_local": metros_local,
        "via": via,
        "conversiones": conversiones,
        "sitios": sitios,
        "norte_verdadero": norte,
    }
