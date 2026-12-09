"""Arnés de bench (encargo 1): solo línea base, sin umbrales que fallen.

Uso: pixi run bench   ->  bench/resultados/AAAA-MM-DD_<commit>.json
Cada caso se repite 5 veces; se informa mediana y p95 (con n=5, p95 = el máximo).
"""

from __future__ import annotations

import datetime
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "server"))
sys.path.insert(0, str(RAIZ / "bench"))

import numpy as np  # noqa: E402
from generar_sintetico import linea_sintetica, mover_fraccion  # noqa: E402
from jej_kernel import comparar, contratos, geo, plano_rapido, reglas  # noqa: E402

REPS = 5


def _tiempo(fn) -> list[float]:
    fn()  # calentamiento (no se cuenta)
    out = []
    for _ in range(REPS):
        t = time.perf_counter()
        fn()
        out.append((time.perf_counter() - t) * 1000.0)
    return out


def _fila(id_: str, ms: list[float]) -> dict:
    ms_orden = sorted(ms)
    return {
        "id": id_,
        "mediana_ms": round(statistics.median(ms), 3),
        "p95_ms": round(ms_orden[min(len(ms_orden) - 1, int(len(ms_orden) * 0.95))], 3),
        "n": len(ms),
    }


def _commit() -> str:
    try:
        h = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True, text=True
        ).stdout.strip()
        sucio = subprocess.run(
            ["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True
        ).stdout.strip()
        return h + ("-dirty" if sucio else "")
    except Exception:  # noqa: BLE001
        return "sin-git"


def _equipo() -> dict:
    return {
        "so": platform.platform(),
        "cpu": platform.processor(),
        "cpus_logicas": os.cpu_count(),
        "python": platform.python_version(),
        "numpy": np.__version__,
    }


def main() -> int:
    lfx = contratos.DIR_FIXTURES / "linea_fx"
    route = contratos.cargar_json(lfx / "linea_fx_v1.route.json")
    params = contratos.cargar_json(lfx / "parametros_fx.json")["parametros"]
    ref = {"proyecto": "FX-PROY", "version": 1}
    vista = contratos.cargar_json(contratos.DIR_FIXTURES / "dibujo" / "vista_planta_fx.json")
    marco = geo.Marco(489573.0, 7456835.0, 2230.0, 30.0, 0.9996)
    rng = np.random.default_rng(1)
    puntos = rng.uniform(-1e6, 1e6, size=(1_000_000, 3))

    a = linea_sintetica(10_000, 42)
    b = mover_fraccion(a, 0.01, 50.0, 7)

    casos = []
    casos.append(_fila("geo_lote_1M", _tiempo(lambda: geo.escena_a_proyectado_lote(puntos, marco))))
    casos.append(
        _fila(
            "qa_fx_x1000",
            _tiempo(lambda: [reglas.evaluar(route, params, ref) for _ in range(1000)]),
        )
    )
    resumen_c1 = {}

    def _c1():
        c = comparar.comparar_c1(a, b, 10.0, "FIXTURE")
        resumen_c1.update(c["resumen"])

    casos.append(_fila("c1_sintetico_20k", _tiempo(_c1)))
    casos[-1]["verificacion"] = {
        "resumen": resumen_c1,
        "elementos_totales": sum(resumen_c1.values()),
    }

    with tempfile.TemporaryDirectory() as tmp:
        destino = Path(tmp) / "planta.dxf"
        casos.append(
            _fila("plano_planta_fx", _tiempo(lambda: plano_rapido.generar(route, vista, destino)))
        )

    salida = {
        "fecha": datetime.date.today().isoformat(),
        "commit": _commit(),
        "equipo": _equipo(),
        "nota": "Línea base del encargo 1; sin umbrales. Datos sintéticos (FIXTURE).",
        "casos": casos,
    }
    destino_json = RAIZ / "bench" / "resultados" / f"{salida['fecha']}_{salida['commit']}.json"
    destino_json.parent.mkdir(parents=True, exist_ok=True)
    destino_json.write_text(
        json.dumps(salida, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(salida, indent=2, ensure_ascii=False))
    print(f"-> {destino_json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
