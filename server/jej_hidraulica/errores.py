"""Errores del motor hidráulico. Un dato faltante NO es un error: da NO_EVALUADO (ver `Motivo`)."""

from __future__ import annotations


class ErrorHidraulico(Exception):
    """Base de los errores del paquete."""


class DatoSinFuente(ErrorHidraulico):
    """Un dato de ingeniería sin `fuente` (o con fuente vacía)."""

    def __init__(self, ruta: str):
        super().__init__(f"dato sin fuente en {ruta}")
        self.ruta = ruta


class UnidadIncorrecta(ErrorHidraulico):
    def __init__(self, ruta: str, esperada: str, recibida: str):
        super().__init__(f"{ruta}: unidad '{recibida}', se esperaba '{esperada}'")
        self.ruta = ruta


class ProcedenciaIncoherente(ErrorHidraulico):
    """`es_fixture` contradice la procedencia de algún dato."""

    def __init__(self, ruta: str, mensaje: str):
        super().__init__(f"{ruta}: {mensaje}")
        self.ruta = ruta


class CasoInvalido(ErrorHidraulico):
    """El caso o las rutas son inconsistentes (referencias, duplicados, geometría)."""


class CasoObsoleto(ErrorHidraulico):
    """El `route_sha256` declarado en el caso no coincide con el de la ruta actual (ADR 0012)."""

    def __init__(self, lineas: list[tuple[str, str, str]]):
        super().__init__(
            "caso obsoleto: "
            + "; ".join(f"{i} declarado {a[:12]} actual {b[:12]}" for i, a, b in lineas)
        )
        self.lineas = lineas  # (linea, sha_declarado, sha_actual)


class UnionLejana(ErrorHidraulico):
    def __init__(self, union_id: str, distancia_m: float, tolerancia_m: float):
        super().__init__(
            f"unión {union_id}: distancia {distancia_m:.6f} m > tolerancia declarada {tolerancia_m:.6f} m"
        )
        self.union_id = union_id
        self.distancia_m = distancia_m
        self.tolerancia_m = tolerancia_m


class SinCargaFija(ErrorHidraulico):
    """El solver recibió una red sin ningún nodo de carga fija."""
