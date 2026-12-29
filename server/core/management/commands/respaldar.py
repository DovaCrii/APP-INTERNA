"""`manage.py respaldar <destino> [--conservar N]`: base y almacén con manifiesto SHA-256 (encargo 36)."""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from core import respaldo


class Command(BaseCommand):
    help = "Respalda la base y el almacén de documentos."

    def add_arguments(self, parser):
        parser.add_argument("destino", type=Path)
        # sin valor por defecto: sin `--conservar` no se borra nada
        parser.add_argument("--conservar", type=int)

    def handle(self, *args, destino, conservar, **opciones):
        if conservar is not None and conservar < 1:
            raise CommandError("--conservar debe ser 1 o más")
        try:
            hecho = respaldo.respaldar(destino)
            self.stdout.write(f"respaldo: {hecho}")
            if conservar is not None:
                for viejo in respaldo.depurar(destino, conservar):
                    self.stdout.write(f"retirado: {viejo.name}")
        except (respaldo.ErrorRespaldo, OSError) as e:
            raise CommandError(str(e)) from e
