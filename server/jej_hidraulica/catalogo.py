"""Carga de catálogos (fluido, tuberías, componentes) con control de fuente y procedencia.

Los catálogos reales viven fuera del repositorio; en el repo solo hay FIXTURE marcados (ADR 0025).
El diámetro interno sale siempre del catálogo; el método SDR solo si la spec lo declara con norma
citada y nunca para acero.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from jej_kernel import contratos

from jej_hidraulica.base.valores import Dato, a_dato, verificar_datos
from jej_hidraulica.errores import CasoInvalido


def sha256_json(obj) -> str:
    """SHA-256 del JSON con claves ordenadas y compacto (independiente de saltos de línea del archivo)."""
    texto = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def cargar_documento(ruta: Path | str, esquema: str) -> dict:
    """Lee un catálogo: DatoSinFuente/ProcedenciaIncoherente primero, luego validación por esquema."""
    doc = contratos.cargar_json(ruta)
    verificar_datos(doc, Path(ruta).name)
    contratos.validar(esquema, doc)
    return doc


@dataclass(frozen=True)
class Fluido:
    id: str
    es_fixture: bool
    densidad: Dato | None
    viscosidad: Dato | None


@dataclass(frozen=True)
class Tuberia:
    spec_ref: str
    material: str
    familia: str
    od_mm: float
    diametro_interno: Dato | None
    di_por_sdr_norma: str | None
    rugosidad: Dato | None

    def diametro_interno_m(self, sdr: float | None) -> tuple[float | None, str | None]:
        """(di en m, origen) o (None, None) si el catálogo no lo declara."""
        if self.diametro_interno is not None:
            return self.diametro_interno.valor / 1000.0, "CATALOGO"
        if self.di_por_sdr_norma is not None:
            if self.familia == "ACERO":
                raise CasoInvalido(f"{self.spec_ref}: el método SDR no se admite para acero")
            if sdr is None or sdr <= 2:
                return None, None
            di_mm = self.od_mm - 2.0 * self.od_mm / sdr  # di = od - 2*od/sdr (espesor = od/SDR)
            return di_mm / 1000.0, f"SDR:{self.di_por_sdr_norma}"
        return None, None


@dataclass(frozen=True)
class Componente:
    catalog_item: str
    tipo: str
    k: Dato | None


@dataclass(frozen=True)
class Catalogos:
    fluido: Fluido
    tuberias: dict[tuple[str, float], Tuberia]
    componentes: dict[str, Componente]
    es_fixture: bool
    sha256: dict[str, str] = field(default_factory=dict)


def _fluido(doc: dict) -> Fluido:
    p = doc["propiedades"]
    return Fluido(
        id=doc["id"],
        es_fixture=doc["es_fixture"],
        densidad=a_dato(p.get("densidad"), "kg/m3", "fluido/densidad"),
        viscosidad=a_dato(p.get("viscosidad_dinamica"), "Pa.s", "fluido/viscosidad_dinamica"),
    )


def _tuberias(doc: dict) -> dict[tuple[str, float], Tuberia]:
    out: dict[tuple[str, float], Tuberia] = {}
    for t in doc["tuberias"]:
        clave = (t["spec_ref"], float(t["od_mm"]))
        if clave in out:
            raise CasoInvalido(f"catálogo de tuberías: {clave} duplicado")
        sdr = t.get("di_por_sdr")
        out[clave] = Tuberia(
            spec_ref=t["spec_ref"],
            material=t["material"],
            familia=t["familia"],
            od_mm=float(t["od_mm"]),
            diametro_interno=a_dato(t.get("diametro_interno"), "mm", f"{clave}/diametro_interno"),
            di_por_sdr_norma=sdr["norma"] if sdr else None,
            rugosidad=a_dato(t.get("rugosidad_absoluta"), "mm", f"{clave}/rugosidad_absoluta"),
        )
    return out


def _componentes(doc: dict) -> dict[str, Componente]:
    out: dict[str, Componente] = {}
    for c in doc["componentes"]:
        if c["catalog_item"] in out:
            raise CasoInvalido(f"catálogo de componentes: {c['catalog_item']} duplicado")
        out[c["catalog_item"]] = Componente(
            c["catalog_item"],
            c["tipo"],
            a_dato(c.get("k_perdida"), "adim", f"{c['catalog_item']}/k_perdida"),
        )
    return out


def cargar_catalogos(base: Path | str, refs: dict) -> Catalogos:
    """`refs` = caso['catalogos'] (rutas relativas a la carpeta del caso `base`)."""
    base = Path(base)
    d_f = cargar_documento(base / refs["fluido"], "fluid-1")
    d_m = cargar_documento(base / refs["material"], "material-1")
    d_c = cargar_documento(base / refs["componentes"], "component-catalog-1")
    return Catalogos(
        fluido=_fluido(d_f),
        tuberias=_tuberias(d_m),
        componentes=_componentes(d_c),
        es_fixture=d_f["es_fixture"] or d_m["es_fixture"] or d_c["es_fixture"],
        sha256={
            "fluido": sha256_json(d_f),
            "material": sha256_json(d_m),
            "componentes": sha256_json(d_c),
        },
    )
