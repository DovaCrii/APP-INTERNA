"""Formato es-CL de gestión (T2, ADR 0035). Mismos casos que web-viewer/test/formato.test.ts. Solo valores sintéticos."""

from __future__ import annotations

import math
import random

import pytest
from core.formato import (
    SIN_DATO,
    NumeroInvalido,
    con_unidad,
    copia_tecnica_o_vacio,
    formato_es_cl,
    leer_decimal,
    metros,
    milimetros,
)
from django.template import Context, Template
from topografia.textos import MSJ_SEPARADOR, mostrar_decimal


def test_casos_del_visor():
    assert formato_es_cl(489573.2143, 3) == "489.573,214"
    assert formato_es_cl(-1234.5, 3) == "−1.234,500"
    assert formato_es_cl(0, 3) == "0,000"
    assert formato_es_cl(999.9994, 3) == "999,999"
    assert formato_es_cl(1000, 3) == "1.000,000"
    assert formato_es_cl(6300000.5, 1) == "6.300.000,5"
    assert formato_es_cl(12345.6, 0) == "12.346"
    assert formato_es_cl(-1.5, 2) == "−1,50"


def test_negativo_que_redondea_a_cero_sin_signo():
    assert formato_es_cl(-0.0004, 3) == "0,000"
    assert formato_es_cl(-0.0, 3) == "0,000"
    assert "−" not in formato_es_cl(-0.0004, 3)


def test_signo_menos_es_u2212_y_nunca_ascii():
    assert "-" not in formato_es_cl(-1.5, 2)


@pytest.mark.parametrize("v", [None, float("nan"), math.inf, -math.inf, True, "1,5"])
def test_ausentes_son_sin_dato(v):
    assert formato_es_cl(v, 3) == SIN_DATO
    assert "nan" not in formato_es_cl(v, 3).lower()


def test_metros_tres_decimales_y_milimetros_uno():
    assert metros(2.5) == "2,500"
    assert milimetros(2.54) == "2,5"
    assert milimetros(1234.56) == "1.234,6"
    assert metros(None) == SIN_DATO and milimetros(float("nan")) == SIN_DATO


def test_con_unidad():
    assert con_unidad(10, "m", 3) == "10,000 m"
    assert con_unidad(-1, "%", 2) == "−1,00 %"
    assert con_unidad(None, "m", 3) == SIN_DATO


def test_copia_tecnica_exacta_sin_miles():
    assert copia_tecnica_o_vacio(489573.2143) == "489573.2143"
    assert copia_tecnica_o_vacio(-1.5) == "-1.5"
    assert copia_tecnica_o_vacio(-0.0) == "0.0"
    assert copia_tecnica_o_vacio(None) == "" and copia_tecnica_o_vacio(float("nan")) == ""
    t = copia_tecnica_o_vacio(6300000.123)
    assert "," not in t and "−" not in t and t.count(".") == 1


def test_golden_ida_y_vuelta_1000_valores():
    """entrada es-CL -> float64 -> pantalla -> copia técnica -> float64, diferencia 0."""
    rng = random.Random(12345)
    for i in range(1000):
        d = i % 4
        x = (rng.random() - 0.5) * 2 * 10 ** (1 + (i % 7))
        entrada = mostrar_decimal(x)  # texto es-CL, coma, sin miles
        x1 = leer_decimal(entrada)
        assert x1 == x, entrada
        pantalla = formato_es_cl(x1, d)
        aprox = float(pantalla.replace("−", "-").replace(".", "").replace(",", "."))
        assert abs(aprox - x1) <= 0.5 * 10**-d + 1e-9, (x1, pantalla)
        x2 = float(copia_tecnica_o_vacio(x1))
        assert x2 == x1 and x2 == x, (x, x2)


@pytest.mark.parametrize("texto", ["1.234,5,6", "1.234.567", "1.234,5"])
def test_ingreso_rechaza_miles_y_dobles_separadores(texto):
    with pytest.raises(NumeroInvalido) as e:
        leer_decimal(texto)
    assert str(e.value) == MSJ_SEPARADOR == "Use un solo separador decimal, sin separador de miles."


def test_ingreso_acepta_un_solo_separador():
    assert leer_decimal("1234,5") == 1234.5
    assert leer_decimal("1234.5") == 1234.5


def test_el_modulo_no_define_valores_de_ingenieria_por_defecto():
    import inspect

    import core.formato as m

    # los decimales son parámetro obligatorio en la API general (sin valor por defecto)
    assert (
        inspect.signature(m.formato_es_cl).parameters["decimales"].default
        is inspect.Parameter.empty
    )
    assert (
        inspect.signature(m.con_unidad).parameters["decimales"].default is inspect.Parameter.empty
    )


def test_filtros_de_plantilla():
    t = Template(
        "{% load formato %}{{ a|es_cl:3 }}|{{ a|es_cl_m }}|{{ a|es_cl_mm }}|{{ a|copia_tecnica }}|{{ n|es_cl_m }}"
    )
    s = t.render(Context({"a": 489573.2143, "n": None}))
    assert s == "489.573,214|489.573,214|489.573,2|489573.2143|sin dato"


# --- D-NUM: E/N/EL sin separador de miles; las demás magnitudes conservan miles -------------------------
def test_coordenada_sin_miles_con_coma_y_tres_decimales():
    from core.formato import coordenada

    assert coordenada(489573.2143) == "489573,214"
    assert coordenada(6300000.5) == "6300000,500"
    assert coordenada(-1234.5) == "−1234,500"  # signo U+2212
    assert coordenada(-0.0004) == "0,000"
    assert coordenada(None) == SIN_DATO and coordenada(float("nan")) == SIN_DATO


def test_control_negativo_otras_magnitudes_conservan_miles():
    assert formato_es_cl(489573.2143, 3) == "489.573,214"
    assert milimetros(12345.6) == "12.345,6"
    assert (
        "." not in __import__("core.formato", fromlist=["x"]).coordenada(1234567.891).split(",")[0]
    )


def test_coordenada_ida_y_vuelta_exacta_con_la_copia_tecnica():
    rng = random.Random(20261214)  # FIXTURE: semilla fija
    for _ in range(2000):
        x = rng.uniform(-1e7, 1e7)
        assert (
            leer_decimal(copia_tecnica_o_vacio(x)) == x
        )  # la copia exacta no depende de la lectura
        lectura = __import__("core.formato", fromlist=["x"]).coordenada(x)
        assert (
            abs(leer_decimal(lectura.replace("−", "-")) - x) <= 0.0005 + 1e-9
        )  # redondeo a 3 decimales; sin miles se lee de vuelta


def test_filtro_es_cl_coord_en_plantilla():
    t = Template("{% load formato %}{{ x|es_cl_coord }}|{{ x|es_cl_m }}")
    assert t.render(Context({"x": 489573.2143})) == "489573,214|489.573,214"
