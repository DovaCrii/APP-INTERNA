from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from jej_kernel import contratos

from projects.unidades import FUENTE_MAX, UNIDADES


def _validar_json(nombre_esquema: str, datos) -> None:
    errs = contratos.errores(nombre_esquema, datos)
    if errs:
        raise ValidationError({"datos": errs})


#: largo máximo del nombre del sistema de coordenadas (política de interfaz)
SISTEMA_MAX = 100


class Project(models.Model):
    ESTADOS = [("ACTIVO", "ACTIVO"), ("CERRADO", "CERRADO")]
    codigo = models.CharField(
        max_length=32, unique=True, validators=[RegexValidator(r"^[A-Z0-9][A-Z0-9._-]{0,31}$")]
    )
    nombre = models.CharField(max_length=200)
    estado = models.CharField(max_length=10, choices=ESTADOS, default="ACTIVO")
    creado_en = models.DateTimeField(auto_now_add=True)
    #: unidad de todas las nubes del proyecto (ADR 0055); vacía: sin fijar. Se cambia con `services.fijar_unidad`.
    unidad_nubes = models.CharField(
        max_length=24, blank=True, default="", choices=[(k, v[0]) for k, v in UNIDADES.items()]
    )
    unidad_nubes_fuente = models.CharField(max_length=FUENTE_MAX, blank=True, default="")
    #: sistema de coordenadas del proyecto (ADR 0056): nombre y fuente, los dos o ninguno. No es un CRS validado.
    #: Se cambia con `services.fijar_sistema`.
    sistema_nombre = models.CharField(max_length=SISTEMA_MAX, blank=True, default="")
    sistema_fuente = models.CharField(max_length=FUENTE_MAX, blank=True, default="")

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(unidad_nubes="", unidad_nubes_fuente="")
                | (~Q(unidad_nubes="") & ~Q(unidad_nubes_fuente="")),
                name="proyecto_unidad_y_fuente",
            ),
            models.CheckConstraint(
                condition=Q(sistema_nombre="", sistema_fuente="")
                | (~Q(sistema_nombre="") & ~Q(sistema_fuente="")),
                name="proyecto_sistema_y_fuente",
            ),
        ]

    def __str__(self):
        return self.codigo

    @property
    def unidad(self) -> tuple[str, float] | None:
        """(nombre, metros por unidad), o None si no está fijada."""
        return UNIDADES.get(self.unidad_nubes)


class GeoReference(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="georeferencias")
    gid = models.CharField(max_length=64)
    datos = models.JSONField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["project", "gid"], name="georef_unica")]

    def clean(self):
        _validar_json("georeference-1", self.datos)
        if self.datos.get("id") != self.gid:
            raise ValidationError({"gid": "gid no coincide con datos.id"})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)


class ProjectParameters(models.Model):
    ESTADOS = [("BORRADOR", "BORRADOR"), ("VIGENTE", "VIGENTE")]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="parametros")
    version = models.PositiveIntegerField()
    estado = models.CharField(max_length=10, choices=ESTADOS)
    datos = models.JSONField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "version"], name="parametros_version_unica"),
            models.UniqueConstraint(
                fields=["project"],
                condition=Q(estado="VIGENTE"),
                name="parametros_un_vigente_por_proyecto",
            ),
        ]

    def clean(self):
        _validar_json("project-parameters-1", self.datos)
        if self.datos.get("version") != self.version or self.datos.get("estado") != self.estado:
            raise ValidationError({"datos": "version/estado no coinciden con el JSON"})
        from jej_kernel import reglas

        try:
            reglas.verificar_parametros(self.datos["parametros"])
        except reglas.ParametrosInconsistentes as e:
            raise ValidationError({"datos": str(e)}) from e

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
