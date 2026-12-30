"""Configuración de seguridad: cabeceras anti-marco, hosts, validadores y `check --deploy` en prod."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings

SERVER = Path(__file__).resolve().parents[2]
# Valores de PRUEBA (FIXTURE): ni claves ni hosts reales. La clave es larga y variada para cumplir W009.
ENV_PROD = {
    "DJANGO_SETTINGS_MODULE": "config.settings.prod",
    "JEJ_SECRET_KEY": "fx-" + "".join(chr(65 + (i * 7) % 58) for i in range(60)) + "-prueba",
    "JEJ_ALLOWED_HOSTS": "jej.fixture.invalid",
    "JEJ_CSRF_TRUSTED_ORIGINS": "https://jej.fixture.invalid",
    "JEJ_HSTS_SECONDS": "3600",  # FIXTURE; el valor real lo decide quien despliega
    "JEJ_HSTS_INCLUDE_SUBDOMAINS": "1",
    "JEJ_HSTS_PRELOAD": "1",
    "JEJ_ENTORNO": "PRODUCCION",
    "JEJ_DB_ENGINE": "postgresql",
    "JEJ_DB_NAME": "fx",
    "JEJ_DB_USER": "fx",
    "JEJ_DB_HOST": "db.fixture.invalid",
    "JEJ_DB_PASSWORD": "x-de-prueba",
    "JEJ_DB_SSLMODE": "verify-full",
    "JEJ_DB_POOL_MIN": "2",
    "JEJ_DB_POOL_MAX": "7",
    "JEJ_STATIC_ROOT": "/fixture/estaticos",
    "JEJ_ALMACEN_DIR": "/fixture/almacen",
    "JEJ_PAQUETES_DIR": "/fixture/paquetes",
    "JEJ_PAQUETES_ACCEL": "/_paquetes/",
}


def _manage(env_extra: dict, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JEJ_", "DJANGO_"))}
    env.update(env_extra)
    return subprocess.run(
        [sys.executable, "manage.py", *args], cwd=SERVER, env=env, capture_output=True, text=True,
        timeout=120,
    )  # fmt: skip


def _ajustes_sin_psycopg(tmp_path, extra: str = "") -> dict:
    # En este entorno no está instalado psycopg (ver pixi.toml): el módulo envoltorio importa prod.py TAL CUAL
    # y solo cambia el motor a SQLite en memoria para que `check` pueda cargar. Las opciones de la base
    # (pool, sslmode, contraseña) se prueban aparte en `test_roles_y_config.py`.
    (tmp_path / "prod_sin_psycopg.py").write_text(
        "from config.settings.prod import *  # noqa\n"
        "DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}\n"
        + extra,
        encoding="utf-8",
    )
    return {
        **ENV_PROD,
        "DJANGO_SETTINGS_MODULE": "prod_sin_psycopg",
        "PYTHONPATH": f"{tmp_path}{os.pathsep}{SERVER}",
    }


def _deploy(tmp_path, extra=None):
    env = _ajustes_sin_psycopg(tmp_path)
    r = _manage(env, "check", "--deploy", "--fail-level", "WARNING")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "no issues" in (r.stdout + r.stderr).lower()


@pytest.mark.parametrize(
    "clave",
    [
        "JEJ_SECRET_KEY", "JEJ_ALLOWED_HOSTS", "JEJ_CSRF_TRUSTED_ORIGINS", "JEJ_HSTS_SECONDS",
        "JEJ_HSTS_INCLUDE_SUBDOMAINS", "JEJ_HSTS_PRELOAD", "JEJ_DB_PASSWORD", "JEJ_DB_SSLMODE",
        "JEJ_ENTORNO", "JEJ_STATIC_ROOT", "JEJ_ALMACEN_DIR",
        "JEJ_PAQUETES_DIR", "JEJ_PAQUETES_ACCEL",
    ],
)  # fmt: skip
def test_prod_sin_una_variable_obligatoria_falla_en_voz_alta(clave):
    env = {k: v for k, v in ENV_PROD.items() if k != clave}
    r = _manage(env, "check")
    assert r.returncode != 0 and "ImproperlyConfigured" in r.stderr and clave in r.stderr


@pytest.mark.parametrize(
    "cambio",
    [
        {"JEJ_ALLOWED_HOSTS": "*"}, {"JEJ_DB_ENGINE": "sqlite"}, {"JEJ_HSTS_PRELOAD": "si"},
        {"JEJ_DB_SSLMODE": "prefer"}, {"JEJ_ENTORNO": "DEMO"}, {"JEJ_ADMIN_DJANGO": "1"},
        {"JEJ_PAQUETES_ACCEL": "/_paquetes"}, {"JEJ_PAQUETES_ACCEL": "_paquetes/"},
    ],
)  # fmt: skip
def test_prod_con_valores_inseguros_falla(cambio):
    r = _manage({**ENV_PROD, **cambio}, "check")
    assert r.returncode != 0 and "ImproperlyConfigured" in r.stderr


#: FIXTURE: cada una está apenas por fuera de un umbral de `security.W009`
CLAVES_DEBILES = {
    "49": ("Aa1-Bb2_" * 7)[:49],
    "50-iguales": "a" * 50,
    "prefijo": "django-insecure-" + "Aa1-Bb2_" * 7,
}


@pytest.mark.parametrize("clave", CLAVES_DEBILES.values(), ids=CLAVES_DEBILES)
def test_prod_no_inicia_con_una_clave_debil_y_no_la_muestra(clave):
    r = _manage({**ENV_PROD, "JEJ_SECRET_KEY": clave}, "check")
    assert r.returncode != 0 and "ImproperlyConfigured" in r.stderr and "JEJ_SECRET_KEY" in r.stderr
    assert clave not in r.stdout + r.stderr


def test_prod_inicia_en_el_umbral_exacto(tmp_path):
    env = {**_ajustes_sin_psycopg(tmp_path), "JEJ_SECRET_KEY": "abcde" * 10}  # 50 y 5 distintos
    r = _manage(env, "check")
    assert r.returncode == 0, r.stdout + r.stderr


def test_prod_nunca_crea_archivo_de_clave():
    fuente = (SERVER / "config" / "settings" / "prod.py").read_text(encoding="utf-8")
    assert "secret_key" not in fuente and "write_text" not in fuente and "open(" not in fuente


def test_testserver_solo_en_test_y_no_en_base():
    from config.settings import base

    assert "testserver" not in base.ALLOWED_HOSTS and "testserver" in settings.ALLOWED_HOSTS


def test_cabeceras_anti_marco(client):
    r = client.get("/api/v1/notificaciones")  # 401 también lleva las cabeceras
    assert r.headers["X-Frame-Options"] == "DENY"
    csp = r.headers["Content-Security-Policy"]
    for directiva in (
        "default-src 'self'", "object-src 'none'", "base-uri 'none'", "form-action 'self'",
        "frame-ancestors 'none'",
    ):  # fmt: skip
        assert directiva in csp
    assert "unsafe" not in csp and "*" not in csp


def test_validadores_de_contrasena_estandar():
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError

    assert len(settings.AUTH_PASSWORD_VALIDATORS) == 4
    for mala in ("12345678", "password", "corta1"):
        with pytest.raises(ValidationError):
            validate_password(mala)
    validate_password("una-frase-larga-y-poco-comun-7421")


def test_secret_key_dev_se_crea_con_0600(tmp_path, monkeypatch):
    from config.settings import local

    monkeypatch.delenv("JEJ_SECRET_KEY", raising=False)
    monkeypatch.setattr(local, "LOCAL_DIR", tmp_path / ".local")
    k = local._secret_key()
    ruta = tmp_path / ".local" / "secret_key"
    assert len(k) >= 50 and ruta.read_text(encoding="utf-8").strip() == k
    if os.name != "nt":
        assert oct(ruta.stat().st_mode & 0o777) == "0o600"


# --- encargo 34 (hallazgos 2, 6, 14 y 15) -------------------------------------------------------
def test_prod_collectstatic_termina(tmp_path):
    destino = tmp_path / "estaticos"
    env = {**_ajustes_sin_psycopg(tmp_path), "JEJ_STATIC_ROOT": str(destino)}
    r = _manage(env, "collectstatic", "--noinput")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (destino / "ui" / "gestion.css").is_file()


def test_prod_toma_el_almacen_del_entorno(tmp_path):
    env = {**_ajustes_sin_psycopg(tmp_path), "JEJ_ALMACEN_DIR": str(tmp_path / "almacen")}
    r = _manage(
        env,
        "shell",
        "-v",
        "0",
        "-c",
        "from django.conf import settings; print(settings.ALMACEN_DIR)",
    )
    assert r.stdout.strip() == str(tmp_path / "almacen"), r.stderr


@pytest.mark.parametrize("clave", [None, "c" * 32])
def test_prod_avisa_si_falta_la_clave_del_mandante(tmp_path, clave):
    env = _ajustes_sin_psycopg(tmp_path)
    if clave:
        env["JEJ_CLAVE_SEUDONIMO"] = clave
    r = _manage(env, "check")
    assert r.returncode == 0, r.stderr
    assert ("JEJ_CLAVE_SEUDONIMO" in r.stderr) is (clave is None)


def test_un_500_en_produccion_deja_traza_sin_cuerpo_ni_clave(tmp_path):
    (tmp_path / "urls_falla.py").write_text(
        "from django.urls import path\n"
        "def falla(request):\n"
        "    request.POST.get('clave')\n"
        "    raise RuntimeError('falla FIXTURE')\n"
        "urlpatterns = [path('falla/', falla)]\n",
        encoding="utf-8",
    )
    env = _ajustes_sin_psycopg(tmp_path, "ROOT_URLCONF = 'urls_falla'\n")
    codigo = (
        "from django.test import Client\n"
        "r = Client(raise_request_exception=False).post('/falla/', {'clave': 'CUERPO-FIXTURE-7421'},"
        " secure=True, HTTP_HOST='jej.fixture.invalid')\n"
        "print(r.status_code)\n"
    )
    r = _manage(env, "shell", "-v", "0", "-c", codigo)
    assert r.stdout.strip().endswith("500"), r.stdout + r.stderr
    assert "Traceback" in r.stderr and "RuntimeError: falla FIXTURE" in r.stderr
    salida = r.stdout + r.stderr
    assert "CUERPO-FIXTURE-7421" not in salida and ENV_PROD["JEJ_SECRET_KEY"] not in salida
    assert ENV_PROD["JEJ_DB_PASSWORD"] not in salida


def test_asgi_exige_declarar_los_ajustes():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JEJ_", "DJANGO_"))}
    env["PYTHONPATH"] = os.pathsep.join([str(SERVER), str(SERVER.parent / "worker")])
    args = [sys.executable, "-c", "import config.asgi"]
    r = subprocess.run(args, cwd=SERVER, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode != 0 and "DJANGO_SETTINGS_MODULE" in r.stderr
    env["DJANGO_SETTINGS_MODULE"] = "config.settings.test"
    r = subprocess.run(args, cwd=SERVER, env=env, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr


def _ingreso_superusuario(tmp_path, extra: str = "") -> str:
    env = _ajustes_sin_psycopg(tmp_path, extra)
    codigo = "from django.conf import settings; print(settings.INGRESO_SUPERUSUARIO)"
    r = _manage(env, "shell", "-c", codigo)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout.strip().splitlines()[-1]


def test_prod_no_deja_entrar_al_superusuario_por_la_web(tmp_path):
    assert _ingreso_superusuario(tmp_path) == "False"


def test_control_negativo_la_lectura_distingue_un_ajuste_abierto(tmp_path):
    assert _ingreso_superusuario(tmp_path, "INGRESO_SUPERUSUARIO = True\n") == "True"


# --- cookies propias (auditoría T1) --------------------------------------------------------------
_COOKIES = """
from django.core.management import call_command
from django.test import Client
from accounts.models import User
call_command("migrate", verbosity=0)
User.objects.create_user("fx-cookies", password="una-frase-larga-de-prueba-7421", tipo=User.EXTERNO)
c, host = Client(), {"HTTP_HOST": "jej.fixture.invalid"}
c.cookies["sessionid"] = "ajena"  # cookie de otra aplicación del mismo host
vistas = {}
r = c.get("/ingresar/", secure=True, **host)
vistas.update(r.cookies)
r = c.post("/ingresar/", {"username": "fx-cookies", "password": "una-frase-larga-de-prueba-7421"}, secure=True, **host)
vistas.update(r.cookies)
for n, m in sorted(vistas.items()):
    print("COOKIE", n, bool(m["secure"]), m["path"], m["domain"] or "-")
