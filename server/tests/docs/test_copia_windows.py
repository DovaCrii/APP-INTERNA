"""Copia de originales, lado Windows (encargo 66, T13): los guiones PowerShell con dobles. El doble de `ssh`
ejecuta el `copia-originales` real contra una carpeta temporal.

No prueba SSH, huellas de servidor, cuentas locales, permisos NTFS, el programador de tareas, Hyper-V ni un USB.
"""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from .test_copia_originales import CONTENIDO, DOS, UNO, Servidor, sha
from .test_instalacion_viewer import PS, SH, VIEWER, _posix

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or PS is None or SH is None, reason="guiones del anfitrión Windows"
)

ANFITRION = VIEWER / "anfitrion"

SSH_FALSO = """
import os, subprocess, sys
args = sys.argv[1:]
inicio = next(i for i, a in enumerate(args) if "@" in a)
pedido = " ".join(args[inicio + 1:])
with open(os.environ["SSH_LOG_FX"], "a", encoding="utf-8") as f:
    f.write(" ".join(args) + "\\n")
if os.environ.get("HUELLA_FX"):
    sys.stderr.write("Host key verification failed.\\n")
    sys.exit(255)
if pedido == "id" and os.environ.get("ID_FX") == "responde":
    sys.stdout.write("uid=1001(fixture)\\n")
    sys.exit(0)
if pedido == "id" and os.environ.get("ID_FX") == "otro-error":
    sys.stderr.write("orden no encontrada\\n")
    sys.exit(1)
if os.environ.get("SIN_CONFIRMAR_FX") and pedido.startswith("confirmar"):
    sys.exit(255)
entorno = dict(os.environ, SSH_ORIGINAL_COMMAND=pedido)
r = subprocess.run([os.environ["SH_FX"], os.environ["GUION_FX"]], env=entorno, capture_output=True)
salida, codigo = r.stdout, r.returncode
if pedido.startswith("leer"):
    if os.environ.get("CORTE_FX"):
        salida, codigo = salida[: int(os.environ["CORTE_FX"])], 255
    if os.environ.get("ALTERA_FX"):
        salida = salida[:-1] + bytes([salida[-1] ^ 1])
sys.stderr.buffer.write(r.stderr)
sys.stdout.buffer.write(salida)
sys.exit(codigo)
"""


class Oficina:
    def __init__(self, base: Path):
        self.servidor = Servidor(base)
        self.destino = base / "SOFOS"
        self.destino.mkdir()
        (self.destino / ".sofos-originales").write_text("fixture\n", "ascii")
        self.log = base / "ssh.log"
        self.bin = base / "bin-win"
        self.bin.mkdir()
        falso = self.bin / "ssh_falso.py"
        falso.write_text(SSH_FALSO, "utf-8")
        (self.bin / "ssh.cmd").write_text(f'@"{sys.executable}" "{falso}" %*\r\n', "mbcs")
        self.config = base / "copia.config.json"
        self.config.write_text(
            json.dumps(
                {
                    "servidor": "fx.invalid",
                    "usuario_servidor": "sofosviewer-copia",
                    "carpeta": str(base / "cfg"),
                    "destino": str(self.destino),
                }
            ),
            "utf-8",
        )

    def correr(self, *args: str, **fx: str):
        entorno = {
            **os.environ,
            "PATH": os.pathsep.join([str(self.bin), os.environ["PATH"]]),
            "SSH_LOG_FX": str(self.log),
            "SH_FX": SH,
            "GUION_FX": _posix(self.servidor.banco.raiz / "guiones" / "copia-originales"),
            **fx,
        }
        entorno.pop("PSModulePath", None)  # powershell 5.1 usa el suyo
        orden = [PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]
        orden += [str(ANFITRION / "4-copiar-originales.ps1"), "-Config", str(self.config), *args]
        return subprocess.run(
            orden, env=entorno, capture_output=True, text=True, errors="replace", timeout=180
        )

    def copia(self, ficha: dict) -> Path:
        return self.destino / "Proyectos" / ficha["proyecto"] / ficha["carpeta"] / ficha["nombre"]

    def llamadas(self, orden: str = "") -> list[str]:
        if not self.log.exists():
            return []
        lineas = self.log.read_text("utf-8").splitlines()
        return [x for x in lineas if f"sofosviewer-copia@fx.invalid {orden}" in x]

    def confirmada(self, ident: str) -> str | None:
        ruta = self.servidor.cargas / "copia" / "confirmadas" / ident
        return ruta.read_text("ascii").strip() if ruta.exists() else None

    def resultados(self) -> list[str]:
        with (self.destino / "registro_copias.csv").open(encoding="utf-8-sig", newline="") as f:
            return [fila["resultado"] for fila in csv.DictReader(f)]


