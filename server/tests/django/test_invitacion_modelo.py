"""Modelo `Invitacion` (encargo 35-ext, X1)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from accounts.models import Invitacion
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone

from tests.django.cuentas_ayudas import cuenta


def _invitacion(proyecto, creador, usuario, huella, **extra):
    return Invitacion.objects.create(
        project=proyecto, nombre="FIXTURE", usuario=usuario, rol="REVISOR", huella=huella,
        creada_por=creador, vence=timezone.now() + timedelta(hours=1), **extra,
    )  # fmt: skip


def test_una_pendiente_por_usuario_sin_distinguir_mayusculas(proyecto):
    jefe = cuenta("fx-jefe")
    _invitacion(proyecto, jefe, "fx-nueva", "a" * 64)
    with pytest.raises(IntegrityError), transaction.atomic():
        _invitacion(proyecto, jefe, "FX-Nueva", "b" * 64)


@pytest.mark.parametrize("campo", ["aceptada_en", "anulada_en"])
def test_una_gastada_o_anulada_no_impide_otra(proyecto, campo):
    jefe = cuenta("fx-jefe")
    _invitacion(proyecto, jefe, "fx-nueva", "a" * 64, **{campo: timezone.now()})
    _invitacion(proyecto, jefe, "fx-nueva", "b" * 64)


def test_no_hay_cambios_sin_migracion(db):
    call_command("makemigrations", "accounts", check=True, dry_run=True, verbosity=0)
