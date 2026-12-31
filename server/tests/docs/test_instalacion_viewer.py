"""Instalación de SOFOS Viewer (encargo 63). Guiones `sh` con DOBLES de los programas del sistema y rutas
reescritas a una carpeta temporal; guiones PowerShell analizados y, el que crea el disco, con dobles de Hyper-V.

No prueba Hyper-V, mkfs, systemd, nginx, PostgreSQL, Tailscale ni scp: todo eso es del servidor.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
VIEWER = RAIZ / "deploy" / "sofosviewer"
INSTALACION = VIEWER / "instalacion"
PASOS = RAIZ / "docs" / "operacion" / "INSTALAR_VIEWER_PASOS.md"

GUIONES_SH = [
    VIEWER / "comprobar-montaje",
    VIEWER / "con-entorno-propio",
    VIEWER / "sofosviewer-manage",
    VIEWER / "comprobar-disco",
    VIEWER / "copia-originales",
    *sorted(p for p in INSTALACION.iterdir() if p.suffix == ""),
]
GUIONES_PS = sorted([*VIEWER.glob("anfitrion/*.ps1"), *VIEWER.glob("oficina/*.ps1")])


def _buscar_sh() -> str | None:
    if sys.platform != "win32":
        return shutil.which("sh")
    git = shutil.which("git")
    if git:
        for relativa in ("usr/bin/sh.exe", "bin/sh.exe"):
            for base in list(Path(git).resolve().parents)[:3]:
                if (base / relativa).is_file():
                    return str(base / relativa)
    return shutil.which("sh")


SH = _buscar_sh()
PS = shutil.which("powershell") or shutil.which("pwsh")
con_sh = pytest.mark.skipif(SH is None, reason="sin sh")


def _codigo(ruta: Path) -> str:
    """Líneas ejecutables (sin comentarios de línea)."""
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    return "\n".join(x for x in lineas if not x.lstrip().startswith("#"))


# --- Estáticas ---


def test_estan_todos_los_guiones():
    assert {p.name for p in INSTALACION.iterdir()} == {
        "actualizar", "autorizar-copia", "compilar", "compilar-potree", "comun", "desinstalar",
        "instalacion.env.ejemplo", "instalar", "potree-2.1.5-linux.patch", "preflight", "preparar-disco", "publicar",
        "revertir",
    }  # fmt: skip
    assert [p.name for p in GUIONES_PS] == [
        "1-mirar.ps1", "2-crear-disco.ps1", "3-preparar-copia.ps1", "4-copiar-originales.ps1",
        "empaquetar.ps1", "enviar.ps1",
    ]  # fmt: skip


@pytest.mark.parametrize("guion", [*GUIONES_SH, *GUIONES_PS], ids=lambda p: p.name)
def test_fin_de_linea_lf(guion):
    assert b"\r" not in guion.read_bytes()


@pytest.mark.parametrize("guion", GUIONES_PS, ids=lambda p: p.name)
def test_powershell_en_ascii(guion):
    guion.read_bytes().decode("ascii")  # PowerShell 5.1 lee sin BOM como ANSI


@con_sh
@pytest.mark.parametrize("guion", GUIONES_SH, ids=lambda p: p.name)
def test_sintaxis_sh(guion):
    if guion.name != "comun":
        assert guion.read_text(encoding="utf-8").startswith("#!/bin/sh\n")
        if guion.name != "sofosviewer-manage":
            assert "\nset -eu\n" in guion.read_text(encoding="utf-8")
    r = subprocess.run([SH, "-n", guion.as_posix()], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.skipif(PS is None, reason="sin PowerShell")
def test_powershell_se_analiza():
    lista = ",".join(f"'{p}'" for p in GUIONES_PS)
    orden = (
        f"foreach ($f in @({lista})) {{ $e = $null; "
        "[void][System.Management.Automation.Language.Parser]::ParseFile($f, [ref]$null, [ref]$e); "
        'foreach ($x in $e) { Write-Output "$f $($x.Message)" } }'
    )
    r = subprocess.run([PS, "-NoProfile", "-Command", orden], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "", r.stdout + r.stderr


def test_los_guiones_del_anfitrion_no_apagan_borran_ni_formatean():
    prohibido = re.compile(
        r"\b(Stop-VM|Restart-VM|Stop-Computer|Restart-Computer|Remove-\w+|Format-\w+|Clear-Disk|"
        r"Initialize-Disk)\b"
    )
    for guion in GUIONES_PS:
        assert prohibido.findall(_codigo(guion)) == [], guion.name
    mirar = _codigo(VIEWER / "anfitrion" / "1-mirar.ps1")
    cambia = r"\b(New|Set|Add|Start|Enable|Disable|Mount|Dismount|Checkpoint|Resize|Move)-\w+"
    assert re.findall(cambia, mirar) == []
    assert prohibido.search("Stop-VM x") and re.search(cambia, "New-VHD")  # control negativo


def test_prohibiciones_en_los_guiones_del_servidor():
    for guion in GUIONES_SH:
        codigo = _codigo(guion)
        assert not re.search(
            r"\bpg_dropcluster\b|\bdropdb\b|\buserdel\b|mkfs[^\n]* -F\b", codigo
        ), guion
        assert not re.search(r"(^|[;&|]\s*)mount\s+-a\b", codigo, re.M), guion
        assert not re.search(r"tailscale\s+funnel", codigo), guion
        if guion.name != "preparar-disco":
            assert "mkfs" not in codigo, guion
    quitar = _codigo(INSTALACION / "desinstalar")
    for linea in quitar.splitlines():
        if re.search(r"^\s*rm\b", linea):
            assert "/srv/" not in linea and "$DATOS_DIR" not in linea, linea
            assert "sofosviewer.env" not in linea and "versiones" not in linea, linea


def test_nada_abre_tailscale_solo_se_imprime_la_orden():
    for guion in GUIONES_SH:
        for linea in _codigo(guion).splitlines():
            if "tailscale serve --bg" in linea:
                assert linea.lstrip().startswith("echo "), linea
    assert "tailscale serve --bg --https=8443" in _codigo(INSTALACION / "instalar")


def test_la_lista_de_pasos_no_publica_en_internet_ni_toca_lo_ajeno():
    texto = PASOS.read_text(encoding="utf-8")
    bloques = "\n".join(re.findall(r"^```\w*\n(.*?)^```", texto, re.M | re.S))
    assert "preflight" in bloques and "--https=8443" in bloques
    assert not re.search(
        r"funnel|serve\s+reset|--https=443\b|\breboot\b|\bapt(-get)?\s|tailscale\s+(up|set)\b",
        bloques,
    )


def test_actualizar_detiene_la_web_antes_de_respaldar():
    codigo = _codigo(INSTALACION / "actualizar")
    detener = codigo.index("systemctl stop sofosviewer-web")
    respaldar = codigo.index("systemctl start sofosviewer-respaldo;")
    assert detener < respaldar < codigo.index("manage migrate")
    fallo = codigo[respaldar : codigo.index("\nfi\n", respaldar)]
    assert "systemctl start sofosviewer-web" in fallo and "fallar" in fallo


# --- Banco de pruebas: rutas reescritas y dobles ---


def _posix(ruta: Path) -> str:
    texto = ruta.resolve().as_posix()
    if sys.platform == "win32":
        texto = "/" + texto[0].lower() + texto[2:]
    return texto


DOBLES = {
    "id": "echo 0",
    "install": """
