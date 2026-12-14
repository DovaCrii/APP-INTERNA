"""Genera los archivos FIXTURE de topografía del paquete (T11, ADR 0034): MDT COG, curvas GeoJSON, sus derivados
`topo-derivative/1` y un QA `qa-control/1`, en `contracts/fixtures/topo/paquete_topo_fx/`.

Necesita el entorno `geo` (PDAL y GDAL): `pixi run -e geo python scripts/gen_topo_paquete_fx.py`. Se ejecuta UNA vez
y su salida se versiona (los bytes del COG dependen de la versión de GDAL); el paquete FIXTURE solo la copia.
Todo es sintético y FIXTURE; no representa ningún sitio.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "server"), str(RAIZ / "worker")]

from jej_worker import topo_curvas, topo_mdt, topo_qa  # noqa: E402
from tests.topo.constructor import cargar_terreno_fx, cota_plano, las_terreno_bytes  # noqa: E402

DESTINO = RAIZ / "contracts" / "fixtures" / "topo" / "paquete_topo_fx"
MARCO = "FX-MARCO-4"  # el de marco_vinculado_fx.json: el paquete con marcos lo trae
FX = "FIXTURE"


def _p(nombre, valor, unidad):
    return {"nombre": nombre, "valor": valor, "unidad": unidad, "fuente": FX}


def _guardar(doc, ruta):
    ruta.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    fx = cargar_terreno_fx()
    DESTINO.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        las = t / "terreno_plano_fx.las"
        las.write_bytes(las_terreno_bytes(fx, "plano", epsg=32719))
        m = topo_mdt.ejecutar(
            las,
            t / "mdt",
            marco_id=MARCO,
            es_fixture=True,
            parametros=[
                _p("resolucion", 1.0, "m"),
                _p("metodo_interpolacion", "idw", "adim"),
                _p("radio_busqueda", 2.0, "m"),
            ],
        )
        c = topo_curvas.ejecutar(
            m["salida"],
            t / "curvas",
            marco_id=MARCO,
            es_fixture=True,
            parametros=[_p("equidistancia", 0.5, "m"), _p("cota_base", 0.0, "m")],
        )
        shutil.copyfile(m["salida"], DESTINO / "mdt_fx.tif")
        shutil.copyfile(c["salida_geojson"], DESTINO / "curvas_fx.geojson")
        dm = json.loads(json.dumps(m["derivado"]))
        dm["salida"]["archivo"] = "mdt_fx.tif"
        dc = json.loads(json.dumps(c["derivado_geojson"]))
        dc["salida"]["archivo"] = "curvas_fx.geojson"
        e0, n0 = fx["origen_e"]["valor"], fx["origen_n"]["valor"]
        pts = [
            {
                "id": f"FX-C{i}",
                "rol": "COMPROBACION",
                "e_m": e0 + de,
                "n_m": n0 + dn,
                "cota_control_m": cota_plano(fx, e0 + de, n0 + dn),
            }
            for i, (de, dn) in enumerate(
                [(4.3, 5.2), (8.7, 11.1), (12.4, 6.6), (15.1, 15.9), (6.0, 14.4)]
            )
        ]
        qa = topo_qa.ejecutar(
            DESTINO / "mdt_fx.tif",
            dm,
            pts,
            marco_puntos=MARCO,
            ids_ajuste=["FX-A1"],
            es_fixture=True,
            parametros=[
                _p("tolerancia_rmse_mm", 20.0, "mm"),
                _p("puntos_comprobacion_min", 4, "puntos"),
            ],
        )
    _guardar(dm, DESTINO / "derivado_mdt.json")
    _guardar(dc, DESTINO / "derivado_curvas.json")
    _guardar(qa, DESTINO / "qa_control.json")
    print("OK", qa["estado"], qa["resultado"])


if __name__ == "__main__":
    main()
