"""Estado de georreferencia DERIVADO (ADR 0032, ficha G1). Función pura; nunca se edita a mano.

Estados: PENDIENTE_DECLARAR, SIN_GEOREFERENCIA (caso B), LOCAL_DECLARADO (caso C), VINCULADO (B/C con vínculo
confirmado dentro de tolerancia hacia un marco absoluto), EPSG_DECLARADO (caso A, por verificar) y EPSG_VALIDADO.
La plataforma NO valida EPSG ni datum: exige que estén declarados y los compara por igualdad.
Tolerancias y mínimo de puntos NO tienen valor por defecto: vienen del marco, con fuente (D7).
Los permisos salen de `contracts/fixtures/georref/matriz_permisos.json` (única fuente, también para el visor).
"""

from __future__ import annotations

from jej_kernel import contratos
from jej_kernel import vinculo as _vinculo

ESTADOS = (
    "PENDIENTE_DECLARAR",
    "SIN_GEOREFERENCIA",
    "LOCAL_DECLARADO",
    "VINCULADO",
    "EPSG_DECLARADO",
    "EPSG_VALIDADO",
)
ABSOLUTOS = ("VINCULADO", "EPSG_DECLARADO", "EPSG_VALIDADO")
FRASE_NO_VALIDADA = "Georreferencia NO validada"
MATRIZ = contratos.DIR_FIXTURES / "georref" / "matriz_permisos.json"


class ErrorIncoherente(ValueError):
    """El estado copiado en un documento difiere del derivado (R2)."""


def _vinculo_aplica(marco: dict, vinculo: dict | None, destino: dict | None) -> bool:
    if vinculo is None or destino is None or vinculo.get("estado") != "CONFIRMADO":
        return False
    if vinculo.get("marco_origen_id") != marco["id"] or marco.get("vinculo_id") != vinculo.get(
        "id"
    ):
        return False
    if vinculo.get("marco_destino_id") != destino.get("id") or _estado_sin_vinculo(destino) not in (
        "EPSG_DECLARADO",
        "EPSG_VALIDADO",
    ):
        return False
    return not _vinculo.verificar_vinculo(vinculo) and _vinculo.dentro_de_tolerancia(vinculo)


def _validado(marco: dict) -> bool:
    h, v = marco["crs_horizontal"], marco["crs_vertical"]
    tol, minimo = (
        marco["tolerancias"]["residuo_mm"],
        marco["tolerancias"]["puntos_comprobacion_min"],
    )
    if h.get("epsg") is None or not h.get("fuente"):
        return False
    if v.get("descripcion") in ("", "PENDIENTE") or not v.get("fuente"):
        return False
    if (
        tol is None or minimo is None
    ):  # sin tolerancia o mínimo con fuente no hay validación posible
        return False
    puntos = marco["puntos_comprobacion"]
    if len(puntos) < minimo["valor"] or any(p["residuo_mm"] > tol["valor"] for p in puntos):
        return False
    val = marco["validacion"]
    persona = (marco.get("declaracion") or {}).get("persona")
    return bool(val.get("validador") and val.get("fecha") and val["validador"] != persona)


def _estado_sin_vinculo(marco: dict) -> str:
    decl = marco.get("declaracion")
    caso = marco.get("caso")
    if caso in (None, "PENDIENTE") or not decl:
        return "PENDIENTE_DECLARAR"  # R1
    if caso == "A":
        if marco["crs_horizontal"].get("epsg") is None:
            return "PENDIENTE_DECLARAR"
        return "EPSG_VALIDADO" if _validado(marco) else "EPSG_DECLARADO"
    return "SIN_GEOREFERENCIA" if caso == "B" else "LOCAL_DECLARADO"


def derivar_estado(marco: dict, vinculo: dict | None = None, destino: dict | None = None) -> str:
    """Estado derivado de un `survey-frame/1`. `vinculo` y `destino` (marco destino) solo cuentan para B y C;
    sin ambos el marco no puede ser VINCULADO."""
    base = _estado_sin_vinculo(marco)
    if base in ("SIN_GEOREFERENCIA", "LOCAL_DECLARADO") and _vinculo_aplica(
        marco, vinculo, destino
    ):
        return "VINCULADO"
    return base


def verificar_marco(marco: dict, vinculo: dict | None = None, destino: dict | None = None) -> str:
    """R2: devuelve el estado derivado o lanza ErrorIncoherente si el copiado difiere."""
    derivado = derivar_estado(marco, vinculo, destino)
    if marco["estado_georreferencia"] != derivado:
        raise ErrorIncoherente(
            f"{marco['id']}: estado declarado {marco['estado_georreferencia']} distinto del derivado {derivado}"
        )
    if derivado != "EPSG_VALIDADO" and not any(
        FRASE_NO_VALIDADA in t for t in marco["que_no_demuestra"]
    ):
        raise ErrorIncoherente(f"{marco['id']}: falta «{FRASE_NO_VALIDADA}» en que_no_demuestra")
    return derivado


