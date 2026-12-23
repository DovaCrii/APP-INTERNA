"""Sesión de 12 h (encargo 31, T1; D-E7 y K1 = A). Usuarios y datos sintéticos."""

from __future__ import annotations

from datetime import timedelta

import pytest
from accounts.models import User
from django.conf import settings
from django.contrib.sessions.models import Session
from django.urls import reverse
from django.utils import timezone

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
