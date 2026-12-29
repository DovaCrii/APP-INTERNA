"""Servidor FIXTURE con ajustes de producción para el E2E de CSP (encargo 36, T9 del E42).

Levanta uvicorn (`prod_local_ajustes`) y delante un intermediario mínimo que hace de proxy: fija
`X-Forwarded-Proto`, sirve `/static/` y atiende `X-Accel-Redirect`. NO es nginx ni lo prueba.
El entorno (claves FIXTURE al azar y carpetas) lo entrega `web-viewer/playwright.prod.config.ts`.
"""

from __future__ import annotations

import http.client
import mimetypes
import os
import re
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SERVER = RAIZ / "server"
PUERTO, PUERTO_APP = 8792, 8793
ESTATICOS = Path(os.environ["JEJ_STATIC_ROOT"])
PAQUETES = Path(os.environ["JEJ_PAQUETES_DIR"])
ACCEL = os.environ["JEJ_PAQUETES_ACCEL"]
mimetypes.add_type("text/javascript", ".js")
# `sembrar_seguimiento_fx` crea sus cuentas sin clave: aquí se les pone la FIXTURE de la corrida
CLAVES_FX = """import os
from accounts.models import User
for nombre in ("fx-coordinador", "fx-mandante"):
    u = User.objects.get(username=nombre)
    u.set_password(os.environ["JEJ_FX_CLAVE"])
    u.save()
"""


class Intermediario(BaseHTTPRequestHandler):
    def log_message(self, *args):  # sin registro: las rutas pueden traer consultas
        pass

    def _enviar(self, estado: int, cabeceras: list[tuple[str, str]], cuerpo: bytes):
        self.send_response(estado)
        for nombre, valor in cabeceras:
            self.send_header(nombre, valor)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(cuerpo)

    def _archivo(self, base: Path, relativa: str, cabeceras: list[tuple[str, str]]):
        ruta = (base / relativa).resolve()
        if not ruta.is_relative_to(base.resolve()) or not ruta.is_file():
            return self._enviar(404, [], b"")
        datos = ruta.read_bytes()
        estado = 200
        if rango := re.fullmatch(r"bytes=(\d+)-(\d+)", self.headers.get("Range", "")):
            desde, hasta = int(rango[1]), min(int(rango[2]), len(datos) - 1)
            cabeceras.append(("Content-Range", f"bytes {desde}-{hasta}/{len(datos)}"))
            datos, estado = datos[desde : hasta + 1], 206
        self._enviar(estado, cabeceras, datos)

    def _atender(self):
        camino = self.path.split("?")[0]
        if camino.startswith("/static/"):
            tipo = mimetypes.guess_type(camino)[0] or "application/octet-stream"
            cabeceras = [("Content-Type", tipo), ("X-Content-Type-Options", "nosniff")]
            return self._archivo(ESTATICOS, camino.removeprefix("/static/"), cabeceras)
        if camino.startswith(ACCEL):  # ubicación `internal`
            return self._enviar(404, [], b"")
        cuerpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        pedido = {k: v for k, v in self.headers.items() if k.lower() != "x-forwarded-proto"}
        pedido["X-Forwarded-Proto"] = "https"
        app = http.client.HTTPConnection("127.0.0.1", PUERTO_APP, timeout=60)
        try:
            app.request(self.command, self.path, body=cuerpo, headers=pedido)
            r = app.getresponse()
            datos = r.read()
            if interna := r.headers.get("X-Accel-Redirect"):
                copiadas = ("content-type", "cache-control", "etag", "strict-transport-security")
                cabeceras = [(k, v) for k, v in r.getheaders() if k.lower() in copiadas]
                cabeceras.append(("X-Content-Type-Options", "nosniff"))
                return self._archivo(PAQUETES, interna.removeprefix(ACCEL), cabeceras)
            omitidas = ("content-length", "transfer-encoding", "connection", "date", "server")
            self._enviar(
                r.status, [(k, v) for k, v in r.getheaders() if k.lower() not in omitidas], datos
            )
        except ConnectionRefusedError:  # uvicorn todavía arrancando
            self._enviar(503, [], b"")
        finally:
            app.close()

    do_GET = do_HEAD = do_POST = _atender


def main() -> int:
    env = {**os.environ}
    env["PYTHONPATH"] = os.pathsep.join([str(RAIZ / "scripts"), str(SERVER), str(RAIZ / "worker")])
    siembra = {**env, "DJANGO_SETTINGS_MODULE": "prod_local_siembra", "JEJ_E2E_LOGIN": "1"}
    for clave in ("JEJ_DB_ENGINE",):
        del siembra[clave]
    (SERVER / ".local").mkdir(exist_ok=True)
    for sufijo in ("", "-wal", "-shm"):
        (SERVER / ".local" / f"e2e_prod.sqlite3{sufijo}").unlink(missing_ok=True)
    for entorno, comando in (
        (siembra, ["migrate", "-v", "0"]),
        (siembra, ["sembrar_topo_fx"]),
        (siembra, ["sembrar_acceso_fx"]),
        (siembra, ["sembrar_seguimiento_fx"]),
        (siembra, ["shell", "-c", CLAVES_FX]),
        (env, ["collectstatic", "--noinput", "-v", "0"]),
    ):
        r = subprocess.run([sys.executable, "manage.py", *comando], cwd=SERVER, env=entorno)
        if r.returncode:
            return r.returncode
    # la salida de la aplicación queda en un archivo: la prueba comprueba que no lleve códigos de invitación
    registro = Path(os.environ["JEJ_REGISTRO_PRUEBA"]).open("wb")
    app = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "config.asgi:application", "--host", "127.0.0.1",
         "--port", str(PUERTO_APP), "--no-access-log"],
        cwd=SERVER, env=env, stdout=registro, stderr=subprocess.STDOUT,
    )  # fmt: skip
    try:
        ThreadingHTTPServer(("127.0.0.1", PUERTO), Intermediario).serve_forever()
    finally:
        app.terminate()


if __name__ == "__main__":
    sys.exit(main())