d= ; destino=
args=
while [ $# -gt 0 ]; do
    case "$1" in -d) d=1 ;; -o | -g | -m) shift ;; *) args="$args $1" ;; esac
    shift
done
set -- $args
if [ -n "$d" ]; then mkdir -p "$@"; else cp "$1" "$2"; fi""",
    "chown": ":",
    "chattr": ":",
    "chmod": ":",
    "getent": "exit ${GETENT_FX:-0}",
    "nproc": "echo ${NPROC_FX:-8}",
    "free": 'echo "cabecera"; echo "Mem: ${TOTAL_FX:-33554432} 0 0 0 0 ${DISPONIBLE_FX:-29360128}"',
    "useradd": ":",
    "systemctl": '[ "$1" != is-active ] || exit ${ACTIVO_FX:-3}',
    "systemd-run": ":",
    "mount": "exit ${MONTAR_FX:-0}",
    "mountpoint": "exit ${MONTAJE_FX:-0}",
    "tailscale": """
case "$*" in
    *--json*) printf '{"AllowFunnel": {"fx.invalid:%s": true}}\\n' "${FUNNEL_FX:-443}" ;;
    *) echo "https://fx.invalid (Funnel on)"; echo "|-- / proxy http://127.0.0.1:${PUERTO_FX:-8020}" ;;
esac""",
    "lsblk": """
case "$*" in
    "-dno TYPE "*) echo "${TIPO_FX:-disk}" ;;
    "-bdno SIZE "*) echo "${BYTES_FX:-1073741824}" ;;
    "-dno HCTL "*) echo "2:0:0:${LUN_FX:-1}" ;;
    "-nro NAME "*) echo sdb; [ -z "${PARTICION_FX:-}" ] || echo sdb1 ;;
    "-nro MOUNTPOINT "*) echo "${MONTADO_FX:-}" ;;
    "-dnbo NAME,SIZE,TYPE") echo "sda 375809638400 disk" ;;
    *) exit 1 ;;
esac""",
    "swapon": 'echo "${SWAP_FX:-/swap.img}"',
    "wipefs": 'echo "${FIRMA_FX:-}"',
    "blkid": '[ "$1" = -p ] && exit ${BLKID_FX:-2}; echo 00000000-fixt-fixt-fixt-000000000000',
    "cmp": "exit ${CEROS_FX:-0}",
    "mkfs.ext4": ":",
    "findmnt": """
