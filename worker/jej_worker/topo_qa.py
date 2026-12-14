"""Job `topo_qa` (T9, ADR 0034): QA de control vertical de un MDT con puntos de COMPROBACION.

Lee el MDT (COG) con GDAL, toma su marco del derivado `topo-derivative/1` (no del archivo) y delega el cálculo en
el kernel (`jej_kernel.topo_qa`). Tolerancia y mínimo de puntos se declaran siempre con fuente o FIXTURE; no hay
valores por omisión. Escribe un informe `qa-control/1` (nunca una declaración ni una validación de norma).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from jej_kernel import contratos, topo_qa
from jej_topo.cabecera import sha256_archivo

from jej_worker import topo_comun, topo_mdt

REQUERIDOS = {"tolerancia_rmse_mm": (int, float), "puntos_comprobacion_min": int}


def sha_puntos(puntos: list[dict]) -> str:
    """SHA-256 del JSON canónico (claves ordenadas, sin espacios) de la lista de puntos."""
    texto = json.dumps(puntos, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def ejecutar(
    mdt: Path | str,
    derivado_mdt: dict,
    puntos: list[dict],
    *,
    marco_puntos: str,
    ids_ajuste,
    es_fixture: bool,
    parametros: list[dict],
    destino: Path | str | None = None,
) -> dict:
    """Devuelve el informe `qa-control/1` (validado) y, si hay `destino`, lo escribe en esa ruta .json.

    `derivado_mdt` debe ser el derivado del propio MDT: su `salida.sha256` ha de coincidir con el archivo."""
    mdt = Path(mdt)
    contratos.validar("topo-derivative-1", derivado_mdt)
    sha_mdt = sha256_archivo(mdt)
    if derivado_mdt["tipo"] != "MDT_COG" or derivado_mdt["salida"]["sha256"] != sha_mdt:
        raise topo_comun.ParametroInvalido(
            "el derivado no corresponde a este MDT (tipo o SHA-256 de salida)"
        )
    if derivado_mdt["es_fixture"] != es_fixture:
        raise topo_comun.ParametroInvalido("es_fixture del QA difiere del del derivado del MDT")
    declarados = topo_comun.validar_parametros(parametros, REQUERIDOS, es_fixture)
    p = {d["nombre"]: d["valor"] for d in declarados}
    g = topo_mdt.leer_mdt(mdt)
    r = topo_qa.qa_control(
        puntos,
        celdas=g["celdas"],
        origen=g["origen"],
        ancho_celda_m=g["ancho_celda_m"],
        alto_celda_m=g["alto_celda_m"],
        nodata=g["nodata"],
        marco_mdt=derivado_mdt["marco_id"],
        marco_puntos=marco_puntos,
        ids_ajuste=ids_ajuste,
        tolerancia_rmse_mm=p["tolerancia_rmse_mm"],
        puntos_minimos=p["puntos_comprobacion_min"],
    )
    sha_p = sha_puntos(puntos)
    doc = {
        "schema": "jej.qa-control/1",
        "id": f"QA-{sha_mdt[:8]}-{sha_p[:8]}".upper(),
        "es_fixture": es_fixture,
        "estado": r["estado"],
        "motivo": r["motivo"],
        "marco_id": r["marco_id"],
        "marco_puntos_id": r["marco_puntos_id"],
        "origen": {"mdt_sha256": sha_mdt, "puntos_sha256": sha_p},
        "metodo": {
            "nombre": "RMSE_Z",
            "muestreo": "CELDA_CONTENEDORA",
            "referencia": topo_qa.REFERENCIA_METODO,
        },
        "parametros": declarados,
        "ids_ajuste_declarados": sorted(ids_ajuste),
        "puntos": r["puntos"],
        "resultado": r["resultado"],
        "que_no_demuestra": list(topo_qa.QUE_NO_DEMUESTRA),
    }
    contratos.validar("qa-control-1", doc)
    if destino is not None:
        topo_comun.escribir_derivado(doc, Path(destino))
    return doc
