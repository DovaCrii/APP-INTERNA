"""SOFOS Viewer en local con datos FIXTURE: paquetes, servidor y código del segundo factor.

    python scripts/viewer_fx.py paquetes --salida <carpeta fuera del repo> --geo-python <python del entorno geo> \
        --convertidor <PotreeConverter.exe> --version-convertidor <versión>
    python scripts/viewer_fx.py servir --paquetes <la misma carpeta> [--puerto 8795]
    python scripts/viewer_fx.py codigo <usuario>

Los datos son el patio sintético de `gen_patio_fx.py` (nube «Nube norte», modelos «Estanques» y «Rack de
tuberías»). `servir` los publica y deja además una emisión con mensaje a tres revisores y una versión
reemplazada. Las miniaturas son los PNG que el recorrido (`e2e-viewer`) guarda en `<paquetes>/miniaturas/`; si
falta alguno se avisa y esa versión la toma el visor al abrirla.

`servir` exige el visor compilado (`npm run build` en `web-viewer`), borra y vuelve a crear su base propia
(`server/.local/sofosviewer_fx`) y atiende solo en 127.0.0.1. La contraseña de las cuentas FIXTURE se toma de
`JEJ_FX_CLAVE` o se genera al azar y se muestra una vez: no se guarda en el repositorio.
Todos los números de este archivo son FIXTURE, sin relación con ningún levantamiento.
"""

from __future__ import annotations

import argparse
import math
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SERVER = RAIZ / "server"
AJUSTES = "config.settings.viewer_fx"
PUERTO = 8795
PROYECTO = ("FX-P1", "Patio FX sintético")
CARPETA = "01 Patio FX"
ADMIN = ("fx-admin", "Administradora FIXTURE", "ADMIN")
OTROS = (
    ("fx-publicador", "Publicadora FIXTURE", "COORDINADOR"),
    ("fx-revisor", "Ana Soto FX", "REVISOR"),
    ("fx-revisor2", "Luis Rojas FX", "REVISOR"),
    ("fx-revisor3", "Sofía Reyes FX", "REVISOR"),
)
#: (carpeta del paquete, nombre con que se publica)
PAQUETES = (("nube", "Nube norte"), ("estanques", "Estanques"), ("rack", "Rack de tuberías"))
#: emisiones de la demostración: (archivo, mensaje). «Estanques» queda «Por emitir»
EMISIONES = (
    ("Nube norte", "Revisar el encuentro del rack con los estanques (FIXTURE)."),
    ("Rack de tuberías", "Líneas 201 a 204 del rack (FIXTURE)."),
)
REEMPLAZADA = ("rack", "Rack de tuberías", "Se cambió la línea 203 (FIXTURE).")


def _entorno(**extra) -> dict:
    env = {**os.environ, "DJANGO_SETTINGS_MODULE": AJUSTES, "PYTHONUTF8": "1", **extra}
    env.setdefault("JEJ_REGISTRO_LIBRE", "1")  # la demostración deja crear cuentas; `0` lo apaga
    env.setdefault("JEJ_REGISTRO_DOMINIO", "oficina.invalid")  # FIXTURE: dominio reservado
    env["PYTHONPATH"] = os.pathsep.join([str(SERVER), str(RAIZ / "worker")])
    env["PYTHONNOUSERSITE"] = env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _correr(comando: list, **kw) -> None:
    if subprocess.run([str(c) for c in comando], **kw).returncode:
        sys.exit(f"viewer-fx: falló {Path(str(comando[1])).name} {comando[2]}")


def manage(*args: str, **extra) -> None:
    _correr([sys.executable, "manage.py", *args], cwd=SERVER, env=_entorno(**extra))


# --- paquetes (entorno geo) ---


