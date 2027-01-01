"""`manage.py proyecto crear|cerrar|cargar-parametros` (encargo 35, T5). Sin valores por defecto.

`--unidad` y `--fuente-unidad` son obligatorios en SOFOS Viewer (ADR 0055)."""

from __future__ import annotations

import json
from pathlib import Path

from accounts.management.commands.cuenta import usuario_so
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from projects import services
from projects.models import Project
from projects.unidades import UNIDADES


def proyecto_existente(codigo: str) -> Project:
    project = Project.objects.filter(codigo=codigo).first()
    if project is None:
        raise CommandError(f"No existe el proyecto «{codigo}».")
    return project


def leer_json(ruta: str):
    try:
        return json.loads(Path(ruta).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise CommandError(f"No se pudo leer «{ruta}»: {e}") from None


def mensajes(e: ValidationError) -> str:
    if hasattr(e, "error_dict"):
        return " ".join(f"{campo}: {' '.join(m)}" for campo, m in e.message_dict.items())
    return " ".join(e.messages)


class Command(BaseCommand):
    help = "Administra proyectos."

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="accion", required=True)
        crear = sub.add_parser("crear")
        crear.add_argument("codigo")
        crear.add_argument("--nombre", required=True)
        crear.add_argument(
            "--unidad", default="", choices=["", *UNIDADES], help="unidad de las nubes"
        )
        crear.add_argument("--fuente-unidad", default="", help="de dónde sale la unidad")
        sub.add_parser("cerrar").add_argument("codigo")
        cargar = sub.add_parser("cargar-parametros")
        cargar.add_argument("codigo")
        cargar.add_argument("archivo", help="JSON según project-parameters-1")

    def handle(self, *args, accion, codigo, **o):
        so = usuario_so()
        try:
            if accion == "crear":
                services.crear(
                    codigo,
                    o["nombre"],
                    unidad=o["unidad"],
                    fuente=o["fuente_unidad"],
                    usuario_so=so,
                )
                hecho = "creado"
            elif accion == "cerrar":
                services.cerrar(proyecto_existente(codigo), usuario_so=so)
                hecho = "cerrado"
            else:
                project = proyecto_existente(codigo)
                p = services.cargar_parametros(project, leer_json(o["archivo"]), usuario_so=so)
                hecho = f"con parámetros versión {p.version} ({p.estado})"
        except ValidationError as e:
            raise CommandError(mensajes(e)) from None
        self.stdout.write(f"Proyecto {codigo} {hecho}.")
