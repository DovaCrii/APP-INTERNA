"""Segundo factor (encargo 35, T7): RFC 6238, un solo uso, contador propio e ingreso por HTML y API."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path

import pytest
from accounts import totp
from accounts.models import IntentoLogin, SegundoFactor, User
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from tests.django.cuentas_ayudas import (
    CLAVE,
    codigo_malo,
    codigo_vigente,
    con_factor,
    cuenta,
)

INICIO = "portal:inicio"


@pytest.fixture(autouse=True)
def _obligatorio(settings):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = True


def test_el_ajuste_base_lo_exige_y_produccion_no_lo_apaga():
    from config.settings import base

    assert base.SEGUNDO_FACTOR_OBLIGATORIO is True
    prod = (Path(base.__file__).parent / "prod.py").read_text(encoding="utf-8")
    assert "SEGUNDO_FACTOR_OBLIGATORIO" not in prod


# --- RFC 6238, apéndice B ------------------------------------------------------------------------
_SEMILLAS = {
    hashlib.sha1: b"12345678901234567890",
    hashlib.sha256: b"12345678901234567890123456789012",
    hashlib.sha512: b"1234567890123456789012345678901234567890123456789012345678901234",
}


@pytest.mark.parametrize(
    ("instante", "sha1", "sha256", "sha512"),
    [
        (59, "94287082", "46119246", "90693936"),
        (1111111109, "07081804", "68084774", "25091201"),
        (1111111111, "14050471", "67062674", "99943326"),
        (1234567890, "89005924", "91819424", "93441116"),
        (2000000000, "69279037", "90698825", "38618901"),
        (20000000000, "65353130", "77737706", "47863826"),
    ],
)
def test_vectores_del_rfc_6238(instante, sha1, sha256, sha512):
    for (algoritmo, semilla), esperado in zip(
        _SEMILLAS.items(), (sha1, sha256, sha512), strict=True
    ):
        secreto = base64.b32encode(semilla).decode().rstrip("=")
        assert totp.codigo_de(secreto, totp.paso_de(instante), 8, algoritmo) == esperado


def test_ventana_de_un_paso_y_sin_repetir():
    s = totp.nuevo_secreto()
    t = 3000.0
    paso = totp.paso_de(t)
    for d in (-1, 0, 1):
        assert totp.paso_que_coincide(s, totp.codigo_de(s, paso + d), t, None) == paso + d
    for d in (-2, 2):
        assert totp.paso_que_coincide(s, totp.codigo_de(s, paso + d), t, None) is None
    assert totp.paso_que_coincide(s, totp.codigo_de(s, paso), t, paso) is None
    for basura in ("", "12345", "1234567", "abcdef", "１２３４５６"):
        assert totp.paso_que_coincide(s, basura, t, None) is None


# --- ingreso por HTML -----------------------------------------------------------------------------
@pytest.fixture
def persona(db):
    u = cuenta("fx-2f")
    return u, con_factor(u)


def _ingresar(c, **extra):
    datos = {"username": "fx-2f", "password": CLAVE, **extra}
    return c.post(reverse("portal:ingresar"), datos)


def _codigo(c, valor):
    return c.post(reverse("portal:codigo"), {"codigo": valor})


def test_clave_correcta_sin_codigo_no_abre_sesion(client, persona):
    r = _ingresar(client)
    assert r.status_code == 302 and r["Location"] == reverse("portal:codigo")
    assert "_auth_user_id" not in client.session
    assert client.get(reverse(INICIO))["Location"].startswith(reverse("portal:ingresar"))


def test_codigo_correcto_ingresa_y_respeta_el_destino(client, persona):
    _, factor = persona
    _ingresar(client, next="/cuenta/contrasena/")
    html = client.get(reverse("portal:codigo")).content.decode()
    assert 'inputmode="numeric"' in html and 'autocomplete="one-time-code"' in html
    r = _codigo(client, codigo_vigente(factor))
    assert r["Location"] == "/cuenta/contrasena/"
    assert client.get(reverse(INICIO)).status_code == 200


def test_un_codigo_sirve_una_sola_vez(persona):
    _, factor = persona
    valor = codigo_vigente(factor)
    a, b = Client(), Client()
    _ingresar(a)
    _ingresar(b)
    assert _codigo(a, valor).status_code == 302
    r = _codigo(b, valor)
    assert r.status_code == 200 and "Código incorrecto." in r.content.decode()
    assert "_auth_user_id" not in b.session


def test_cinco_fallos_bloquean_el_factor_y_no_el_ingreso_con_clave(client, persona):
    u, factor = persona
    _ingresar(client)
    for _ in range(4):
        assert _codigo(client, codigo_malo(factor)).status_code == 200
    r = _codigo(client, codigo_malo(factor))
    assert r.status_code == 429 and "Espere 15 minutos" in r.content.decode()
    assert _codigo(client, codigo_vigente(factor)).status_code == 429  # ni el bueno
    assert "_auth_user_id" not in client.session
    assert not IntentoLogin.objects.exists()  # contador propio
    _ingresar(client)  # volver a poner la clave no reinicia el contador
    assert _codigo(client, codigo_vigente(factor)).status_code == 429
    SegundoFactor.objects.filter(user=u).update(bloqueado_hasta=timezone.now())
    assert _codigo(client, codigo_vigente(factor)).status_code == 302


def test_ingreso_a_medias_vencido_vuelve_a_ingresar(client, persona, settings):
    _, factor = persona
    settings.SEGUNDO_FACTOR_ESPERA_SEGUNDOS = -1
    _ingresar(client)
    r = client.get(reverse("portal:codigo"))
    assert r["Location"] == reverse("portal:ingresar")
    assert "El ingreso venció." in client.get(r["Location"]).content.decode()
    assert _codigo(client, codigo_vigente(factor))["Location"] == reverse("portal:ingresar")


@pytest.mark.parametrize("cambio", ["desactivar", "clave"])
def test_ingreso_a_medias_no_sobrevive_a_la_cuenta(client, persona, cambio):
    u, factor = persona
    _ingresar(client)
    if cambio == "desactivar":
        u.is_active = False
    else:
        u.set_password("otra clave larga de prueba 11")
    u.save()
    _codigo(client, codigo_vigente(factor))
    assert "_auth_user_id" not in client.session


def test_codigo_sin_ingreso_previo_vuelve_a_ingresar(client, db):
    assert client.get(reverse("portal:codigo"))["Location"] == reverse("portal:ingresar")


def test_sesion_abierta_antes_de_activar_se_cierra(db):
    u = cuenta("fx-2f", tipo="EXTERNO")
    vieja = Client()
    vieja.force_login(u)
    assert vieja.get(reverse(INICIO)).status_code == 200
    con_factor(u)
    r = vieja.get(reverse(INICIO))
    assert r.status_code == 302 and r["Location"].startswith(reverse("portal:ingresar"))
    assert "_auth_user_id" not in vieja.session


# --- activación -----------------------------------------------------------------------------------
def test_interno_sin_factor_va_obligado_a_activarlo(client, db):
    cuenta("fx-2f")
    _ingresar(client)
    pantalla = reverse("portal:segundo_factor")
    r = client.get(reverse(INICIO))
    assert r["Location"] == f"{pantalla}?next={reverse(INICIO)}"
    assert client.get("/api/v1/notificaciones").status_code == 403
    assert client.get(reverse("portal:contrasena")).status_code == 302

    html = client.get(pantalla).content.decode()
    factor = SegundoFactor.objects.get()
    assert totp.en_grupos(factor.secreto) in html and "otpauth://totp/" in html
    assert totp.en_grupos(factor.secreto) in client.get(pantalla).content.decode()  # no cambia
    r = client.post(pantalla, {"codigo": codigo_malo(factor)})
    assert (
        "Código incorrecto." in r.content.decode() and 'aria-invalid="true"' in r.content.decode()
    )

    r = client.post(pantalla, {"codigo": codigo_vigente(factor), "next": "/cuenta/contrasena/"})
    assert r["Location"] == "/cuenta/contrasena/"
    assert client.get(reverse(INICIO)).status_code == 200
    html = client.get(pantalla).content.decode()
    assert "La clave no se vuelve a mostrar." in html and factor.secreto not in html
    assert totp.en_grupos(factor.secreto) not in html


def test_para_el_externo_es_opcional(client, db):
    u = cuenta("fx-cliente", tipo="EXTERNO")
    client.force_login(u)
    assert client.get(reverse(INICIO)).status_code == 200
    assert client.get(reverse("portal:segundo_factor")).status_code == 200
    assert client.get(reverse(INICIO)).status_code == 200  # un secreto sin confirmar no obliga


def test_primero_la_clave_y_despues_el_factor(client, db):
    u = cuenta("fx-2f")
    u.debe_cambiar_clave = True
    u.save()
    _ingresar(client)
    assert client.get(reverse("portal:segundo_factor"))["Location"].startswith(
        reverse("portal:contrasena")
    )


# --- API ------------------------------------------------------------------------------------------
def _api(c, **extra):
    datos = {"username": "fx-2f", "password": CLAVE, **extra}
    return c.post("/api/auth/login", datos, content_type="application/json")


def test_la_api_tambien_exige_el_codigo(client, persona):
    _, factor = persona
    r = _api(client)
    assert r.status_code == 401 and r.json()["segundo_factor"] is True
    assert "_auth_user_id" not in client.session
    assert _api(client, codigo=codigo_malo(factor)).status_code == 401
    assert "_auth_user_id" not in client.session
    assert _api(client, codigo=codigo_vigente(factor)).status_code == 200
    assert client.get("/api/v1/notificaciones").status_code == 200


def test_la_api_bloquea_por_codigos_malos(client, persona):
    _, factor = persona
    estados = [_api(client, codigo=codigo_malo(factor)).status_code for _ in range(5)]
    assert estados == [401] * 4 + [429]
    assert _api(client, codigo=codigo_vigente(factor)).status_code == 429


def test_sin_la_clave_el_codigo_no_sirve(client, persona):
    _, factor = persona
    r = _api(client, password="mala-mala-mala-000", codigo=codigo_vigente(factor))
    assert r.status_code == 401 and "segundo_factor" not in r.json()
    assert User.objects.get().segundo_factor.ultimo_paso is None


# --- cuentas sin clasificar (ADR 0049, auditoría T3) ----------------------------------------------
@pytest.mark.parametrize(
    ("tipo", "obligada"), [(None, True), (User.INTERNO, True), (User.EXTERNO, False)]
)
def test_sin_clasificar_tambien_debe_activar_el_segundo_factor(client, db, tipo, obligada):
    u = cuenta("fx-2f")
    User.objects.filter(pk=u.pk).update(tipo=tipo)
    assert _ingresar(client).status_code == 302
    r = client.get(reverse(INICIO))
    api = client.get("/api/v1/notificaciones")
    if obligada:
        assert r.status_code == 302 and r["Location"].startswith(reverse("portal:segundo_factor"))
        assert api.status_code == 403
    else:  # control: la regla de EXTERNO no cambia
        assert r.status_code == 200 and api.status_code == 200
