"""Genera los datos locales del visor (FIXTURE) en datos_locales/visor_fx/{v1,v2}/ (fuera de Git).

Uso: pixi run gen-visor-fx. Determinista: 3 corridas dan el mismo SHA de todas las salidas (incluye perfil-v1.json).
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "server"))

from jej_kernel import comparar, contratos, perfil, reglas  # noqa: E402
from jej_kernel.modelo import generar  # noqa: E402

FX = contratos.DIR_FIXTURES
SALIDA = RAIZ / "datos_locales" / "visor_fx"
# Tolerancia C1 del visor: dato FIXTURE con fuente, no una constante del código (decisión D3 del encargo 9).
TOLERANCIA_C1 = RAIZ / "scripts" / "datos_fx" / "c1_tolerancia_fx.json"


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
    # v1 y v2 son las versiones de diseño; v3 y v4 son COPIAS FIXTURE de v1 y v2 que solo sirven
    # para probar el caché de 3 modelos del visor (README §2.1).
    for numero, route, base in ((1, v1, 1), (2, v2, 2), (3, v1, 1), (4, v2, 2)):
        cfg = contratos.cargar_json(FX / "visor_fx" / f"scene_config_fx_v{base}.json")
        if numero != base:
            cfg = {
                **cfg,
                "version": numero,
                "titulo": f"FX-L1 v{numero} (copia FIXTURE de v{base} para probar el caché)",
                "modelo": {k: f"v{numero}/{p.split('/')[-1]}" for k, p in cfg["modelo"].items()},
            }
        contratos.validar("scene-config-1", cfg)
        colores = {c["k"]: c["color"] for c in cfg["capas"]}
        qa = reglas.evaluar(route, parametros, {"proyecto": "FX-PROY", "version": 1})
        salida = generar.generar_modelo(
            route, georef, params_geom, colores, version_numero=numero,
            design_version_numero=numero, qa_informe=qa,
        )  # fmt: skip
        shas = generar.escribir_salidas(salida, SALIDA / f"v{numero}")
        resumen[f"v{numero}"] = shas
        (SALIDA / f"scene-config-v{numero}.json").write_text(
            json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    # Comparación C1 v1 ↔ v2 emitida por el kernel (comparison/1); determinista: mismo route-model y misma tolerancia, mismo JSON.
    tol = contratos.cargar_json(TOLERANCIA_C1)["c1_tol_pos_mm"]
    if tol["unidad"] != "mm" or not tol["fuente"]:
        raise SystemExit("c1_tolerancia_fx.json: la tolerancia necesita unidad mm y fuente")
    c1 = comparar.comparar_c1(v1, v2, tol["valor"], tol["fuente"], "v1", "v2")
    contratos.validar("comparison-1", c1)
    texto_c1 = json.dumps(c1, indent=2, ensure_ascii=False) + "\n"
    (SALIDA / "comparacion-v1-v2.json").write_text(texto_c1, encoding="utf-8")
    resumen["comparacion-v1-v2.json"] = hashlib.sha256(texto_c1.encode("utf-8")).hexdigest()
    # Perfil longitudinal de v1 (kernel `perfil.py`, profile-view-1); determinista.
    p1 = perfil.calcular(v1)
    contratos.validar("profile-view-1", p1)
    texto_p1 = perfil.serializar(p1)
    (SALIDA / "perfil-v1.json").write_text(texto_p1, encoding="utf-8", newline="\n")
    resumen["perfil-v1.json"] = hashlib.sha256(texto_p1.encode("utf-8")).hexdigest()
    (SALIDA / "versiones.json").write_text(
        json.dumps({"versiones": [1, 2, 3, 4]}) + "\n", encoding="utf-8"
    )
    for nombre, origen in (("georef.json", "georef_fx.json"), ("georef-validada.json", None)):
        fuente = lfx / "georef_fx.json" if origen else FX / "visor_fx" / "georef_fx_validada.json"
        (SALIDA / nombre).write_text(fuente.read_text(encoding="utf-8"), encoding="utf-8")
    print(json.dumps(resumen, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
