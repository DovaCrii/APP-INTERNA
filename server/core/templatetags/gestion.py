"""Etiquetas de plantilla de las pantallas de gestión (ADR 0035). Usar: `{% load gestion %}`."""

from __future__ import annotations

from django import template

from core import estados

register = template.Library()


@register.inclusion_tag("core/_estado.html")
def estado(nivel, texto="", detalle="", no_verificado=None, mono=False, solo_texto=False):
    """`{% estado "advertencia" texto="Georreferencia NO validada" no_verificado=True %}`."""
    return estados.contexto_estado(nivel, texto, detalle, no_verificado, mono, solo_texto)


@register.inclusion_tag("core/_icono.html")
def icono(nombre):
    """Ícono del sprite, decorativo (`aria-hidden`): la palabra siempre va en texto."""
    return {"nombre": nombre}
