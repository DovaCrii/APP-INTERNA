"""Cuentas FIXTURE para probar el ingreso real (encargo 31, T8). Solo el servidor de pruebas E2E.

Crea los roles que `sembrar_topo_fx` no trae, una persona sin proyectos y otra con dos, y les asigna la clave de
`JEJ_FX_CLAVE` (generada al azar en cada corrida; no se guarda ni se muestra). No toca los `fx-*` de topografía.
Se niega sin `E2E_LOGIN`.
"""

from __future__ import annotations

import os

from accounts.models import Membership, User
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from projects.models import Project

VARIABLE_CLAVE = "JEJ_FX_CLAVE"
PROYECTO_PRINCIPAL = ("FX-P1", "Proyecto FIXTURE de topografía")
PROYECTO_SIN_LEVANTAMIENTOS = ("FX-P2", "Proyecto FIXTURE sin levantamientos")

#: (usuario, ((código de proyecto, rol), …))
CUENTAS = (
    ("fx-administrador", (("FX-P1", "ADMIN"),)),
    ("fx-direccion", (("FX-P1", "DIRECCION"),)),
    ("fx-especialista", (("FX-P1", "ESPECIALISTA"),)),
    ("fx-modelador", (("FX-P1", "MODELADOR"),)),
    ("fx-sin-proyectos", ()),
    ("fx-mandante-vacio", (("FX-P2", "CLIENTE_OBSERVADOR"),)),
    ("fx-dos-proyectos", (("FX-P1", "TOPOGRAFO"), ("FX-P2", "REVISOR"))),
)

#: una por ancho del recorrido de cambio de clave y código (encargo 35, T9): parten con clave temporal
TEMPORALES = ("fx-temporal-1280", "fx-temporal-360", "fx-temporal-menu")
#: miembro desactivado, para ver ese estado en «Personas»
DESACTIVADA = ("fx-desactivada", "FX-P1", "REVISOR")


class Command(BaseCommand):
    help = "Siembra cuentas FIXTURE con clave para el E2E del ingreso (exige E2E_LOGIN)."

    @transaction.atomic
    def handle(self, *args, **opciones):
        if not getattr(settings, "E2E_LOGIN", False):
            raise CommandError("sembrar_acceso_fx solo corre con E2E_LOGIN (servidor de pruebas).")
        clave = os.environ.get(VARIABLE_CLAVE, "")
        if not clave:
            raise CommandError(f"Falta {VARIABLE_CLAVE}: no hay clave por defecto.")
        proyectos = {
            codigo: Project.objects.get_or_create(codigo=codigo, defaults={"nombre": nombre})[0]
            for codigo, nombre in (PROYECTO_PRINCIPAL, PROYECTO_SIN_LEVANTAMIENTOS)
        }
        for nombre, membresias in CUENTAS:
            usuario, _ = User.objects.get_or_create(username=nombre)
            solo_mandante = bool(membresias) and all(
                r == "CLIENTE_OBSERVADOR" for _, r in membresias
            )
            usuario.tipo = User.EXTERNO if solo_mandante else User.INTERNO
            usuario.set_password(clave)
            usuario.save()
            for codigo, rol in membresias:
                Membership.objects.get_or_create(
                    user=usuario, project=proyectos[codigo], defaults={"rol": rol}
                )
        for nombre in TEMPORALES:
            usuario, _ = User.objects.get_or_create(username=nombre)
            usuario.tipo, usuario.debe_cambiar_clave = User.INTERNO, True
            usuario.set_password(clave)
            usuario.save()
        nombre, codigo, rol = DESACTIVADA
        usuario, _ = User.objects.get_or_create(username=nombre)
        usuario.tipo, usuario.is_active = User.INTERNO, False
        usuario.set_unusable_password()
        usuario.save()
        Membership.objects.get_or_create(
            user=usuario, project=proyectos[codigo], defaults={"rol": rol}
        )
        self.stdout.write(f"sembrar_acceso_fx: {len(CUENTAS)} cuentas FIXTURE.")
