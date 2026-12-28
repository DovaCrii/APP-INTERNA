"""Ingreso y salida en el servidor (encargo 31, T3). Cuentas y claves sintéticas."""

from __future__ import annotations

import re
from datetime import timedelta

import pytest
from accounts import bloqueo
from accounts.models import IntentoLogin, User
from django.conf import settings
from django.test import Client
from django.urls import reverse
from django.utils import timezone

CLAVE = "clave-de-prueba-larga-7421"
MALA = "clave-equivocada-0000"
CREDENCIALES = "Usuario o contraseña incorrectos."
BLOQUEO = "Demasiados intentos fallidos con este usuario. Espere 15 minutos"


@pytest.fixture
def usuario(db):
    return User.objects.create_user("fx-ingreso", password=CLAVE)


def _enviar(client, nombre="fx-ingreso", clave=CLAVE, **extra):
    return client.post(reverse("portal:ingresar"), {"username": nombre, "password": clave, **extra})


def _cuerpo(respuesta, nombre: str) -> str:
    html = re.sub(r'name="csrfmiddlewaretoken" value="[^"]*"', "", respuesta.content.decode())
    return html.replace(nombre, "")


@pytest.mark.parametrize("ruta", ["portal:portada", "portal:ingresar"])
def test_la_portada_e_ingresar_muestran_el_mismo_formulario(client, db, ruta):
    html = client.get(reverse(ruta)).content.decode()
    assert f'action="{reverse("portal:ingresar")}"' in html
    assert 'autocomplete="username"' in html and 'autocomplete="current-password"' in html
    assert "Ingrese para continuar." not in html and "Sesión cerrada." not in html


def test_ingresar_lleva_a_inicio_y_cambia_la_clave_de_sesion(client, usuario):
    sesion = client.session
    sesion["marca"] = 1
    sesion.save()
    previa = client.cookies[settings.SESSION_COOKIE_NAME].value
    r = _enviar(client)
    assert r.status_code == 302 and r["Location"] == reverse("portal:inicio")
    assert client.cookies[settings.SESSION_COOKIE_NAME].value != previa
    assert client.get(reverse("portal:inicio")).status_code == 200


def test_con_sesion_la_portada_e_ingresar_redirigen(client, usuario):
    client.force_login(usuario)
    for ruta in ("portal:portada", "portal:ingresar"):
        r = client.get(reverse(ruta))
        assert r.status_code == 302 and r["Location"] == reverse("portal:inicio")
        r = client.get(reverse(ruta) + "?next=/proyectos/FX/topografia/1/")
        assert r["Location"] == "/proyectos/FX/topografia/1/"


@pytest.mark.parametrize(
    ("datos", "textos"),
    [
        ({"username": "", "password": "x"}, ["Ingrese su usuario."]),
        ({"username": "x", "password": ""}, ["Ingrese su contraseña."]),
        ({}, ["Ingrese su usuario.", "Ingrese su contraseña."]),
    ],
)
def test_campos_vacios(client, db, datos, textos):
    r = client.post(reverse("portal:ingresar"), datos)
    html = r.content.decode()
    assert r.status_code == 200 and all(t in html for t in textos)
    assert CREDENCIALES not in html and not IntentoLogin.objects.exists()


def test_mala_inexistente_y_desactivada_son_indistinguibles(client, usuario):
    User.objects.create_user("fx-apagada", password=CLAVE, is_active=False)
    casos = [("fx-ingreso", MALA), ("fx-nadie", MALA), ("fx-apagada", CLAVE)]
    respuestas = [(_enviar(Client(), n, c), n, c) for n, c in casos]
    assert {r.status_code for r, _, _ in respuestas} == {200}
    assert len({_cuerpo(r, n) for r, n, _ in respuestas}) == 1
    for r, _, c in respuestas:
        assert CREDENCIALES in r.content.decode() and c not in r.content.decode()


@pytest.mark.parametrize("nombre", ["fx-ingreso", "fx-fantasma"])
def test_el_quinto_fallo_bloquea_y_la_clave_correcta_no_entra(client, usuario, nombre):
    for _ in range(4):
        assert _enviar(client, nombre, MALA).status_code == 200
    r = _enviar(client, nombre, MALA)
    assert r.status_code == 429 and BLOQUEO in r.content.decode()
    r = _enviar(client, nombre, CLAVE)
    assert r.status_code == 429 and BLOQUEO in r.content.decode()
    assert "_auth_user_id" not in client.session and CLAVE not in r.content.decode()


def test_control_negativo_sin_fallos_previos_la_misma_clave_entra(client, usuario):
    assert _enviar(client).status_code == 302 and "_auth_user_id" in client.session


