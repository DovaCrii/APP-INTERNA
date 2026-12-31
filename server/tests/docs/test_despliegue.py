"""Revisión ESTÁTICA de `deploy/` (encargo 36). No prueba nginx ni systemd: eso queda para el servidor o la CI."""

from __future__ import annotations

import os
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


VIEWER = DEPLOY / "sofosviewer"
GUIA_VIEWER = (DEPLOY.parent / "docs" / "operacion" / "DESPLIEGUE_VIEWER.md").read_text(
    encoding="utf-8"
)


def _ordenes(guia: str = GUIA, viewer: bool = False) -> list[str]:
    """Líneas ejecutables: bloques `bash` de una guía y sus archivos de `deploy/`, sin comentarios.

    Cada aplicación se revisa por separado; `aislamiento.sh` (solo lectura) cuenta para las dos.
    """
    bloques = re.findall(r"^```bash\n(.*?)^```", guia, re.M | re.S)
    archivos = [
        p.read_text(encoding="utf-8")
        for p in DEPLOY.rglob("*")
        if p.is_file() and (p.is_relative_to(VIEWER) == viewer or p.name == "aislamiento.sh")
    ]
    lineas = [x for t in (*bloques, *archivos) for x in _sin_comentarios(t).splitlines()]
    return [re.sub(r"\s#.*$", "", x) for x in lineas]


def test_nada_global_ni_sobre_servicios_ajenos():
    prohibido = re.compile(
        r"\bapt(-get)?\s+\w|\breboot\b|\bshutdown\b|tailscale\s+(serve|funnel)\s+reset|"
        r"tailscale\s+(up|down|set|reset)\b|--https=443|\bdocker\s|\bpkill\b|\bkillall\b"
    )
    ordenes = [*_ordenes(), *_ordenes(GUIA_VIEWER, viewer=True)]
    assert [x for x in ordenes if prohibido.search(x)] == []


def _solo_unidades(ordenes: list[str], prefijo: str) -> None:
    verbos = r"systemctl\s+(?:start|stop|restart|reload|enable|disable|kill|mask)\b"
    for linea in ordenes:
        for resto in re.split(verbos, re.sub(r"\s-s\s+\w+", "", linea))[1:]:
            nombres = [x for x in re.split(r"&&|\|\||;", resto)[0].split() if not x.startswith("-")]
            assert nombres and all(x.startswith(prefijo) for x in nombres), linea


def test_systemctl_solo_actua_sobre_nuestras_unidades():
    _solo_unidades(_ordenes(), "plataforma-")


@pytest.mark.parametrize("unidad", UNIDADES, ids=lambda p: p.name)
def test_unidades_con_los_limites_marcados_por_definir(unidad):
    texto = unidad.read_text(encoding="utf-8")
    assert "POR DEFINIR" in texto and "\n# MemoryMax=\n# CPUQuota=\n" in texto


