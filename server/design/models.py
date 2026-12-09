from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from jej_kernel import changeset as kc
from jej_kernel import contratos
from jej_kernel.canonico import CANONICO_VERSION


class ChangeSetCongelado(Exception):
    """Un ChangeSet fuera de BORRADOR no puede cambiar su contenido."""


class VersionInmutable(Exception):
    """Una DesignVersion publicada no se puede modificar."""


class Line(models.Model):
    DUENOS = [("PLATAFORMA", "PLATAFORMA"), ("OPM", "OPM")]
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="lineas")
    codigo = models.CharField(max_length=32)
    dueno = models.CharField(max_length=12, choices=DUENOS)
    contador_cs = models.PositiveIntegerField(default=0)  # numeración de ChangeSet por línea

    class Meta:
        constraints = [models.UniqueConstraint(fields=["project", "codigo"], name="linea_unica")]

    def __str__(self):
        return f"{self.project.codigo}/{self.codigo}"


class DesignVersion(models.Model):
    ESTADOS = [(e, e) for e in ("VIGENTE", "CONGELADA", "OBSOLETA")]
    line = models.ForeignKey(Line, on_delete=models.PROTECT, related_name="versiones")
    numero = models.PositiveIntegerField()
    estado = models.CharField(max_length=10, choices=ESTADOS)
    route_model = models.JSONField()
    route_sha256 = models.CharField(max_length=64)
    canonico_version = models.CharField(max_length=24, default=CANONICO_VERSION)
    changeset = models.OneToOneField(
        "design.ChangeSet", on_delete=models.PROTECT, related_name="version_publicada"
    )
    publicada_en = models.DateTimeField(auto_now_add=True)
    publicada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["line", "numero"], name="version_numero_unico"),
            models.UniqueConstraint(
                fields=["line"], condition=Q(estado="VIGENTE"), name="una_vigente_por_linea"
            ),
        ]

    def save(self, *args, **kwargs):
        # Una versión publicada es inmutable salvo su estado (VIGENTE -> OBSOLETA/CONGELADA).
        if not self._state.adding:
            uf = kwargs.get("update_fields")
            if uf is None or set(uf) - {"estado"}:
                raise VersionInmutable("DesignVersion solo permite cambiar su estado")
        super().save(*args, **kwargs)


class ChangeSet(models.Model):
    TIPOS = [("EDITADO", "EDITADO"), ("IMPORTADO", "IMPORTADO")]
    ESTADOS = [(e, e) for e in ("BORRADOR", "EN_REVISION", "APROBADO", "RECHAZADO", "PUBLICADO")]
    cid = models.CharField(max_length=64, unique=True)
    line = models.ForeignKey(Line, on_delete=models.PROTECT, related_name="changesets")
    base_version = models.ForeignKey(
        DesignVersion, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    tipo = models.CharField(max_length=10, choices=TIPOS)
    estado = models.CharField(max_length=12, choices=ESTADOS, default="BORRADOR")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    operaciones = models.JSONField()
    route_model_resultante = models.JSONField(null=True, blank=True)
    route_sha256 = models.CharField(max_length=64, null=True, blank=True)
    canonico_version = models.CharField(max_length=24, default=CANONICO_VERSION)
    qa_informe = models.JSONField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)  # concurrencia optimista
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    def clean(self):
        errs = {}
        try:
            kc.validar_operaciones(self.operaciones)
        except kc.ChangeSetInvalido as e:
            errs["operaciones"] = str(e)
        if self.qa_informe is not None:
            e2 = contratos.errores_ref(
                "urn:jej:schema:changeset:1#/$defs/qa_informe", self.qa_informe
            )
            if e2:
                errs["qa_informe"] = e2
        if self.route_model_resultante is not None:
            e3 = contratos.errores("route-model-1", self.route_model_resultante)
            if e3:
                errs["route_model_resultante"] = e3
        if errs:
            raise ValidationError(errs)

    CAMPOS_CONGELADOS = (
        "operaciones",
        "route_model_resultante",
        "route_sha256",
        "canonico_version",
    )

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        if not self._state.adding:
            actual = (
                ChangeSet.objects.filter(pk=self.pk)
                .values("estado", *self.CAMPOS_CONGELADOS)
                .first()
            )
            if actual and actual["estado"] != "BORRADOR":
                tocados = self.CAMPOS_CONGELADOS if update_fields is None else update_fields
                for campo in tocados:
                    if campo in self.CAMPOS_CONGELADOS and actual[campo] != getattr(self, campo):
                        raise ChangeSetCongelado(
                            f"{campo} no se puede modificar en un ChangeSet {actual['estado']}"
                        )
        if update_fields is None:
            self.clean()
        super().save(*args, **kwargs)


class ToolElementRef(models.Model):
    TIPOS = [(t, t) for t in ("HANDLE_DWG", "ELEMENT_ID_DGN", "GLOBALID_IFC", "OTRO")]
    import_changeset = models.ForeignKey(ChangeSet, on_delete=models.CASCADE, related_name="refs")
    jej_id = models.CharField(max_length=64)
    tipo = models.CharField(max_length=16, choices=TIPOS)
    valor = models.CharField(max_length=128)
