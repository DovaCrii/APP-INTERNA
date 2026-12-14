"""Topografía: levantamientos, marcos de georreferencia y vínculos (ficha UI Topo/G1; ADR 0032).

Reglas de datos:
- El `sha256` de un levantamiento es inmutable; un levantamiento no se elimina (se archiva con motivo).
- Marco y vínculo son de SOLO AGREGAR (`core.models._Inmutable`): cada cambio es una versión nueva (R3).
- `MarcoLevantamiento.estado` es la salida de `jej_kernel.georref_estado.derivar_estado` calculada por
  `topografia.servicios`; nunca se edita a mano. `servicios.verificar_integridad` lo recalcula (R2).
"""

from __future__ import annotations

from core.models import _Inmutable
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from jej_kernel import georref_estado

U = settings.AUTH_USER_MODEL
_SHA256 = RegexValidator(r"^[0-9a-f]{64}$", "sha256 inválido (64 hex en minúscula)")


class ErrorInmutable(Exception):
    """Se intentó cambiar el sha256 de un levantamiento o eliminar uno."""


class Levantamiento(models.Model):
    TIPOS = [(t, t) for t in ("LAS", "LAZ", "COPC", "GEOTIFF", "MANIFIESTO")]

    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="levantamientos"
    )
    nombre = models.CharField(max_length=200)
    tipo = models.CharField(max_length=10, choices=TIPOS)
    sha256 = models.CharField(max_length=64, validators=[_SHA256])
    es_fixture = models.BooleanField(default=False)
    # Lo que trae el archivo (cabecera normalizada o info IFC): solo para COMPARAR tras confirmar la
    # declaración (D-U1 b). No se muestra ni se precarga antes.
    cabecera_archivo = models.JSONField(null=True, blank=True)
    archivado = models.BooleanField(default=False)
    motivo_archivo = models.TextField(blank=True)
    archivado_por = models.ForeignKey(
        U, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    archivado_en = models.DateTimeField(null=True, blank=True)
    compartido_mandante = models.BooleanField(default=False)
    creado_por = models.ForeignKey(
        U, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "sha256"], name="levantamiento_sha_unico"),
            models.CheckConstraint(
                condition=Q(archivado=False) | ~Q(motivo_archivo=""),
                name="levantamiento_archivo_con_motivo",
            ),
        ]

    def __str__(self):
        return f"LEV-{self.pk}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            previo = (
                Levantamiento.objects.filter(pk=self.pk).values_list("sha256", flat=True).first()
            )
            if previo is not None and previo != self.sha256:
                raise ErrorInmutable("el sha256 de un levantamiento es inmutable")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ErrorInmutable("un levantamiento no se elimina: se archiva con motivo")


class VinculoMarcos(_Inmutable):
    """Documento `frame-link/1`. Las ids de marco son las del documento (texto), no claves foráneas."""

    levantamiento = models.ForeignKey(
        Levantamiento, on_delete=models.PROTECT, related_name="vinculos"
    )
    vinculo_id = models.CharField(max_length=64, unique=True)
    marco_origen_id = models.CharField(max_length=64)
    marco_destino = models.ForeignKey(
        "MarcoLevantamiento", on_delete=models.PROTECT, related_name="+"
    )
    datos = models.JSONField()
    creado_por = models.ForeignKey(
        U, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    creado_en = models.DateTimeField(auto_now_add=True)


class MarcoLevantamiento(_Inmutable):
    """Una versión de `survey-frame/1`. La vigente es la de mayor `version`."""

    levantamiento = models.ForeignKey(
        Levantamiento, on_delete=models.PROTECT, related_name="marcos"
    )
    version = models.PositiveIntegerField()
    marco_id = models.CharField(max_length=64, unique=True)
    datos = models.JSONField()
    estado = models.CharField(max_length=20, choices=[(e, e) for e in georref_estado.ESTADOS])
    vinculo = models.ForeignKey(
        VinculoMarcos, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    origen = models.CharField(max_length=10, default="USUARIO")
    creado_por = models.ForeignKey(
        U, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["levantamiento", "version"], name="marco_version_unica")
        ]
        ordering = ["levantamiento_id", "version"]


class DerivadoTopo(models.Model):
    """Registro mínimo de un job/derivado. Su estado de ejecución NO toca la georreferencia."""

    TIPOS = [(t, t) for t in ("COPC", "MDT_COG", "CURVAS", "VOLUMEN", "QA")]
    ESTADOS = [(e, e) for e in ("PENDIENTE", "EN_CURSO", "TERMINADO", "FALLIDO")]

    levantamiento = models.ForeignKey(
        Levantamiento, on_delete=models.PROTECT, related_name="derivados"
    )
    tipo = models.CharField(max_length=10, choices=TIPOS)
    estado = models.CharField(max_length=10, choices=ESTADOS, default="PENDIENTE")
    salida_sha256 = models.CharField(max_length=64, blank=True)
    detalle = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)
