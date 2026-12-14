"""Inicio de sesión del E2E de gestión (ADR 0035, T7). Existe solo si `settings.E2E_LOGIN` (config.settings.e2e).

Sin contraseña y solo para los usuarios FIXTURE `fx-*` sembrados por `sembrar_topo_fx`. Además se niega si
DEBUG está apagado, por si el flag quedara activo por error.
"""

from __future__ import annotations

from accounts.models import User
from django.conf import settings
from django.contrib.auth import login
from django.http import Http404, HttpResponseRedirect
from django.utils.http import url_has_allowed_host_and_scheme

PREFIJO = "fx-"


def login_e2e(request, username):
    if not (getattr(settings, "E2E_LOGIN", False) and settings.DEBUG):
        raise Http404
    usuario = User.objects.filter(
        username=username, is_staff=False, is_superuser=False, is_active=True
    ).first()
    if not username.startswith(PREFIJO) or usuario is None:
        raise Http404
    login(request, usuario, backend="accounts.backends.BackendConBloqueo")
    destino = request.GET.get("next", "/")
    if not url_has_allowed_host_and_scheme(destino, allowed_hosts=None) or not destino.startswith(
        "/"
    ):
        destino = "/"
    return HttpResponseRedirect(destino)
