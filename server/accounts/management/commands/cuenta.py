"""`manage.py cuenta crear|listar|clasificar|desactivar|reactivar|restablecer|desbloquear` (encargo 35).
En SOFOS Viewer, además `cuenta administrador <usuario>` y `cuenta quitar-administrador <usuario>`, que revoca
sus membresías ADMIN salvo las de `--conservar <CODIGO>` (repetible) (ADR 0055).

La clave temporal se genera aquí (no se pasa por argumentos) y se muestra una sola vez, solo si la entrada y la
salida son un terminal: así no queda en registros ni en archivos.
"""

from __future__ import annotations

import getpass
import sys

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from accounts import servicios
from accounts.models import User


def usuario_so() -> str:
    try:
        return getpass.getuser()
    except (OSError, KeyError, ImportError):
        return "desconocido"


def terminal_interactiva() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def cuenta_existente(nombre: str) -> User:
    user = User.objects.filter(username=nombre).first()
    if user is None:
        raise CommandError(f"No existe la cuenta «{nombre}».")
    return user


class Command(BaseCommand):
    help = "Administra cuentas. No hay claves por argumento."

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="accion", required=True)
        crear = sub.add_parser("crear")
        crear.add_argument("usuario")
        crear.add_argument("--tipo", required=True, choices=[User.INTERNO, User.EXTERNO])
        crear.add_argument("--nombre", default="")
        crear.add_argument("--apellido", default="")
        sub.add_parser("listar")
        clasificar = sub.add_parser("clasificar")
        clasificar.add_argument("usuario")
        clasificar.add_argument("--tipo", required=True, choices=[User.INTERNO, User.EXTERNO])
        for nombre in ("desactivar", "reactivar", "desbloquear"):
            sub.add_parser(nombre).add_argument("usuario")
        sub.add_parser("administrador").add_argument("usuario")
        quitar = sub.add_parser("quitar-administrador")
        quitar.add_argument("usuario")
        quitar.add_argument("--conservar", action="append", default=[], metavar="CODIGO")
        restablecer = sub.add_parser("restablecer")
        restablecer.add_argument("usuario")
        restablecer.add_argument("--quitar-segundo-factor", action="store_true")

    def handle(self, *args, accion, **o):
        so = usuario_so()
        try:
            getattr(self, f"_{accion.replace('-', '_')}")(o, so)
        except servicios.UltimoAdmin as e:
            raise CommandError(str(e)) from None
        except ValidationError as e:
            raise CommandError(" ".join(e.messages)) from None

    def _exigir_viewer(self):
        if not settings.SOFOS_VIEWER:
            raise CommandError("El administrador general existe solo en SOFOS Viewer.")

    def _administrador(self, o, so):
        self._exigir_viewer()
        user = cuenta_existente(o["usuario"])
        nueva = servicios.nombrar_administrador(user, usuario_so=so)
        hecho = "quedó como" if nueva else "ya era"
        self.stdout.write(f"{user.username} {hecho} administrador general.")

    def _quitar_administrador(self, o, so):
        self._exigir_viewer()
        user = cuenta_existente(o["usuario"])
        hecho = servicios.quitar_administrador(user, conservar=o["conservar"], usuario_so=so)
        if hecho is None:
            self.stdout.write(f"{user.username} no era administrador general.")
            return
        self.stdout.write(f"{user.username} ya no es administrador general.")
        for titulo, codigos in zip(("Se revocó", "Conserva"), hecho, strict=True):
            self.stdout.write(f"{titulo} ADMIN en: {', '.join(codigos) or 'ninguno'}.")

    def _exigir_terminal(self):
        if not terminal_interactiva():
            raise CommandError(
                "Se necesita un terminal interactivo para mostrar la clave temporal."
            )

    def _mostrar(self, clave: str):
        horas = settings.CLAVE_TEMPORAL_SEGUNDOS // 3600
        self.stdout.write(f"Clave temporal (se muestra una sola vez, vence en {horas} h): {clave}")

    def _crear(self, o, so):
        self._exigir_terminal()
        user, clave = servicios.crear(
            o["usuario"], o["tipo"], nombre=o["nombre"], apellido=o["apellido"], usuario_so=so
        )
        self.stdout.write(f"Cuenta creada: {user.username} ({user.tipo}).")
        self._mostrar(clave)

    def _restablecer(self, o, so):
        self._exigir_terminal()
        user = cuenta_existente(o["usuario"])
        clave = servicios.restablecer(
            user, quitar_segundo_factor=o["quitar_segundo_factor"], usuario_so=so
        )
        self._mostrar(clave)

    def _listar(self, o, so):
        for u in User.objects.order_by("username").select_related("segundo_factor"):
            factor = getattr(u, "segundo_factor", None)
            self.stdout.write(
                "  ".join(
                    (
                        u.username,
                        u.tipo or "sin clasificar",
                        "activa" if u.is_active else "desactivada",
                        "clave temporal" if u.debe_cambiar_clave else "clave propia",
                        "2.º factor" if factor and factor.activado_en else "sin 2.º factor",
                    )
                )
            )

    def _clasificar(self, o, so):
        servicios.clasificar(cuenta_existente(o["usuario"]), o["tipo"], usuario_so=so)
        self.stdout.write(f"Cuenta clasificada como {o['tipo']}.")

    def _desactivar(self, o, so):
        servicios.desactivar(cuenta_existente(o["usuario"]), usuario_so=so)
        self.stdout.write("Cuenta desactivada.")

    def _reactivar(self, o, so):
        servicios.reactivar(cuenta_existente(o["usuario"]), usuario_so=so)
        self.stdout.write("Cuenta reactivada.")

    def _desbloquear(self, o, so):
        servicios.desbloquear(o["usuario"], usuario_so=so)
        self.stdout.write("Contadores de fallos borrados.")