@pytest.fixture
def oficina(tmp_path):
    return Oficina(tmp_path)


def _todo(r) -> str:
    return r.stdout + r.stderr


def test_copia_comprueba_y_confirma_sin_borrar(oficina):
    a = oficina.servidor.publicar(UNO, nombre=f"Nube ñandú_v1_{UNO[:8]}.laz")
    b = oficina.servidor.publicar(DOS, b"otra nube fixture", carpeta="Modelos")
    r = oficina.correr()
    assert r.returncode == 0, _todo(r)
    assert oficina.copia(a).read_bytes() == CONTENIDO
    assert oficina.copia(b).read_bytes() == b"otra nube fixture"
    assert oficina.confirmada(UNO) == sha(CONTENIDO)
    assert oficina.resultados() == ["COPIADO", "COPIADO"]
    assert (oficina.servidor.cargas / "originales" / UNO / "original.laz").exists()
    assert list(oficina.destino.rglob("*.parcial")) == []
    for linea in oficina.llamadas():
        assert "BatchMode=yes" in linea and "StrictHostKeyChecking=yes" in linea
        assert "UserKnownHostsFile=" in linea and "known_hosts" in linea


def test_mismo_nombre_de_dos_cargas_son_dos_archivos(oficina):
    a = oficina.servidor.publicar(UNO, nombre=f"Nube_v1_{UNO[:8]}.laz")
    b = oficina.servidor.publicar(DOS, b"dos", nombre=f"Nube_v1_{DOS[:8]}.laz")
    assert oficina.correr().returncode == 0
    assert oficina.copia(a).read_bytes() == CONTENIDO and oficina.copia(b).read_bytes() == b"dos"


def test_un_corte_se_continua_desde_donde_quedo(oficina):
    ficha = oficina.servidor.publicar(UNO)
    r = oficina.correr(CORTE_FX="1000")
    assert r.returncode == 1, _todo(r)
    parcial = Path(f"{oficina.copia(ficha)}.parcial")
    assert parcial.read_bytes() == CONTENIDO[:1000] and not oficina.copia(ficha).exists()
    assert oficina.confirmada(UNO) is None
    r = oficina.correr()
    assert r.returncode == 0, _todo(r)
    assert oficina.copia(ficha).read_bytes() == CONTENIDO and not parcial.exists()
    assert oficina.llamadas("leer")[-1].endswith(f"leer {UNO} 1000")


def test_un_byte_alterado_no_se_confirma_y_se_vuelve_a_bajar(oficina):
    ficha = oficina.servidor.publicar(UNO)
    r = oficina.correr(ALTERA_FX="1")
    assert r.returncode == 1 and "SHA_DISTINTO" in r.stderr, _todo(r)
    assert not oficina.copia(ficha).exists() and oficina.confirmada(UNO) is None
    assert oficina.llamadas("confirmar") == []
    assert oficina.correr().returncode == 0
    assert oficina.copia(ficha).read_bytes() == CONTENIDO
    assert oficina.llamadas("leer")[-1].endswith(f"leer {UNO} 0")


def test_corte_al_confirmar_termina_despues_sin_duplicar(oficina):
    ficha = oficina.servidor.publicar(UNO)
    assert oficina.correr(SIN_CONFIRMAR_FX="1").returncode == 1
    assert oficina.copia(ficha).exists() and oficina.confirmada(UNO) is None
    r = oficina.correr()
    assert r.returncode == 0, _todo(r)
    assert oficina.confirmada(UNO) == sha(CONTENIDO) and len(oficina.llamadas("leer")) == 1
    assert oficina.resultados() == ["SIN_CONFIRMAR", "YA_COPIADO"]
    assert len([p for p in (oficina.destino / "Proyectos").rglob("*") if p.is_file()]) == 1