def paquetes(a) -> None:
    salida = a.salida.resolve()
    if salida.is_relative_to(RAIZ):
        sys.exit("viewer-fx: la carpeta de salida debe estar fuera del repositorio")
    if any((salida / n).exists() for n, _ in PAQUETES):
        sys.exit(f"viewer-fx: ya hay paquetes en {salida}; no se sobrescriben")
    fuentes = salida / "fuentes"
    geo = a.geo_python.resolve()
    env = _entorno()
    base = geo.parent
    env["PATH"] = os.pathsep.join(
        [str(base), str(base / "Library" / "bin"), str(base / "Scripts"), env.get("PATH", "")]
    )
    _correr([geo, RAIZ / "scripts" / "gen_patio_fx.py", "--salida", fuentes], env=env)
    preparar = [geo, "-m", "jej_worker.preparar"]
    _correr(
        [*preparar, "nube", fuentes / "fx_patio_1000000.laz", salida / "nube",
         "--id", "FX-PATIO-NUBE", "--fixture", "--unidad", "metro", "--factor-a-m", "1.0",
         "--fuente-unidad", "FIXTURE gen_patio_fx", "--convertidor", a.convertidor.resolve(),
         "--version-convertidor", a.version_convertidor],
        env=env,
    )  # fmt: skip
    for nombre in ("estanques", "rack"):
        _correr(
            [*preparar, "ifc", fuentes / f"fx_{nombre}.ifc", salida / nombre,
             "--id", f"FX-PATIO-{nombre.upper()}", "--fixture",
             "--tolerancia-lineal-m", "0.001",
             "--tolerancia-angular-rad", str(math.radians(20)),
             "--fuente-tolerancias", "FIXTURE", "--elementos-por-bloque", "500"],
            env=env,
        )  # fmt: skip


# --- servidor ---

_SIEMBRA = """
import os
from accounts import servicios
from accounts.models import User
from projects import services
from projects.models import Project
p = services.crear(
    os.environ["FX_PROYECTO"], os.environ["FX_NOMBRE"], unidad="METRO", fuente="FIXTURE sintética", usuario_so="viewer-fx"
)
for usuario, nombre, rol in eval(os.environ["FX_CUENTAS"]):
    u = servicios.crear_con_clave(usuario, os.environ["JEJ_FX_CLAVE"], nombre=nombre, usuario_so="viewer-fx")
    servicios.asignar(u, p, rol, usuario_so="viewer-fx")
    if rol == "ADMIN":  # invita y atiende cuentas solo el administrador general (ADR 0055)
        servicios.nombrar_administrador(u, usuario_so="viewer-fx")
"""


_EMITIR = """
import os
from accounts.models import User
from visor import emisiones
from visor.models import ArchivoVisor
u = User.objects.get(username="fx-publicador")
for nombre, mensaje in eval(os.environ["FX_EMITIR"]):
    a = ArchivoVisor.objects.get(project__codigo=os.environ["FX_PROYECTO"], nombre=nombre)
    revisores = list(emisiones.revisores(a.project))
    emisiones.emitir(a.paquetes.order_by("-version").first(), u, revisores, mensaje)
"""


_MINIATURA = """
import os
from accounts.models import User
from visor import miniaturas
from visor.models import ArchivoVisor
u = User.objects.get(username="fx-publicador")
a = ArchivoVisor.objects.get(project__codigo=os.environ["FX_PROYECTO"], nombre=os.environ["FX_ARCHIVO"])
with open(os.environ["FX_PNG"], "rb") as f:
    miniaturas.fijar(a.paquetes.order_by("-version").first(), u, f.read(), solo_si_falta=True)
"""