[ -z "${ROMPE_FX:-}" ] || ! grep -q nofail "$FSTAB_FX" || { echo "   [E] fixture"; exit 1; }
exit 0""",
    "curl": ":",
}


class Banco:
    """Copia de `deploy/sofosviewer` con /etc, /opt, /srv, /root y /sys dentro de una carpeta temporal."""

    def __init__(self, base: Path):
        self.base = base
        self.raiz = base / "r"
        self.bin = base / "bin"
        self.registro = base / "llamadas"
        for carpeta in (
            "etc",
            "opt",
            "srv",
            "root",
            "var/lib",
            "sys/block/sdb/holders",
            "guiones/instalacion",
        ):
            (self.raiz / carpeta).mkdir(parents=True, exist_ok=True)
        self.bin.mkdir()
        for nombre, cuerpo in DOBLES.items():
            anota = f'echo "{nombre} $*" >>"{_posix(self.registro)}"\n'
            doble = self.bin / nombre
            doble.write_text(f"#!/bin/sh\n{anota}{cuerpo}\n", encoding="utf-8", newline="\n")
            doble.chmod(0o755)
        for origen in GUIONES_SH:
            relativa = origen.relative_to(VIEWER)
            texto = self.reescribir(origen.read_text("utf-8"))
            self.escribir(self.raiz / "guiones" / relativa, texto)

    def reescribir(self, texto: str) -> str:
        return re.sub(
            r"(?<![\w.$}])/(?=(etc|opt|srv|root|sys|var)/)", _posix(self.raiz) + "/", texto
        )

    @staticmethod
    def escribir(ruta: Path, texto: str) -> Path:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8", newline="\n")
        return ruta

    def correr(self, guion: str, *args: str, entrada: str = "", **fx: str):
        rutas = [str(self.bin), str(Path(SH).parent), os.environ["PATH"]]
        entorno = {**os.environ, "PATH": os.pathsep.join(rutas), **fx}
        entorno["FSTAB_FX"] = _posix(self.raiz / "etc" / "fstab")
        orden = [SH, _posix(self.raiz / "guiones" / guion), *args]
        return subprocess.run(
            orden, env=entorno, input=entrada.encode(), capture_output=True, timeout=120
        )

    def llamadas(self, programa: str) -> list[str]:
        if not self.registro.exists():
            return []
        lineas = self.registro.read_text(encoding="utf-8").splitlines()
        return [x for x in lineas if x.split(" ", 1)[0] == programa]

    def marcar(self) -> None:
        self.escribir(self.raiz / "srv/sofosviewer/.sofosviewer-disco", "sofosviewer-datos-1\n")


@pytest.fixture
def banco(tmp_path):
    if SH is None:
        pytest.skip("sin sh")
    return Banco(tmp_path)


def _todo(r) -> str:
    return (r.stdout + r.stderr).decode("utf-8", "replace")


# --- comprobar-montaje ---


def test_sin_marca_sale_78(banco):
    assert banco.correr("comprobar-montaje").returncode == 78
    banco.escribir(banco.raiz / "srv/sofosviewer/.sofosviewer-disco", "otra-cosa\n")
    assert banco.correr("comprobar-montaje").returncode == 78
    banco.marcar()
    assert banco.correr("comprobar-montaje", MONTAJE_FX="1").returncode == 0


# --- preparar-disco ---

FORMATEAR = (
    "instalacion/preparar-disco",
    "formatear",
    "/dev/sdb",
    "--bytes",
    "1073741824",
    "--lun",
    "1",
)
CONFIRMA = "FORMATEAR /dev/sdb 1073741824\n"
FSTAB = "UUID=fixture / ext4 defaults 0 1\n"


def _listo(banco: Banco) -> Path:
    banco.escribir(banco.raiz / "etc/fstab", FSTAB)
    banco.escribir(banco.raiz / "root/sofosviewer-antes/discos", "sda 375809638400 disk\n")
    return banco.raiz / "etc" / "fstab"


def test_formatear_un_disco_nuevo_y_vacio(banco):
    fstab = _listo(banco)
    r = banco.correr(*FORMATEAR, entrada=CONFIRMA)
    assert r.returncode == 0, _todo(r)
    assert banco.llamadas("mkfs.ext4") == ["mkfs.ext4 -L sofosviewer -m 0 /dev/sdb"]
    assert len(banco.llamadas("chattr")) == 1
    lineas = fstab.read_text(encoding="utf-8").splitlines()
    assert lineas[0] == FSTAB.strip() and len(lineas) == 2
    assert lineas[1].endswith("/srv/sofosviewer ext4 defaults,nofail,nosuid,nodev,noexec 0 2")
    montar = banco.llamadas("mount")
    assert len(montar) == 1 and montar[0].endswith("/srv/sofosviewer")
    assert banco.correr("comprobar-montaje").returncode == 0


@pytest.mark.parametrize(
    "fx",
    [
        {"TIPO_FX": "part"},
        {"BYTES_FX": "999"},
        {"LUN_FX": "2"},
        {"PARTICION_FX": "1"},
        {"MONTADO_FX": "/mnt"},
        {"SWAP_FX": "/dev/sdb"},
        {"FIRMA_FX": "sdb 0x438 ext4"},
        {"BLKID_FX": "0"},
        {"BLKID_FX": "4"},
        {"CEROS_FX": "1"},
    ],
    ids=lambda f: "-".join(f"{k}{v}" for k, v in f.items()).replace("/", "_").replace(" ", "_"),
)
def test_no_formatea_si_el_disco_no_cumple(banco, fx):
    fstab = _listo(banco)
    r = banco.correr(*FORMATEAR, entrada=CONFIRMA, **fx)
    assert r.returncode != 0, _todo(r)
    assert banco.llamadas("mkfs.ext4") == [] and banco.llamadas("mount") == []
    assert fstab.read_text(encoding="utf-8") == FSTAB


def _sin_foto(b):
    (b.raiz / "root/sofosviewer-antes/discos").unlink()


def _ya_existia(b):
    b.escribir(b.raiz / "root/sofosviewer-antes/discos", "sda 1 disk\nsdb 1073741824 disk\n")


def _con_dependientes(b):
    b.escribir(b.raiz / "sys/block/sdb/holders/dm-0", "")


def _carpeta_existe(b):
    (b.raiz / "srv/sofosviewer").mkdir(parents=True)


def _ya_en_fstab(b):
    linea = f"UUID=x {_posix(b.raiz)}/srv/sofosviewer ext4 defaults 0 2\n"
    b.escribir(b.raiz / "etc/fstab", FSTAB + linea)


@pytest.mark.parametrize(
    "romper", [_sin_foto, _ya_existia, _con_dependientes, _carpeta_existe, _ya_en_fstab]
)
def test_no_formatea_si_el_estado_no_cumple(banco, romper):
    fstab = _listo(banco)
    romper(banco)
    antes = fstab.read_text(encoding="utf-8")
    r = banco.correr(*FORMATEAR, entrada=CONFIRMA)
    assert r.returncode != 0, _todo(r)
    assert banco.llamadas("mkfs.ext4") == []
    assert fstab.read_text(encoding="utf-8") == antes


@pytest.mark.parametrize(
    "respuesta", ["", "si\n", "FORMATEAR /dev/sdb\n", "formatear /dev/sdb 1073741824\n"]
)
def test_no_formatea_sin_la_confirmacion_exacta(banco, respuesta):
    _listo(banco)
    r = banco.correr(*FORMATEAR, entrada=respuesta)
    assert r.returncode != 0 and banco.llamadas("mkfs.ext4") == []


@pytest.mark.parametrize(
    "args",
    [
        (),
        ("formatear", "/dev/sdb"),
        ("formatear", "/dev/sdb1", "--bytes", "1", "--lun", "1"),
        ("formatear", "/dev/sdb", "--bytes", "x", "--lun", "1"),
    ],
)
def test_preparar_disco_sin_parametros_sale_2(banco, args):
    _listo(banco)
    assert banco.correr("instalacion/preparar-disco", *args).returncode == 2
    assert banco.llamadas("mkfs.ext4") == []


def test_fstab_se_restaura_si_la_verificacion_empeora(banco):
    fstab = _listo(banco)
    r = banco.correr(*FORMATEAR, entrada=CONFIRMA, ROMPE_FX="1")
    assert r.returncode != 0 and "restaurado" in _todo(r)
    assert fstab.read_text(encoding="utf-8") == FSTAB and banco.llamadas("mount") == []


def test_sin_montaje_no_se_escribe_la_marca(banco):
    _listo(banco)
    r = banco.correr(*FORMATEAR, entrada=CONFIRMA, MONTAR_FX="1")
    assert r.returncode != 0
    assert not (banco.raiz / "srv/sofosviewer/.sofosviewer-disco").exists()


def test_la_foto_no_se_pisa(banco):
    assert banco.correr("instalacion/preparar-disco", "foto").returncode == 0
    assert banco.correr("instalacion/preparar-disco", "foto").returncode != 0


# --- instalar ---

PARAMETROS = {  # FIXTURE
    "HOST": "fx.invalid",
    "PG_VERSION": "18",
    "PG_PUERTO": "5499",
    "DB_POOL_MIN": "4",
    "DB_POOL_MAX": "8",
    "RESERVA_GB": "10",
    "OPERADOR": "operadorfx",
    "PIXI": "/usr/bin/true",
    "RESPALDOS_AJENOS": "-",
    "MEMORIA_MAX": "4G",
    "CPU_MAX": "200%",
    "CONVERSION_MEMORIA_MAX": "3G",
    "CONVERSION_CPU_MAX": "100%",
    "CONVERSION_CPUS": "4-7",
    "CONVERSION_PLAZO_S": "3600",
    "DATOS": "sistema",
}


def _env(valores: dict[str, str]) -> str:
    return "".join(f"{k}={v}\n" for k, v in valores.items())


def _parametros(banco: Banco, **cambios: str) -> str:
    ruta = banco.escribir(
        banco.raiz / "etc/sofosviewer-instalacion.env", _env(PARAMETROS | cambios)
    )
    return _posix(ruta)


def test_el_ejemplo_de_parametros_no_trae_valores():
    lineas = _codigo(INSTALACION / "instalacion.env.ejemplo").split()
    assert lineas == [f"{k}=" for k in PARAMETROS]


def test_instalar_carpetas_en_el_disco_del_sistema(banco):
    archivo = banco.escribir(banco.base / "instalacion.env", _env(PARAMETROS))
    r = banco.correr("instalacion/instalar", "carpetas", _posix(archivo), MONTAJE_FX="1")
    assert r.returncode == 0, _todo(r)
    assert "disco del SISTEMA" in _todo(r)
    datos = banco.raiz / "srv/sofosviewer"
    assert (datos / ".sofosviewer-disco").read_text() == "sofosviewer-datos-1\n"
    assert {p.name for p in datos.iterdir() if p.is_dir()} == {
        "recepcion", "entrada", "estaticos", "almacen", "paquetes", "respaldos", "fuentes", "apartado",
        "cargas", "conversion",
    }  # fmt: skip


def test_instalar_carpetas_con_disco_exige_montaje_y_marca(banco):
    archivo = _posix(banco.escribir(banco.base / "i.env", _env(PARAMETROS | {"DATOS": "disco"})))
    orden = ("instalacion/instalar", "carpetas", archivo)
    assert banco.correr(*orden, MONTAJE_FX="1").returncode != 0  # sin montar
    assert banco.correr(*orden).returncode == 78  # montado y sin marca
    assert not (banco.raiz / "srv/sofosviewer/entrada").exists()
    banco.marcar()
    r = banco.correr(*orden)
    assert r.returncode == 0, _todo(r)


@pytest.mark.parametrize(
    "cambio",
    [
        {"MEMORIA_MAX": ""},
        {"CPU_MAX": ""},
        {"MEMORIA_MAX": "4"},
        {"PG_PUERTO": "5432"},
        {"PG_VERSION": "14"},
        {"HOST": "@HOST@"},
        {"DATOS": ""},
        {"DATOS": "otro"},
        {"OPERADOR": "root"},
        {"PIXI": "pixi"},
        {"RESPALDOS_AJENOS": ""},
        {"HOST": "$(touch x)"},
    ],
    ids=lambda c: "-".join(c) + "-" + str(abs(hash(str(c))) % 1000),
)
def test_instalar_sin_un_parametro_valido_sale_2(banco, cambio):
    banco.marcar()
    archivo = _posix(banco.escribir(banco.base / "i.env", _env(PARAMETROS | cambio)))
    r = banco.correr("instalacion/instalar", "carpetas", archivo, MONTAJE_FX="1")
    assert r.returncode == 2, _todo(r)
    assert banco.llamadas("useradd") == []


def test_instalar_programa_rechaza_un_sha_alterado(banco):
    banco.marcar()
    _parametros(banco)
    tar = banco.escribir(banco.base / f"sofosviewer-{'a' * 40}.tar.gz", "fixture")
    r = banco.correr("instalacion/instalar", "programa", _posix(tar), "0" * 64)
    assert r.returncode == 1 and "no coincide" in _todo(r), _todo(r)
    assert banco.llamadas("systemd-run") == []
    assert not (banco.raiz / "opt/sofosviewer-versiones").exists()


@pytest.mark.parametrize("fase", ["programa", "base", "ajustes", "encender"])
def test_instalar_sin_marca_sale_78(banco, fase):
    _parametros(banco)
    args = ("x", "0" * 64) if fase == "programa" else ()
    assert banco.correr("instalacion/instalar", fase, *args).returncode == 78


AJUSTES = {  # FIXTURE
    "JEJ_SECRET_KEY": "fixture",
    "JEJ_DB_PASSWORD": "fixture",
    "JEJ_ALLOWED_HOSTS": "fx.invalid",
    "JEJ_HSTS_SECONDS": "1",
    "JEJ_HSTS_INCLUDE_SUBDOMAINS": "0",
    "JEJ_HSTS_PRELOAD": "0",
    "JEJ_DB_PORT": "5499",
    "JEJ_DB_POOL_MIN": "4",
    "JEJ_DB_POOL_MAX": "8",
    "JEJ_DISCO_RESERVA_GB": "10",
    "JEJ_REGISTRO_LIBRE": "1",
    "JEJ_REGISTRO_DOMINIO": "fx.invalid",
}


def _encender(banco: Banco, cambios: dict[str, str], **fx: str):
    banco.marcar()
    _parametros(banco)
    banco.escribir(banco.raiz / "etc/sofosviewer.env", _env(AJUSTES | cambios))
    nginx = banco.raiz / "opt/sofosviewer/.pixi/envs/servidor/bin/nginx"
    banco.escribir(nginx, "#!/bin/sh\necho --with-http_realip_module\n").chmod(0o755)
    deploy = banco.raiz / "opt/sofosviewer/deploy/sofosviewer"
    shutil.copytree(VIEWER / "systemd", deploy / "systemd", dirs_exist_ok=True)
    shutil.copytree(VIEWER / "nginx", deploy / "nginx", dirs_exist_ok=True)
    shutil.copytree(VIEWER / "logrotate", deploy / "logrotate", dirs_exist_ok=True)
    for carpeta in ("systemd/system", "logrotate.d"):
        (banco.raiz / "etc" / carpeta).mkdir(parents=True, exist_ok=True)
    return banco.correr("instalacion/instalar", "encender", **fx)


@pytest.mark.parametrize(
    ("cambio", "nombra"),
    [
        ({"JEJ_ALLOWED_HOSTS": "@HOST@"}, "@HOST@"),
        ({"JEJ_SECRET_KEY": ""}, "JEJ_SECRET_KEY"),
        ({"JEJ_DB_PASSWORD": '""'}, "JEJ_DB_PASSWORD"),
        ({"JEJ_HSTS_SECONDS": ""}, "JEJ_HSTS_SECONDS"),
        ({"JEJ_DB_PORT": "5432"}, "5432"),
        ({"JEJ_REGISTRO_DOMINIO": ""}, "JEJ_REGISTRO_DOMINIO"),
    ],
)
def test_no_enciende_con_ajustes_incompletos(banco, cambio, nombra):
    r = _encender(banco, cambio)
    assert r.returncode == 1 and nombra in _todo(r), _todo(r)
    assert banco.llamadas("systemctl") == []


def test_no_enciende_con_el_8443_abierto_a_internet(banco):
    r = _encender(banco, {}, FUNNEL_FX="8443")
    assert r.returncode == 1 and "Funnel" in _todo(r), _todo(r)
    assert banco.llamadas("systemctl") == []


def test_enciende_con_limites_y_solo_imprime_la_orden_de_tailscale(banco):
    r = _encender(banco, {"JEJ_REGISTRO_LIBRE": "0", "JEJ_REGISTRO_DOMINIO": ""})
    assert r.returncode == 0, _todo(r)
    assert "tailscale serve --bg --https=8443 http://127.0.0.1:8020" in _todo(r)
    assert all("--bg" not in x for x in banco.llamadas("tailscale"))
    limites = banco.raiz / "etc/systemd/system/sofosviewer.slice.d/limites.conf"
    assert limites.read_text() == "[Slice]\nMemoryMax=4G\nCPUQuota=200%\n"
    conf = (banco.raiz / "etc/sofosviewer-nginx.conf").read_text(encoding="utf-8")
    assert "@HOST@" not in _sin_comentarios_nginx(conf) and "server_name fx.invalid;" in conf


def _sin_comentarios_nginx(texto: str) -> str:
    return "\n".join(x for x in texto.splitlines() if not x.lstrip().startswith("#"))


# --- carga web (encargo 66) ---

#: FIXTURE de los topes decididos para la VM de 8 vCPU: los controles negativos de la ficha
VM = {
    "MEMORIA_MAX": "16G",
    "CPU_MAX": "500%",
    "CONVERSION_MEMORIA_MAX": "12G",
    "CONVERSION_CPU_MAX": "400%",
}


@pytest.mark.parametrize(
    "cambio",
    [
        {"CONVERSION_MEMORIA_MAX": "16G"},
        {"CONVERSION_MEMORIA_MAX": "16384M"},
        {"CONVERSION_MEMORIA_MAX": "17G"},
        {"CONVERSION_MEMORIA_MAX": "12"},
        {"CONVERSION_MEMORIA_MAX": ""},
        {"CONVERSION_CPU_MAX": "500%"},
        {"CONVERSION_CPU_MAX": "0%"},
        {"CONVERSION_CPU_MAX": "400"},
        {"CONVERSION_CPUS": "8"},
        {"CONVERSION_CPUS": "4-8"},
        {"CONVERSION_CPUS": "7-4"},
        {"CONVERSION_CPUS": "4,"},
        {"CONVERSION_CPUS": "a"},
        {"CONVERSION_CPUS": ""},
        {"CONVERSION_PLAZO_S": "0"},
        {"CONVERSION_PLAZO_S": "6h"},
    ],
    ids=lambda c: "-".join(f"{k}={v}" for k, v in c.items()),
)
def test_instalar_rechaza_limites_de_conversion(banco, cambio):
    banco.marcar()
    archivo = _posix(banco.escribir(banco.base / "i.env", _env(PARAMETROS | VM | cambio)))
    r = banco.correr("instalacion/instalar", "carpetas", archivo, MONTAJE_FX="1")
    assert r.returncode == 2, _todo(r)
    assert banco.llamadas("useradd") == []


@pytest.mark.parametrize("cpus", ["4-7", "0,4-5", "7"])
def test_instalar_admite_los_limites_decididos(banco, cpus):
    archivo = banco.escribir(
        banco.base / "i.env", _env(PARAMETROS | VM | {"CONVERSION_CPUS": cpus})
    )
    r = banco.correr("instalacion/instalar", "carpetas", _posix(archivo), MONTAJE_FX="1")
    assert r.returncode == 0, _todo(r)


def test_instalar_carpetas_crea_las_cuentas_y_permisos_de_la_carga(banco):
    archivo = banco.escribir(banco.base / "i.env", _env(PARAMETROS))
    r = banco.correr(
        "instalacion/instalar", "carpetas", _posix(archivo), MONTAJE_FX="1", GETENT_FX="2"
    )
    assert r.returncode != 0  # falta la cuenta operadora: con GETENT_FX no existe ninguna
    assert banco.llamadas("useradd") == []
    banco.escribir(banco.bin / "getent", '#!/bin/sh\n[ "$2" = operadorfx ] && exit 0; exit 2\n')
    r = banco.correr("instalacion/instalar", "carpetas", _posix(archivo), MONTAJE_FX="1")
    assert r.returncode == 0, _todo(r)
    cuentas = {x.split()[-1]: x for x in banco.llamadas("useradd")}
    assert set(cuentas) == {"sofosviewer", "sofosviewer-conv", "sofosviewer-copia"}
    assert "--shell /usr/sbin/nologin" in cuentas["sofosviewer-conv"]
    assert "--groups" not in cuentas["sofosviewer-conv"]
    copia = cuentas["sofosviewer-copia"]
    assert (
        "--shell /bin/sh" in copia
        and "--password *" in copia
        and "--groups sofosviewer-conv" in copia
    )
    datos = _posix(banco.raiz / "srv/sofosviewer")
    permisos = {
        x.split()[-1].removeprefix(datos + "/"): " ".join(x.split()[1:-1])
        for x in banco.llamadas("install")
        if x.split()[-1].startswith((datos + "/cargas", datos + "/conversion"))
    }
    leen = "-d -o sofosviewer -g sofosviewer-conv -m 2750"
    escribe_copia = "-d -o sofosviewer -g sofosviewer-copia -m 2770"
    assert permisos == {
        **{c: leen for c in ("cargas", "cargas/recibiendo", "cargas/originales", "cargas/ordenes")},
        "cargas/copia": leen,
        "cargas/copia/pendientes": leen,
        "cargas/copia/confirmadas": escribe_copia,
        "cargas/copia/conexion": escribe_copia,
        "conversion": "-d -o sofosviewer-conv -g sofosviewer -m 2770",
    }


def _carga_web(banco: Banco) -> dict[str, str]:
    datos = _posix(banco.raiz / "srv/sofosviewer")
    return {
        "JEJ_CARGA_WEB": "1",
        "JEJ_CARGAS_DIR": f"{datos}/cargas",
        "JEJ_CONVERSION_DIR": f"{datos}/conversion",
        "JEJ_CARGA_MAX_GB": "1",
        "JEJ_CARGA_CUOTA_PROYECTO_GB": "2",
        "JEJ_CARGA_ABIERTAS_MAX": "2",
        "JEJ_CARGA_VENCE_H": "1",
        "JEJ_CONVERSION_NUBES": "0",
        "JEJ_CONVERSION_MAX_PUNTOS": "1000",
        "JEJ_IFC_TOLERANCIA_LINEAL_M": "0.001",
        "JEJ_IFC_TOLERANCIA_ANGULAR_RAD": "0.1",
        "JEJ_IFC_FUENTE_TOLERANCIAS": "FIXTURE",
        "JEJ_IFC_ELEMENTOS_POR_BLOQUE": "10",
    }  # fmt: skip


def _convertidor(banco: Banco) -> None:
    banco.escribir(banco.raiz / "opt/sofosviewer/.potree/build/version.txt", "2.1.5+fixture\n")


DROPIN = "etc/systemd/system/sofosviewer-conversion.service.d/limites.conf"


def test_enciende_la_cola_y_el_conversor_con_sus_limites(banco):
    _convertidor(banco)
    r = _encender(banco, _carga_web(banco))
    assert r.returncode == 0, _todo(r)
    assert "systemctl enable --now sofosviewer-cola sofosviewer-conversion" in banco.llamadas(
        "systemctl"
    )
    assert (banco.raiz / DROPIN).read_text() == (
        "[Service]\nMemoryMax=3G\nCPUQuota=100%\nAllowedCPUs=4-7\n"
        "Environment=CONVERSION_PLAZO_S=3600 JEJ_DISCO_RESERVA_GB=10 JEJ_POTREECONVERTER_VERSION=2.1.5+fixture\n"
    )


def test_sin_carga_web_no_hay_cola_ni_conversor(banco):
    r = _encender(banco, {})
    assert r.returncode == 0, _todo(r)
    assert "systemctl disable --now sofosviewer-cola sofosviewer-conversion" in banco.llamadas(
        "systemctl"
    )
    assert all("enable --now sofosviewer-cola" not in x for x in banco.llamadas("systemctl"))


#: systemctl con estado: «enable --now» solo arranca lo que no corre; «restart» relee la configuración
SYSTEMCTL_CON_PROCESOS = """#!/bin/sh
echo "systemctl $*" >>"@REGISTRO@"
accion=$1
shift
[ "$1" != --now ] || shift
for u in "$@"; do
    [ "$u" = sofosviewer-conversion ] || continue
    case "$accion" in
        enable) [ -f "@PROCESO@" ] || cp "@DROPIN@" "@PROCESO@" ;;
        restart) cp "@DROPIN@" "@PROCESO@" ;;
        disable) rm -f "@PROCESO@" ;;
    esac
