"""Genera los datos locales del visor (FIXTURE) en datos_locales/visor_fx/{v1,v2}/ (fuera de Git).

Uso: pixi run gen-visor-fx. Determinista: 3 corridas dan el mismo SHA de todas las salidas (incluye perfil-v1.json).
La lógica vive en `server/jej_paquete/visor_fx.py` (la reutiliza `python -m jej_paquete armar`).
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "server"))

from jej_kernel import comparar, contratos, geo, georref_estado, perfil  # noqa: E402
from jej_kernel import vinculo as kvinculo  # noqa: E402
from jej_paquete import armar  # noqa: E402
from jej_paquete.visor_fx import (  # noqa: E402
    TOLERANCIA_C1,
    aplicar_mods,
    generar_datos_visor,
)

SALIDA = RAIZ / "datos_locales" / "visor_fx"
# Archivos generados y versionados (E24b): la tabla de permisos del visor y los oráculos del kernel para Vitest.
PERMISOS_TS = RAIZ / "web-viewer" / "src" / "app" / "permisos.ts"
ORACULO_PERMISOS = RAIZ / "web-viewer" / "test" / "datos" / "permisos_kernel.json"
ORACULO_VINCULO = RAIZ / "web-viewer" / "test" / "datos" / "vinculo_kernel.json"
ORACULO_COMPARABLES = RAIZ / "web-viewer" / "test" / "datos" / "comparables_kernel.json"
ORACULO_C1_VINCULO = RAIZ / "web-viewer" / "test" / "datos" / "comparacion_vinculo_kernel.json"
MARCOS_ORACULO = (
    "pendiente",
    "sin_georref",
    "local",
    "vinculado",
    "epsg_declarado",
    "epsg_validado",
)


def _json(x: object) -> str:
    return json.dumps(x, indent=2, ensure_ascii=False) + "\n"


def texto_oraculo_comparables() -> str:
    """`comparables()` del kernel para los 36 pares de marcos FIXTURE, con y sin el vínculo."""
    d = contratos.DIR_FIXTURES / "georref"
    marcos = [contratos.cargar_json(d / f"marco_{n}_fx.json") for n in MARCOS_ORACULO]
    vinculo = contratos.cargar_json(d / "vinculo_fx.json")
    return _json(
        [
            {
                "a": a["id"],
                "b": b["id"],
                "con_vinculo": con,
                **georref_estado.comparables(a, b, [vinculo] if con else []),
            }
            for a in marcos
            for b in marcos
            for con in (False, True)
        ]
    )


def texto_oraculo_c1_vinculo() -> str:
    """C1 con vínculo calculada por el kernel: v2 llevada al marco 5 y comparada contra v1 (marco 4)."""
    lfx = contratos.DIR_FIXTURES / "linea_fx"
    v1 = contratos.cargar_json(lfx / "linea_fx_v1.route.json")
    v2 = aplicar_mods(v1, contratos.cargar_json(lfx / "linea_fx_v2.mods.json")["mods"])
    vinculo = contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / "vinculo_fx.json")
    for nodo in v2["nodos"]:
        nodo["e_m"], nodo["n_m"], nodo["el_m"] = kvinculo.aplicar(
            vinculo["parametros"], (nodo["e_m"], nodo["n_m"], nodo["el_m"])
        )
    tol = contratos.cargar_json(TOLERANCIA_C1)["c1_tol_pos_mm"]
    c1 = comparar.comparar_c1_con_marcos(
        v1, v2, "FX-MARCO-4", "FX-MARCO-5", tol["valor"], tol["fuente"], "v1", "v2", [vinculo]
    )
    contratos.validar("comparison-1", c1)
    return _json(c1)


def texto_permisos_ts() -> str:
    """`permisos.ts` desde la matriz única (ADR 0032): nada se escribe a mano en el visor."""
    matriz = contratos.cargar_json(georref_estado.MATRIZ)["permisos"]
    claves = list(matriz[georref_estado.ESTADOS[0]])
    tipos = {k: " | ".join(sorted({json.dumps(f[k]) for f in matriz.values()})) for k in claves}
    estados = "".join(f'  "{e}",\n' for e in georref_estado.ESTADOS)
    campos = "".join(f"  {k}: {tipos[k]};\n" for k in claves)
    filas = "".join(
        f"  {e}: {{ " + ", ".join(f"{k}: {json.dumps(matriz[e][k])}" for k in claves) + " },\n"
        for e in georref_estado.ESTADOS
    )
    cmp_ = contratos.cargar_json(georref_estado.MATRIZ)["comparacion_marcos_distintos_mismo_crs"]
    comparacion = "".join(
        f"  {a}: {{ "
        + ", ".join(f"{b}: {json.dumps(cmp_[a][b])}" for b in georref_estado.ESTADOS)
        + " },\n"
        for a in georref_estado.ESTADOS
    )
    return (
        "// GENERADO por scripts/gen_visor_fx.py desde contracts/fixtures/georref/matriz_permisos.json. No editar.\n"
        f"export const ESTADOS = [\n{estados}] as const;\n"
        "export type EstadoGeorref = (typeof ESTADOS)[number];\n\n"
        f"export interface Permisos {{\n{campos}}}\n\n"
        f"export const PERMISOS: Readonly<Record<EstadoGeorref, Permisos>> = {{\n{filas}}};\n\n"
        "// Dos marcos DISTINTOS, sin vínculo y con el mismo CRS horizontal y vertical.\n"
        "export const COMPARACION_MISMO_CRS: "
        'Readonly<Record<EstadoGeorref, Readonly<Record<EstadoGeorref, "NO" | "PRELIMINAR">>>> = {\n'
        f"{comparacion}}};\n"
    )


def texto_oraculo_permisos() -> str:
    return _json({e: georref_estado.permisos(e) for e in georref_estado.ESTADOS})


def texto_oraculo_vinculo() -> str:
    """Composición del vínculo FIXTURE calculada por el kernel: oráculo de paridad de `vinculo.ts`."""
    v = contratos.cargar_json(contratos.DIR_FIXTURES / "georref" / "vinculo_fx.json")
    par = v["parametros"]
    g = contratos.cargar_json(contratos.DIR_FIXTURES / "linea_fx" / "georef_fx.json")
    base = geo.Marco(
        g["origen"]["e_m"], g["origen"]["n_m"], g["origen"]["el_m"],
        g["rotacion_deg"], g["factor_escala"],
    )  # fmt: skip
    # Marcos de entrada: el FIXTURE y uno rotado y escalado (sintético) que ejercita el envoltorio del ángulo.
    bases = [base, geo.Marco(100.0, 200.0, 10.0, 179.75, 1.00002)]
    campos = ("e0_m", "n0_m", "h0_m", "rotacion_deg", "factor_escala")
    casos = []
    for m in bases:
        c = kvinculo.componer(m, par)
        casos.append(
            {
                "marco": {k: getattr(m, k) for k in campos},
                "compuesto": {k: getattr(c, k) for k in campos},
            }
        )
    puntos = [
        {"origen_m": q["origen_m"], "destino_m": list(kvinculo.aplicar(par, q["origen_m"]))}
        for q in v["puntos"]
    ]
    return _json({"parametros": par, "puntos": puntos, "casos": casos})


def generados() -> dict[Path, str]:
    return {
        PERMISOS_TS: texto_permisos_ts(),
        ORACULO_PERMISOS: texto_oraculo_permisos(),
        ORACULO_VINCULO: texto_oraculo_vinculo(),
        ORACULO_COMPARABLES: texto_oraculo_comparables(),
        ORACULO_C1_VINCULO: texto_oraculo_c1_vinculo(),
    }


def armar_variantes(salida: Path) -> None:
    """Datos del visor con marcos (E24b): raíz = variante VISOR; `estados/<ESTADO>/` = un paquete por estado."""
    for sub in ("estados", "marcos", "vinculos"):
        shutil.rmtree(salida / sub, ignore_errors=True)
    with tempfile.TemporaryDirectory() as tmp:
        visor = Path(tmp) / "visor"
        armar.armar_fx(visor, variante="VISOR", hidraulica=False)
        shutil.copytree(visor, salida, dirs_exist_ok=True)
    for estado in georref_estado.ESTADOS:
        armar.armar_fx(salida / "estados" / estado, variante=estado, hidraulica=False)


def main() -> int:
    resumen, rutas = generar_datos_visor(SALIDA)
    # Perfil longitudinal de v1 (kernel perfil.py, profile-view-1). Va aqui y no en visor_fx.py: el armado del paquete
    # exige declarar cada archivo en disco y el perfil no es un rol del paquete (no se cambia project-package-1).
    p1 = perfil.calcular(rutas[1])
    contratos.validar("profile-view-1", p1)
    texto_p1 = perfil.serializar(p1)
    (SALIDA / "perfil-v1.json").write_text(texto_p1, encoding="utf-8", newline="\n")
    resumen["perfil-v1.json"] = hashlib.sha256(texto_p1.encode("utf-8")).hexdigest()
    armar_variantes(SALIDA)
    for ruta, texto in generados().items():
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8", newline="\n")
    print(json.dumps(resumen, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