def servir(a) -> None:
    if not (RAIZ / "web-viewer" / "dist" / "manifiesto-vite.json").is_file():
        sys.exit("viewer-fx: falta compilar el visor (`npm run build` en web-viewer)")
    carpetas = []
    if not a.vacio:
        if a.paquetes is None:
            sys.exit("viewer-fx: indique --paquetes <carpeta> (ver `paquetes`) o --vacio")
        carpetas = [(a.paquetes.resolve() / n, nombre) for n, nombre in PAQUETES]
        for carpeta, _ in carpetas:
            if not (carpeta / "paquete.json").is_file():
                sys.exit(f"viewer-fx: no hay paquete en {carpeta}")
    _correr([sys.executable, RAIZ / "scripts" / "sync_estaticos.py"], stdout=subprocess.DEVNULL)

    generada = not os.environ.get("JEJ_FX_CLAVE")
    clave = os.environ.get("JEJ_FX_CLAVE") or secrets.token_urlsafe(18)
    # solo la carpeta propia de estos ajustes
    shutil.rmtree(SERVER / ".local" / "sofosviewer_fx", ignore_errors=True)
    manage("migrate", "-v", "0")
    cuentas = [ADMIN] if a.vacio else [ADMIN, *OTROS]
    manage(
        "shell", "-v", "0", "-c", _SIEMBRA,
        JEJ_FX_CLAVE=clave, FX_PROYECTO=PROYECTO[0], FX_NOMBRE=PROYECTO[1], FX_CUENTAS=repr(cuentas),
    )  # fmt: skip
    if carpetas:
        publicador = OTROS[0][0]
        en = ("--proyecto", PROYECTO[0], "--usuario", publicador)
        manage("visor", "carpeta", *en, "--ruta", CARPETA)

        def miniatura(origen: Path, nombre: str) -> None:
            png = origen.parent / "miniaturas" / f"{origen.name}.png"
            if not png.is_file():
                print(f"viewer-fx: sin miniatura para «{nombre}» (falta {png})", flush=True)
                return
            manage(
                "shell", "-v", "0", "-c", _MINIATURA,
                FX_PROYECTO=PROYECTO[0], FX_ARCHIVO=nombre, FX_PNG=str(png),
            )  # fmt: skip

        for carpeta, nombre in carpetas:
            manage("visor", "publicar", str(carpeta), *en, "--carpeta", CARPETA, "--nombre", nombre)
            miniatura(carpeta, nombre)

        def emitir(filas) -> None:
            manage(
                "shell", "-v", "0", "-c", _EMITIR, FX_PROYECTO=PROYECTO[0], FX_EMITIR=repr(filas)
            )

        emitir(list(EMISIONES))
        # la versión 2 cierra la 1 como reemplazada
        origen, nombre, mensaje = REEMPLAZADA
        manage(
            "visor", "publicar", str(a.paquetes.resolve() / origen), *en,
            "--carpeta", CARPETA, "--nombre", nombre, "--nueva-version",
        )  # fmt: skip
        miniatura(a.paquetes.resolve() / origen, nombre)
        emitir([(nombre, mensaje)])

    print(f"\nSOFOS Viewer FIXTURE: http://127.0.0.1:{a.puerto}/  (proyecto {PROYECTO[0]})")
    print("Cuentas: " + ", ".join(u for u, _, _ in cuentas))
    print(f"Contraseña (todas): {clave}" if generada else "Contraseña: la de JEJ_FX_CLAVE")
    if os.environ.get("JEJ_FX_SIN_FACTOR") == "1":
        print("Segundo factor apagado (JEJ_FX_SIN_FACTOR=1).  (Ctrl+C detiene)\n", flush=True)
    else:
        print("Al ingresar pide activar el segundo factor; el código sale de la aplicación de")
        print(
            "autenticación o de: python scripts/viewer_fx.py codigo <usuario>  (Ctrl+C detiene)\n",
            flush=True,
        )
    sys.exit(
        subprocess.call(
            [
                sys.executable,
                "manage.py",
                "runserver",
                f"127.0.0.1:{a.puerto}",
                "--noreload",
                "--insecure",
            ],
            cwd=SERVER,
            env=_entorno(),
        )
    )


_CODIGO = """
import os, time
from accounts import totp
from accounts.models import SegundoFactor
f = SegundoFactor.objects.filter(user__username=os.environ["FX_USUARIO"]).first()
paso = totp.paso_de(time.time())
print(totp.codigo_de(f.secreto, paso) if f else "Esa cuenta aún no abre la pantalla del segundo factor.")
"""


def codigo(a) -> None:
    manage("shell", "-v", "0", "-c", _CODIGO, FX_USUARIO=a.usuario)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="SOFOS Viewer local con datos FIXTURE.")
    sub = p.add_subparsers(dest="accion", required=True)
    q = sub.add_parser("paquetes", help="genera y prepara el patio FIXTURE: una nube y dos IFC")
    q.add_argument("--salida", type=Path, required=True)
    q.add_argument("--geo-python", type=Path, required=True)
    q.add_argument("--convertidor", type=Path, required=True)
    q.add_argument("--version-convertidor", required=True)
    s = sub.add_parser("servir", help="base nueva, datos FIXTURE y servidor en 127.0.0.1")
    s.add_argument("--paquetes", type=Path)
    s.add_argument("--vacio", action="store_true", help="solo el proyecto y su administradora")
    s.add_argument("--puerto", type=int, default=PUERTO)
    sub.add_parser("codigo", help="código vigente del segundo factor").add_argument("usuario")
    a = p.parse_args(argv)
    {"paquetes": paquetes, "servir": servir, "codigo": codigo}[a.accion](a)


if __name__ == "__main__":
    main()
