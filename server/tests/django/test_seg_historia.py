"""Historia y comparación de cortes (encargo 30, T7). Datos FIXTURE de `sembrar_seguimiento_fx`."""

from __future__ import annotations

from io import StringIO

import pytest
from accounts.models import User
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from projects.models import Project
from seguimiento import cronograma as crono
from seguimiento import historia, servicios
from seguimiento.models import AvanceElemento, CorteAvance, Incidencia

pytestmark = pytest.mark.django_db


@pytest.fixture
def sembrado():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    return Project.objects.get(codigo="FX-P1")


def _consultas(project) -> int:
    with CaptureQueriesContext(connection) as c:
        historia.eventos(project)
    return len(c.captured_queries)


def test_el_numero_de_consultas_no_depende_de_los_eventos(sembrado):
    vacio = Project.objects.create(codigo="FX-VACIO", nombre="Vacío FIXTURE")
    inc = Incidencia.objects.filter(estado="ABIERTA").first()
    antes = _consultas(sembrado)
    co = User.objects.get(username="fx-coordinador")
    for n in range(50):
        servicios.transicionar(
            Incidencia.objects.get(pk=inc.pk), co, "REASIGNAR", inc.version + n,
            {"vence": f"2027-01-{n % 28 + 1:02d}"},
        )  # fmt: skip
    assert _consultas(sembrado) == antes
    assert historia.eventos(vacio)["total"] == 0
    r = historia.eventos(sembrado)
    assert len(r["eventos"]) == 50 and r["paginas"] > 1


def test_orden_por_fecha_del_hecho_y_luego_de_registro(sembrado):
    ev = historia.eventos(sembrado, tipo="AVANCE")["eventos"]
    claves = [(e["hecho"], e["registro"]) for e in ev]
    assert claves == sorted(claves, reverse=True) and len(claves) == 8


def test_filtros_y_nada_de_otro_proyecto_ni_comentarios(sembrado):
    todo = historia.eventos(sembrado)
    assert {e["tipo"] for e in todo["eventos"]} == set(historia.TIPOS)
    del_tramo = historia.eventos(sembrado, elemento="FX-L1-S01")["eventos"]
    assert del_tramo and {e["jej_id"] for e in del_tramo} == {"FX-L1-S01"}
    otro = Project.objects.create(codigo="FX-OTRO", nombre="Otro FIXTURE")
    assert historia.eventos(otro, elemento="FX-L1-S01")["total"] == 0
    assert not any("próxima visita" in e["texto"] for e in todo["eventos"])
    assert historia.eventos(sembrado, linea="NO-HAY", tipo="AVANCE")["total"] == 0


def test_una_anulacion_se_muestra(sembrado):
    a = AvanceElemento.objects.get(jej_id="FX-L1-S06")
    co = User.objects.get(username="fx-coordinador")
    crono.anular_avance(a, co, "Se declaró el tramo equivocado")
    textos = [e["texto"] for e in historia.eventos(sembrado, elemento="FX-L1-S06")["eventos"]]
    assert any("Declaración anulada en FX-L1-S06" in t and "equivocado" in t for t in textos)


def test_comparar_solo_resta_lo_guardado(sembrado):
    a, b = (CorteAvance.objects.get(fecha_corte=f"2026-12-{d}").resultado for d in (11, 18))
    c = historia.comparar_cortes(a, b)
    assert c["global"]["real_declarado_pct"] == round(
        b["global"]["real_declarado_pct"] - a["global"]["real_declarado_pct"], 4
    )
    assert c["tramos"]["FX-L1-S01"] == {"antes": 0, "ahora": 2, "cambio": "CAMBIO"}
    assert c["tramos"]["FX-L1-S04"]["cambio"] == "IGUAL"
    assert not c["distinto_diseno"] and not c["distinto_cronograma"]


def test_no_evaluado_o_ausente_se_lee_no_comparable(sembrado):
    base = CorteAvance.objects.get(fecha_corte="2026-12-18").resultado
    tarea = base["tareas"][0]
    tid, tramo = tarea["id_externo"], tarea["elementos"][0]["id"]
    sin = {**tarea, "estado": "NO_EVALUADO", "elementos": []}
    actual = {**base, "tareas": [sin, *base["tareas"][1:]]}
    for a, b in ((base, actual), (actual, base)):
        c = historia.comparar_cortes(a, b)
        assert c["tareas"][tid]["comparable"] is False
        assert c["tareas"][tid]["real_declarado_pct"] is None
        assert c["tramos"][tramo]["cambio"] == historia.NO_COMPARABLE
    distinto = {**base, "entradas": {**base["entradas"], "design_version_numero": 9}}
    assert historia.comparar_cortes(base, distinto)["distinto_diseno"]


def _variantes(resultado: dict) -> list[dict]:
    """La misma lectura con una tarea sin evaluar y con un peso distinto."""
    tarea, *resto = resultado["tareas"]
    sin = {**tarea, "estado": "NO_EVALUADO", "elementos": []}
    otro_peso = {**tarea, "peso_valor": tarea["peso_valor"] + 1}
    return [{**resultado, "tareas": [t, *resto]} for t in (sin, otro_peso)]


def test_el_total_solo_se_resta_con_las_mismas_tareas_y_pesos(sembrado):
    a, b = (CorteAvance.objects.get(fecha_corte=f"2026-12-{d}").resultado for d in (11, 18))
    tid = b["tareas"][0]["id_externo"]
    casos = [(x, b) for x in _variantes(a)] + [(a, x) for x in _variantes(b)]
    casos.append((a, {**b, "global": None}))
    for base, actual in casos:
        c = historia.comparar_cortes(base, actual)
        assert not c["global_comparable"] and set(c["global"].values()) == {None}
    assert historia.comparar_cortes(a, casos[2][1])["difieren"] == [tid]
    # control: con los dos cortes sembrados la diferencia sigue
    c = historia.comparar_cortes(a, b)
    assert c["global_comparable"] and c["global"]["programado_pct"] == 36.3636


def test_solo_baja_la_primera_letra():
    assert historia._minuscula_inicial("Compartida con el Mandante") == "compartida con el Mandante"