def test_nunca_sobrescribe(oficina):
    ficha = oficina.servidor.publicar(UNO)
    oficina.copia(ficha).parent.mkdir(parents=True)
    oficina.copia(ficha).write_bytes(b"algo anterior")
    r = oficina.correr()
    assert r.returncode == 1 and "YA_EXISTE_DISTINTO" in r.stderr, _todo(r)
    assert oficina.copia(ficha).read_bytes() == b"algo anterior"
    assert oficina.confirmada(UNO) is None and oficina.llamadas("leer") == []


def test_sin_la_marca_no_se_conecta_ni_escribe(oficina):
    oficina.servidor.publicar(UNO)
    (oficina.destino / ".sofos-originales").unlink()
    r = oficina.correr()
    assert r.returncode == 3, _todo(r)
    assert list(oficina.destino.iterdir()) == [] and oficina.llamadas() == []


def test_no_corren_dos_copias_a_la_vez(oficina):
    oficina.servidor.publicar(UNO)
    with (oficina.destino / ".copia.lock").open("wb"):
        r = oficina.correr()
    assert r.returncode == 4 and oficina.llamadas() == [], _todo(r)


def test_sin_espacio_no_baja_nada(oficina):
    oficina.servidor.publicar(UNO, tamano_bytes=10**15 - 1)
    r = oficina.correr()
    assert r.returncode == 1 and "SIN_ESPACIO" in r.stderr, _todo(r)
    assert oficina.llamadas("leer") == [] and oficina.confirmada(UNO) is None


def test_huella_de_servidor_distinta_no_copia(oficina):
    oficina.servidor.publicar(UNO)
    r = oficina.correr(HUELLA_FX="1")
    assert r.returncode == 1 and "SIN_CONEXION" in r.stderr, _todo(r)
    assert not (oficina.destino / "Proyectos").exists()


@pytest.mark.parametrize("respuesta", ["responde", "otro-error"])
def test_si_la_clave_no_esta_restringida_no_copia(oficina, respuesta):
    oficina.servidor.publicar(UNO)
    r = oficina.correr(ID_FX=respuesta)
    assert r.returncode == 1 and "CLAVE_SIN_RESTRICCION" in r.stderr, _todo(r)
    assert len(oficina.llamadas()) == 1 and len(oficina.llamadas("id")) == 1
    assert oficina.confirmada(UNO) is None and not (oficina.destino / "Proyectos").exists()
    assert oficina.resultados() == ["CLAVE_SIN_RESTRICCION"]


def test_primero_comprueba_la_restriccion_y_despues_lista(oficina):
    oficina.servidor.publicar(UNO)
    assert oficina.correr().returncode == 0
    primeras = oficina.llamadas()[:2]
    assert primeras[0].endswith("@fx.invalid id") and primeras[1].endswith("@fx.invalid listar")


@pytest.mark.parametrize(
    "cambios",
    [
        {"proyecto": ".."},
        {"proyecto": "CON"},
        {"carpeta": "..\\.."},
        {"nombre": f"..\\..\\fuera_v1_{UNO[:8]}.laz"},
        {"nombre": "sin-identificador.laz"},
        {"formato": 2},
        {"id": "../x"},
    ],
    ids=lambda c: next(iter(c)),
)
def test_una_ficha_rara_no_se_usa_como_ruta(oficina, cambios):
    oficina.servidor.publicar(UNO, **cambios)
    r = oficina.correr()
    assert r.returncode == 1 and "FICHA_NO_VALIDA" in r.stderr, _todo(r)
    assert not (oficina.destino / "Proyectos").exists() and oficina.llamadas("leer") == []


def test_verificar_avisa_y_no_borra(oficina):
    a = oficina.servidor.publicar(UNO)
    b = oficina.servidor.publicar(DOS, b"dos")
    assert oficina.correr().returncode == 0
    antes = len(oficina.llamadas())
    r = oficina.correr("-Verificar")
    assert r.returncode == 0 and "Verificadas 2 copias; 0" in r.stdout, _todo(r)
    oficina.copia(a).write_bytes(CONTENIDO[:-1] + b"X")
    oficina.copia(b).unlink()
    r = oficina.correr("-Verificar")
    assert r.returncode == 1 and "DISTINTO" in r.stderr and "FALTA" in r.stderr, _todo(r)
    assert oficina.copia(a).exists() and len(oficina.llamadas()) == antes


