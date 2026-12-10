"""Seguimiento 4D: incidencias, cronograma, avance por tramo y cortes C3 (ficha C4D, T-d7).

Reglas de datos:
- El historial de incidencias, los comentarios, el cronograma importado y los cortes emitidos son
  INMUTABLES (solo agregar; ver `core.models`).
- La incidencia solo cambia de estado por `seguimiento.servicios` (UPDATE condicional por versión).
- Los ids visibles (`INC-nnnnnn`, `U-nnnn`) se derivan de claves internas; no hay datos de clientes.
"""

from __future__ import annotations

from core.models import AuditoriaInmutable, _Inmutable
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone
from jej_kernel import seguimiento as kernel

U = settings.AUTH_USER_MODEL
_JEJ_ID = RegexValidator(r"^[A-Z0-9][A-Z0-9._-]{0,63}$", "jej_id inválido")


def id_persona(user_id: int | None) -> str | None:
    return None if user_id is None else f"U-{user_id:04d}"


def _choices(xs):
    return [(x, x) for x in xs]


class ContadorIncidencia(models.Model):
    """Correlativo de incidencias por proyecto (se incrementa bajo bloqueo)."""

    project = models.OneToOneField("projects.Project", on_delete=models.CASCADE, related_name="+")
    ultimo = models.PositiveIntegerField(default=0)


class Incidencia(models.Model):
    TIPOS = _choices(("DEFECTO", "CONSULTA", "OBSERVACION", "TAREA"))
    PRIORIDADES = _choices(("ALTA", "MEDIA", "BAJA"))
    VISIBILIDADES = _choices(("INTERNA", "COMPARTIDA_MANDANTE"))
    CLASES = _choices(("NODO", "TRAMO", "COMPONENTE", "SOPORTE"))

    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="incidencias"
    )
    numero = models.PositiveIntegerField()
    tipo = models.CharField(max_length=12, choices=TIPOS)
    titulo = models.CharField(max_length=200)
    descripcion = models.TextField(blank=True)
    prioridad = models.CharField(max_length=5, choices=PRIORIDADES)
    estado = models.CharField(max_length=10, choices=_choices(kernel.ESTADOS), default="ABIERTA")
    visibilidad = models.CharField(max_length=20, choices=VISIBILIDADES, default="INTERNA")
    # Ancla: jej_id sobre una versión concreta de una línea.
    line = models.ForeignKey("design.Line", on_delete=models.PROTECT, related_name="+")
    design_version = models.ForeignKey(
        "design.DesignVersion", on_delete=models.PROTECT, related_name="+"
    )
    jej_id = models.CharField(max_length=64, validators=[_JEJ_ID])
    clase_elemento = models.CharField(max_length=10, choices=CLASES)
    punto = models.JSONField(null=True, blank=True)
    camara = models.JSONField(null=True, blank=True)
    autor = models.ForeignKey(U, on_delete=models.PROTECT, related_name="+")
    responsable = models.ForeignKey(U, on_delete=models.PROTECT, related_name="+")
    resuelta_por = models.ForeignKey(
        U, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    cerrada_por = models.ForeignKey(
        U, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    resolucion = models.TextField(blank=True)
    motivo = models.TextField(blank=True)
    vence = models.DateField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    es_fixture = models.BooleanField(default=False)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "numero"], name="incidencia_numero_unico"),
            models.CheckConstraint(
                condition=~Q(estado__in=["RESUELTA", "CERRADA"]) | ~Q(resolucion=""),
                name="incidencia_resuelta_exige_resolucion",
            ),
            models.CheckConstraint(
                condition=~Q(estado="DESCARTADA") | ~Q(motivo=""),
                name="incidencia_descartada_exige_motivo",
            ),
            models.CheckConstraint(
                condition=Q(cerrada_por__isnull=True) | ~Q(cerrada_por=F("resuelta_por")),
                name="incidencia_cerrada_por_distinto_de_resuelta_por",
            ),
        ]
        indexes = [
            models.Index(fields=["project", "estado"]),
            models.Index(fields=["responsable", "estado"]),
        ]

    @property
    def codigo(self) -> str:
        return f"INC-{self.numero:06d}"

    def __str__(self):
        return f"{self.project.codigo}/{self.codigo}"


