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
