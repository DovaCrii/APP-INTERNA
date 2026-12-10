"""Resume resultados/<etiqueta>.jsonl en una tabla Markdown (mediana de las repeticiones).

Uso: python resumen.py matriz [pgnopool ...]
Celda p95 = mediana de los p95 de las repeticiones [mín-máx]. PASA si TODAS las repeticiones
cumplen p95 <= 200 ms en lista, alta y PATCH condicional.
"""

import json
import statistics
import sys
from pathlib import Path

UMBRAL = 200
RES = Path(__file__).resolve().parent / "resultados"


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def fmt(x):
    return "-" if x is None else f"{x:.0f}"


def main():
    regs = []
    for et in sys.argv[1:] or ["matriz"]:
        archivo = RES / f"{et}.jsonl"
        regs += [json.loads(ln) for ln in archivo.read_text(encoding="utf-8").splitlines()]
    grupos: dict = {}
    for r in regs:
        grupos.setdefault((r["motor"], r["jobs"], r["n"]), []).append(r)
    print(
        "| Motor | Jobs | Filas | Reps | Lista p50 | Lista p95 [mín-máx] | Alta p50 | Alta p95 "
        "[mín-máx] | PATCH p50 | PATCH p95 [mín-máx] | 5xx/locked | 409 | Filas jobs +| Veredicto |"
    )
    print("|" + "---|" * 14)
    for (motor, jobs, n), rs in sorted(
        grupos.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])
    ):
        celdas = []
        pasa = True
        for k in ("list", "create", "patch"):
            p50 = med([r["carga"]["latencia_ms"][k]["p50"] for r in rs])
            p95s = [r["carga"]["latencia_ms"][k]["p95"] for r in rs]
            p95s = [p for p in p95s if p is not None]
            pasa &= bool(p95s) and max(p95s) <= UMBRAL
            celdas += [fmt(p50), f"{fmt(med(p95s))} [{fmt(min(p95s))}-{fmt(max(p95s))}]"]
        e5 = sum(r["carga"]["errores"]["5xx"] + r["carga"]["errores"]["locked"] for r in rs)
        e409 = sum(r["carga"]["errores"]["409"] for r in rs)
        extra = med([r["bd"]["filas_jobresult"] - n for r in rs])
        print(
            f"| {motor} | {'con' if jobs else 'sin'} | {n:,} | {len(rs)} | "
            + " | ".join(celdas)
            + f" | {e5} | {e409} | {fmt(extra)} | {'PASA' if pasa else 'NO PASA'} |"
        )


main()
