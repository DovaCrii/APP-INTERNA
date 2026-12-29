"""Revisión ESTÁTICA de `deploy/` (encargo 36). No prueba nginx ni systemd: eso queda para el servidor o la CI."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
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


# Rutas sin sesión que comprueban una clave, un código o un enlace.
RUTAS_DE_INGRESO = ("/", "/ingresar/", "/ingresar/codigo/", "/invitacion/", "/api/auth/login")


def _con_limite(ruta: str, texto: str = NGINX) -> bool:
    """¿La ubicación que nginx elegiría para `ruta` (exacta antes que expresión) limita los ingresos?"""
    bloques = re.findall(r"location\s+(=|~)\s+(\S+)\s*\{([^}]*)\}", texto)
    for operador, patron, cuerpo in sorted(bloques, key=lambda b: b[0] != "="):
        if ruta == patron if operador == "=" else re.search(patron, ruta):
            return "limit_req zone=ingreso" in cuerpo
    return False


def test_toda_ruta_que_autentica_tiene_limite():
    from django.urls import resolve

    for ruta in RUTAS_DE_INGRESO:
        resolve(ruta)  # existe en la aplicación
        assert _con_limite(ruta), ruta
    assert not _con_limite("/inicio/") and not _con_limite("/ingresar/otra")
    # control negativo: sin la ubicación exacta, la portada queda sin límite
    sin_portada = re.sub(r"location = / \{[^}]*\}", "", NGINX)
    assert sin_portada != NGINX and not _con_limite("/", sin_portada)


def test_logrotate_reabre_sin_privilegios_y_los_registros_quedan_cerrados():
    rotar = _sin_comentarios(_leer("logrotate/plataforma"))
    pid = re.search(r"^pid (\S+);", NGINX, re.M)[1]
    assert "su plataforma plataforma" in rotar and "create 0640" in rotar
    assert "systemctl" not in rotar and f'kill -USR1 "$(cat {pid})"' in rotar
    unidad = _leer("systemd/plataforma-nginx.service")
    assert "\nLogsDirectoryMode=0750\n" in unidad and "\nUMask=0027\n" in unidad


@pytest.mark.parametrize("nombre", ["web", "worker", "respaldo"])
def test_solo_la_unidad_de_respaldo_escribe_en_respaldos(nombre):
    texto = _sin_comentarios(_leer(f"systemd/plataforma-{nombre}.service"))
    rutas = re.search(r"^ReadWritePaths=(.*)$", texto, re.M)[1].split()
    esperadas = {"/srv/plataforma/almacen", "/srv/plataforma/paquetes"}
    assert set(rutas) == ({"/srv/plataforma/respaldos"} if nombre == "respaldo" else esperadas)
    assert "ProtectSystem=strict" in texto


@pytest.mark.parametrize(
    ("nombre", "tapadas"),
    [
        ("web", {"respaldos"}),
        ("worker", {"respaldos"}),
        ("nginx", {"respaldos", "almacen"}),
        ("respaldo", set()),
    ],
)
def test_cada_servicio_tiene_tapado_lo_que_no_necesita(nombre, tapadas):
    texto = _sin_comentarios(_leer(f"systemd/plataforma-{nombre}.service"))
    halladas = {r for x in re.findall(r"^InaccessiblePaths=(.*)$", texto, re.M) for r in x.split()}
    # control: la unidad de respaldo no tapa nada y sigue pudiendo escribir en `respaldos`
    assert halladas == {f"/srv/plataforma/{x}" for x in tapadas}
    if nombre == "respaldo":
        assert "ReadWritePaths=/srv/plataforma/respaldos" in texto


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
    # HSTS no viene decidido: afecta a todo el nombre de host
    assert [valores[k] for k in valores if k.startswith("JEJ_HSTS_")] == ["", "", ""]


def test_el_ejemplo_trae_toda_variable_obligatoria():
    from tests.django.test_seguridad_config import ENV_PROD

    ejemplo = _leer("plataforma.env.ejemplo")
    assert [k for k in ENV_PROD if f"\n{k}=" not in ejemplo] == []


# --- Aislamiento: nada de lo nuestro toca servicios ajenos ---

GUIA = (DEPLOY.parent / "docs" / "operacion" / "DESPLIEGUE.md").read_text(encoding="utf-8")


def _ordenes() -> list[str]:
    """Líneas ejecutables: bloques `bash` de la guía y archivos de `deploy/`, sin comentarios."""
    bloques = re.findall(r"^```bash\n(.*?)^```", GUIA, re.M | re.S)
    archivos = [p.read_text(encoding="utf-8") for p in DEPLOY.rglob("*") if p.is_file()]
    lineas = [x for t in (*bloques, *archivos) for x in _sin_comentarios(t).splitlines()]
    return [re.sub(r"\s#.*$", "", x) for x in lineas]


def test_nada_global_ni_sobre_servicios_ajenos():
    prohibido = re.compile(
        r"\bapt(-get)?\s+\w|\breboot\b|\bshutdown\b|tailscale\s+(serve|funnel)\s+reset|"
        r"tailscale\s+(up|down|set|reset)\b|--https=443|\bdocker\s|\bpkill\b|\bkillall\b"
    )
    assert [x for x in _ordenes() if prohibido.search(x)] == []


def test_systemctl_solo_actua_sobre_nuestras_unidades():
    verbos = r"systemctl\s+(?:start|stop|restart|reload|enable|disable|kill|mask)\b"
    for linea in _ordenes():
        for resto in re.split(verbos, re.sub(r"\s-s\s+\w+", "", linea))[1:]:
            nombres = [x for x in re.split(r"&&|\|\||;", resto)[0].split() if not x.startswith("-")]
            assert nombres and all(x.startswith("plataforma-") for x in nombres), linea


@pytest.mark.parametrize("unidad", UNIDADES, ids=lambda p: p.name)
def test_unidades_con_los_limites_marcados_por_definir(unidad):
    texto = unidad.read_text(encoding="utf-8")
    assert "POR DEFINIR" in texto and "\n# MemoryMax=\n# CPUQuota=\n" in texto


DOBLES = {
    "ss": 'printf "LISTEN 0 1 127.0.0.1:%s 0.0.0.0:*\\n" ${PUERTOS_FX:-22}',
    "tailscale": 'echo "${SERVE_FX:-https://fx.invalid (Funnel on)}"',
    "getent": "exit 2",
    "systemctl": '[ "$1" = cat ] && { [ "$2" = "${UNIDAD_FX:-}" ]; exit; }; echo "${SERVICIOS_FX:-fx.service}"',
    "pg_lsclusters": 'echo "18 main 5432 online"; [ -z "${CLUSTER_FX:-}" ] || echo "$CLUSTER_FX"',
    "df": 'echo cabecera; k=${LIBRE_KB_FX:-104857600}; [ "$2" != /var ] || k=${LIBRE_VAR_KB_FX:-$k}; echo "fx 1 1 $k 1% /"',
    "curl": "printf 200",
}


@pytest.mark.skipif(sys.platform == "win32" or not shutil.which("sh"), reason="guion POSIX")
def test_aislamiento_aborta_ante_un_choque(tmp_path):
    for nombre, cuerpo in DOBLES.items():
        doble = tmp_path / nombre
        doble.write_text(f"#!/bin/sh\n{cuerpo}\n", encoding="utf-8", newline="\n")
        doble.chmod(0o755)

    def correr(*args, **fx):
        entorno = {"PATH": f"{tmp_path}:/usr/bin:/bin", **fx}
        orden = [shutil.which("sh"), str(DEPLOY / "aislamiento.sh"), *args]
        return subprocess.run(orden, env=entorno, capture_output=True, text=True, encoding="utf-8")

    limpio = correr("choques", "5433", "10")
    assert limpio.returncode == 0, limpio.stdout + limpio.stderr
    for fx in (
        {"PUERTOS_FX": "22 8011"},
        {"PUERTOS_FX": "5433"},
        {"SERVE_FX": "https://fx.invalid:8443"},
        {"UNIDAD_FX": "plataforma-web.service"},
        {"LIBRE_KB_FX": "1048576"},
        {"LIBRE_VAR_KB_FX": "1048576"},  # solo /var sin espacio
        {"CLUSTER_FX": "18 otro 5433 down"},  # detenido: no escucha, pero el puerto es suyo
        {"CLUSTER_FX": "18 otro 8011 down"},
    ):
        r = correr("choques", "5433", "10", **fx)
        assert r.returncode == 1 and "ABORTAR" in r.stdout, (fx, r.stdout, r.stderr)
    assert correr("choques", "5433", "x").returncode == 2
    otro = correr("choques", "5433", "10", CLUSTER_FX="18 otro 5434 down")
    assert otro.returncode == 0, otro.stdout + otro.stderr

    antes, despues = tmp_path / "antes", tmp_path / "despues"
    antes.write_text(correr("foto", "http://fx.invalid/", SERVICIOS_FX="a.service").stdout)
    despues.write_text(correr("foto", "http://fx.invalid/", SERVICIOS_FX="b.service").stdout)
    assert correr("comparar", str(antes), str(antes)).returncode == 0
    r = correr("comparar", str(antes), str(despues))
    assert r.returncode == 1 and "a.service" in r.stdout
