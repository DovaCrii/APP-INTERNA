"""Job `topo_copc` (T5, ADR 0034): LAS/LAZ -> COPC con PDAL (`writers.copc`), en el entorno `geo`.

Conserva la escala y el desplazamiento de origen: se leen de la cabecera del archivo subido y se pasan
explícitos al escritor (no se confía en el valor que PDAL elegiría). No reproyecta ni valida CRS: el que
trae el archivo viaja tal cual. El job no tiene parámetros de ingeniería: `parametros` queda vacío salvo
que quien lo invoque declare otros, y entonces deben traer fuente o FIXTURE.
"""

from __future__ import annotations

import json
from pathlib import Path

from jej_topo import cabecera

from jej_worker import topo_comun

TIPO = "COPC"
EXTENSIONES_ENTRADA = {".las", ".laz"}


class EntradaInvalida(ValueError):
    """El archivo de origen no es una nube LAS/LAZ legible, o ya es COPC."""


def ejecutar(
    origen: Path | str,
    destino_dir: Path | str,
    *,
    marco_id: str,
    es_fixture: bool,
    parametros: list[dict] | None = None,
) -> dict:
    """Devuelve `{"derivado": <topo-derivative/1>, "salida": Path, "verificacion": {...}}`."""
    import pdal

    origen, destino_dir = Path(origen), Path(destino_dir)
    if origen.suffix.lower() not in EXTENSIONES_ENTRADA:
        raise EntradaInvalida(f"extensión no admitida: {origen.suffix}")
    try:
        h = cabecera.leer_cabecera(origen)
    except cabecera.ErrorCabecera as e:
        raise EntradaInvalida(str(e)) from e
    if h["formato"] not in ("LAS", "LAZ"):
        raise EntradaInvalida(f"el origen ya es {h['formato']}: no se convierte")
    declarados = topo_comun.validar_parametros(parametros or [], {}, es_fixture)
    destino_dir.mkdir(parents=True, exist_ok=True)
    salida = destino_dir / (origen.stem + ".copc.laz")
    escritor = {"type": "writers.copc", "filename": str(salida)}
    for eje, esc, desp in zip("xyz", h["escala"], h["desplazamiento"], strict=True):
        escritor[f"scale_{eje}"] = esc
        escritor[f"offset_{eje}"] = desp
    pdal.Pipeline(
        json.dumps([{"type": "readers.las", "filename": str(origen)}, escritor])
    ).execute()
    hc = cabecera.leer_cabecera(salida)
    derivado = topo_comun.construir_derivado(
        tipo=TIPO,
        origen=origen,
        marco_id=marco_id,
        es_fixture=es_fixture,
        herramienta={"nombre": "PDAL writers.copc", "version": pdal.info.version},
        parametros=declarados,
        salida=salida,
        formato="COPC",
        sha_origen=h["sha256"],
    )
    return {
        "derivado": derivado,
        "salida": salida,
        "verificacion": {
            "formato": hc["formato"],
            "puntos_origen": h["puntos"],
            "puntos_salida": hc["puntos"],
            "escala_origen": h["escala"],
            "escala_salida": hc["escala"],
            "desplazamiento_origen": h["desplazamiento"],
            "desplazamiento_salida": hc["desplazamiento"],
            "crs_origen": h["crs_declarado"],
            "crs_salida": hc["crs_declarado"],
        },
    }