# --- preparación y mirada del anfitrión ---

DOBLES = """
$ErrorActionPreference = 'Stop'
function Get-Volume { param($DriveLetter) $fs = 'NTFS'; if ($env:SISTEMA) { $fs = $env:SISTEMA }
    [pscustomobject]@{ FileSystem = $fs; SizeRemaining = 50GB; Size = 100GB } }
function Get-LocalUser { param($Name) if ($env:CUENTA_AJENA) { [pscustomobject]@{ Description = 'una persona' } } }
function New-LocalUser { Write-Host 'LLAMADA New-LocalUser' }
function Set-LocalUser { Write-Host 'LLAMADA Set-LocalUser' }
function Register-ScheduledTask { Write-Host 'LLAMADA Register' }
function icacls.exe { Write-Host 'LLAMADA icacls' }
function Get-VM { [CmdletBinding()] param($Name) [pscustomobject]@{ Name = $Name; State = 'Running'; Generation = 2; ReplicationState = 'Disabled' } }
function Get-VMMemory { param($VMName) [pscustomobject]@{ Startup = 32GB; DynamicMemoryEnabled = $false } }
function Get-VMScsiController { param($VMName) }
function Get-VMHardDiskDrive { param($VMName) foreach ($r in 'C:\\fx\\sistema.vhdx', 'E:\\fx\\datos.vhdx') {
    [pscustomobject]@{ ControllerType = 'SCSI'; ControllerNumber = 0; ControllerLocation = 0; Path = $r } } }
function Get-VHD { param($Path) [pscustomobject]@{ VhdType = 'Dynamic'; Size = 450GB; FileSize = 90GB } }
function Get-Partition { }
function Get-VMSnapshot { param($VMName) }
"""


def _con_dobles(tmp_path: Path, guion: str, args: str, **fx: str):
    conductor = tmp_path / "conductor.ps1"
    conductor.write_text(
        f"{DOBLES}\n& '{ANFITRION / guion}' {args}\nexit $LASTEXITCODE\n", encoding="utf-8-sig"
    )
    entorno = {**os.environ, **fx}
    entorno.pop("PSModulePath", None)
    return subprocess.run(
        [PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(conductor)],
        env=entorno, capture_output=True, text=True, errors="replace", timeout=120,
    )  # fmt: skip


def _config(tmp_path: Path, **cambios) -> Path:
    datos = json.loads((ANFITRION / "copia.config.ejemplo.json").read_text("ascii"))
    datos.update(
        servidor="fx.invalid",
        hora="03:00",
        carpeta=str(tmp_path / "cfg"),
        destino=str(tmp_path / "SOFOS"),
    )
    datos.update(cambios)
    ruta = tmp_path / "copia.config.json"
    ruta.write_text(json.dumps(datos), "utf-8")
    return ruta


def test_el_ejemplo_no_trae_servidor_ni_hora(tmp_path):
    datos = json.loads((ANFITRION / "copia.config.ejemplo.json").read_text("ascii"))
    assert datos["servidor"] == "" and datos["hora"] == ""
    r = _con_dobles(
        tmp_path,
        "3-preparar-copia.ps1",
        f"-Config '{ANFITRION / 'copia.config.ejemplo.json'}' -WhatIf",
    )
    assert r.returncode == 2 and "servidor" in r.stderr and "hora" in r.stderr, _todo(r)


def test_preparar_con_whatif_no_hace_nada(tmp_path):
    config = _config(tmp_path)
    antes = sorted(p.name for p in tmp_path.iterdir())
    r = _con_dobles(tmp_path, "3-preparar-copia.ps1", f"-Config '{config}' -WhatIf")
    assert r.returncode == 0 and "No se hizo nada" in r.stdout, _todo(r)
    assert "LLAMADA" not in r.stdout
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted([*antes, "conductor.ps1"])


