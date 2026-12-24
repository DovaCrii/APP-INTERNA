"""Textos de las pantallas de seguimiento (encargo 30, T2): ícono y palabra por estado, y siempre de «usted»."""

from __future__ import annotations

import itertools
import re

import pytest
from core import estados
from jej_kernel import seguimiento as kernel
from seguimiento import presentacion as p

#: formas tuteadas de los textos del kernel y de los servicios
_TUTEO = re.compile(
    r"\b(tú|tu|tus|te|ti|contigo|indica|confirma|recarga|escribe|elige|ingresa|puedes|editabas)\b",
    re.IGNORECASE,
)


def _tutea(texto: str) -> bool:
    return bool(_TUTEO.search(texto))


def test_los_cinco_estados_tienen_icono_y_palabra():
    assert set(p.ESTADOS) == set(kernel.ESTADOS)
    iconos = set()
    for clave in kernel.ESTADOS:
        e = p.estado(clave)
        assert e["texto"] and e["icono"] and e["nivel"] in estados.NIVELES
        iconos.add(e["icono"])
    assert len(iconos) == len(kernel.ESTADOS), "cada estado se reconoce por su silueta"


def test_todas_las_acciones_tienen_palabra_en_el_historial():
    assert set(p.HECHOS) == set(kernel.ACCIONES)


def _motivos_mostrados():
    relaciones = [
        frozenset(c)
        for n in range(len(kernel.RELACIONES) + 1)
        for c in itertools.combinations(kernel.RELACIONES, n)
    ]
    for accion, rol, rel in itertools.product(kernel.ACCIONES, kernel.ROLES, relaciones):
        yield p.motivo_accion(accion, rol, rel)


def test_ningun_texto_mostrado_tutea():
    textos = [
        *_motivos_mostrados(),
        *(t for par in p.TEXTOS.values() for t in par),
        *(p.conflicto(e, "fx-revisor") for e in kernel.ESTADOS),
        *p.HECHOS.values(),
        p.MSJ_REASIGNAR_SIN_CAMBIO,
        p.MSJ_SIN_PERMISO,
        p.MSJ_COMENTARIO_VACIO,
    ]
    assert [t for t in textos if _tutea(t)] == []


@pytest.mark.parametrize(
    "texto",
    [
        "Tu rol no opera incidencias",
        "Indica por qué dejas de compartir.",
        "Recarga para ver el cambio.",
    ],
)
def test_control_negativo_un_texto_tuteado_se_detecta(texto):
    assert _tutea(texto)


def test_motivos_por_causa():
    assert p.motivo_accion("INICIAR", "AD") == "Su rol no opera incidencias."
    assert p.motivo_accion("INICIAR", "PR") == "Solo el responsable o un Coordinador puede iniciar."
    assert (
        p.motivo_accion("VERIFICAR_CERRAR", "CO", {"RESUELTA_POR"})
        == "No puede verificar y cerrar quien resolvió."
    )
