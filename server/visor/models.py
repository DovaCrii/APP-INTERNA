"""Carpetas, archivos y paquetes del visor en línea (encargo 42, T5).

La carpeta solo ordena: no guarda archivos ni otorga permisos. Un `PaqueteVisor` es inmutable salvo su
estado y no se borra. Los originales no están aquí: el paquete registra su SHA-256 en el manifiesto.
"""

from __future__ import annotations

import unicodedata
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from jej_kernel import contratos

#: Niveles de carpetas permitidos. Propuesta operativa del encargo (FIXTURE, sin fuente).
NIVELES_MAX = 5
#: Largo máximo de un nombre de carpeta o de archivo (política de interfaz).
NOMBRE_MAX = 100


class ErrorInmutable(Exception):
    """Se intentó cambiar lo que no se cambia o borrar lo que no se borra."""


def clave_nombre(nombre: str) -> str:
    """Forma comparable de un nombre: sin distinguir mayúsculas, también fuera de ASCII."""
    return unicodedata.normalize("NFC", nombre).casefold()


def validar_nombre(nombre: str) -> None:
    if nombre in (".", "..") or any(unicodedata.category(c).startswith("C") for c in nombre):
        raise ValidationError({"nombre": "Ese nombre no se puede usar."})
    if (
        not nombre
        or nombre != nombre.strip()
        or len(nombre) > NOMBRE_MAX
        or any(c in "/\\" for c in nombre)
    ):
        raise ValidationError(
            {
                "nombre": f"Use entre 1 y {NOMBRE_MAX} caracteres, sin barras ni espacios al inicio "
                "o al final."
            }
        )


def _exigir_iguales(objeto, campos: tuple[str, ...]) -> None:
    previo = type(objeto).objects.filter(pk=objeto.pk).values(*campos).get()
    cambiados = [c for c in campos if previo[c] != getattr(objeto, c)]
    if cambiados:
        raise ErrorInmutable(f"{type(objeto).__name__}: no cambia {', '.join(cambiados)}")


class Carpeta(models.Model):
    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="carpetas_visor"
    )
    superior = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="subcarpetas"
    )
    nombre = models.CharField(max_length=NOMBRE_MAX)
    clave = models.CharField(max_length=NOMBRE_MAX * 3, editable=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["project", "superior", "clave"],
                condition=Q(superior__isnull=False),
                name="carpeta_unica_en_su_nivel",
            ),
            models.UniqueConstraint(
                fields=["project", "clave"],
                condition=Q(superior__isnull=True),
                name="carpeta_unica_en_la_raiz",
            ),
        ]

    def __str__(self):
        return self.nombre

    def nivel(self) -> int:
        n, c = 1, self.superior
        while c is not None:
            n, c = n + 1, c.superior
        return n

    def save(self, *args, **kwargs):
        validar_nombre(self.nombre)
        self.clave = clave_nombre(self.nombre)
        if not self._state.adding:
            # La superior no cambia, así que no se pueden formar ciclos.
            _exigir_iguales(self, ("project_id", "superior_id"))
        elif self.superior is not None:
            if self.superior.project_id != self.project_id:
                raise ValidationError({"superior": "La carpeta superior es de otro proyecto."})
            if self.superior.nivel() >= NIVELES_MAX:
                raise ValidationError({"superior": f"Máximo {NIVELES_MAX} niveles de carpetas."})
        super().save(*args, **kwargs)


class ArchivoVisor(models.Model):
    TIPOS = [("NUBE", "NUBE"), ("IFC", "IFC")]

    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="archivos_visor"
    )
    carpeta = models.ForeignKey(Carpeta, on_delete=models.PROTECT, related_name="archivos")
    nombre = models.CharField(max_length=NOMBRE_MAX)
    clave = models.CharField(max_length=NOMBRE_MAX * 3, editable=False)
    tipo = models.CharField(max_length=4, choices=TIPOS)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["carpeta", "clave"], name="archivo_unico_en_carpeta")
        ]

    def __str__(self):
        return self.nombre

    def save(self, *args, **kwargs):
        validar_nombre(self.nombre)
        self.clave = clave_nombre(self.nombre)
        if self.tipo not in dict(self.TIPOS):
            raise ValidationError({"tipo": f"Tipo no válido: {self.tipo}"})
        if self.carpeta.project_id != self.project_id:
            raise ValidationError({"carpeta": "La carpeta es de otro proyecto."})
        if not self._state.adding:
            _exigir_iguales(self, ("project_id", "tipo"))
        super().save(*args, **kwargs)


class _SinCambiosMasivos(models.QuerySet):
    def update(self, **kwargs):
        raise ErrorInmutable("update masivo prohibido")

    def delete(self):
        raise ErrorInmutable("los paquetes no se borran")


class PaqueteVisor(models.Model):
    PUBLICADO = "PUBLICADO"
    RETIRADO = "RETIRADO"
    DANADO = "DAÑADO"
    ESTADOS = [(e, e) for e in (PUBLICADO, RETIRADO, DANADO)]
    _FIJOS = (
        "archivo_id",
        "version",
        "uuid",
        "manifiesto",
        "manifiesto_sha256",
        "autor_id",
        "fecha",
    )

    archivo = models.ForeignKey(ArchivoVisor, on_delete=models.PROTECT, related_name="paquetes")
    version = models.PositiveIntegerField()
    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    manifiesto = models.JSONField()
    manifiesto_sha256 = models.CharField(max_length=64)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    fecha = models.DateTimeField(auto_now_add=True)
    estado = models.CharField(max_length=10, choices=ESTADOS, default=PUBLICADO)

    objects = _SinCambiosMasivos.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["archivo", "version"], name="paquete_version_unica")
        ]

    def save(self, *args, **kwargs):
        if self.estado not in dict(self.ESTADOS):
            raise ValidationError({"estado": f"Estado no válido: {self.estado}"})
        if self._state.adding:
            errores = contratos.errores("viewer-package-1", self.manifiesto)
            if errores:
                raise ValidationError({"manifiesto": errores})
            if self.manifiesto["tipo"] != self.archivo.tipo:
                raise ValidationError({"manifiesto": "El tipo no coincide con el del archivo."})
        else:
            _exigir_iguales(self, self._FIJOS)
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ErrorInmutable("un paquete no se borra: se retira")
