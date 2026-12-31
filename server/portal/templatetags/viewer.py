"""Piezas de las pantallas de SOFOS Viewer (ADR 0054): íconos, glifos de estado, persona y figura α β γ.

Todo sale como SVG en línea sin atributos `style` (la CSP no admite estilos en línea); los colores van en la hoja.
Íconos `home`, `folder`, `users`, `alert-triangle` y `search`: Tabler Icons (MIT). `nube` y `elementos`: íconos SOFOS
del repositorio (`web-viewer/src/ui/iconos/sofos`).
"""

from __future__ import annotations

import math

from accounts import registro_libre, roles, servicios
from core.modulos import ETIQUETA_ROL
from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

#: Nombres del viewer donde difieren de los de la plataforma.
ETIQUETAS_VIEWER = {"COORDINADOR": "Publicador"}

ESTADOS = {
    "emitir": "Por emitir",
    "revision": "En revisión",
    "cerrada": "Cerrada",
    "retirada": "Retirada",
    "nodisp": "No disponible",
}

_NUBE = [
    (12, 3.5),
    (7.5, 5),
    (16.5, 5),
    (4.6, 8.6),
    (10, 8),
    (14.6, 8.4),
    (19.4, 8.6),
    (3.6, 12.6),
    (8, 12),
    (12.4, 12),
    (16.8, 12.2),
    (20.4, 12.6),
    (5, 16.6),
    (10, 16),
    (14.6, 16.2),
    (19, 16.6),
    (8, 19.6),
    (12, 20.6),
    (16, 19.6),
]
_ICONOS = {
    "inicio": '<path d="M5 12l-2 0l9-9l9 9l-2 0M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7M9 21v-6a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v6"/>',
    "carpeta": '<path d="M5 4h4l3 3h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-14a2 2 0 0 1-2-2v-11a2 2 0 0 1 2-2"/>',
    "personas": '<path d="M5 7a4 4 0 1 0 8 0a4 4 0 1 0-8 0M3 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2M16 3.13a4 4 0 0 1 0 7.75M21 21v-2a4 4 0 0 0-3-3.85"/>',
    "aviso": '<path d="M12 9v4M10.363 3.591l-8.106 13.534a1.914 1.914 0 0 0 1.636 2.871h16.214a1.914 1.914 0 0 0 1.636-2.87l-8.106-13.536a1.914 1.914 0 0 0-3.274 0M12 16h.01"/>',
    "buscar": '<path d="M3 10a7 7 0 1 0 14 0a7 7 0 1 0-14 0M21 21l-6-6"/>',
    "nube": "".join(f'<circle class="punto" cx="{x}" cy="{y}" r="1.15"/>' for x, y in _NUBE),
    "elementos": '<path d="M5 3.5h14v3.2h-5.2v10.6H19v3.2H5v-3.2h5.2V6.7H5z"/>',
}

_GLIFOS = {
    "emitir": '<g class="g-puntos"><circle cx="5" cy="6" r="4"/><circle cx="15.5" cy="6" r="3.2"/><circle cx="24.5" cy="6" r="2.6"/><circle cx="32.5" cy="6" r="2"/></g>',
    "revision": '<g class="g-activo"><circle cx="4" cy="6" r="3.2"/><circle cx="12.5" cy="6" r="2.6"/></g><path class="g-linea-activa" d="M18 6H35"/>',
    "cerrada": '<path class="g-linea" d="M1 6H35"/>',
    "retirada": '<path class="g-corte" d="M1 6H35M13 11L23 1"/>',
    "nodisp": '<path class="g-aviso" d="M18 1.5L23.5 10.5H12.5Z"/>',
}


@register.simple_tag
def icono_v(nombre: str):
    return mark_safe(  # noqa: S308 - constantes de este módulo
        f'<svg class="ic" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{_ICONOS[nombre]}</svg>'
    )