DOBLES = {
    "ss": 'printf "LISTEN 0 1 127.0.0.1:%s 0.0.0.0:*\\n" ${PUERTOS_FX:-22}',
    "tailscale": 'echo "${SERVE_FX:-https://fx.invalid (Funnel on)}"',
    "getent": '[ "$2" != "${CUENTA_FX:-}" ] || exit 0; exit 2',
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

    viewer = ("--sofosviewer", "choques", "5433", "10")
    assert correr(*viewer, PUERTOS_FX="22 8010 8011").returncode == 0  # la plataforma no choca
    for fx in (
        {"PUERTOS_FX": "8020"},
        {"PUERTOS_FX": "8021"},
        {"SERVE_FX": "https://fx.invalid:8443"},
        {"UNIDAD_FX": "sofosviewer-web.service"},
        {"CLUSTER_FX": "18 sofosviewer 5440 online"},
        {"CUENTA_FX": "sofosviewer-conv"},
        {"CUENTA_FX": "sofosviewer-copia"},
        {"UNIDAD_FX": "sofosviewer-conversion.service"},
    ):
        r = correr(*viewer, **fx)
        assert r.returncode == 1 and "ABORTAR" in r.stdout, (fx, r.stdout, r.stderr)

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


# --- SOFOS Viewer (ADR 0054, encargo 58): mismo endurecimiento, nada compartido con la plataforma ---

UNIDADES_VIEWER = sorted((VIEWER / "systemd").glob("*.service"))


def _viewer(relativa: str) -> str:
    return (VIEWER / relativa).read_text(encoding="utf-8")


def _como_viewer(texto: str) -> str:
    """Lo que debe quedar de un archivo de la plataforma al pasarlo al viewer."""
    for antes, despues in (
        ("plataforma", "sofosviewer"), ("8010", "8020"), ("8011", "8021"),
        # única diferencia de rutas: el viewer no tiene API de ingreso y sí registro libre (encargo 62)
        ("|api/auth/login)$", "|crear-cuenta/)$"),
    ):  # fmt: skip
        texto = texto.replace(antes, despues)
    return texto


@pytest.mark.parametrize(
    ("plataforma", "viewer"),
    [
        ("nginx/plataforma.conf.plantilla", "nginx/sofosviewer.conf.plantilla"),
        ("logrotate/plataforma", "logrotate/sofosviewer"),
    ],
)
def test_viewer_nginx_y_logrotate_solo_cambian_nombres_y_puertos(plataforma, viewer):
    # así heredan las comprobaciones de arriba (bucle local, paquetes internos, registros sin consulta)
    esperado = _como_viewer(_sin_comentarios(_leer(plataforma)))
    assert _sin_comentarios(_viewer(viewer)).split() == esperado.split()


@pytest.mark.parametrize("ruta", [r for r in RUTAS_DE_INGRESO if r != "/api/auth/login"])
def test_viewer_toda_ruta_que_autentica_tiene_limite(ruta):
    from django.urls import resolve

    resolve(ruta, urlconf="config.urls_viewer")
    assert _con_limite(ruta, _sin_comentarios(_viewer("nginx/sofosviewer.conf.plantilla")))


def test_viewer_crear_cuenta_tiene_limite():
    from django.urls import resolve

    resolve("/crear-cuenta/", urlconf="config.urls_viewer")
    texto = _sin_comentarios(_viewer("nginx/sofosviewer.conf.plantilla"))
    assert _con_limite("/crear-cuenta/", texto)
    # control negativo: sin declararla en la ubicación limitada, queda sin límite
    sin_ella = texto.replace("|crear-cuenta/)$", ")$")
    assert sin_ella != texto and not _con_limite("/crear-cuenta/", sin_ella)


@pytest.mark.parametrize("unidad", UNIDADES_VIEWER, ids=lambda p: p.name)
def test_viewer_unidades_endurecidas_y_sin_acceso_a_la_plataforma(unidad):
    texto = _sin_comentarios(unidad.read_text(encoding="utf-8"))
    for clave in (
        "User=sofosviewer", "ProtectSystem=strict", "NoNewPrivileges=true", "PrivateTmp=true",
    ):  # fmt: skip
        assert clave in texto
    assert "pixi run" not in texto
    assert "InaccessiblePaths=-/srv/plataforma -/etc/plataforma.env " in texto
    if (
        "EnvironmentFile=" in texto
    ):  # todo lo que lee las variables pasa por la barrera del entorno propio
        orden = re.search(r"^ExecStart=(.*)$", texto, re.M)[1]
        assert orden.startswith("/bin/sh /opt/sofosviewer/deploy/sofosviewer/con-entorno-propio ")
    completo = unidad.read_text(encoding="utf-8")
    assert "POR DEFINIR" in completo and "\n# MemoryMax=\n# CPUQuota=\n" in completo


def test_viewer_unidades_sin_worker_y_uvicorn_en_8021():
    assert sorted(p.name for p in (VIEWER / "systemd").iterdir()) == [
        "sofosviewer-aviso@.service",
        "sofosviewer-cola.service",
        "sofosviewer-conversion.service",
        "sofosviewer-disco.service",
        "sofosviewer-disco.timer",
        "sofosviewer-nginx.service",
        "sofosviewer-respaldo.service",
        "sofosviewer-respaldo.timer",
        "sofosviewer-verificar.service",
        "sofosviewer-verificar.timer",
        "sofosviewer-web.service",
        "sofosviewer.slice",
    ]
    orden = re.search(r"^ExecStart=(.*)$", _viewer("systemd/sofosviewer-web.service"), re.M)[1]
    assert "--host 127.0.0.1 --port 8021" in orden and "--no-access-log" in orden
    # `aislamiento.sh` revisa que ninguna de ellas exista antes de instalar
    guion = _leer("aislamiento.sh")
    for nombre in (
        "verificar.service",
        "verificar.timer",
        "disco.service",
        "disco.timer",
        "aviso@.service",
        "cola.service",
        "conversion.service",
    ):
        assert f"$APP-{nombre}" in guion
    for nombre in ("$APP.slice", "/opt/$APP-versiones", "/etc/$APP-instalacion.env"):
        assert nombre in guion


def _escrituras(texto: str) -> list[str]:
    limpio = _sin_comentarios(texto)
    return [r for x in re.findall(r"^ReadWritePaths=(.*)$", limpio, re.M) for r in x.split()]


#: lo único que cada unidad puede escribir; las demás, nada
ESCRITURAS = {
    "sofosviewer-respaldo.service": ["/srv/sofosviewer/respaldos"],
    "sofosviewer-web.service": ["/srv/sofosviewer/cargas/recibiendo"],
    "sofosviewer-cola.service": [
        "/srv/sofosviewer/cargas",
        "/srv/sofosviewer/conversion",
        "/srv/sofosviewer/paquetes",
    ],
    "sofosviewer-conversion.service": ["/srv/sofosviewer/conversion"],
}


def _web_solo_escribe_lo_que_recibe(texto: str) -> None:
    """ADR 0055: la web es de solo lectura salvo la carpeta de lo que se está subiendo (cambio de requisito)."""
    assert _escrituras(texto) == ["/srv/sofosviewer/cargas/recibiendo"]
    assert "\nReadOnlyPaths=/srv/sofosviewer\n" in _sin_comentarios(texto)


def test_viewer_cada_unidad_escribe_solo_lo_suyo():
    for unidad in UNIDADES_VIEWER:
        esperadas = ESCRITURAS.get(unidad.name, [])
        assert _escrituras(unidad.read_text(encoding="utf-8")) == esperadas, unidad.name
    web = _viewer("systemd/sofosviewer-web.service")
    _web_solo_escribe_lo_que_recibe(web)
    # controles negativos: la misma comprobación rechaza las cargas completas, los paquetes, la raíz y sin lectura
    linea = "ReadWritePaths=/srv/sofosviewer/cargas/recibiendo"
    for alterado in (
        web.replace(linea, "ReadWritePaths=/srv/sofosviewer/cargas"),
        web + "\nReadWritePaths=/srv/sofosviewer/paquetes\n",
        web + "\nReadWritePaths=/srv/sofosviewer\n",
        web.replace(linea, "ReadWritePaths=/"),
        web.replace("ReadOnlyPaths=/srv/sofosviewer", ""),
    ):
        with pytest.raises(AssertionError):
            _web_solo_escribe_lo_que_recibe(alterado)


def test_viewer_el_conversor_esta_aislado():
    texto = _sin_comentarios(_viewer("systemd/sofosviewer-conversion.service"))
    for linea in (
        "User=sofosviewer-conv", "Group=sofosviewer-conv", "PrivateNetwork=yes", "PrivateDevices=yes",
        "CapabilityBoundingSet=", "SystemCallFilter=@system-service", "MemorySwapMax=0", "CPUWeight=idle",
        "IOSchedulingClass=idle", "OOMPolicy=continue", "Slice=sofosviewer.slice",
    ):  # fmt: skip
        assert f"\n{linea}\n" in texto, linea
    assert "EnvironmentFile" not in texto and "SupplementaryGroups" not in texto
    tapadas = " ".join(re.findall(r"^InaccessiblePaths=(.*)$", texto, re.M)).split()
    for ruta in (
        "/etc/sofosviewer.env", "/run/postgresql", "/srv/sofosviewer/paquetes", "/srv/sofosviewer/almacen",
        "/srv/sofosviewer/respaldos", "/srv/sofosviewer/cargas/copia", "/var/lib/sofosviewer-copia",
    ):  # fmt: skip
        assert f"-{ruta}" in tapadas, ruta


@pytest.mark.parametrize("nombre", ["aviso@", "disco", "nginx", "respaldo", "verificar"])
def test_viewer_las_demas_unidades_no_ven_las_cargas(nombre):
    texto = _sin_comentarios(_viewer(f"systemd/sofosviewer-{nombre}.service"))
    assert "InaccessiblePaths=-/srv/sofosviewer/cargas -/srv/sofosviewer/conversion\n" in texto


@pytest.mark.parametrize("nombre", ["respaldo", "verificar", "disco"])
def test_viewer_las_tareas_avisan_si_fallan(nombre):
    texto = _sin_comentarios(_viewer(f"systemd/sofosviewer-{nombre}.service"))
    assert "\nOnFailure=sofosviewer-aviso@%n.service\n" in texto
    assert 'ExecStart=/bin/echo "<3>' in _viewer("systemd/sofosviewer-aviso@.service")


@pytest.mark.skipif(sys.platform == "win32" or not shutil.which("sh"), reason="guion POSIX")
def test_viewer_control_de_espacio(tmp_path):
    doble = tmp_path / "df"
    doble.write_text(f"#!/bin/sh\n{DOBLES['df']}\n", encoding="utf-8", newline="\n")
    doble.chmod(0o755)

    def correr(**fx):
        orden = [shutil.which("sh"), str(VIEWER / "comprobar-disco")]
        entorno = {"PATH": f"{tmp_path}:/usr/bin:/bin", **fx}
        return subprocess.run(orden, env=entorno, capture_output=True, text=True, encoding="utf-8")

    libre = {"LIBRE_KB_FX": str(20 * 1024 * 1024)}  # FIXTURE: 20 GB libres
    assert correr(JEJ_DISCO_RESERVA_GB="10", **libre).returncode == 0
    assert correr(JEJ_DISCO_RESERVA_GB="30", **libre).returncode == 1
    for sin_valor in ({}, {"JEJ_DISCO_RESERVA_GB": ""}, {"JEJ_DISCO_RESERVA_GB": "x"}):
        assert correr(**sin_valor, **libre).returncode == 78


def test_viewer_no_comparte_nombres_rutas_ni_puertos_internos():
    ajenos = [
        x
        for x in _ordenes(GUIA_VIEWER, viewer=True)
        if re.search(r"plataforma|\b801[01]\b", x) and "InaccessiblePaths=" not in x
    ]
    # `aislamiento.sh` sirve a las dos aplicaciones: nombra a ambas
    compartido = _sin_comentarios(_leer("aislamiento.sh")).splitlines()
    assert [x for x in ajenos if x not in compartido] == []


def test_viewer_systemctl_solo_actua_sobre_sus_unidades():
    _solo_unidades(_ordenes(GUIA_VIEWER, viewer=True), "sofosviewer-")


def test_viewer_la_guia_no_publica_en_internet():
    assert [x for x in _ordenes(GUIA_VIEWER, viewer=True) if "funnel" in x] == []


def _variables(texto: str) -> dict[str, str]:
    return dict(x.split("=", 1) for x in _sin_comentarios(texto).split() if x)


def test_viewer_ejemplo_de_variables():
    from tests.django.test_seguridad_config import ENV_PROD

    valores = _variables(_viewer("sofosviewer.env.ejemplo"))
    assert [k for k in ENV_PROD if k not in valores] == []
    assert valores["DJANGO_SETTINGS_MODULE"] == "config.settings.viewer_prod"
    assert valores["JEJ_SECRET_KEY"] == valores["JEJ_DB_PASSWORD"] == ""
    assert valores["JEJ_DB_PORT"] == ""
    assert valores["JEJ_DISCO_RESERVA_GB"] == ""  # obligatoria, sin umbral inventado
    assert [valores[k] for k in valores if k.startswith("JEJ_HSTS_")] == ["", "", ""]
    propias = {"JEJ_DB_NAME": "sofosviewer", "JEJ_DB_USER": "sofosviewer"}
    assert {k: valores[k] for k in propias} == propias


def _barrera_con_doble(carpeta: Path, codigo: int) -> str:
    """Copia de la barrera junto a un doble de `comprobar-montaje` (la real exige el disco del servidor)."""
    copia = carpeta / "con-entorno-propio"
    copia.write_bytes((VIEWER / "con-entorno-propio").read_bytes())
    doble = carpeta / "comprobar-montaje"
    doble.write_text(f"#!/bin/sh\nexit {codigo}\n", encoding="utf-8", newline="\n")
    return copia.as_posix()


@pytest.mark.skipif(not shutil.which("sh"), reason="guion POSIX")
def test_viewer_no_arranca_sin_la_marca_del_disco(tmp_path):
    entorno = _variables(_viewer("sofosviewer.env.ejemplo")) | {"JEJ_DB_PORT": "5499"}  # FIXTURE
    r = subprocess.run(
        [shutil.which("sh"), _barrera_con_doble(tmp_path, 78), "echo", "ARRANCA"],
        env={**os.environ, **entorno}, capture_output=True, text=True, encoding="utf-8",
    )  # fmt: skip
    assert r.returncode == 78 and "ARRANCA" not in r.stdout


@pytest.mark.skipif(not shutil.which("sh"), reason="guion POSIX")
@pytest.mark.parametrize(
    "cambio",
    [
        {},
        {"DJANGO_SETTINGS_MODULE": "config.settings.prod"},
        {"JEJ_DB_NAME": "plataforma"},
        {"JEJ_DB_USER": "plataforma"},
        {"JEJ_DB_HOST": "db.fixture.invalid"},
        {"JEJ_DB_PORT": ""},
        {"JEJ_DB_PORT": "5432"},
        {"JEJ_ALMACEN_DIR": "/srv/plataforma/almacen"},
        {"JEJ_PAQUETES_DIR": "/srv/sofosviewer/../plataforma/paquetes"},
        {"JEJ_STATIC_ROOT": "/srv/plataforma/estaticos"},
        {"JEJ_CARGAS_DIR": "/srv/sofosviewer/paquetes"},
        {"JEJ_CARGAS_DIR": ""},
        {"JEJ_CONVERSION_DIR": "/srv/plataforma/conversion"},
    ],
    ids=lambda c: "-".join(c) or "propio",
)
def test_viewer_no_arranca_con_la_base_ni_las_carpetas_de_la_plataforma(tmp_path, cambio):
    barrera = _barrera_con_doble(tmp_path, 0)
    entorno = _variables(_viewer("sofosviewer.env.ejemplo"))
    entorno |= {"JEJ_DB_PORT": "5499", **cambio}  # puerto FIXTURE
    r = subprocess.run(
        [shutil.which("sh"), barrera, "echo", "ARRANCA"],
        env={**os.environ, **entorno}, capture_output=True, text=True, encoding="utf-8",
    )  # fmt: skip
    if cambio:
        assert r.returncode == 78 and "ARRANCA" not in r.stdout, r.stderr
    else:
        assert r.returncode == 0 and r.stdout.strip() == "ARRANCA", r.stderr
