"""Convertidores de rutas de Seguimiento (encargo 33)."""

from __future__ import annotations


class ReferenciaMandante:
    """`R-` + 10 hexadecimales en minúscula (ADR 0042). Ni `INC-…` ni números calzan."""

    regex = r"R-[0-9a-f]{10}"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value: str) -> str:
        return value