def estado_de_georeference(
    geo: dict, marco: dict | None = None, vinculo=None, destino=None
) -> tuple[str, str]:
    """(copiado, derivado) de un `georeference/1`. Con `marco` (survey-frame) se deriva de él; sin marco el
    documento antiguo solo puede llegar a EPSG_DECLARADO: un VALIDADO sin marco que lo respalde es incoherente."""
    copiado = geo.get("estado_georreferencia") or (
        "EPSG_VALIDADO" if geo["validacion"]["estado"] == "VALIDADO" else None
    )
    if marco is not None:
        return copiado or "PENDIENTE_DECLARAR", derivar_estado(marco, vinculo, destino)
    if geo["crs_horizontal"]["epsg"] is not None:
        derivado = "EPSG_DECLARADO"
    elif geo["tipo_coordenadas"]["valor"] == "LOCAL_ARBITRARIO":
        derivado = "LOCAL_DECLARADO"
    else:
        derivado = "PENDIENTE_DECLARAR"
    return copiado or derivado, derivado


def verificar_georeference(geo: dict, marco: dict | None = None, vinculo=None, destino=None) -> str:
    copiado, derivado = estado_de_georeference(geo, marco, vinculo, destino)
    if copiado != derivado:
        raise ErrorIncoherente(f"{geo['id']}: estado {copiado} distinto del derivado {derivado}")
    return derivado


def _matriz() -> dict:
    return contratos.cargar_json(MATRIZ)


def permisos(estado: str) -> dict:
    """Permisos del estado según la matriz única."""
    if estado not in ESTADOS:
        raise ValueError(f"estado desconocido: {estado}")
    return dict(_matriz()["permisos"][estado])


def comparables(a: dict, b: dict, vinculos: list[dict] | None = None) -> dict:
    """¿Se pueden comparar por coordenadas dos marcos? Devuelve {comparable, via, preliminar, motivo}.

    vía MISMO_MARCO (mismo id) · VINCULO (confirmado entre ambos) · MISMO_CRS (EPSG_DECLARADO/EPSG_VALIDADO con el
    mismo CRS horizontal y vertical: preliminar, solo interno, nunca en informes al mandante). Si no, NO_EVALUADO.
    """
    if a["id"] == b["id"]:
        return {"comparable": True, "via": "MISMO_MARCO", "preliminar": False, "motivo": ""}
    for v in vinculos or []:
        if v.get("estado") == "CONFIRMADO" and {v["marco_origen_id"], v["marco_destino_id"]} == {
            a["id"],
            b["id"],
        }:
            return {"comparable": True, "via": "VINCULO", "preliminar": False, "motivo": ""}
    ea, eb = _estado_sin_vinculo(a), _estado_sin_vinculo(b)
    if ea in ("EPSG_DECLARADO", "EPSG_VALIDADO") and eb in ("EPSG_DECLARADO", "EPSG_VALIDADO"):
        ha, hb, va, vb = (
            a["crs_horizontal"],
            b["crs_horizontal"],
            a["crs_vertical"],
            b["crs_vertical"],
        )
        igual_h = ha["epsg"] == hb["epsg"]
        igual_v = (
            va["descripcion"] not in ("", "PENDIENTE")
            and (va["descripcion"], va["epsg"], va["modelo_geoide"]) == (vb["descripcion"], vb["epsg"], vb["modelo_geoide"])
        )  # fmt: skip
        if igual_h and igual_v:
            return {"comparable": True, "via": "MISMO_CRS", "preliminar": True, "motivo": ""}
    return {"comparable": False, "via": None, "preliminar": False, "motivo": "marcos distintos"}


def punto_proyectado_permitido(punto: dict | None) -> bool:
    """¿Se puede guardar este `ancla.punto` de una incidencia? Un punto PROYECTADO (marco explícito, o implícito
    cuando trae `estado_georreferencia`) exige un estado con coordenadas absolutas. Un punto sin marco ni estado
    es el formato anterior a G1 y se acepta tal cual (sin afirmar nada sobre su georreferencia)."""
    if not punto:
        return True
    estado = punto.get("estado_georreferencia")
    marco = punto.get("marco") or ("PROYECTADO_ENEL_M" if estado is not None else None)
    if marco != "PROYECTADO_ENEL_M":
        return True
    return estado in ABSOLUTOS


def coordenadas_visibles_para_mandante(estado: str | None) -> bool:
    return estado is not None and estado in ESTADOS and permisos(estado)["coordenadas_mandante"]


def comparable_por_estados(ea: str, eb: str) -> str:
    """Para dos marcos DISTINTOS, sin vínculo y con el mismo CRS: NO o PRELIMINAR (matriz 6×6 de la fixture)."""
    return (
        "PRELIMINAR"
        if ea in ("EPSG_DECLARADO", "EPSG_VALIDADO") and eb in ("EPSG_DECLARADO", "EPSG_VALIDADO")
        else "NO"
    )