class HistorialIncidencia(_Inmutable):
    incidencia = models.ForeignKey(Incidencia, on_delete=models.PROTECT, related_name="historial")
    ts = models.DateTimeField()
    actor = models.ForeignKey(U, on_delete=models.PROTECT, related_name="+")
    accion = models.CharField(max_length=24, choices=_choices(kernel.ACCIONES))
    estado_nuevo = models.CharField(max_length=10, choices=_choices(kernel.ESTADOS))
    nota = models.TextField(blank=True)
    version_resultante = models.PositiveIntegerField()

    class Meta:
        ordering = ["id"]


class ComentarioIncidencia(_Inmutable):
    """Comentario inmutable. `visibilidad` decide si lo ve el Mandante (ADR 0030); por defecto INTERNO."""

    VISIBILIDADES = _choices(("INTERNO", "COMPARTIDO"))
    visibilidad = models.CharField(max_length=10, choices=VISIBILIDADES, default="INTERNO")
    incidencia = models.ForeignKey(Incidencia, on_delete=models.PROTECT, related_name="comentarios")
    autor = models.ForeignKey(U, on_delete=models.PROTECT, related_name="+")
    texto = models.TextField()
    creado_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class Notificacion(models.Model):
    TIPOS = _choices(
        (
            "ASIGNADA",
            "CAMBIO_ESTADO",
            "POR_VERIFICAR",
            "RESOLUCION_RECHAZADA",
            "COMENTARIO",
            "CORTE_EMITIDO",
        )
    )
    destinatario = models.ForeignKey(U, on_delete=models.CASCADE, related_name="notificaciones")
    project = models.ForeignKey("projects.Project", on_delete=models.CASCADE, related_name="+")
    tipo = models.CharField(max_length=24, choices=TIPOS)
    incidencia = models.ForeignKey(
        Incidencia, null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    corte = models.ForeignKey(
        "seguimiento.CorteAvance", null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    texto = models.CharField(max_length=300)
    creada_en = models.DateTimeField(auto_now_add=True)
    leida_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["destinatario", "leida_en"])]


# --- cronograma ---------------------------------------------------------------------------------
class Cronograma(_Inmutable):
    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="cronogramas"
    )
    version = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    nombre_original = models.CharField(max_length=255)  # solo metadato
    importado_por = models.ForeignKey(U, on_delete=models.PROTECT, related_name="+")
    importado_en = models.DateTimeField(auto_now_add=True)
    es_fixture = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "version"], name="cronograma_version_unica"),
            models.UniqueConstraint(fields=["project", "sha256"], name="cronograma_sha_unico"),
        ]


class TareaCronograma(_Inmutable):
    cronograma = models.ForeignKey(Cronograma, on_delete=models.PROTECT, related_name="tareas")
    id_externo = models.CharField(max_length=64)
    wbs = models.CharField(max_length=64)
    nombre = models.CharField(max_length=300)
    inicio_plan = models.DateField()
    fin_plan = models.DateField()
    predecesoras = models.JSONField(default=list)
    peso_valor = models.FloatField()
    peso_unidad = models.CharField(max_length=2, choices=_choices(("m", "kg", "hh")))
    consulta_elementos = models.CharField(max_length=2000, blank=True)
    fuente = models.CharField(max_length=200)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["cronograma", "id_externo"], name="tarea_id_unico"),
            models.CheckConstraint(
                condition=Q(fin_plan__gte=F("inicio_plan")), name="tarea_fechas_ordenadas"
            ),
        ]


class VinculoTareaElemento(_Inmutable):
    """Expansión de `consulta_elementos` al importar: tarea ↔ jej_id."""

    tarea = models.ForeignKey(TareaCronograma, on_delete=models.PROTECT, related_name="vinculos")
    jej_id = models.CharField(max_length=64)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tarea", "jej_id"], name="vinculo_unico")]


class _AvanceQuerySet(models.QuerySet):
    """Solo se admite el UPDATE de verificación (`verificado_por`, `fecha_verificacion`); nada se borra."""

    _CAMPOS_VERIFICACION = frozenset(
        {
            "verificado_por",
            "verificado_por_id",
            "fecha_verificacion",
            "verificado_en",
            "motivo_verificacion",
        }
    )

    def update(self, **kwargs):
        if not kwargs or not set(kwargs) <= self._CAMPOS_VERIFICACION:
            raise AuditoriaInmutable("AvanceElemento solo admite actualizar la verificación")
        return super().update(**kwargs)

    def delete(self):
        raise AuditoriaInmutable("AvanceElemento no se puede borrar")


