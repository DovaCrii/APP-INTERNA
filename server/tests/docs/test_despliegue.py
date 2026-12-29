"""Revisión ESTÁTICA de `deploy/` (encargo 36). No prueba nginx ni systemd: eso queda para el servidor o la CI."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

DEPLOY = Path(__file__).resolve().parents[3] / "deploy"


def _leer(relativa: str) -> str:
    return (DEPLOY / relativa).read_text(encoding="utf-8")


def _sin_comentarios(texto: str) -> str:
    return "\n".join(x for x in texto.splitlines() if not x.lstrip().startswith("#"))


NGINX = _sin_comentarios(_leer("nginx/plataforma.conf.plantilla"))
UNIDADES = sorted((DEPLOY / "systemd").glob("*.service"))


def _bloque(inicio: str) -> str:
    desde = NGINX.index("{", NGINX.index(inicio))
    nivel = 0
    for i, c in enumerate(NGINX[desde:], desde):
        nivel += {"{": 1, "}": -1}.get(c, 0)
        if not nivel:
            return NGINX[desde:i]
    raise AssertionError("llaves sin cerrar")


def test_nginx_solo_escucha_en_bucle_local_y_va_al_8011():
    assert NGINX.count("{") == NGINX.count("}")
    escuchas = re.findall(r"^\s*listen\s+([^;]+);", NGINX, re.M)
    assert escuchas and all(e.startswith("127.0.0.1:8010") for e in escuchas)
    assert "server 127.0.0.1:8011;" in NGINX
    assert "return 444;" in NGINX  # host desconocido


def test_paquetes_internos_sin_compresion_y_con_el_etag_de_django():
    bloque = _bloque("location /_paquetes/")
    for directiva in (
        "internal;", "gzip off;", "etag off;", "add_header ETag $upstream_http_etag",
        "add_header X-Content-Type-Options nosniff", "max_ranges 1;",
    ):  # fmt: skip
        assert directiva in bloque, directiva
    assert "gzip on" not in NGINX and "proxy_pass" not in bloque


def test_registros_sin_consulta():
    formatos = re.findall(r"log_format\s+\S+\s+'([^']*)';", NGINX)
    assert len(formatos) == 1
    for prohibida in (
        "$request ", "$request_uri", "$args", "$query_string", "$http_referer", "$http_cookie",
    ):  # fmt: skip
        assert prohibida not in formatos[0] + " ", prohibida
    assert "$ruta_sin_consulta" in formatos[0]
    registros = re.findall(r"^\s*access_log\s+[^;]+;", NGINX, re.M)
    assert [r.split()[-1] for r in registros] == ["sin_consulta;"]
    assert re.findall(r"^\s*error_log\s+\S+\s+(\w+);", NGINX, re.M) == ["crit"]


def test_la_ruta_registrada_no_lleva_el_codigo_de_invitacion():
    patron = re.search(r'map \$request_uri \$ruta_sin_consulta \{\s*"~([^"]+)"\s+\$antes;', NGINX)[
        1
    ]
    hallado = re.match(patron.replace("(?<", "(?P<"), "/invitacion/?t=MARCA-DE-PRUEBA&x=1")
    assert hallado["antes"] == "/invitacion/"


def test_la_cabecera_de_proto_se_sobrescribe():
    assert "proxy_set_header X-Forwarded-Proto https;" in NGINX
    assert "$http_x_forwarded_proto" not in NGINX


def test_uvicorn_en_8011_sin_registro_de_accesos():
    orden = re.search(r"^ExecStart=(.*)$", _leer("systemd/plataforma-web.service"), re.M)[1]
    assert "--host 127.0.0.1 --port 8011" in orden and "--no-access-log" in orden


@pytest.mark.parametrize("unidad", UNIDADES, ids=lambda p: p.name)
def test_unidades_sin_pixi_run_y_endurecidas(unidad):
    texto = _sin_comentarios(unidad.read_text(encoding="utf-8"))
    for clave in (
        "User=plataforma",
        "ProtectSystem=strict",
        "NoNewPrivileges=true",
        "PrivateTmp=true",
    ):
        assert clave in texto
    assert "pixi run" not in texto and "/.pixi/envs/servidor/bin/" in texto


def test_el_ejemplo_de_variables_no_trae_secretos():
    valores = dict(
        x.split("=", 1) for x in _sin_comentarios(_leer("plataforma.env.ejemplo")).split() if x
    )
    for clave in ("JEJ_SECRET_KEY", "JEJ_CLAVE_SEUDONIMO", "JEJ_DB_PASSWORD"):
        assert valores[clave] == ""
    assert valores["JEJ_ALLOWED_HOSTS"] == "@HOST@"


def test_el_ejemplo_trae_toda_variable_obligatoria():
    from tests.django.test_seguridad_config import ENV_PROD

    ejemplo = _leer("plataforma.env.ejemplo")
    assert [k for k in ENV_PROD if f"\n{k}=" not in ejemplo] == []