def _destino_ocupado(tmp_path):
    (tmp_path / "SOFOS").mkdir()
    (tmp_path / "SOFOS" / "de-otro.txt").write_text("x", "ascii")


def _carpeta_ocupada(tmp_path):
    (tmp_path / "cfg").mkdir()
    (tmp_path / "cfg" / "de-otro.txt").write_text("x", "ascii")


@pytest.mark.parametrize(
    ("preparar", "cambios", "fx", "codigo"),
    [
        (None, {}, {"SISTEMA": "exFAT"}, 1),
        (None, {}, {"CUENTA_AJENA": "1"}, 1),
        (_destino_ocupado, {}, {}, 1),
        (_carpeta_ocupada, {}, {}, 1),
        (None, {"destino": "D:\\"}, {}, 2),
        (None, {"hora": "25:00"}, {}, 2),
        (None, {"carpeta": "C:\\con espacios"}, {}, 2),
        (None, {"cuenta_local": ""}, {}, 2),
    ],
    ids=["exfat", "cuenta-ajena", "destino", "carpeta", "raiz", "hora", "espacios", "sin-cuenta"],
)
def test_preparar_se_niega(tmp_path, preparar, cambios, fx, codigo):
    if preparar:
        preparar(tmp_path)
    config = _config(tmp_path, **cambios)
    # con -WhatIf, para que un 1 no se deba solo a no ser administrador
    r = _con_dobles(tmp_path, "3-preparar-copia.ps1", f"-Config '{config}' -WhatIf", **fx)
    assert r.returncode == codigo, _todo(r)
    assert "LLAMADA" not in r.stdout and "WhatIf:" not in r.stdout


def test_mirar_muestra_el_libre_de_la_unidad_de_cada_disco(tmp_path):
    r = _con_dobles(tmp_path, "1-mirar.ps1", "-VM fx")
    assert r.returncode == 0, _todo(r)
    # la primera sección: el doble de Get-VM rechaza argumentos sobrantes
    assert "== Maquina" in r.stdout and "Nombre: fx" in r.stdout, _todo(r)
    assert "unidad C: libre 50 GB de 100 GB" in r.stdout
    assert "unidad E: libre 50 GB de 100 GB" in r.stdout


def test_la_prueba_impresa_activa_lanza_y_permite_desactivar():
    texto = (ANFITRION / "3-preparar-copia.ps1").read_text("ascii")
    assert 0 <= texto.find("Enable-ScheduledTask") < texto.find("Start-ScheduledTask")
    assert "Disable-ScheduledTask" in texto
    # la tarea sigue naciendo desactivada
    assert "-MultipleInstances IgnoreNew -Disable" in texto


# --- regla de OpenSSH para Windows sobre la clave privada, con una clave temporal ---

SISTEMA32 = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32"
KEYGEN = SISTEMA32 / "OpenSSH" / "ssh-keygen.exe"


def _sistema(*orden) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(x) for x in orden], stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=60
    )  # fmt: skip


@pytest.mark.skipif(not KEYGEN.is_file(), reason="sin el OpenSSH de Windows")
def test_openssh_rechaza_una_clave_que_otra_cuenta_puede_leer(tmp_path):
    clave = tmp_path / "clave_fixture"
    assert _sistema(KEYGEN, "-q", "-t", "ed25519", "-N", "", "-f", clave).returncode == 0
    yo = (
        _sistema(SISTEMA32 / "whoami.exe", "/user", "/fo", "csv", "/nh")
        .stdout.strip()
        .split(",")[-1]
        .strip('"')
    )
    icacls = SISTEMA32 / "icacls.exe"
    assert _sistema(icacls, clave, "/inheritance:r", "/grant:r", f"*{yo}:F").returncode == 0
    # control positivo: solo el usuario actual
    r = _sistema(KEYGEN, "-y", "-f", clave)
    assert r.returncode == 0, _todo(r)
    # control negativo: el grupo Usuarios tambien puede leerla
    assert _sistema(icacls, clave, "/grant", "*S-1-5-32-545:R").returncode == 0
    r = _sistema(KEYGEN, "-y", "-f", clave)
    assert r.returncode != 0 and "permissions" in r.stderr.lower(), _todo(r)
