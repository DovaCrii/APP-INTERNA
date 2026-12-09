"""Genera los datos locales del visor (FIXTURE) en datos_locales/visor_fx/{v1,v2}/ (fuera de Git).

Uso: pixi run gen-visor-fx. Determinista: 3 corridas dan el mismo SHA de las 4 salidas.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "server"))

from jej_kernel import contratos, reglas  # noqa: E402
from jej_kernel.modelo import generar  # noqa: E402

FX = contratos.DIR_FIXTURES
SALIDA = RAIZ / "datos_locales" / "visor_fx"


def aplicar_mods(route: dict, mods: list[dict]) -> dict:
    r = copy.deepcopy(route)
    for m in mods:
        col = r[m["coleccion"]]
        if m["op"] == "set":
            next(e for e in col if e["id"] == m["id"])[m["campo"]] = m["valor"]
        elif m["op"] == "remove":
            col[:] = [e for e in col if e["id"] != m["id"]]
        elif m["op"] == "add":
            col.append(copy.deepcopy(m["elemento"]))
    return r


def main() -> int:
    lfx = FX / "linea_fx"
    v1 = contratos.cargar_json(lfx / "linea_fx_v1.route.json")
    v2 = aplicar_mods(v1, contratos.cargar_json(lfx / "linea_fx_v2.mods.json")["mods"])
    georef = contratos.cargar_json(lfx / "georef_fx.json")
    params_geom = contratos.cargar_json(FX / "visor_fx" / "generador_params_fx.json")
    parametros = contratos.cargar_json(lfx / "parametros_fx.json")["parametros"]
    resumen = {}
    for numero, route in ((1, v1), (2, v2)):
        cfg = contratos.cargar_json(FX / "visor_fx" / f"scene_config_fx_v{numero}.json")
        colores = {c["k"]: c["color"] for c in cfg["capas"]}
        qa = reglas.evaluar(route, parametros, {"proyecto": "FX-PROY", "version": 1})
        salida = generar.generar_modelo(
            route, georef, params_geom, colores, version_numero=numero,
            design_version_numero=numero, qa_informe=qa,
        )  # fmt: skip
        shas = generar.escribir_salidas(salida, SALIDA / f"v{numero}")
        resumen[f"v{numero}"] = shas
    (SALIDA / "scene-config-v1.json").write_text(
        (FX / "visor_fx" / "scene_config_fx_v1.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (SALIDA / "scene-config-v2.json").write_text(
        (FX / "visor_fx" / "scene_config_fx_v2.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    for nombre, origen in (("georef.json", "georef_fx.json"), ("georef-validada.json", None)):
        fuente = lfx / "georef_fx.json" if origen else FX / "visor_fx" / "georef_fx_validada.json"
        (SALIDA / nombre).write_text(fuente.read_text(encoding="utf-8"), encoding="utf-8")
    print(json.dumps(resumen, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
