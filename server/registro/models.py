"""Registro de documentos: Entregable -> Revision (con SHA-256 del archivo).

Portado de AeroBim b7ded835434255c1bff86dbffa71ec873d92495e services/api/apps/documents/models.py — MIT © 2026 Cristóbal Muñoz — DovaCrii

Adaptaciones: solo el esqueleto (el entregable no tiene archivo; el archivo pertenece a una revisión
que nunca se sobreescribe). El archivo vive en `core.SourceFile` (direccionado por SHA-256, inmutable).
NO se portaron: códigos de idoneidad ISO 19650 ni su tabla de avance por idoneidad (valores numéricos
sin fuente y estados = decisión de diseño pendiente), transmittals, observaciones, IDS ni compartir.
"""

from __future__ import annotations

from core.models import SourceFile, _Inmutable
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

_CODIGO = RegexValidator(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$", "código inválido")
_CORRELATIVO = RegexValidator(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,19}$", "correlativo inválido")


class Entregable(models.Model):
    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="entregables"
    )
    codigo = models.CharField(max_length=80, validators=[_CODIGO])
    titulo = models.CharField(max_length=250)
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["codigo"]
        constraints = [
            models.UniqueConstraint(fields=["project", "codigo"], name="entregable_codigo_unico")
        ]

    def __str__(self):
        return f"{self.project.codigo}/{self.codigo}"

    @property
    def revision_vigente(self):
        """La última emitida (sin estados de publicación todavía)."""
        return self.revisiones.order_by("-id").first()


class Revision(_Inmutable):
    """Una versión del entregable. Nunca se modifica ni se borra: se emite otra."""

    entregable = models.ForeignKey(Entregable, on_delete=models.PROTECT, related_name="revisiones")
    correlativo = models.CharField(max_length=20, validators=[_CORRELATIVO])
    fuente = models.ForeignKey(SourceFile, on_delete=models.PROTECT, related_name="+")
    nombre_original = models.CharField(max_length=255)  # solo metadato; nunca se usa en disco
    subida_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    emitida_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["entregable", "correlativo"], name="revision_correlativo_unico"
            )
        ]

    @property
    def sha256(self) -> str:
        return self.fuente_id

    def __str__(self):
        return f"{self.entregable} rev. {self.correlativo}"