print("DENTRO", c.get("/inicio/", secure=True, **host).status_code)
"""


def _cookies(tmp_path, extra: str = "") -> tuple[list[list[str]], str]:
    r = _manage(_ajustes_sin_psycopg(tmp_path, extra), "shell", "-v", "0", "-c", _COOKIES)
    assert r.returncode == 0, r.stdout + r.stderr
    lineas = [x.split() for x in r.stdout.splitlines()]
    (dentro,) = [x[1] for x in lineas if x[0] == "DENTRO"]
    return [x[1:] for x in lineas if x[0] == "COOKIE"], dentro


def _propias(cookies) -> bool:
    return all(
        nombre.startswith("__Host-") and segura == "True" and ruta == "/" and dominio == "-"
        for nombre, segura, ruta, dominio in cookies
    )


def test_prod_usa_solo_cookies_propias(tmp_path):
    cookies, dentro = _cookies(tmp_path)
    assert {c[0] for c in cookies} == {"__Host-plataforma_csrf", "__Host-plataforma_sesion"}
    assert _propias(cookies) and dentro == "200"


def test_control_negativo_sin_nombre_propio_se_detecta(tmp_path):
    cookies, _ = _cookies(tmp_path, "SESSION_COOKIE_NAME = 'sessionid'\n")
    assert not _propias(cookies)
