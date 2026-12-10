"""CLI: python -m jej_hidraulica calcular --caso CASO.json --rutas RUTA... --salida RESULTADO.json

Códigos de salida: 0 CALCULADO; 1 NO_EVALUADO o NO_CONVERGIDO (el resultado se escribe);
3 OBSOLETO (se escribe un resultado sin cálculo); 2 error de entrada (no se escribe resultado).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from jej_kernel import contratos

from jej_hidraulica import catalogo, resultado
from jej_hidraulica.base import red as R
from jej_hidraulica.base.valores import verificar_datos
from jej_hidraulica.errores import CasoObsoleto, ErrorHidraulico
from jej_hidraulica.motor_1d.calculo import calcular


def ejecutar(ruta_caso: Path, rutas: list[Path], salida: Path) -> int:
    caso = contratos.cargar_json(ruta_caso)
    verificar_datos(caso, "caso")
    contratos.validar("hydraulic-case-1", caso)
    cats = catalogo.cargar_catalogos(ruta_caso.parent, caso["catalogos"])
    mapa = R.leer_rutas(rutas)
    try:
        red = R.construir_red(caso, mapa, cats)
    except CasoObsoleto as e:
        fx = any(mapa[lin["id"]]["es_fixture"] for lin in caso["lineas"] if lin["id"] in mapa)
        res = resultado.resultado_obsoleto(caso, cats, e, fx)
        resultado.escribir(res, salida)
        print(f"OBSOLETO: {e}", file=sys.stderr)
        return 3
    res = resultado.construir_resultado(red, calcular(red))
    resultado.escribir(res, salida)
    print(f"{res['estado']} sha256={res['resultado_sha256']}")
    return 0 if res["estado"] == "CALCULADO" else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m jej_hidraulica", description=__doc__)
    sub = ap.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("calcular", help="calcula un caso hidráulico 1D de agua")
    c.add_argument("--caso", required=True, type=Path)
    c.add_argument("--rutas", required=True, nargs="+", type=Path, help="route-models o carpetas")
    c.add_argument("--salida", required=True, type=Path)
    a = ap.parse_args(argv)
    try:
        return ejecutar(a.caso, a.rutas, a.salida)
    except (ErrorHidraulico, contratos.ContratoInvalido, OSError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
