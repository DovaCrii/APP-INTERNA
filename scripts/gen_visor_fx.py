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

from jej_kernel import contratos, geo, georref_estado, perfil  # noqa: E402
from jej_kernel import vinculo as kvinculo  # noqa: E402
from jej_paquete import armar  # noqa: E402
from jej_paquete.visor_fx import generar_datos_visor  # noqa: E402

SALIDA = RAIZ / "datos_locales" / "visor_fx"
# Archivos generados y versionados (E24b): la tabla de permisos del visor y los oráculos del kernel para Vitest.
PERMISOS_TS = RAIZ / "web-viewer" / "src" / "app" / "permisos.ts"
ORACULO_PERMISOS = RAIZ / "web-viewer" / "test" / "datos" / "permisos_kernel.json"
ORACULO_VINCULO = RAIZ / "web-viewer" / "test" / "datos" / "vinculo_kernel.json"


def _json(x: object) -> str:
    return json.dumps(x, indent=2, ensure_ascii=False) + "\n"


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
    return (
        "// GENERADO por scripts/gen_visor_fx.py desde contracts/fixtures/georref/matriz_permisos.json. No editar.\n"
        f"export const ESTADOS = [\n{estados}] as const;\n"
        "export type EstadoGeorref = (typeof ESTADOS)[number];\n\n"
        f"export interface Permisos {{\n{campos}}}\n\n"
        f"export const PERMISOS: Readonly<Record<EstadoGeorref, Permisos>> = {{\n{filas}}};\n"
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