class AvanceElemento(models.Model):
    """Declaración de avance de un tramo. Solo la verificación puede completarse después.

    Inmutable: `save()` solo inserta, no se borra, y el único UPDATE permitido es el condicional de
    verificación (`cronograma.verificar_avance`, que exige `verificado_por IS NULL`).
    """

    objects = _AvanceQuerySet.as_manager()

    line = models.ForeignKey("design.Line", on_delete=models.PROTECT, related_name="+")
    jej_id = models.CharField(max_length=64, validators=[_JEJ_ID])
    completado = models.BooleanField()
    fecha_declaracion = models.DateField()
    declarado_por = models.ForeignKey(U, on_delete=models.PROTECT, related_name="+")
    verificado_por = models.ForeignKey(
        U, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    fecha_verificacion = models.DateField(null=True, blank=True)
    # Fecha del HECHO = `fecha_declaracion` / `fecha_verificacion` (la declara el usuario). Fecha de REGISTRO =
    # `creado_en` / `verificado_en` (la pone el servidor; nunca se acepta del cliente). ADR 0031.
    creado_en = models.DateTimeField(auto_now_add=True)
    verificado_en = models.DateTimeField(null=True, blank=True)
    motivo_registro = models.TextField(blank=True, default="")  # exigido si la fecha ≤ último corte
    motivo_verificacion = models.TextField(blank=True, default="")

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise AuditoriaInmutable(
                "AvanceElemento es inmutable: la verificación usa UPDATE condicional"
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditoriaInmutable("AvanceElemento no se puede borrar")

    class Meta:
        ordering = ["fecha_declaracion", "id"]
        indexes = [models.Index(fields=["line", "jej_id"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(verificado_por__isnull=True) | ~Q(verificado_por=F("declarado_por")),
                name="avance_verificador_distinto_del_declarante",
            ),
            models.CheckConstraint(
                condition=Q(verificado_por__isnull=True, fecha_verificacion__isnull=True)
                | (Q(verificado_por__isnull=False, fecha_verificacion__isnull=False)),
                name="avance_verificacion_completa_o_vacia",
            ),
            # verificado_en sin verificador es incoherente (el inverso puede darse en filas anteriores al ADR 0031).
            models.CheckConstraint(
                condition=Q(verificado_en__isnull=True) | Q(verificado_por__isnull=False),
                name="avance_verificado_en_exige_verificador",
            ),
        ]


class AnulacionAvance(_Inmutable):
    """Anulación de una declaración de avance (corrección). Una por declaración; no se edita ni se borra.

    El cálculo deja de contar la declaración desde `anulada_en`; el dato correcto se declara aparte (ADR 0031).
    """

    avance = models.OneToOneField(
        AvanceElemento, on_delete=models.PROTECT, related_name="anulacion"
    )
    anulada_por = models.ForeignKey(U, on_delete=models.PROTECT, related_name="+")
    motivo = models.TextField()
    anulada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(motivo=""), name="anulacion_exige_motivo"),
        ]


class CorteAvance(_Inmutable):
    """Corte C3 emitido. Una vez emitido no se recalcula: el resultado queda congelado."""

    project = models.ForeignKey("projects.Project", on_delete=models.PROTECT, related_name="cortes")
    line = models.ForeignKey("design.Line", on_delete=models.PROTECT, related_name="+")
    cronograma = models.ForeignKey(Cronograma, on_delete=models.PROTECT, related_name="+")
    design_version = models.ForeignKey(
        "design.DesignVersion", on_delete=models.PROTECT, related_name="+"
    )
    fecha_corte = models.DateField()
    resultado = models.JSONField()
    resultado_sha256 = models.CharField(max_length=64)
    emitido_por = models.ForeignKey(U, on_delete=models.PROTECT, related_name="+")
    # Se fija al emitir (default, no auto_now_add) para que el cálculo use exactamente este instante como `conocido_a`.
    emitido_en = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-fecha_corte", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "line", "fecha_corte"], name="corte_unico_por_fecha"
            )
        ]