def _svg_glifo(estado: str, anima: bool = False) -> str:
    cuerpo = _GLIFOS[estado]
    if anima:
        cuerpo = cuerpo.replace('class="g-linea-activa"', 'class="g-linea-activa traza"')
    return f'<svg class="glifo" width="36" height="12" viewBox="0 0 36 12" aria-hidden="true">{cuerpo}</svg>'


@register.simple_tag
def glifo(estado: str):
    return mark_safe(_svg_glifo(estado))  # noqa: S308


@register.simple_tag
def estado_v(estado: str, anima: bool = False):
    """Glifo y texto del estado de una versión."""
    return mark_safe(  # noqa: S308
        f'<span class="estado">{_svg_glifo(estado, anima)}<b>{ESTADOS[estado]}</b></span>'
    )


@register.simple_tag
def cuentas_por_asignar(user) -> list:
    """Cuentas creadas y sin aprobar; solo para el administrador general (ADR 0055)."""
    if not servicios.es_administrador_general(user):
        return []
    return list(registro_libre.pendientes())


@register.filter
def iniciales(nombre: str) -> str:
    return "".join(p[0] for p in str(nombre).split()[:2]).upper()


@register.simple_tag
def hexa(nombre: str):
    return format_html(
        '<svg class="hexa" width="36" height="40" viewBox="0 0 36 40" aria-hidden="true">'
        '<path d="M18 1L35 10.5V29.5L18 39L1 29.5V10.5Z"/><text x="18" y="25" text-anchor="middle">{}</text></svg>',
        iniciales(nombre),
    )


@register.filter
def publica(rol: str) -> bool:
    """¿Este rol carga y organiza Archivos 3D?"""
    return roles.puede(rol, "visor.publicar")


@register.filter
def rol_viewer(codigo: str) -> str:
    return ETIQUETAS_VIEWER.get(codigo) or ETIQUETA_ROL.get(codigo, codigo)


def _figura(ancho: int, alto: int, clase: str) -> str:
    """Círculo, triángulo inscrito y sus medianas; un lado en rojo de marca pasa de cuatro puntos a línea."""
    chica = alto < 260
    r = min(ancho, alto) / 2 - (28 if chica else 64)
    cx, cy = ancho / 2, alto / 2 + (8 if chica else 0)
    grados = (-90, 150, 30)
    p = [(cx + r * math.cos(math.radians(g)), cy + r * math.sin(math.radians(g))) for g in grados]

    def medio(a, b):
        return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)

    def seg(a, b, extra=""):
        return f'<path d="M{a[0]:.1f} {a[1]:.1f}L{b[0]:.1f} {b[1]:.1f}"{extra}/>'

    a, b, c = p

    def en(t):
        return (b[0] + (c[0] - b[0]) * t, b[1] + (c[1] - b[1]) * t)

    k = 0.55 if chica else 1
    puntos = "".join(
        f'<circle class="f-marca" cx="{en(t)[0]:.1f}" cy="{en(t)[1]:.1f}" r="{q * k:.2f}"/>'
        for t, q in ((0.02, 2.4), (0.11, 3.4), (0.2, 4.4), (0.29, 5.4))
    )
    letras = "".join(
        f'<text class="griega" x="{cx + (r + 16) * math.cos(math.radians(g)):.1f}" '
        f'y="{cy + (r + 16) * math.sin(math.radians(g)) + 6:.1f}" text-anchor="middle">{letra}</text>'
        for letra, g in zip("αβγ", grados, strict=True)
    )
    return (
        f'<svg class="figura {clase}" viewBox="0 0 {ancho} {alto}" aria-hidden="true">'
        f'<g class="f-trazo"><circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}"/>{seg(a, b)}{seg(a, c)}'
        f"{seg(a, medio(b, c))}{seg(b, medio(a, c))}{seg(c, medio(a, b))}</g>"
        f"{seg(en(0.34), c, ' class="f-lado"')}{puntos}{letras}</svg>"
    )


@register.simple_tag
def figura():
    return mark_safe(_figura(840, 700, "grande-f") + _figura(366, 160, "chica-f"))  # noqa: S308
