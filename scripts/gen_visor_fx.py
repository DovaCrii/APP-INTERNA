"""Genera los datos locales del visor (FIXTURE) en datos_locales/visor_fx/{v1,v2}/ (fuera de Git).

Uso: pixi run gen-visor-fx. Determinista: 3 corridas dan el mismo SHA de las 4 salidas.
La lógica vive en `server/jej_paquete/visor_fx.py` (la reutiliza `python -m jej_paquete armar`).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "server"))

from jej_paquete.visor_fx import generar_datos_visor  # noqa: E402

SALIDA = RAIZ / "datos_locales" / "visor_fx"


def main() -> int:
    resumen, _ = generar_datos_visor(SALIDA)
    print(json.dumps(resumen, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
