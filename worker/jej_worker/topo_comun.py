"""Piezas comunes de los jobs de Topografía del worker (ADR 0034).

Sin Django ni PDAL/GDAL: valida parámetros (siempre con fuente o FIXTURE; nunca por omisión) y arma el
derivado `topo-derivative/1`. Los jobs importan PDAL/GDAL de forma diferida, solo en el entorno `geo`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from jej_kernel import contratos
from jej_topo.cabecera import sha256_archivo

FIXTURE = "FIXTURE"
_ID = re.compile(r"[^A-Z0-9._-]")

QUE_NO_DEMUESTRA = (
    "No demuestra exactitud absoluta ni que el marco esté validado.",
    "No es una declaración: solo una persona declara.",
)


class ParametroInvalido(ValueError):
    """Parámetro sin fuente, sin unidad, ausente, no esperado o con rótulo FIXTURE incoherente."""


def validar_parametros(
    declarados: list[dict], requeridos: dict[str, type | tuple], es_fixture: bool
) -> list[dict]:
    """Exige exactamente los parámetros `requeridos`, cada uno con valor, unidad y fuente (CLAUDE.md §3).

    FIXTURE solo en derivados FIXTURE y nunca en uno real. No hay valores por omisión: lo ausente se rechaza.
    """
    vistos: dict[str, dict] = {}
    for p in declarados:
        nombre = p.get("nombre")
        if nombre in vistos:
            raise ParametroInvalido(f"parámetro repetido: {nombre}")
        vistos[nombre] = p
    faltan = sorted(set(requeridos) - set(vistos))
    if faltan:
        raise ParametroInvalido(f"faltan parámetros: {', '.join(faltan)}")
    sobran = sorted(set(vistos) - set(requeridos))
    if sobran:
        raise ParametroInvalido(f"parámetros no esperados: {', '.join(sobran)}")
    for nombre, tipo in requeridos.items():
        p = vistos[nombre]
        if "valor" not in p or isinstance(p["valor"], bool) and tipo is not bool:
            raise ParametroInvalido(f"{nombre}: sin valor")
        if not isinstance(p["valor"], tipo):
            raise ParametroInvalido(f"{nombre}: tipo de valor inválido")
        if not str(p.get("unidad") or "").strip():
            raise ParametroInvalido(f"{nombre}: sin unidad")
        fuente = str(p.get("fuente") or "").strip()
        if not fuente:
            raise ParametroInvalido(f"{nombre}: sin fuente (cita o rótulo FIXTURE)")
        if es_fixture and fuente != FIXTURE:
            raise ParametroInvalido(f"{nombre}: derivado FIXTURE solo admite parámetros FIXTURE")
        if not es_fixture and fuente == FIXTURE:
            raise ParametroInvalido(f"{nombre}: un derivado real no admite el rótulo FIXTURE")
    return [{k: vistos[n][k] for k in ("nombre", "valor", "unidad", "fuente")} for n in requeridos]


def _id_derivado(tipo: str, sha_origen: str, sha_salida: str) -> str:
    return _ID.sub("-", f"DER-{tipo}-{sha_origen[:8]}-{sha_salida[:8]}".upper())


def construir_derivado(
    *,
    tipo: str,
    origen: Path,
    marco_id: str,
    es_fixture: bool,
    herramienta: dict,
    parametros: list[dict],
    salida: Path,
    formato: str,
    que_no_demuestra: tuple[str, ...] = QUE_NO_DEMUESTRA,
    sha_origen: str | None = None,
) -> dict:
    """Arma y valida el derivado. El estado es siempre DERIVADO; el SHA de origen es el del archivo subido."""
    sha_o = sha_origen or sha256_archivo(origen)
    sha_s = sha256_archivo(salida)
    doc = {
        "schema": "jej.topo-derivative/1",
        "id": _id_derivado(tipo, sha_o, sha_s),
        "es_fixture": es_fixture,
        "tipo": tipo,
        "origen": {"sha256": sha_o, "nombre": Path(origen).name},
        "marco_id": marco_id,
        "estado": "DERIVADO",
        "herramienta": herramienta,
        "parametros": parametros,
        "salida": {"archivo": Path(salida).name, "sha256": sha_s, "formato": formato},
        "que_no_demuestra": list(que_no_demuestra),
    }
    contratos.validar("topo-derivative-1", doc)
    return doc


def escribir_derivado(doc: dict, destino: Path) -> Path:
    destino.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destino