@pytest.mark.parametrize(
    "destino",
    [
        "https://evil.example",
        "//evil.example",
        "/\\evil.example",
        "evil",
        "/",
        "/ingresar/",
        "/salir/",
        "/ingresar/?next=/x",
    ],
)
def test_next_no_valido_lleva_a_inicio(client, usuario, destino):
    html = client.get(reverse("portal:ingresar"), {"next": destino}).content.decode()
    assert "Ingrese para continuar." not in html and "evil" not in html
    r = _enviar(client, next=destino)
    assert r["Location"] == reverse("portal:inicio")


def test_next_valido_avisa_y_se_respeta(client, usuario):
    destino = "/proyectos/FX/topografia/1/?pestana=control"
    html = client.get(reverse("portal:ingresar"), {"next": destino}).content.decode()
    assert "Ingrese para continuar." in html
    assert _enviar(client, next=destino)["Location"] == destino


@pytest.mark.parametrize("nombre", ["a\x00b", "u" * 151])
def test_nombre_con_nulo_o_demasiado_largo_no_da_500(client, db, nombre):
    r = _enviar(client, nombre, MALA)
    assert r.status_code == 200 and CREDENCIALES in r.content.decode()
    assert "\x00" not in r.content.decode() and MALA not in r.content.decode()


@pytest.mark.parametrize(
    ("segundos", "texto"), [(30, "Espere 1 minuto o"), (90, "Espere 2 minutos o")]
)
def test_el_plazo_del_bloqueo_en_singular_y_plural(client, db, segundos, texto):
    IntentoLogin.objects.create(
        clave=bloqueo.clave_de("fx-plazo"),
        bloqueado_hasta=timezone.now() + timedelta(seconds=segundos),
    )
    r = _enviar(client, "fx-plazo", MALA)
    html = r.content.decode()
    assert r.status_code == 429 and texto in html and "1 minutos" not in html


def test_get_salir_da_405_y_no_cierra(client, usuario):
    client.force_login(usuario)
    assert client.get(reverse("portal:salir")).status_code == 405
    assert "_auth_user_id" in client.session


def test_salir_por_post_cierra_y_lo_dice(client, usuario):
    client.force_login(usuario)
    r = client.post(reverse("portal:salir"), follow=True)
    assert r.redirect_chain == [(reverse("portal:ingresar"), 302)]
    assert "Sesión cerrada." in r.content.decode() and "_auth_user_id" not in client.session
    assert "Sesión cerrada." not in client.get(reverse("portal:ingresar")).content.decode()


@pytest.mark.parametrize("ruta", ["portal:salir", "portal:ingresar"])
def test_post_sin_csrf_da_403_con_texto_propio(usuario, ruta):
    c = Client(enforce_csrf_checks=True)
    c.force_login(usuario)
    r = c.post(reverse(ruta), {"username": "fx-ingreso", "password": CLAVE})
    assert r.status_code == 403
    html = r.content.decode()
    assert "El formulario venció o se abrió en otra pestaña." in html
    assert "Vuelva a abrir la página e inténtelo de nuevo." in html
    assert f'<a href="{reverse("portal:ingresar")}">Ir a Ingresar</a>' in html
    assert "_auth_user_id" in c.session


def test_ingreso_no_se_guarda_en_cache(client, db):
    assert "no-store" in client.get(reverse("portal:ingresar"))["Cache-Control"]


# --- sustitutos Unicode sueltos (E41 T4): llegan con un `multipart` de charset distinto de UTF-8 --------


def _multipart(client, campos: dict[str, str]):
    cuerpo = "".join(
        f'--BB\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
        for k, v in campos.items()
    )
    return client.generic(
        "POST",
        reverse("portal:ingresar"),
        f"{cuerpo}--BB--\r\n".encode("ascii"),
        content_type="multipart/form-data; boundary=BB; charset=raw_unicode_escape",
    )


@pytest.mark.parametrize("campo", ["username", "password"])
def test_un_sustituto_suelto_muestra_el_mensaje_comun(client, usuario, campo):
    r = _multipart(client, {"username": "fx-ingreso", "password": CLAVE, campo: "a\\ud800"})
    assert r.status_code == 200 and CREDENCIALES in r.content.decode()


def test_un_sustituto_en_next_se_descarta(client, usuario):
    r = _multipart(client, {"username": "fx-ingreso", "password": CLAVE, "next": "/a\\ud800"})
    assert r.status_code == 302 and r["Location"] == reverse("portal:inicio")


def test_un_nombre_con_tildes_y_emoji_no_se_rechaza(client, db):
    User.objects.create_user("fx-ñandú", password="clave-\U0001f600-larga-7421")
    r = _enviar(client, "fx-ñandú", "clave-\U0001f600-larga-7421")
    assert r.status_code == 302
