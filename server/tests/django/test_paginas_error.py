"""Páginas 400 y 500 propias (E41 T3; hallazgo A-04)."""

from __future__ import annotations

import pytest
from django.test import Client

pytestmark = pytest.mark.django_db


def _sin_datos_tecnicos(html: str) -> None:
    for texto in (
        "Traceback",
        "SECRETO-FIXTURE",
        "RuntimeError",
        "_prueba",
        "DisallowedHost",
        ".py",
    ):
        assert texto not in html


def _comun(html: str) -> None:
    assert "Ir a Inicio" in html and 'href="/inicio/"' in html
    assert "ui/tokens.css" in html and "ui/gestion.css" in html
    assert "Error" in html and 'id="contenido"' in html
    _sin_datos_tecnicos(html)


def test_500_propio_sin_consultas(settings, django_assert_num_queries):
    settings.ROOT_URLCONF = "tests.django.urls_error"
    with django_assert_num_queries(0):
        r = Client(raise_request_exception=False).get("/_prueba/falla/")
    assert r.status_code == 500 and settings.DEBUG is False
    html = r.content.decode()
    assert "No se pudo completar la solicitud." in html
    assert "Inténtelo de nuevo. Si continúa, avise al administrador." in html
    _comun(html)


def test_400_por_host_no_permitido(client, django_assert_num_queries):
    with django_assert_num_queries(0):
        r = client.get("/ingresar/", HTTP_HOST="malo.fixture.invalid")
    assert r.status_code == 400
    html = r.content.decode()
    assert "La solicitud no es válida." in html and "malo.fixture" not in html
    _comun(html)
