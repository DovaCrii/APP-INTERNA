"""Ingreso de un levantamiento (ADR 0032, ficha G1): la cabecera SUGIERE, una persona DECLARA.

- Cabecera con EPSG: sugerencia de caso A con `requiere_confirmacion`; estado PENDIENTE_DECLARAR hasta que una
  persona declare (R1).
- Cabecera sin EPSG (o solo WKT sin código): `requiere_decision_humana`; no se infiere nada (R5: ni EPSG ni zona).
- Ninguna salida devuelve VINCULADO ni EPSG_VALIDADO: eso lo derivan jej_kernel.georref_estado con la declaración,
  los puntos de comprobación y el vínculo. La IA nunca confirma.
"""

from __future__ import annotations

ESTADO_SUGERENCIA = "PENDIENTE_DECLARAR"
AVISO_CRS_DIFIERE = "El CRS de la cabecera difiere del declarado"


def sugerir_declaracion(cabecera: dict) -> dict:
    """Sugerencia de declaración desde la cabecera normalizada de `jej_topo.cabecera.leer_cabecera`."""
    crs = cabecera.get("crs_declarado") or {}
    epsg = crs.get("epsg")
    base = {
        "estado_georreferencia": ESTADO_SUGERENCIA,
        "levantamiento_sha256": cabecera["sha256"],
        "unidades_lineales": "SIN_VERIFICAR",
        "avisos": [],
    }
    if epsg is not None:
        base.update(
            caso_sugerido="A",
            requiere_confirmacion=True,
            requiere_decision_humana=False,
            crs_horizontal_sugerido={
                "epsg": epsg,
                "wkt": crs.get("wkt"),
                "estado": "POR_VERIFICAR",
                "fuente": "CABECERA_ARCHIVO",
            },
        )
        base["avisos"].append(
            "El CRS viene de la cabecera del archivo: una persona debe declararlo y confirmarlo"
        )
        return base
    base.update(
        caso_sugerido=None,
        requiere_confirmacion=False,
        requiere_decision_humana=True,
        crs_horizontal_sugerido=None,
    )
    base["avisos"].append(
        "Sin código EPSG en la cabecera: decida si es caso A, B o C (no se infiere)"
    )
    if crs.get("wkt"):
        base["avisos"].append("La cabecera trae WKT sin código EPSG: no se deduce el código")
    return base


def avisos_de_cabecera(cabecera: dict, marco: dict) -> list[str]:
    """Alertas al contrastar la cabecera con el marco declarado (solo igualdad de código, no validación)."""
    en_cabecera = (cabecera.get("crs_declarado") or {}).get("epsg")
    declarado = marco["crs_horizontal"].get("epsg")
    if en_cabecera is not None and declarado is not None and en_cabecera != declarado:
        return [AVISO_CRS_DIFIERE]
    return []


AVISO_VINCULO_IFC = "El vínculo del IFC lo declara el archivo: requiere puntos de comprobación"
AVISO_SOLO_SITIO = (
    "El IFC solo trae IfcSite: sitúa el proyecto pero no orienta ni escala; no hay vínculo"
)
AVISO_SIN_GEO_IFC = (
    "El IFC no declara georreferencia (IfcMapConversion ni IfcSite con coordenadas): decida el caso"
)


def sugerir_declaracion_ifc(info: dict) -> dict:
    """Sugerencia de declaración desde la georreferencia leída de un IFC (`jej_worker.ifc_cabecera`).

    Siempre PENDIENTE_DECLARAR (R1): lo que el archivo dice no es una declaración de persona ni valida un vínculo.
    Con `IfcMapConversion` se sugiere el caso C (geometría local) con el vínculo declarado en el archivo como dato
    informativo; ese vínculo exige puntos de comprobación. Sin conversión, o con solo IfcSite, decide una persona.
    Nunca devuelve VINCULADO ni EPSG_VALIDADO ni sugiere EPSG horizontal (R5).
    """
    base = {
        "estado_georreferencia": ESTADO_SUGERENCIA,
        "levantamiento_sha256": info.get("sha256"),
        "unidades_lineales": "SIN_VERIFICAR",
        "metros_por_unidad_local": info.get("metros_por_unidad_local"),
        "crs_horizontal_sugerido": None,
        "caso_sugerido": None,
        "requiere_confirmacion": False,
        "requiere_decision_humana": True,
        "requiere_puntos_comprobacion": False,
        "vinculo_declarado_en_archivo": None,
        "avisos": [],
    }
    if "error" in info:
        base["avisos"].append(f"No se pudo leer el IFC: {info['error']}")
        return base
    validas = [c for c in info.get("conversiones", []) if "error" not in c]
    for c in info.get("conversiones", []):
        if "error" in c:
            base["avisos"].append(f"IfcMapConversion ilegible: {c['error']}")
    if validas:
        c = validas[0]
        base.update(
            caso_sugerido="C",
            requiere_confirmacion=True,
            requiere_decision_humana=False,
            requiere_puntos_comprobacion=True,
            vinculo_declarado_en_archivo={
                "este": c["este"],
                "norte": c["norte"],
                "altura": c["altura"],
                "escala": c["escala"],
                "giro_deg": c["giro_deg"],
                "sistema": c["sistema"],
                "epsg": c["epsg"],
            },
        )
        base["avisos"].append(AVISO_VINCULO_IFC)
        if len(validas) > 1:
            base["avisos"].append(
                "El IFC trae más de un IfcMapConversion: se informa solo el primero"
            )
        if c["escala"] is None:
            base["avisos"].append("El IFC no declara Scale: no se supone 1 (C-15 abierta)")
        return base
    if info.get("via") == "IfcSite":
        base["avisos"].append(AVISO_SOLO_SITIO)
    else:
        base["avisos"].append(AVISO_SIN_GEO_IFC)
    return base
