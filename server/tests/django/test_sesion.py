"""Sesión de 12 h (encargo 31, T1; D-E7 y K1 = A). Usuarios y datos sintéticos."""

from __future__ import annotations

import hashlib
from datetime import timedelta

import pytest
from accounts.models import User
from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.models import Session
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import HttpResponse, JsonResponse
from django.test import RequestFactory
from django.urls import reverse
from django.utils import timezone
from portal.acceso import sin_cache_con_sesion
from registro import servicios as registro

CLAVE = "clave-de-prueba-larga-7421"


@pytest.fixture
def usuario(db):
    return User.objects.create_user("fx-sesion", password=CLAVE)


def test_ajustes_de_sesion():
    assert settings.SESSION_COOKIE_AGE == 12 * 3600
    assert settings.SESSION_EXPIRE_AT_BROWSER_CLOSE is True
    assert settings.SESSION_SAVE_EVERY_REQUEST is False
    assert settings.LOGIN_URL == "portal:ingresar"


def _entrar(client):
    r = client.post(
        "/api/auth/login",
        {"username": "fx-sesion", "password": CLAVE},
        content_type="application/json",
    )
    assert r.status_code == 200
    return r


def test_vence_a_las_12_h_y_la_cookie_no_lleva_max_age(client, usuario):
    antes = timezone.now()
    r = _entrar(client)
    cookie = r.cookies[settings.SESSION_COOKIE_NAME]
    assert cookie["max-age"] == "" and cookie["expires"] == ""
    vence = Session.objects.get().expire_date
    assert antes + timedelta(hours=12) <= vence <= timezone.now() + timedelta(hours=12)


def test_abrir_paginas_no_extiende_el_vencimiento(client, usuario):
    _entrar(client)
    vence = Session.objects.get().expire_date
    for _ in range(3):
        assert client.get(reverse("portal:inicio")).status_code == 200
        client.get("/health/")
        client.get("/api/v1/notificaciones")
    assert Session.objects.get().expire_date == vence


def test_una_sesion_vencida_deja_de_valer(client, usuario):
    _entrar(client)
    assert client.get("/api/v1/notificaciones").status_code == 200
    Session.objects.update(expire_date=timezone.now() - timedelta(seconds=1))
    assert client.get("/api/v1/notificaciones").status_code == 401


# --- sin caché para todo lo servido con sesión (E41 T2, hallazgo A-03) ---------------------------

PDF = b"%PDF-1.4\n% FIXTURE sintetico, sin datos reales\n1 0 obj<<>>endobj\n%%EOF\n"


@pytest.mark.parametrize("ruta", ["/api/proyectos/FX-PROY/entregables", "/api/v1/notificaciones"])
def test_el_json_con_sesion_no_se_guarda(client, proyecto, coordinador, ruta):
    client.force_login(coordinador)
    r = client.get(ruta)
    assert r.status_code == 200 and r["Cache-Control"] == "no-store"


def test_la_descarga_no_se_guarda_y_llega_intacta(client, proyecto, coordinador):
    e = registro.crear_entregable(proyecto, coordinador, "FX-E1", "FIXTURE")
    rev = registro.subir_revision(
        e, coordinador, "P01", SimpleUploadedFile("a.pdf", PDF, "application/pdf")
    )
    client.force_login(coordinador)
    r = client.get(f"/api/proyectos/{proyecto.codigo}/entregables/FX-E1/revisiones/P01/archivo")
    assert r.status_code == 200 and r["Cache-Control"] == "no-store"
    assert r["X-JEJ-SHA256"] == rev.sha256 == hashlib.sha256(PDF).hexdigest()
    assert 'filename="FX-E1_P01.pdf"' in r["Content-Disposition"]
    assert b"".join(r.streaming_content) == PDF


def _pasar(usuario, respuesta):
    request = RequestFactory().get("/x")
    request.user = usuario
    return sin_cache_con_sesion(lambda _: respuesta)(request)


def test_una_cabecera_propia_no_se_pisa(usuario):
    propia = JsonResponse({})
    propia["Cache-Control"] = "private, no-cache"
    assert _pasar(usuario, propia)["Cache-Control"] == "private, no-cache"


def test_el_html_con_sesion_siempre_es_no_store(usuario):
    html = HttpResponse("x")
    html["Cache-Control"] = "private, no-cache"
    assert _pasar(usuario, html)["Cache-Control"] == "no-store"


def test_sin_sesion_no_se_agrega_la_cabecera():
    assert "Cache-Control" not in _pasar(AnonymousUser(), JsonResponse({}))
