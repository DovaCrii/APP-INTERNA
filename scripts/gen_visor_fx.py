"""Genera los datos locales del visor (FIXTURE) en datos_locales/visor_fx/{v1,v2}/ (fuera de Git).

Uso: pixi run gen-visor-fx. Determinista: 3 corridas dan el mismo SHA de todas las salidas (incluye perfil-v1.json).
La lógica vive en `server/jej_paquete/visor_fx.py` (la reutiliza `python -m jej_paquete armar`).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "server"))

from jej_kernel import contratos, perfil  # noqa: E402
from jej_paquete.visor_fx import generar_datos_visor  # noqa: E402

SALIDA = RAIZ / "datos_locales" / "visor_fx"


def main() -> int:
    resumen, rutas = generar_datos_visor(SALIDA)
    # Perfil longitudinal de v1 (kernel perfil.py, profile-view-1). Va aqui y no en visor_fx.py: el armado del paquete
    # exige declarar cada archivo en disco y el perfil no es un rol del paquete (no se cambia project-package-1).
    p1 = perfil.calcular(rutas[1])
    contratos.validar("profile-view-1", p1)
    texto_p1 = perfil.serializar(p1)
    (SALIDA / "perfil-v1.json").write_text(texto_p1, encoding="utf-8", newline="\n")
    resumen["perfil-v1.json"] = hashlib.sha256(texto_p1.encode("utf-8")).hexdigest()
    print(json.dumps(resumen, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
