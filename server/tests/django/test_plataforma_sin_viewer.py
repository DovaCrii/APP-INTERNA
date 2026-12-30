"""La plataforma no carga las pantallas ni las rutas de SOFOS Viewer (ADR 0054, tanda S5)."""

from __future__ import annotations

import pytest
from django.conf import settings
from django.template.loader import get_template
from django.urls import NoReverseMatch, reverse


def test_plantillas_y_estaticos_de_la_plataforma():
    assert not settings.SOFOS_VIEWER
    assert not any("viewer_ui" in str(d) for t in settings.TEMPLATES for d in t.get("DIRS", []))
    assert not any("viewer" in str(d) for d in settings.STATICFILES_DIRS)
    for nombre in (
        "portal/ingreso.html",
        "core/404.html",
        "500.html",
        "portal/personas/lista.html",
    ):
        assert "viewer_ui" not in get_template(nombre).origin.name, nombre


@pytest.mark.parametrize(
    "nombre,args",
    [
        ("visor:detalle", ["FX", 1]),
        ("visor:emitir", ["FX", 1, 1]),
        ("visor:retirar", ["FX", 1, 1]),
        ("portal:personas_accesos", ["FX", 1]),
    ],
)
def test_las_rutas_del_viewer_no_existen_en_la_plataforma(nombre, args):
    with pytest.raises(NoReverseMatch):
        reverse(nombre, args=args)
