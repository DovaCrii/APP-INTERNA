"""`manage.py visor carpeta|publicar|retirar|verificar` (encargo 42, T6).

Las tres primeras acciones exigen una persona (`--usuario`) con `visor.publicar` en el proyecto.
"""

from __future__ import annotations

from pathlib import Path

from accounts.models import User
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError
from projects.models import Project

from visor import publicacion, servicios
from visor.models import ArchivoVisor


def _proyecto(codigo: str) -> Project:
    p = Project.objects.filter(codigo=codigo).first()
    if p is None:
        raise CommandError(f"No existe el proyecto {codigo}")
    return p


def _usuario(nombre: str) -> User:
    u = User.objects.filter(username=nombre).first()
    if u is None:
        raise CommandError(f"No existe la persona {nombre}")
    return u


class Command(BaseCommand):
    help = "Archivos 3D: crear carpetas, publicar, retirar y verificar paquetes."

    def add_arguments(self, parser):
        acciones = parser.add_subparsers(dest="accion", required=True)
        c = acciones.add_parser("carpeta", help="crea la carpeta y las superiores que falten")
        c.add_argument("--proyecto", required=True)
        c.add_argument("--ruta", required=True)
        c.add_argument("--usuario", required=True)
        p = acciones.add_parser("publicar", help="publica un paquete preparado")
        p.add_argument("paquete")
        p.add_argument("--proyecto", required=True)
        p.add_argument("--carpeta", required=True)
        p.add_argument("--nombre", required=True)
        p.add_argument("--usuario", required=True)
        p.add_argument("--nueva-version", action="store_true")
        p.add_argument("--confirmo-datos-reales", action="store_true")
        r = acciones.add_parser("retirar", help="deja de mostrar una versión")
        r.add_argument("--archivo", type=int, required=True)
        r.add_argument("--version", type=int, required=True, dest="numero")
        r.add_argument("--motivo", required=True)
        r.add_argument("--usuario", required=True)
        v = acciones.add_parser("verificar", help="compara los paquetes con su manifiesto")
        v.add_argument("--proyecto")

    def handle(self, *args, accion, **o):
        try:
            getattr(self, f"_{accion}")(o)
        except (servicios.ErrorVisor, PermissionDenied) as e:
            raise CommandError(str(e)) from e
        except ValidationError as e:
            raise CommandError(" ".join(e.messages)) from e

    def _carpeta(self, o):
        _, creadas = servicios.crear_ruta(
            _proyecto(o["proyecto"]), _usuario(o["usuario"]), o["ruta"]
        )
        self.stdout.write(f"Carpeta lista: {o['ruta']} (creadas: {creadas})")

    def _publicar(self, o):
        project, usuario = _proyecto(o["proyecto"]), _usuario(o["usuario"])
        servicios.exigir_publicador(usuario, project)
        carpeta = servicios.buscar_carpeta(project, o["carpeta"])
        if carpeta is None:
            raise CommandError(f"No existe la carpeta {o['carpeta']}: créela con `visor carpeta`.")
        paquete = publicacion.publicar(
            project, usuario, Path(o["paquete"]), carpeta, o["nombre"],
            nueva_version=o["nueva_version"], confirmo_datos_reales=o["confirmo_datos_reales"],
        )  # fmt: skip
        self.stdout.write(
            f"Publicado: archivo {paquete.archivo_id}, versión {paquete.version}, {paquete.uuid}"
        )

    def _retirar(self, o):
        archivo = ArchivoVisor.objects.select_related("project").filter(pk=o["archivo"]).first()
        if archivo is None:
            raise CommandError(f"No existe el archivo {o['archivo']}")
        publicacion.retirar(archivo, o["numero"], _usuario(o["usuario"]), o["motivo"])
        self.stdout.write(f"Retirada la versión {o['numero']} del archivo {archivo.pk}")

    def _verificar(self, o):
        project = _proyecto(o["proyecto"]) if o["proyecto"] else None
        problemas, revisados = publicacion.verificar(project)
        for problema in problemas:
            self.stdout.write(problema)
        self.stdout.write(f"Paquetes revisados: {revisados}; problemas: {len(problemas)}")
        if problemas:
            raise CommandError("la verificación encontró problemas", returncode=1)
