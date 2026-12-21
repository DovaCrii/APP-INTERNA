"""Generador determinista del fixture `vuelo_fx` (Encargo 21, T4). TODO es FIXTURE sintético.

Escribe una carpeta con la forma de una salida `vuelo-ppk` de AeroGeo (manifiesto, hallazgos, fotos.csv, fotos.geojson,
vuelo.gpkg opaco) con EPSG sintéticos 9900xx. Nada de los vuelos reales. Repetirlo no deja diff.

    pixi run python scripts/datos_fx/aerogeo/generar_vuelo_fx.py
        # reescribe scripts/datos_fx/aerogeo/vuelo_fx y contracts/fixtures/aerogeo_flight/{valido,sin_proyectada}.json
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path

DESTINO_POR_OMISION = Path(__file__).resolve().parent / "vuelo_fx"

EPSG_GEOGRAFICO = 990001  # FIXTURE: no existe en el registro EPSG
EPSG_PROYECTADO = 990002  # FIXTURE
EPSG_VERTICAL = 990003  # FIXTURE
MODELO_GEOIDE = "FIXTURE-GEOIDE"
ALTURA = f"ortométrica ({MODELO_GEOIDE})"

# Cabecera de `fotos.csv` de AeroGeo (docs/topo/VUELO_AEROGEO_COLUMNAS.md §1), con las tres proyectadas al final.
BASE = (
    "foto", "disparo", "lat", "lon", "altura_m", "referencia_de_altura", "sdn_m", "sde_m", "sdu_m", "calidad",
    "t_gps_s", "desfase_antena_n_mm", "desfase_antena_e_mm", "desfase_antena_v_mm", "desfase_aplicado",
    "gimbal_guinada_deg", "gimbal_cabeceo_deg", "gimbal_alabeo_deg", "motivo", "codigo_motivo", "marco",
    "realizacion", "epoca", "epsg_geografico", "tipo_altura", "modelo_geoide",
)  # fmt: skip
PROYECTADAS = ("este_m", "norte_m", "epsg_proyectado")
_REF = ("FIXTURE-MARCO", "FIXTURE realizacion", "2000.0000", str(EPSG_GEOGRAFICO))
_ALT = ("ortométrica", MODELO_GEOIDE)


def _fila(foto, disparo, lat, lon, h, calidad, t, motivo, codigo, e, n):
    comunes = [
        foto, disparo, lat, lon, h, ALTURA, "0.0100" if lat else "", "0.0100" if lat else "",
        "0.0200" if lat else "", calidad, t, "0.0", "0.0", "0.0", "no", "", "", "", motivo, codigo, *_REF, *_ALT,
    ]  # fmt: skip
    return comunes, [e, n, str(EPSG_PROYECTADO)]


FILAS = [
    _fila("FX_0001.JPG", "1", "10.000000000", "20.000000000", "100.1235", "fija", "100000.500000", "", "", "500000.1235", "4000000.5000"),
    _fila("FX_0002.JPG", "2", "10.000100000", "20.000100000", "100.2000", "flotante", "100001.500000", "", "", "500010.0001", "4000010.0010"),
    _fila("FX_0003.JPG", "3", "10.000200000", "20.000200000", "100.3000", "fija", "100002.500000", "", "", "500020.0000", "4000020.0000"),
    _fila("FX_0004.JPG", "4", "", "", "", "", "100003.500000", "en un hueco de la trayectoria", "en_hueco", "", ""),
]  # fmt: skip


def _csv(con_proyectada: bool) -> bytes:
    sal = io.StringIO()
    w = csv.writer(sal, lineterminator="\n")
    w.writerow((*BASE, *PROYECTADAS) if con_proyectada else BASE)
    for comunes, proy in FILAS:
        w.writerow([*comunes, *proy] if con_proyectada else comunes)
    return sal.getvalue().encode("utf-8")


def _geojson() -> bytes:
    feats = [
        {"type": "Feature", "properties": {"foto": c[0], "disparo": c[1]}, "geometry": None}
        for c, _ in FILAS
    ]
    return (json.dumps({"type": "FeatureCollection", "features": feats}, indent=2) + "\n").encode(
        "utf-8"
    )


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def construir(destino: Path, *, con_proyectada: bool = True) -> Path:
    """Escribe la carpeta `destino` y devuelve la ruta del manifiesto."""
    destino.mkdir(parents=True, exist_ok=True)
    contenidos = {
        "fotos.csv": _csv(con_proyectada),
        "fotos.geojson": _geojson(),
        "hallazgos.json": (
            json.dumps({"esquema": "aerogeo/hallazgos@1", "trabajo": "FX-VUELO-1", "generado": "2026-01-01T00:01:00Z",
                        "hallazgos": []}, indent=2) + "\n"
        ).encode("utf-8"),
        "vuelo.gpkg": b"FIXTURE: contenido opaco; la plataforma no lo lee (D-A3)\n",
    }  # fmt: skip
    for nombre, datos in contenidos.items():
        (destino / nombre).write_bytes(datos)
    referencia = {
        "marco": "FIXTURE-MARCO",
        "realizacion": "FIXTURE realizacion",
        "epoca": 2000.0,
        "epsg_geografico": EPSG_GEOGRAFICO,
        "origen": "base_declarada",
        "altura": ALTURA,
        "modelo_geoide": MODELO_GEOIDE,
        "altura_unidad": "m",
    }
    if con_proyectada:
        referencia["entrega_proyectada"] = {
            "epsg": EPSG_PROYECTADO,
            "nombre": "FIXTURE proyectado",
            "realizacion": "FIXTURE realizacion",
            "epsg_geografico": EPSG_GEOGRAFICO,
            "via": "conversion",
            "columnas": list(PROYECTADAS),
            "archivos": ["fotos.csv", "vuelo.gpkg:fotos", "vuelo.gpkg:trayectoria"],
            "altura": ALTURA,
            "epsg_vertical": EPSG_VERTICAL,
        }
    manifiesto = {
        "esquema": "aerogeo/manifiesto@1",
        "id_trabajo": "FX-VUELO-1",
        "herramienta": "vuelo-ppk",
        "version": "0.0.0-fixture",
        "versiones": {"aerogeo": "0.0.0-fixture"},
        "inicio": "2026-01-01T00:00:00Z",
        "fin": "2026-01-01T00:01:00Z",
        "parametros": {},
        "entradas": [
            {
                "rol": "rover",
                "ruta": "rover.obs",
                "sha256": "2" * 64,
                "huella": "sha256",
                "detalle": {},
            }
        ],
        "referencia": referencia,
        "escala_tiempo": None,
        "altura_antena": None,
        "confirmaciones": [],
        "externos": [],
        "productos": [],
        "resumen": {},
        "salidas": ["manifiesto.json", *sorted(contenidos)],
        "archivos_salida": [
            {"ruta": n, "bytes": len(d), "sha256": sha(d), "verificado_por": "FIXTURE: relectura"}
            for n, d in sorted(contenidos.items())
        ],
        "estado": "ok",
        "motivo": None,
        "codigo_motivo": None,
    }
    ruta = destino / "manifiesto.json"
    ruta.write_bytes((json.dumps(manifiesto, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return ruta


PROCEDENCIA_FX = {"tipo": "ARBOL", "version": "0.0.0-fixture", "sha256": "ab" * 32}
DESTINO_CONTRATOS = (
    Path(__file__).resolve().parents[3] / "contracts" / "fixtures" / "aerogeo_flight"
)


def documentos_de_contrato(trabajo: Path) -> dict[str, bytes]:
    """Los dos documentos `jej.aerogeo-flight/1` de los fixtures, ingeridos con el worker (`valido`, `sin_proyectada`)."""
    from jej_worker.aerogeo_vuelo import ingerir_vuelo

    salida = {}
    for nombre, con in (("valido", True), ("sin_proyectada", False)):
        construir(trabajo / nombre, con_proyectada=con)
        doc = ingerir_vuelo(trabajo / nombre, procedencia=PROCEDENCIA_FX, es_fixture=True)
        salida[f"{nombre}.json"] = (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode(
            "utf-8"
        )
    return salida


if __name__ == "__main__":
    import sys
    import tempfile

    sys.path[:0] = [
        str(Path(__file__).resolve().parents[3] / "server"),
        str(Path(__file__).resolve().parents[3] / "worker"),
    ]
    print(construir(DESTINO_POR_OMISION))
    DESTINO_CONTRATOS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for nombre, datos in documentos_de_contrato(Path(tmp)).items():
            (DESTINO_CONTRATOS / nombre).write_bytes(datos)
            print(DESTINO_CONTRATOS / nombre)
