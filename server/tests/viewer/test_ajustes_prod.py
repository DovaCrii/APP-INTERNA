"""`viewer_prod` carga con sus variables y conserva el endurecimiento de producción. Valores FIXTURE.

Solo lee los ajustes: no inicia Django ni se conecta a PostgreSQL.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SERVER = Path(__file__).resolve().parents[2]
RAIZ = SERVER.parent

CODIGO = """
from django.conf import settings as s
assert s.SOFOS_VIEWER and not s.DEBUG and not s.INGRESO_SUPERUSUARIO
assert s.SESSION_COOKIE_NAME == "__Host-sofosviewer_sesion" and s.SESSION_COOKIE_SECURE
assert s.CSRF_COOKIE_NAME == "__Host-sofosviewer_csrf"
assert s.ROOT_URLCONF == "config.urls_viewer" and "design" not in s.INSTALLED_APPS
assert "django_tasks_db" not in s.INSTALLED_APPS
"""


def test_viewer_prod(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JEJ_", "DJANGO_"))}
    env.update(
        DJANGO_SETTINGS_MODULE="config.settings.viewer_prod",
        PYTHONPATH=os.pathsep.join([str(SERVER), str(RAIZ / "worker")]),
        JEJ_SECRET_KEY="FIXTURE-clave-larga-y-variada-solo-para-esta-prueba-0123456789",
        JEJ_ENTORNO="PRUEBA",
        JEJ_ALLOWED_HOSTS="fx.invalid",
        JEJ_CSRF_TRUSTED_ORIGINS="-",
        JEJ_HSTS_SECONDS="1",
        JEJ_HSTS_INCLUDE_SUBDOMAINS="0",
        JEJ_HSTS_PRELOAD="0",
        JEJ_STATIC_ROOT=str(tmp_path / "static"),
        JEJ_ALMACEN_DIR=str(tmp_path / "almacen"),
        JEJ_PAQUETES_DIR=str(tmp_path / "paquetes"),
        JEJ_PAQUETES_ACCEL="/_paquetes/",
        JEJ_DB_ENGINE="postgresql",
        JEJ_DB_NAME="fx",
        JEJ_DB_USER="fx",
        JEJ_DB_HOST="fx.invalid",
        JEJ_DB_PASSWORD="FIXTURE",
        JEJ_DB_SSLMODE="require",
        JEJ_DB_POOL_MIN="1",
        JEJ_DB_POOL_MAX="2",
        JEJ_DISCO_RESERVA_GB="1",
    )

    def cargar(entorno: dict, ademas: str = "") -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-c", CODIGO + ademas], cwd=SERVER, env=entorno, capture_output=True,
            text=True, timeout=120,
        )  # fmt: skip

    r = cargar(env)
    assert r.returncode == 0, r.stdout + r.stderr
    # segundo factor: obligatorio si no se dice otra cosa; solo `0` lo apaga
    for valor, obligatorio in ((None, True), ("1", True), ("0", False)):
        extra = {} if valor is None else {"JEJ_SEGUNDO_FACTOR": valor}
        r = cargar({**env, **extra}, f"print(s.SEGUNDO_FACTOR_OBLIGATORIO is {obligatorio})")
        assert r.returncode == 0 and r.stdout.split() == ["True"], (valor, r.stdout, r.stderr)
    for valor in ("", "no", "2", "false"):
        malo = cargar({**env, "JEJ_SEGUNDO_FACTOR": valor})
        assert malo.returncode != 0 and "JEJ_SEGUNDO_FACTOR debe ser 0 o 1" in malo.stderr, valor
    # registro libre: apagado si no se dice otra cosa; solo `1` lo enciende. Tope entero mayor que 0
    for valor, activo in ((None, False), ("", False), ("0", False), ("1", True)):
        extra = {} if valor is None else {"JEJ_REGISTRO_LIBRE": valor}
        if activo:
            extra["JEJ_REGISTRO_DOMINIO"] = "oficina.invalid"
        r = cargar({**env, **extra}, f"print(s.REGISTRO_LIBRE is {activo})")
        assert r.returncode == 0 and r.stdout.split() == ["True"], (valor, r.stdout, r.stderr)
    for valor, tope in (("", 20), ("7", 7)):
        r = cargar(
            {**env, "JEJ_REGISTRO_MAX_PENDIENTES": valor}, "print(s.REGISTRO_MAX_PENDIENTES)"
        )
        assert r.returncode == 0 and r.stdout.split() == [str(tope)], (valor, r.stdout, r.stderr)
    for nombre, valor, texto in (
        ("JEJ_REGISTRO_LIBRE", "si", "debe ser 0 o 1"),
        ("JEJ_REGISTRO_LIBRE", "2", "debe ser 0 o 1"),
        ("JEJ_REGISTRO_MAX_PENDIENTES", "0", "debe ser un entero mayor que 0"),
        ("JEJ_REGISTRO_MAX_PENDIENTES", "-1", "debe ser un entero mayor que 0"),
        ("JEJ_REGISTRO_MAX_PENDIENTES", "diez", "debe ser un entero mayor que 0"),
    ):
        malo = cargar({**env, nombre: valor})
        assert malo.returncode != 0 and f"{nombre} {texto}" in malo.stderr, (nombre, valor)
    # con el registro encendido el dominio es obligatorio y válido; apagado se ignora
    libre = {**env, "JEJ_REGISTRO_LIBRE": "1"}
    for valor in (
        None, "", "@oficina.invalid", "oficina", "a.invalid,b.invalid", "oficina .invalid", " oficina.invalid",
    ):  # fmt: skip
        extra = {} if valor is None else {"JEJ_REGISTRO_DOMINIO": valor}
        malo = cargar({**libre, **extra})
        assert malo.returncode != 0 and "JEJ_REGISTRO_DOMINIO" in malo.stderr, valor
    for encendido, dominio, queda in (
        ("1", "Oficina.INVALID", "oficina.invalid"),
        ("0", "no vale", ""),
    ):
        r = cargar(
            {**env, "JEJ_REGISTRO_LIBRE": encendido, "JEJ_REGISTRO_DOMINIO": dominio},
            f"print(s.REGISTRO_DOMINIO == {queda!r})",
        )
        assert r.returncode == 0 and r.stdout.split() == ["True"], (dominio, r.stdout, r.stderr)
    # la reserva de disco es obligatoria y entera
    for valor in ("", "-1", "1,5"):
        malo = cargar({**env, "JEJ_DISCO_RESERVA_GB": valor})
        assert malo.returncode != 0 and "JEJ_DISCO_RESERVA_GB" in malo.stderr, valor


#: valores FIXTURE de la carga web (ADR 0055): todos obligatorios con `JEJ_CARGA_WEB=1`
CARGA = {
    "JEJ_CARGA_MAX_GB": "1",
    "JEJ_CARGA_CUOTA_PROYECTO_GB": "2",
    "JEJ_CARGA_ABIERTAS_MAX": "2",
    "JEJ_CARGA_VENCE_H": "72",
    "JEJ_IFC_TOLERANCIA_LINEAL_M": "0.001",
    "JEJ_IFC_TOLERANCIA_ANGULAR_RAD": "0.35",
    "JEJ_IFC_FUENTE_TOLERANCIAS": "FIXTURE",
    "JEJ_IFC_ELEMENTOS_POR_BLOQUE": "100",
    "JEJ_DISCO_RESERVA_GB": "1",
    "JEJ_CONVERSION_NUBES": "1",
    "JEJ_CONVERSION_MAX_PUNTOS": "1000",
}


def test_carga_web_sin_algun_ajuste_no_inicia(tmp_path):
    base = {k: v for k, v in os.environ.items() if not k.startswith(("JEJ_", "DJANGO_"))}
    base.update(
        DJANGO_SETTINGS_MODULE="config.settings.viewer",
        PYTHONPATH=os.pathsep.join([str(SERVER), str(RAIZ / "worker")]),
    )
    completo = {
        **base,
        **CARGA,
        "JEJ_CARGA_WEB": "1",
        "JEJ_CARGAS_DIR": str(tmp_path / "cargas"),
        "JEJ_CONVERSION_DIR": str(tmp_path / "conversion"),
    }

    def cargar(entorno):
        codigo = "from django.conf import settings as s\nprint(s.CARGA_WEB)"
        return subprocess.run(
            [sys.executable, "-c", codigo], cwd=SERVER, env=entorno, capture_output=True,
            text=True, timeout=120,
        )  # fmt: skip

    r = cargar(completo)
    assert r.returncode == 0 and r.stdout.strip() == "True", r.stderr
    for apagada in ({}, {"JEJ_CARGA_WEB": "0"}):  # apagada no exige nada
        r = cargar({**base, **apagada})
        assert r.returncode == 0 and r.stdout.strip() == "False", r.stderr
    for falta in [*CARGA, "JEJ_CARGAS_DIR", "JEJ_CONVERSION_DIR"]:
        r = cargar({k: v for k, v in completo.items() if k != falta})
        assert r.returncode != 0 and falta in r.stderr, falta
    for nombre, valor in (
        ("JEJ_CARGA_WEB", "si"),
        ("JEJ_CARGA_MAX_GB", "0"),
        ("JEJ_CARGA_VENCE_H", "-1"),
        ("JEJ_IFC_TOLERANCIA_LINEAL_M", "nan"),
        ("JEJ_CONVERSION_NUBES", "si"),
        ("JEJ_CONVERSION_NUBES", "2"),
        ("JEJ_CONVERSION_MAX_PUNTOS", "0"),
        ("JEJ_IFC_FUENTE_TOLERANCIAS", "ADR"),  # en PRUEBA la fuente es FIXTURE
    ):
        r = cargar({**completo, nombre: valor})
        assert r.returncode != 0 and nombre in r.stderr, nombre