done
"""


def test_repetir_encender_lleva_la_reserva_nueva_al_conversor(banco):
    _convertidor(banco)
    proceso = banco.base / "proceso-conversor"
    guion = SYSTEMCTL_CON_PROCESOS.replace("@REGISTRO@", _posix(banco.registro))
    guion = guion.replace("@PROCESO@", _posix(banco.base) + "/proceso-conversor")
    banco.escribir(banco.bin / "systemctl", guion.replace("@DROPIN@", _posix(banco.raiz / DROPIN)))
    r = _encender(banco, _carga_web(banco))
    assert r.returncode == 0, _todo(r)
    assert "JEJ_DISCO_RESERVA_GB=10 " in proceso.read_text()
    assert "conversión en curso" not in _todo(r)
    (banco.raiz / "srv/sofosviewer/conversion/fx").mkdir(parents=True)  # a medias: sin resultado
    r = _encender(banco, _carga_web(banco) | {"JEJ_DISCO_RESERVA_GB": "20"})
    assert r.returncode == 0, _todo(r)
    assert "JEJ_DISCO_RESERVA_GB=20 " in proceso.read_text()
    assert "hay una conversión en curso" in _todo(r)
    reinicios = [x for x in banco.llamadas("systemctl") if x.startswith("systemctl restart")]
    assert "systemctl restart sofosviewer-web sofosviewer-nginx" in reinicios
    assert "systemctl restart sofosviewer-cola sofosviewer-conversion" in reinicios


def test_sin_espacio_no_reinicia_y_lo_dice(banco):
    _convertidor(banco)
    banco.escribir(
        banco.bin / "systemctl",
        f'#!/bin/sh\necho "systemctl $*" >>"{_posix(banco.registro)}"\n'
        '[ "$*" != "start sofosviewer-disco" ]\n',
    )
    r = _encender(banco, _carga_web(banco))
    assert r.returncode == 1 and "no se reiniciaron" in _todo(r), _todo(r)
    assert not [x for x in banco.llamadas("systemctl") if x.startswith("systemctl restart")]


def test_una_conversion_terminada_no_cuenta_como_en_curso(banco):
    banco.escribir(banco.raiz / "srv/sofosviewer/conversion/fx/resultado.json", "{}")
    assert _funcion(banco, "conversion_en_curso").returncode != 0


def test_el_preflight_solo_avisa_si_sshd_excluye_la_copia():
    codigo = _codigo(INSTALACION / "preflight")
    bloque = codigo[codigo.index("sshd_admite_copia") : codigo.index('titulo "Discos"')]
    assert "falta " not in bloque and "AVISO" in bloque
    assert "No bloquea instalar; bloquea activar la copia de originales." in bloque


def test_no_enciende_la_carga_sin_potree_compilado(banco):
    r = _encender(banco, _carga_web(banco))
    assert r.returncode == 1 and "PotreeConverter" in _todo(r), _todo(r)
    assert all("enable" not in x for x in banco.llamadas("systemctl"))


@pytest.mark.parametrize(
    "falta",
    ["JEJ_CARGAS_DIR", "JEJ_CARGA_MAX_GB", "JEJ_CONVERSION_NUBES", "JEJ_IFC_FUENTE_TOLERANCIAS"],
)
def test_no_enciende_con_la_carga_incompleta(banco, falta):
    _convertidor(banco)
    r = _encender(banco, _carga_web(banco) | {falta: ""})
    assert r.returncode == 1 and falta in _todo(r), _todo(r)
    assert banco.llamadas("systemctl") == []


def _funcion(banco: Banco, llamada: str, **fx: str):
    """Corre una función de `comun` sola."""
    guion = 'set -eu\nMEMORIA_MAX=16G\n. "$(dirname -- "$0")/comun"\n' + llamada + "\n"
    banco.escribir(banco.raiz / "guiones/instalacion/fx", guion)
    return banco.correr("instalacion/fx", **fx)


def test_aviso_de_memoria(banco):
    # FIXTURE: 32 GB de total; con 16 GB para el visor quedan 16
    holgado = _funcion(banco, "aviso_memoria", DISPONIBLE_FX=str(24 * 1048576))
    assert (
        holgado.returncode == 0
        and "quedan 16 GB" in _todo(holgado)
        and "AVISO" not in _todo(holgado)
    )
    justo = _funcion(banco, "aviso_memoria", DISPONIBLE_FX=str(8 * 1048576))
    assert justo.returncode == 0 and "AVISO" in _todo(justo), _todo(justo)


@pytest.mark.parametrize(
    ("efectiva", "admite"),
    [
        ("port 22", True),
        ("allowusers operadorfx\nallowusers sofosviewer-copia", True),
        ("allowusers operadorfx", False),
        ("allowusers sofosviewer-copiafalsa", False),
        ("allowgroups sofosviewer-conv", True),
        ("allowgroups sudo", False),
    ],
)
def test_la_revision_de_sshd(banco, efectiva, admite):
    banco.escribir(banco.base / "sshd", efectiva + "\n")
    r = _funcion(banco, f'sshd_admite_copia "$(cat "{_posix(banco.base / "sshd")}")"')
    assert (r.returncode == 0) == admite, _todo(r)


def test_desinstalar_quita_el_acceso_de_la_copia_y_conserva_las_cargas(banco):
    clave = banco.escribir(banco.raiz / "var/lib/sofosviewer-copia/.ssh/authorized_keys", "fixture")
    original = banco.escribir(banco.raiz / "srv/sofosviewer/cargas/originales/a", "fixture")
    unidad = banco.escribir(banco.raiz / "etc/systemd/system/sofosviewer-conversion.service", "x")
    r = banco.correr("instalacion/desinstalar", entrada="QUITAR SOFOSVIEWER\n")
    assert r.returncode == 0, _todo(r)
    assert not clave.exists() and not unidad.exists() and original.read_text() == "fixture"


def test_actualizar_detiene_la_cola_y_el_conversor_antes_de_respaldar():
    codigo = _codigo(INSTALACION / "actualizar")
    detener = codigo.index("systemctl stop sofosviewer-cola sofosviewer-conversion")
    assert detener < codigo.index("systemctl start sofosviewer-respaldo;")
    assert codigo.index("cuentas_y_carpetas_de_carga") < codigo.index("instalar_unidades")


def test_compilar_instala_el_entorno_de_conversion_y_potree():
    codigo = _codigo(INSTALACION / "compilar")
    assert '"$1" install --locked -e conversion' in codigo
    assert "-e conversion sh deploy/sofosviewer/instalacion/compilar-potree .potree" in codigo


# --- publicar ---

UUID = "01234567-89ab-cdef-0123-456789abcdef"
PUBLICAR = ("instalacion/publicar", "p1", "--proyecto", "FX", "--carpeta", "a", "--nombre", "Uno Dos",
            "--usuario", "u")  # fmt: skip


def _recibido(banco: Banco, codigo: int = 0) -> Path:
    banco.marcar()
    _parametros(banco)
    datos = banco.raiz / "srv/sofosviewer"
    for carpeta in ("recepcion", "entrada", "fuentes"):
        (datos / carpeta).mkdir()
    banco.escribir(datos / "recepcion/p1/paquete.json", "{}")
    banco.escribir(
        banco.raiz / "opt/sofosviewer/deploy/sofosviewer/sofosviewer-manage",
        f'echo "manage $*" >>"{_posix(banco.registro)}"\necho "Publicado: {UUID}"\nexit {codigo}\n',
    )
    return datos


def test_publicar_borra_solo_la_copia_de_entrada(banco):
    datos = _recibido(banco)
    banco.escribir(datos / "recepcion/p1.fuente/original.laz", "fixture")
    r = banco.correr(*PUBLICAR, "--guardar-fuente")
    assert r.returncode == 0, _todo(r)
    assert not (datos / "entrada/p1").exists() and not (datos / "recepcion/p1").exists()
    assert (datos / "fuentes/p1/original.laz").is_file()
    anotado = (datos / "publicaciones.tsv").read_text(encoding="utf-8").split("\t")
    assert anotado[1:6] == ["p1", "FX", "a", "Uno Dos", UUID]
    assert "--nombre Uno Dos" in banco.llamadas("manage")[0]


def test_publicar_devuelve_el_paquete_si_falla(banco):
    datos = _recibido(banco, codigo=1)
    r = banco.correr(*PUBLICAR)
    assert r.returncode == 1
    assert (datos / "recepcion/p1/paquete.json").is_file() and not (datos / "entrada/p1").exists()
    assert not (datos / "publicaciones.tsv").exists()


@pytest.mark.parametrize(
    "nombre", ["../p1", "a/b", "p1.parcial", "p1.fuente", ".oculto", "-x", "a b"]
)
def test_publicar_rechaza_nombres(banco, nombre):
    _recibido(banco)
    r = banco.correr(PUBLICAR[0], nombre, *PUBLICAR[2:])
    assert r.returncode == 2 and banco.llamadas("manage") == [], _todo(r)


def test_publicar_no_sobrescribe_un_original(banco):
    datos = _recibido(banco)
    banco.escribir(datos / "recepcion/p1.fuente/o.laz", "nuevo")
    banco.escribir(datos / "fuentes/p1/o.laz", "anterior")
    r = banco.correr(*PUBLICAR, "--guardar-fuente")
    assert r.returncode == 1 and banco.llamadas("manage") == []
    assert (datos / "fuentes/p1/o.laz").read_text() == "anterior"


# --- desinstalar ---


def test_desinstalar_exige_confirmacion_y_conserva_los_datos(banco):
    conservar = [
        banco.escribir(banco.raiz / relativa, "fixture")
        for relativa in (
            "srv/sofosviewer/almacen/a",
            "etc/sofosviewer.env",
            "etc/sofosviewer-instalacion.env",
            "etc/fstab",
            "opt/sofosviewer-versiones/v/x",
        )  # fmt: skip
    ]
    unidad = banco.escribir(banco.raiz / "etc/systemd/system/sofosviewer-web.service", "x")
    r = banco.correr("instalacion/desinstalar", entrada="quitar sofosviewer\n")
    assert r.returncode != 0 and unidad.exists() and banco.llamadas("systemctl") == []
    r = banco.correr("instalacion/desinstalar", entrada="QUITAR SOFOSVIEWER\n")
    assert r.returncode == 0, _todo(r)
    assert not unidad.exists() and all(p.read_text() == "fixture" for p in conservar)
    assert banco.llamadas("tailscale")[-1] == "tailscale serve --https=8443 off"


@pytest.mark.parametrize(
    ("fx", "codigo"), [({"PUERTO_FX": "9999"}, 0), ({"ACTIVO_FX": "0"}, 1)], ids=["ajeno", "activo"]
)
def test_desinstalar_no_toca_lo_ajeno_ni_lo_que_sigue_en_marcha(banco, fx, codigo):
    unidad = banco.escribir(banco.raiz / "etc/systemd/system/sofosviewer-web.service", "x")
    r = banco.correr("instalacion/desinstalar", entrada="QUITAR SOFOSVIEWER\n", **fx)
    assert r.returncode == codigo, _todo(r)
    apagados = [x for x in banco.llamadas("tailscale") if x.endswith(" off")]
    assert apagados == ([] if "PUERTO_FX" in fx else ["tailscale serve --https=8443 off"])
    assert unidad.exists() == ("ACTIVO_FX" in fx)


# --- anfitrión: 2-crear-disco.ps1 con dobles de Hyper-V ---

DOBLES_HYPERV = """
$ErrorActionPreference = 'Stop'
function Get-VM { param($Name) if ($env:SIN_VM) { throw 'no' }; $r = 'Disabled'; if ($env:REPLICA) { $r = 'Replicating' }
    [pscustomobject]@{ Name = $Name; ReplicationState = $r } }
