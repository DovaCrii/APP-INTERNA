"""Ensamblado del `hydraulic-result/1`: derivado del trazado (ADR 0012), determinista y con SHA propio."""

from __future__ import annotations

import json
from pathlib import Path

from jej_kernel import contratos

from jej_hidraulica import MOTOR_1D
from jej_hidraulica.base.red import Red
from jej_hidraulica.base.valores import Motivo
from jej_hidraulica.catalogo import Catalogos, sha256_json
from jej_hidraulica.errores import CasoObsoleto
from jej_hidraulica.motor_1d.calculo import Calculo, calcular

QUE_NO_DEMUESTRA_BASE = (
    "Depende de la C-15 (EPSG y datum vertical sin resolver): longitudes y cotas se leen de E/N/EL "
    "tal como vienen en el route-model y no se valida ninguna georreferenciación.",
    "Sin calibración: no se contrastó con mediciones de planta ni ensayos; está validado solo contra "
    "los oráculos de prueba listados en el informe del encargo.",
    "No evalúa transitorios (golpe de ariete), cavitación ni NPSH, bombas, válvulas de control, aire "
    "atrapado ni la carga de velocidad en los nodos.",
    "Es un derivado del trazado (ADR 0012): vale solo para los route_sha256 declarados; si cambia la "
    "DesignVersion queda OBSOLETO.",
)
QUE_NO_DEMUESTRA_FIXTURE = (
    "Algún dato es FIXTURE sintético (es_fixture=true): no representa ninguna instalación real.",
)


def sin_sha(resultado: dict) -> dict:
    return {k: v for k, v in resultado.items() if k != "resultado_sha256"}


def sellar(resultado: dict) -> dict:
    """Agrega `resultado_sha256` (hash del contenido sin ese campo) y valida contra el contrato."""
    r = sin_sha(resultado)
    r["resultado_sha256"] = sha256_json(r)
    contratos.validar("hydraulic-result-1", r)
    return r


def _que_no_demuestra(es_fixture: bool) -> list[str]:
    return list(QUE_NO_DEMUESTRA_BASE) + (list(QUE_NO_DEMUESTRA_FIXTURE) if es_fixture else [])


def construir_resultado(red: Red, calculo: Calculo | None = None) -> dict:
    c = calculo or calcular(red)
    return sellar(
        {
            "schema": "jej.hydraulic-result/1",
            "caso_id": red.caso_id,
            "caso_sha256": red.caso_sha256,
            "motor": MOTOR_1D,
            "estado": c.estado,
            "es_fixture": red.es_fixture,
            "calibracion": "SIN_CALIBRAR",
            "lineas": [
                {"id": lid, "route_sha256": red.sha_rutas[lid]} for lid in red.sha_declarado
            ],
            "catalogos_sha256": dict(red.catalogos.sha256),
            "tramos": c.tramos,
            "nodos": c.nodos,
            "balance": {
                "iteraciones_adim": c.iteraciones,
                "residuo_continuidad_max_m3_s": c.residuo_continuidad,
                "residuo_energia_max_m": c.residuo_energia,
            },
            "advertencias": [m.a_dict() for m in c.advertencias],
            "no_evaluado": [m.a_dict() for m in c.no_evaluado],
            "que_no_demuestra": _que_no_demuestra(red.es_fixture),
            "relojes": red.relojes,
        }
    )


def resultado_obsoleto(
    caso: dict, catalogos: Catalogos, error: CasoObsoleto, es_fixture_rutas: bool
) -> dict:
    """Resultado sin cálculo cuando el route_sha256 del caso ya no coincide con la ruta (ADR 0012)."""
    actual = {lid: a for lid, _d, a in error.lineas}
    es_fx = caso["es_fixture"] or catalogos.es_fixture or es_fixture_rutas
    return sellar(
        {
            "schema": "jej.hydraulic-result/1",
            "caso_id": caso["id"],
            "caso_sha256": sha256_json({k: v for k, v in caso.items() if k != "relojes"}),
            "motor": MOTOR_1D,
            "estado": "OBSOLETO",
            "es_fixture": es_fx,
            "calibracion": "SIN_CALIBRAR",
            "lineas": [
                {
                    "id": lin["id"],
                    "route_sha256": lin["route_sha256"],
                    **({"route_sha256_actual": actual[lin["id"]]} if lin["id"] in actual else {}),
                }
                for lin in caso["lineas"]
            ],
            "catalogos_sha256": dict(catalogos.sha256),
            "tramos": [],
            "nodos": [],
            "balance": {
                "iteraciones_adim": None,
                "residuo_continuidad_max_m3_s": None,
                "residuo_energia_max_m": None,
            },
            "advertencias": [],
            "no_evaluado": [
                Motivo(
                    "CASO_OBSOLETO",
                    lid,
                    "el route_sha256 del caso no coincide con la ruta actual; no se calculó",
                ).a_dict()
                for lid in actual
            ],
            "que_no_demuestra": _que_no_demuestra(es_fx),
            "relojes": caso["relojes"],
        }
    )


def escribir(resultado: dict, destino: Path | str) -> None:
    texto = json.dumps(resultado, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
    Path(destino).write_text(texto + "\n", encoding="utf-8")
