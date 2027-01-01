"""Copia de originales, lado servidor (encargo 66, T12): `copia-originales` y `autorizar-copia`, con las rutas
reescritas a una carpeta temporal y claves FIXTURE.

No prueba sshd (`restrict`, `command=`), la cuenta real ni los permisos entre usuarios: todo eso es del servidor.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from .test_instalacion_viewer import INSTALACION, RAIZ, SH, VIEWER, Banco, _codigo, _posix, _todo

UNO = "11111111-1111-4111-8111-111111111111"
DOS = "22222222-2222-4222-8222-222222222222"
AJENO = "33333333-3333-4333-8333-333333333333"
CONTENIDO = bytes(range(256)) * 40 + b"\r\n\x00fin-fixture"
#: lo que la cola exige a una confirmación (`visor/cola.py`)
CONFIRMACION = re.compile(rb"([0-9a-f]{64})\n?")


def sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


class Servidor:
    """`CARGAS` como lo deja la cola tras publicar."""

    def __init__(self, base: Path):
        self.banco = Banco(base)
        self.cargas = self.banco.raiz / "srv" / "sofosviewer" / "cargas"
        for carpeta in ("copia/pendientes", "copia/confirmadas", "copia/conexion", "originales"):
            (self.cargas / carpeta).mkdir(parents=True, exist_ok=True)

    def publicar(self, ident: str, datos: bytes = CONTENIDO, **cambios) -> dict:
        original = self.cargas / "originales" / ident / "original.laz"
        original.parent.mkdir(parents=True, exist_ok=True)
        original.write_bytes(datos)
        ficha = {
            "formato": 1,
            "id": ident,
            "sha256": sha(datos),
            "tamano_bytes": len(datos),
            "proyecto": "FX-1",
            "carpeta": "Nubes",
            "nombre": f"Nube fixture_v1_{ident[:8]}.laz",
            "ruta": f"originales/{ident}/original.laz",
            **cambios,
        }
        texto = json.dumps(ficha, ensure_ascii=False)  # igual que `_escribir_json` de la cola
        (self.cargas / "copia" / "pendientes" / f"{ident}.json").write_text(texto, "utf-8")
        return ficha

    def orden(self, pedido: str | None) -> subprocess.CompletedProcess:
        entorno = {k: v for k, v in os.environ.items() if k != "SSH_ORIGINAL_COMMAND"}
        if pedido is not None:
            entorno["SSH_ORIGINAL_COMMAND"] = pedido
        guion = _posix(self.banco.raiz / "guiones" / "copia-originales")
        return subprocess.run([SH, guion], env=entorno, capture_output=True, timeout=60)

    def estado(self) -> dict:
        return {
            str(p.relative_to(self.cargas)): p.read_bytes() if p.is_file() else None
            for p in sorted(self.cargas.rglob("*"))
        }


@pytest.fixture
def servidor(tmp_path):
    if SH is None:
        pytest.skip("sin sh")
    s = Servidor(tmp_path)
    s.publicar(UNO)
    return s


def test_la_ficha_que_espera_es_la_de_la_cola():
    cola = (RAIZ / "server" / "visor" / "cola.py").read_text(encoding="utf-8")
    assert re.search(r'"ruta": f"originales/\{carga\.uuid\}/\{archivo\.ruta\}",\s*\}', cola)
    assert '_cargas() / "copia" / "pendientes"' in cola


def test_no_usa_eval_ni_toca_sshd():
    for guion in (VIEWER / "copia-originales", INSTALACION / "autorizar-copia"):
        codigo = _codigo(guion)
        assert not re.search(r"\beval\b|sshd_config|systemctl", codigo), guion.name
        assert not re.search(r"^\s*(rm|mv)\b[^\n]*originales", codigo, re.M), guion.name


def test_listar_da_una_ficha_por_linea_y_anota_la_conexion(servidor):
    servidor.publicar(DOS)
    pendientes = servidor.cargas / "copia" / "pendientes"
    (pendientes / f".{AJENO}.json.parcial").write_text("{", "utf-8")
    (pendientes / "otra-cosa.json").write_text("{}", "utf-8")
    ultima = servidor.cargas / "copia" / "conexion" / "ultima"
    assert not ultima.exists()
    r = servidor.orden("listar")
    assert r.returncode == 0, _todo(r)
    fichas = [json.loads(x) for x in r.stdout.decode("utf-8").splitlines()]
    assert [f["id"] for f in fichas] == [UNO, DOS]
    assert ultima.is_file() and ultima.stat().st_size == 0


def test_listar_sin_la_carpeta_de_fichas_falla_y_no_anota(tmp_path):
    if SH is None:
        pytest.skip("sin sh")
    s = Servidor(tmp_path)
    (s.cargas / "copia" / "pendientes").rmdir()
    assert s.orden("listar").returncode != 0
    assert not (s.cargas / "copia" / "conexion" / "ultima").exists()


@pytest.mark.parametrize("desde", [0, 1, 4097, len(CONTENIDO)])
def test_leer_devuelve_los_bytes_exactos_desde_la_posicion(servidor, desde):
    r = servidor.orden(f"leer {UNO} {desde}")
    assert r.returncode == 0, _todo(r)
    assert r.stdout == CONTENIDO[desde:]


def test_leer_no_se_confunde_con_un_nombre_que_imita_la_ruta(servidor):
    servidor.publicar(DOS, b"dos", nombre=f', "ruta": "originales/{DOS}/original.ifc"}}')
    r = servidor.orden(f"leer {DOS} 0")
    assert r.returncode == 0 and r.stdout == b"dos", _todo(r)


def test_confirmar_deja_lo_que_la_cola_lee(servidor):
    huella = sha(CONTENIDO)
    r = servidor.orden(f"confirmar {UNO} {huella}")
    assert r.returncode == 0, _todo(r)
    confirmadas = servidor.cargas / "copia" / "confirmadas"
    assert [p.name for p in confirmadas.iterdir()] == [UNO]
    leido = CONFIRMACION.fullmatch((confirmadas / UNO).read_bytes())
    assert leido and leido[1].decode() == huella
    # el original sigue ahí: borrarlo es cosa de la cola
    assert (servidor.cargas / "originales" / UNO / "original.laz").read_bytes() == CONTENIDO


HUELLA = sha(CONTENIDO)


@pytest.mark.parametrize(
    "pedido",
    [
        None,
        "",
        "id",
        "sh -i",
        "/usr/lib/openssh/sftp-server",
        "scp -f /etc/sofosviewer.env",
        "listar ",
        " listar",
        "listar todo",
        "listar; id",
        "listar\nid",
        "$(id)",
        "*",
        "leer",
        f"leer {UNO}",
        f"leer {UNO} -1",
        f"leer {UNO} 00",
        f"leer {UNO} 1x",
        f"leer {UNO} 0 0",
        f"leer {UNO} 0;id",
        f"leer  {UNO} 0",
        f"leer {UNO} {'9' * 16}",
        f"leer {AJENO} 0",
        "leer ../../../../etc/passwd 0",
        f"leer {UNO}/../{UNO} 0",
        f"leer {'-' * 36} 0",
        f"confirmar {AJENO} {HUELLA}",
        f"confirmar ../pendientes/{UNO} {HUELLA}",
        f"confirmar {UNO} {HUELLA[:-1]}",
        f"confirmar {UNO} {HUELLA.upper()}",
        f"confirmar {UNO} {HUELLA} extra",
        f"borrar {UNO}",
    ],
)
def test_cualquier_otra_orden_no_entrega_ni_crea_nada(servidor, pedido):
    antes = servidor.estado()
    r = servidor.orden(pedido)
    assert r.returncode != 0 and r.stdout == b"", _todo(r)
    assert servidor.estado() == antes


@pytest.mark.parametrize(
    "ruta", ["originales/{u}/../x", "copia/pendientes/{u}.json", "originales/{d}/original.laz"]
)
def test_leer_rechaza_una_ficha_con_otra_ruta(servidor, ruta):
    servidor.publicar(DOS)
    servidor.publicar(UNO, ruta=ruta.format(u=UNO, d=DOS))
    r = servidor.orden(f"leer {UNO} 0")
    assert r.returncode != 0 and r.stdout == b""


@pytest.mark.skipif(sys.platform == "win32", reason="enlaces simbólicos")
def test_leer_no_sigue_enlaces(servidor):
    original = servidor.cargas / "originales" / UNO / "original.laz"
    original.unlink()
    original.symlink_to("/etc/passwd")
    r = servidor.orden(f"leer {UNO} 0")
    assert r.returncode != 0 and r.stdout == b""


# --- autorizar-copia ---

#: FIXTURE: clave pública con 32 bytes en cero, no corresponde a nadie
CLAVE = base64.b64encode(b"\0\0\0\x0bssh-ed25519\0\0\0 " + bytes(32)).decode()


def _cuenta(servidor, existe: bool = True) -> Path:
    banco = servidor.banco
    hogar = banco.raiz / "srv" / "copia-fx"
    hogar.mkdir(parents=True)
    cuerpo = f'echo "copia:x:900:900::{_posix(hogar)}:/bin/sh"' if existe else "exit 2"
    (banco.bin / "getent").write_text(f"#!/bin/sh\n{cuerpo}\n", "utf-8", newline="\n")
    return hogar


def _autorizar(servidor, texto: str):
    archivo = servidor.banco.raiz / "clave.pub"
    archivo.write_bytes(texto.encode())
    return servidor.banco.correr("instalacion/autorizar-copia", _posix(archivo))


def test_autorizar_escribe_una_sola_clave_restringida(servidor):
    hogar = _cuenta(servidor)
    for comentario in ("persona@equipo-fx", "otro"):  # repetirlo reemplaza, no acumula
        r = _autorizar(servidor, f"ssh-ed25519 {CLAVE} {comentario}\r\n")
        assert r.returncode == 0, _todo(r)
    lineas = (hogar / ".ssh" / "authorized_keys").read_text("utf-8").splitlines()
    orden = servidor.banco.reescribir(
        "/bin/sh /opt/sofosviewer/deploy/sofosviewer/copia-originales"
    )
    assert lineas == [f'restrict,command="{orden}" ssh-ed25519 {CLAVE} sofos-copia']


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQfixture",
        f"ssh-ed25519 {CLAVE}\nssh-ed25519 {CLAVE}\n",
        f'command="id" ssh-ed25519 {CLAVE}',
        f"restrict ssh-ed25519 {CLAVE}",
        f"ssh-ed25519 {CLAVE[:-4]}",
        f"ssh-ed25519 {CLAVE}AAAA",
        "ssh-ed25519 AAAA$(id)",
        "-----BEGIN OPENSSH PRIVATE KEY-----\nfixture\n",
    ],
)
def test_autorizar_rechaza_lo_que_no_es_una_clave(servidor, texto):
    hogar = _cuenta(servidor)
    r = _autorizar(servidor, texto)
    assert r.returncode != 0, _todo(r)
    assert not (hogar / ".ssh").exists()


def test_autorizar_sin_la_cuenta_no_crea_nada(servidor):
    hogar = _cuenta(servidor, existe=False)
    r = _autorizar(servidor, f"ssh-ed25519 {CLAVE}\n")
    assert r.returncode != 0 and "no existe la cuenta" in _todo(r)
    assert not (hogar / ".ssh").exists() and servidor.banco.llamadas("useradd") == []
