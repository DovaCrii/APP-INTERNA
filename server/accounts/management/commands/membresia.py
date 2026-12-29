"""`manage.py membresia asignar|revocar` (encargo 35). Desde el servidor sí se otorga y quita ADMIN."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from projects.models import Project

from accounts import roles, servicios
from accounts.management.commands.cuenta import cuenta_existente, usuario_so
from accounts.models import Membership


class Command(BaseCommand):
    help = "Asigna o revoca membresías de proyecto."

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="accion", required=True)
        asignar = sub.add_parser("asignar")
        asignar.add_argument("usuario")
        asignar.add_argument("proyecto")
        asignar.add_argument("rol", choices=roles.ROLES)
        revocar = sub.add_parser("revocar")
        revocar.add_argument("usuario")
        revocar.add_argument("proyecto")

    def handle(self, *args, accion, **o):
        user = cuenta_existente(o["usuario"])
        project = Project.objects.filter(codigo=o["proyecto"]).first()
        if project is None:
            raise CommandError(f"No existe el proyecto «{o['proyecto']}».")
        try:
            if accion == "asignar":
                m, creada = servicios.asignar(user, project, o["rol"], usuario_so=usuario_so())
                hecho = "asignada" if creada else "actualizada"
                self.stdout.write(f"Membresía {hecho}: {user.username} {project.codigo} {m.rol}.")
            else:
                abiertas = servicios.revocar(user, project, usuario_so=usuario_so())
                self.stdout.write(
                    f"Membresía revocada. Incidencias abiertas a su nombre (no se reasignan): {abiertas}."
                )
        except Membership.DoesNotExist:
            raise CommandError("Esa cuenta no es miembro del proyecto.") from None
        except servicios.UltimoAdmin as e:
            raise CommandError(str(e)) from None
        except ValidationError as e:
            raise CommandError(" ".join(e.messages)) from None
