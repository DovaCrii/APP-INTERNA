"""Datos locales del visor (FIXTURE) en {v1..v4}/, scene-config-v{n}.json, comparación C1 y georef.

Es la lógica que antes vivía en `scripts/gen_visor_fx.py` (que ahora solo la invoca) y que
reutiliza `jej_paquete.armar`: una sola implementación, determinista (mismo SHA en cada corrida).
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from jej_kernel import comparar, contratos, reglas
from jej_kernel.modelo import generar

RAIZ = Path(__file__).resolve().parents[2]
FX = contratos.DIR_FIXTURES
# Tolerancia C1 del visor: dato FIXTURE con fuente, no una constante del código (decisión D3 del encargo 9).
TOLERANCIA_C1 = RAIZ / "scripts" / "datos_fx" / "c1_tolerancia_fx.json"
# (número de versión, versión de diseño base). v3 y v4 son COPIAS FIXTURE de v1 y v2 que solo sirven
# para probar el caché de 3 modelos del visor (README §2.1).
VERSIONES = ((1, 1), (2, 2), (3, 1), (4, 2))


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


def generar_datos_visor(salida: Path) -> tuple[dict, dict[int, dict]]:
    """Escribe los datos del visor en `salida`. Devuelve (resumen de SHA por salida, route por versión)."""
    salida = Path(salida)
    lfx = FX / "linea_fx"
    v1 = contratos.cargar_json(lfx / "linea_fx_v1.route.json")
    v2 = aplicar_mods(v1, contratos.cargar_json(lfx / "linea_fx_v2.mods.json")["mods"])
    georef = contratos.cargar_json(lfx / "georef_fx.json")
    params_geom = contratos.cargar_json(FX / "visor_fx" / "generador_params_fx.json")
    parametros = contratos.cargar_json(lfx / "parametros_fx.json")["parametros"]
    resumen: dict[str, object] = {}
    rutas: dict[int, dict] = {}
    for numero, base in VERSIONES:
        route = v1 if base == 1 else v2
        rutas[numero] = route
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
        modelo = generar.generar_modelo(
            route, georef, params_geom, colores, version_numero=numero,
            design_version_numero=numero, qa_informe=qa,
        )  # fmt: skip
        shas = generar.escribir_salidas(modelo, salida / f"v{numero}")
        resumen[f"v{numero}"] = shas
        (salida / f"scene-config-v{numero}.json").write_text(
            json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    # Comparación C1 v1 ↔ v2 emitida por el kernel (comparison/1); determinista: mismo route-model y misma tolerancia, mismo JSON.
    tol = contratos.cargar_json(TOLERANCIA_C1)["c1_tol_pos_mm"]
    if tol["unidad"] != "mm" or not tol["fuente"]:
        raise SystemExit("c1_tolerancia_fx.json: la tolerancia necesita unidad mm y fuente")
    c1 = comparar.comparar_c1(v1, v2, tol["valor"], tol["fuente"], "v1", "v2")
    contratos.validar("comparison-1", c1)
    texto_c1 = json.dumps(c1, indent=2, ensure_ascii=False) + "\n"
    (salida / "comparacion-v1-v2.json").write_text(texto_c1, encoding="utf-8")
    resumen["comparacion-v1-v2.json"] = hashlib.sha256(texto_c1.encode("utf-8")).hexdigest()
    (salida / "versiones.json").write_text(
        json.dumps({"versiones": [n for n, _ in VERSIONES]}) + "\n", encoding="utf-8"
    )
    # EXCEPCION EXPLICITA (H2): georef_fx_validada.json afirma validacion VALIDADO con epsg null, incoherente
    # con R2 (georref_estado.verificar_georeference lo rechaza). Se mantiene tal cual porque el visor y sus E2E
    # dependen de este fixture y cambiarlo altera contracts/ y el indice_sha256 del paquete; no se aplica R2 a
    # este archivo en armar.validar. Pendiente con el visor (T10 de la ficha G1). Fijado por
    # test_georef_fx_validada_es_excepcion_explicita_del_paquete.
    for nombre, origen in (("georef.json", "georef_fx.json"), ("georef-validada.json", None)):
        fuente = lfx / "georef_fx.json" if origen else FX / "visor_fx" / "georef_fx_validada.json"
        (salida / nombre).write_text(fuente.read_text(encoding="utf-8"), encoding="utf-8")
    return resumen, rutas
