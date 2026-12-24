"""La documentación automática de django-ninja no se publica (mostraría la estructura de la API)."""

from __future__ import annotations

import pytest

RUTAS = ["/api/docs", "/api/openapi.json", "/api/v1/docs", "/api/v1/openapi.json"]


@pytest.mark.django_db
@pytest.mark.parametrize("ruta", RUTAS)
def test_documentacion_cerrada_sin_sesion(client, ruta):
    assert client.get(ruta).status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("ruta", RUTAS)
def test_documentacion_cerrada_con_sesion(client, django_user_model, ruta):
    client.force_login(django_user_model.objects.create_user(username="fx-docs"))
    assert client.get(ruta).status_code == 404
