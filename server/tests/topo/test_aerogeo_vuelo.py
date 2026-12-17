"""Encargo 21 (ADR 0045): vuelo AeroGeo como candidato. Todo sintético (EPSG 9900xx); no importa código de AeroGeo."""

import csv
import importlib.util
import io
import json
import re
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
FX = RAIZ / "scripts" / "datos_fx" / "aerogeo" / "vuelo_fx"
GEN = RAIZ / "scripts" / "datos_fx" / "aerogeo" / "generar_vuelo_fx.py"

_spec = importlib.util.spec_from_file_location("generar_vuelo_fx", GEN)
generador = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generador)

RANGO_FIXTURE = range(990000, 990100)  # 9900xx: códigos que NO existen en el registro EPSG


def epsg_fuera_de_fixture(carpeta: Path) -> list[str]:
    """Hallazgos: todo `epsg*` entero (JSON), toda columna `epsg*` (CSV) y todo texto «EPSG:n» debe ser 9900xx."""
    hallazgos: list[str] = []

    def en_json(obj, donde):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k.startswith("epsg") and isinstance(v, int) and v not in RANGO_FIXTURE:
                    hallazgos.append(f"{donde}: {k}={v}")
                en_json(v, donde)
        elif isinstance(obj, list):
            for v in obj:
                en_json(v, donde)

    for f in sorted(carpeta.rglob("*")):
        if not f.is_file():
            continue
        texto = f.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"EPSG\s*:\s*(\d+)", texto):
            if int(m.group(1)) not in RANGO_FIXTURE:
                hallazgos.append(f"{f.name}: EPSG:{m.group(1)}")
        if f.suffix in (".json", ".geojson"):
            en_json(json.loads(texto), f.name)
        elif f.suffix == ".csv":
            for fila in csv.DictReader(io.StringIO(texto)):
                for k, v in fila.items():
                    if k.startswith("epsg") and v.isdigit() and int(v) not in RANGO_FIXTURE:
                        hallazgos.append(f"{f.name}: {k}={v}")
    return hallazgos


def test_fixture_sin_epsg_reales():
    assert epsg_fuera_de_fixture(FX) == []


def test_control_negativo_11_fixture_con_epsg_real_falla(tmp_path):
    for origen in ("csv", "manifiesto", "texto"):
        copia = tmp_path / origen
        shutil.copytree(FX, copia)
        if origen == "csv":
            f = copia / "fotos.csv"
            f.write_text(f.read_text(encoding="utf-8").replace("990002", "20049"), encoding="utf-8")
        elif origen == "manifiesto":
            f = copia / "manifiesto.json"
            f.write_text(f.read_text(encoding="utf-8").replace("990003", "5773"), encoding="utf-8")
        else:
            (copia / "hallazgos.json").write_text('{"nota": "EPSG:32719"}', encoding="utf-8")
        assert epsg_fuera_de_fixture(copia), origen


def test_el_generador_es_determinista_y_no_deja_diff(tmp_path):
    generador.construir(tmp_path / "otra")
    for f in sorted(FX.iterdir()):
        assert (tmp_path / "otra" / f.name).read_bytes() == f.read_bytes(), f.name