function Get-VMScsiController { param($VMName) if ($env:SIN_SCSI) { return }
    [pscustomobject]@{ ControllerNumber = 0; Drives = @([pscustomobject]@{ ControllerLocation = 0 }) } }
function Get-VMSnapshot { param($VMName) if ($env:CHECKPOINT) { 'punto' } }
function Get-Volume { param($DriveLetter) [pscustomobject]@{ SizeRemaining = 100GB } }
function New-VHD { param($Path, $SizeBytes, [switch]$Fixed) Write-Host "LLAMADA New-VHD $SizeBytes $Fixed" }
function Add-VMHardDiskDrive { param($VMName, $ControllerType, $ControllerNumber, $ControllerLocation, $Path, $MaximumIOPS)
    Write-Host "LLAMADA Add $ControllerType $ControllerNumber $ControllerLocation $MaximumIOPS" }
function Get-VHD { param($Path) [pscustomobject]@{ Size = 10GB } }
function Read-Host { param($Prompt) $env:RESPUESTA }
"""
RUTA_FX = r"D:\sofosviewer-fixture-inexistente-63.vhdx"


def _crear_disco(tmp_path: Path, args: str, **fx: str):
    guion = VIEWER / "anfitrion" / "2-crear-disco.ps1"
    conductor = tmp_path / "conductor.ps1"
    conductor.write_text(
        f"{DOBLES_HYPERV}\n& '{guion}' {args}\nexit $LASTEXITCODE\n", encoding="utf-8-sig"
    )
    return subprocess.run(
        [PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(conductor)],
        env={**os.environ, **fx}, capture_output=True, text=True, errors="replace", timeout=120,
    )  # fmt: skip


hyperv = pytest.mark.skipif(sys.platform != "win32" or PS is None, reason="rutas de Windows")
ARGS = f"-VM fx -Ruta {RUTA_FX} -TamanoGB 10 -ReservaAnfitrionGB 20"


@hyperv
@pytest.mark.parametrize(
    ("args", "fx", "codigo"),
    [
        ("", {}, 2),
        ("-VM fx", {}, 2),
        (ARGS.replace("-TamanoGB 10", "-TamanoGB 0"), {}, 2),
        (ARGS.replace("D:", "C:"), {}, 1),
        (ARGS.replace(".vhdx", ".vhd"), {}, 1),
        (ARGS.replace("-TamanoGB 10", "-TamanoGB 90"), {}, 1),
        (ARGS, {"SIN_VM": "1"}, 1),
        (ARGS, {"SIN_SCSI": "1"}, 1),
        (ARGS, {"CHECKPOINT": "1"}, 1),
        (ARGS, {"REPLICA": "1"}, 1),
        (ARGS, {"RESPUESTA": "crear fx"}, 1),
        (ARGS, {"RESPUESTA": ""}, 1),
        (ARGS + " -WhatIf", {"RESPUESTA": "CREAR fx"}, 0),
    ],
)
def test_crear_disco_se_niega_o_no_hace_nada(tmp_path, args, fx, codigo):
    r = _crear_disco(tmp_path, args, **fx)
    assert r.returncode == codigo, r.stdout + r.stderr
    assert "LLAMADA" not in r.stdout


@hyperv
def test_crear_disco_fijo_en_scsi_con_confirmacion(tmp_path):
    r = _crear_disco(tmp_path, ARGS + " -MaximoIOPS 500", RESPUESTA="CREAR fx")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "LLAMADA New-VHD 10737418240 True" in r.stdout
    assert "LLAMADA Add SCSI 0 1 500" in r.stdout
    assert "--bytes 10737418240 --lun 1" in r.stdout
