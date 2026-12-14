"""Filtros de plantilla para el formato es-CL de gestión (ADR 0035). Usar: `{% load formato %}`."""

from __future__ import annotations

from django import template

from core import formato as f

register = template.Library()


@register.filter(name="es_cl")
def es_cl(valor, decimales):
    """`{{ x|es_cl:3 }}` -> «489.573,214»; los decimales son obligatorios."""
    return f.formato_es_cl(valor, int(decimales))


@register.filter(name="es_cl_m")
def es_cl_m(valor):
    return f.metros(valor)


@register.filter(name="es_cl_mm")
def es_cl_mm(valor):
    return f.milimetros(valor)


@register.filter(name="copia_tecnica")
def copia_tecnica(valor):
    return f.copia_tecnica_o_vacio(valor)
