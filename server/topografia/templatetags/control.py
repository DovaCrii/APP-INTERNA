"""Etiquetas de la pestaña Control (encargo 27). Usar: `{% load control %}`. Solo presentan lo ya calculado."""

from __future__ import annotations

from core import formato
from django import template
from django.utils.html import format_html

from topografia import presentacion

register = template.Library()


@register.simple_tag
def resumen_comprobacion(filas):
    return presentacion.resumen_comprobacion(filas)


@register.filter
def cifra_mm(valor):
    """«12,3 mm»; si falta, «sin dato» neutro y sin unidad."""
    texto = formato.milimetros(valor)
    if texto == formato.SIN_DATO:
        return format_html('<span class="sin-dato">{}</span>', texto)
    return f"{texto} mm"
