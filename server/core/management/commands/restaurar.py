"""`manage.py restaurar <respaldo>`: solo sobre base y almacén vacíos (encargo 36)."""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Restaura un respaldo sobre una base y un almacén vacíos."
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("respaldo", type=Path)
        parser.add_argument(
            "--solo-comprobar", action="store_true", help="revisa los SHA-256 y no escribe"
        )

    def handle(self, *args, respaldo: Path, solo_comprobar: bool, **opciones):
        from core import respaldo as modulo

        try:
            m = (modulo.comprobar if solo_comprobar else modulo.restaurar)(respaldo)
        except (modulo.ErrorRespaldo, OSError) as e:
            raise CommandError(str(e)) from e
        que = "comprobado" if solo_comprobar else "restaurado"
        self.stdout.write(f"{que}: {len(m['archivos'])} archivos, {len(m['filas'])} tablas")
