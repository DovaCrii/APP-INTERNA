"""`manage.py visor_cola --una-vez | --pausa-s N`: la cola de las cargas web (ADR 0055)."""

from __future__ import annotations

import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from visor import cola


class Command(BaseCommand):
    help = "Procesa las cargas web: acepta, publica, limpia y vence."

    def add_arguments(self, parser):
        modo = parser.add_mutually_exclusive_group(required=True)
        modo.add_argument("--una-vez", action="store_true", help="una pasada y termina")
        modo.add_argument("--pausa-s", type=float, help="sin parar, con esta pausa en segundos")

    def handle(self, *args, **opciones):
        if not settings.CARGA_WEB:
            raise CommandError("La carga web está apagada (JEJ_CARGA_WEB).")
        pausa = opciones["pausa_s"]
        if pausa is not None and not pausa > 0:
            raise CommandError("--pausa-s debe ser mayor que 0.")
        if opciones["una_vez"]:
            if not cola.pasada():
                raise CommandError("Otra cola está trabajando.")
            return
        while True:
            close_old_connections()
            cola.pasada()
            time.sleep(pausa)
