"""Auditoría de solo agregar y fuentes inmutables."""

from django.conf import settings
from django.db import models


class AuditoriaInmutable(Exception):
    """Un registro de auditoría o una fuente no se puede modificar ni borrar."""


class _SoloAgregarQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise AuditoriaInmutable("update masivo prohibido")

    def delete(self):
        raise AuditoriaInmutable("delete masivo prohibido")


class _Inmutable(models.Model):
    objects = _SoloAgregarQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise AuditoriaInmutable(f"{type(self).__name__} es inmutable")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditoriaInmutable(f"{type(self).__name__} no se puede borrar")


class AuditEvent(_Inmutable):
    ORIGENES = [("USUARIO", "USUARIO"), ("JOB", "JOB"), ("AI", "AI"), ("SISTEMA", "SISTEMA")]

    ts = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    origen = models.CharField(max_length=10, choices=ORIGENES)
    accion = models.CharField(max_length=64)
    objeto_tipo = models.CharField(max_length=64)
    objeto_id = models.CharField(max_length=64)
    proyecto = models.ForeignKey(
        "projects.Project", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    antes = models.JSONField(null=True, blank=True)
    despues = models.JSONField(null=True, blank=True)


class SourceFile(_Inmutable):
    sha256 = models.CharField(max_length=64, primary_key=True)
    tamano_bytes = models.BigIntegerField()
    tipo_verificado = models.CharField(max_length=32)
    nombre_original = models.CharField(max_length=255)  # solo metadato; nunca se usa en disco
    ruta_relativa = models.CharField(max_length=255)
    subido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    subido_en = models.DateTimeField(auto_now_add=True)
