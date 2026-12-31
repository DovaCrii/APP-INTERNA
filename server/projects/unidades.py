"""Unidades que puede declarar un proyecto para sus nubes (ADR 0055, enmienda «unidad del proyecto»).

Factores exactos por definición (NIST SP 811, apéndice B): el pie internacional es 0,3048 m y el pie topográfico de
EE. UU. 1200/3937 m. No hay unidad por defecto: se declara con su fuente.
"""

from __future__ import annotations

UNIDADES = {
    "METRO": ("metro", 1.0),
    "MILIMETRO": ("milímetro", 0.001),
    "PIE_INTERNACIONAL": ("pie internacional", 0.3048),
    "PIE_TOPOGRAFICO_EEUU": ("pie topográfico de EE. UU.", 1200 / 3937),
}
#: Largo máximo de «de dónde sale la unidad» (política de interfaz).
FUENTE_MAX = 200
