"""Consultas compartidas de seguimiento (encargo 30, T1). Solo datos sintéticos.

La API tiene además una segunda barrera para el Mandante (la proyección del kernel); esta prueba mira el
filtro de la consulta, que es el que usan las pantallas.
"""

from __future__ import annotations

from seguimiento import consultas, servicios


def test_el_mandante_solo_ve_lo_compartido(proyecto, linea, dv1, coordinador, autor):
    jej_id = dv1.route_model["tramos"][0]["id"]
    interna, compartida = (
        servicios.crear_incidencia(
            proyecto,
            coordinador,
            linea,
            jej_id,
            "DEFECTO",
            f"FIXTURE {n}",
            "ALTA",
            autor,
            es_fixture=True,
        )
        for n in ("interna", "compartida")
    )
    servicios.transicionar(compartida, coordinador, "COMPARTIR", 1, {"confirmar": True})
    ver = lambda p: sorted(i.pk for i in consultas.incidencias_visibles(proyecto, p))  # noqa: E731
    assert ver("MA") == [compartida.pk]
    assert ver("CO") == sorted([interna.pk, compartida.pk])
