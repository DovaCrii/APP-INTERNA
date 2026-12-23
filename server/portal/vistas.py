"""Pantallas de entrada (encargo 31)."""

from __future__ import annotations

from django.http import HttpResponse
from django.views.decorators.http import require_safe


@require_safe
def ingresar(request):
    """Provisional de T2 para que `LOGIN_URL` resuelva; el formulario llega en T3."""
    return HttpResponse("Ingresar")
