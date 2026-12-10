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
from jej_hidraulica.base import friccion  # noqa: E402
from jej_hidraulica.motor_1d import solver as solver_1d  # noqa: E402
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


def red_hidraulica_sintetica(
    n_tubos: int, semilla: int, demanda_rango: tuple[float, float] = (1e-3, 5e-3)
) -> dict:
    """Red 1D de agua sintética: árbol + cuerdas, un nodo de carga fija. Todos los valores son FIXTURE."""
    rng = np.random.default_rng(semilla)
    n_nodos = int(n_tubos * 0.7)
    desde = list(
        rng.integers(0, np.arange(1, n_nodos))
    )  # árbol: cada nodo i cuelga de uno anterior
    hasta = list(range(1, n_nodos))
    pares = set(zip(desde, hasta, strict=True))
    while len(desde) < n_tubos:
        a, b = sorted(rng.choice(n_nodos, size=2, replace=False))
        if (a, b) not in pares:
            pares.add((a, b))
            desde.append(int(a))
            hasta.append(int(b))
    n = len(desde)
    demanda = np.where(
        rng.random(n_nodos) < 0.5, rng.uniform(demanda_rango[0], demanda_rango[1], n_nodos), 0.0
    )
    demanda[0] = 0.0
    return {
        "desde": np.array(desde, dtype=int),
        "hasta": np.array(hasta, dtype=int),
        "n_nodos": n_nodos,
        "L": rng.uniform(20.0, 200.0, n),
        "D": rng.choice([0.063, 0.08, 0.1, 0.15], n),
        "eps": np.full(n, 1.5e-6),
        "K": rng.uniform(0.0, 1.0, n),
        "demanda": demanda,
    }


def _caso_hid_red_sint(
    n_tubos: int,
    metodo: str = "COLEBROOK_SIN_INTERPOLAR",
    demanda_rango: tuple[float, float] = (1e-3, 5e-3),
):
    r = red_hidraulica_sintetica(n_tubos, 11, demanda_rango)
    # FIXTURE sintéticos: agua, g y límites de régimen de prueba (no son datos de ingeniería reales)
    kw = dict(rho=998.0, mu=1.0e-3, g=9.81, re_lam_max=2000.0, re_turb_min=4000.0,
              tol_colebrook=1e-14, max_iter_colebrook=100,
              metodo_transicion=metodo)  # fmt: skip

    def ley(q):
        p = friccion.perdida_tuberia(q, r["L"], r["D"], r["eps"], r["K"], **kw)
        return p.h_m, p.dh

    def correr():
        return solver_1d.resolver(
            r["desde"], r["hasta"], r["n_nodos"], ley, r["demanda"], [0], [150.0], 1e-12, 100
        )

    return correr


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

    correr_hid = _caso_hid_red_sint(1000)
    sol_hid = correr_hid()
    casos.append(_fila("hid_red_sint_1000", _tiempo(correr_hid)))
    casos[-1]["verificacion"] = {
        "tubos": 1000,
        "convergido": sol_hid.convergido,
        "iteraciones": sol_hid.iteraciones,
        "residuo_continuidad_m3_s": sol_hid.residuo_continuidad_m3_s,
    }

    # H1b: demanda baja (muchos tubos en la banda de transición), informativo y con campo `convergido`.
    # El método antiguo no converge aquí; HERMITE_CUBICA_RE sí (ADR 0026). Sin umbral.
    correr_baja = _caso_hid_red_sint(1000, "HERMITE_CUBICA_RE", (1e-4, 5e-4))
    sol_baja = correr_baja()
    casos.append(_fila("hid_red_sint_1000_baja_demanda", _tiempo(correr_baja)))
    casos[-1]["verificacion"] = {
        "tubos": 1000,
        "metodo_transicion": "HERMITE_CUBICA_RE",
        "convergido": sol_baja.convergido,
        "iteraciones": sol_baja.iteraciones,
        "residuo_continuidad_m3_s": sol_baja.residuo_continuidad_m3_s,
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
