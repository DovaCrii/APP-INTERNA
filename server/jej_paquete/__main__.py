"""CLI: python -m jej_paquete armar --fx --salida DIR | validar --paquete DIR

Códigos de salida: 0 correcto; 1 el paquete no valida; 2 error de entrada o de armado.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from jej_kernel import contratos

from jej_paquete import armar


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m jej_paquete", description=__doc__)
    sub = ap.add_subparsers(dest="orden", required=True)
    a = sub.add_parser("armar", help="arma un paquete project-package/1")
    a.add_argument(
        "--fx", action="store_true", help="datos FIXTURE sintéticos (único modo por ahora)"
    )
    a.add_argument("--salida", required=True, type=Path)
    a.add_argument("--sin-hidraulica", action="store_true")
    a.add_argument(
        "--con-marcos",
        action="store_true",
        help="suma marcos de levantamiento y vínculo FIXTURE (ADR 0032)",
    )
    a.add_argument(
        "--con-topografia",
        action="store_true",
        help="suma derivados de Topografía y un QA de control FIXTURE (ADR 0034)",
    )
    v = sub.add_parser("validar", help="valida un paquete en disco")
    v.add_argument("--paquete", required=True, type=Path)
    args = ap.parse_args(argv)
    try:
        if args.orden == "armar":
            if not args.fx:
                print("ERROR: solo está implementado --fx (datos sintéticos)", file=sys.stderr)
                return 2
            p = armar.armar_fx(
                args.salida,
                hidraulica=not args.sin_hidraulica,
                marcos=args.con_marcos,
                topografia=args.con_topografia,
            )
            print(f"OK indice_sha256={p['indice_sha256']} archivos={len(p['archivos'])}")
            return 0
        problemas = armar.validar(args.paquete)
        for x in problemas:
            print(f"- {x}", file=sys.stderr)
        print("OK" if not problemas else f"{len(problemas)} problema(s)")
        return 0 if not problemas else 1
    except (armar.ErrorPaquete, contratos.ContratoInvalido, OSError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
