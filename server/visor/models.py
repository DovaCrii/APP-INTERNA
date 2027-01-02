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
#: Largo máximo del mensaje de una emisión (ADR 0054; política de interfaz).
MENSAJE_MAX = 500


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


class MiniaturaPaquete(models.Model):
    """Imagen de la lista para UNA versión: una versión nueva no hereda la anterior. No cambia el paquete.

    Va en la base y no en `PAQUETES_DIR`, donde `verificar` la informaría como archivo sin registro.
    """

    paquete = models.OneToOneField(PaqueteVisor, on_delete=models.PROTECT, related_name="miniatura")
    png = models.BinaryField()
    sha256 = models.CharField(max_length=64)
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    fecha = models.DateTimeField(auto_now=True)


class Emision(models.Model):
    """Una versión puesta a revisión (ADR 0054). Sin emisión está «Por emitir»; con `cerrada_en`, «Cerrada»."""

    paquete = models.OneToOneField(PaqueteVisor, on_delete=models.PROTECT, related_name="emision")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    fecha = models.DateTimeField(auto_now_add=True)
    mensaje = models.CharField(max_length=MENSAJE_MAX, blank=True)
    cerrada_en = models.DateTimeField(null=True, blank=True)
    motivo_cierre = models.CharField(max_length=100, blank=True)


class Destinatario(models.Model):
    """Revisor de una emisión. Va atado a la membresía: al quitarla se pierde el acceso y no vuelve solo."""

    emision = models.ForeignKey(Emision, on_delete=models.CASCADE, related_name="destinatarios")
    membresia = models.ForeignKey(
        "accounts.Membership", on_delete=models.CASCADE, related_name="emisiones_recibidas"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["emision", "membresia"], name="destinatario_unico")
        ]


class _RespuestasFijas(models.QuerySet):
    def update(self, **kwargs):
        raise ErrorInmutable("update masivo prohibido")

    def delete(self):
        raise ErrorInmutable("las respuestas no se borran")


class Respuesta(models.Model):
    """Respuesta de un revisor a una emisión (ADR 0054). Cada envío es una fila fija; vale la última.

    Cuelga de la emisión y de la persona, no del destinatario: quitar el acceso no la borra.
    """

    REVISADO = "REVISADO"
    OBSERVACIONES = "OBSERVACIONES"
    RESULTADOS = [(REVISADO, "Revisado"), (OBSERVACIONES, "Con observaciones")]

    emision = models.ForeignKey(Emision, on_delete=models.PROTECT, related_name="respuestas")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    resultado = models.CharField(max_length=13, choices=RESULTADOS)
    texto = models.CharField(max_length=MENSAJE_MAX, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)

    objects = _RespuestasFijas.as_manager()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(resultado__in=["REVISADO", "OBSERVACIONES"]),
                name="respuesta_resultado_valido",
            ),
            models.CheckConstraint(
                condition=~Q(resultado="OBSERVACIONES") | ~Q(texto=""),
                name="respuesta_observaciones_con_texto",
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ErrorInmutable("una respuesta no cambia")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ErrorInmutable("las respuestas no se borran")


class _NotasFijas(models.QuerySet):
    def update(self, **kwargs):
        raise ErrorInmutable("update masivo prohibido")

    def delete(self):
        raise ErrorInmutable("las notas no se borran en bloque")


class Nota(models.Model):
    """Nota anclada a una versión (ADR 0057). `documento` cumple `viewer-note-1`.

    Enviada, no cambian `documento`, `paquete` ni `autor`; solo se borra un borrador.
    """

    BORRADOR, ABIERTA, RESUELTA, DESCARTADA = "BORRADOR", "ABIERTA", "RESUELTA", "DESCARTADA"
    ESTADOS = [(e, e) for e in (BORRADOR, ABIERTA, RESUELTA, DESCARTADA)]

    uuid = models.UUIDField(unique=True, editable=False)  # lo genera el navegador
    paquete = models.ForeignKey(PaqueteVisor, on_delete=models.PROTECT, related_name="notas")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    documento = models.JSONField()
    estado = models.CharField(max_length=10, choices=ESTADOS, default=BORRADOR)
    compartida = models.BooleanField(default=False)
    rev = models.PositiveIntegerField(default=1)
    creada = models.DateTimeField(auto_now_add=True)
    enviada_en = models.DateTimeField(null=True, blank=True)

    objects = _NotasFijas.as_manager()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(estado__in=["BORRADOR", "ABIERTA", "RESUELTA", "DESCARTADA"]),
                name="nota_estado_valido",
            ),
            models.CheckConstraint(
                condition=Q(estado="BORRADOR", enviada_en__isnull=True)
                | (~Q(estado="BORRADOR") & Q(enviada_en__isnull=False)),
                name="nota_borrador_sin_envio",
            ),
            models.CheckConstraint(
                condition=~Q(estado="BORRADOR") | Q(compartida=False),
                name="nota_borrador_no_se_comparte",
            ),
        ]

    def save(self, *args, **kwargs):
        if self._state.adding:
            self._exigir_documento()
        else:
            previo = Nota.objects.values("documento", "enviada_en").get(pk=self.pk)
            _exigir_iguales(self, ("uuid", "paquete_id", "autor_id"))
            if previo["documento"] != self.documento:
                if previo["enviada_en"] is not None:
                    raise ErrorInmutable("una nota enviada no cambia")
                self._exigir_documento()
        super().save(*args, **kwargs)

    def _exigir_documento(self) -> None:
        if errores := contratos.errores("viewer-note-1", self.documento):
            raise ValidationError({"documento": errores})

    def delete(self, *args, **kwargs):
        if Nota.objects.values_list("estado", flat=True).get(pk=self.pk) != self.BORRADOR:
            raise ErrorInmutable("solo se borra un borrador")
        return super().delete(*args, **kwargs)


class _EventosFijos(models.QuerySet):
    def update(self, **kwargs):
        raise ErrorInmutable("update masivo prohibido")

    def delete(self):
        raise ErrorInmutable("el historial no se borra")


class EventoNota(models.Model):
    """Historial de una nota enviada (ADR 0057). Inmutable; empieza con ENVIADA."""

    ENVIADA, RESUELTA, DESCARTADA = "ENVIADA", "RESUELTA", "DESCARTADA"
    REABIERTA, COMPARTIDA, NO_COMPARTIDA = "REABIERTA", "COMPARTIDA", "NO_COMPARTIDA"

    nota = models.ForeignKey(Nota, on_delete=models.PROTECT, related_name="eventos")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    accion = models.CharField(max_length=13)
    texto = models.CharField(max_length=MENSAJE_MAX, blank=True)
    fecha = models.DateTimeField(auto_now_add=True)

    objects = _EventosFijos.as_manager()

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ErrorInmutable("el historial no cambia")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ErrorInmutable("el historial no se borra")


class DeclaracionSistema(models.Model):
    """Respuesta a «¿Este archivo está en el sistema del proyecto?» de UNA versión (ADR 0056).

    Sin fila: «Sin declarar». Una versión nueva no la hereda. Es una declaración de una persona: no se comprueba
    contra los datos. El historial de correcciones queda en la auditoría.
    """

    paquete = models.OneToOneField(
        PaqueteVisor, on_delete=models.PROTECT, related_name="declaracion_sistema"
    )
    en_sistema = models.BooleanField()
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    fecha = models.DateTimeField(auto_now=True)
    motivo = models.CharField(max_length=MENSAJE_MAX, blank=True)


class Carga(models.Model):
    """Una subida desde la web y su camino hasta quedar «Por emitir» (ADR 0055). La tabla es la cola.

    No se borra. El nombre que puso la persona nunca forma parte de una ruta: los archivos se guardan bajo el
    `uuid` y con nombres fijos (`CargaArchivo.ruta`).
    """

    NUBE, IFC, OCTREE = "NUBE", "IFC", "OCTREE"
    TIPOS = [(NUBE, "Nube"), (IFC, "Modelo IFC"), (OCTREE, "Octree preparado")]

    SUBIENDO, EN_COLA, CONVIRTIENDO, PUBLICANDO = (
        "SUBIENDO",
        "EN_COLA",
        "CONVIRTIENDO",
        "PUBLICANDO",
    )
    PUBLICADA, FALLO, CANCELADA, VENCIDA = "PUBLICADA", "FALLO", "CANCELADA", "VENCIDA"
    ESTADOS = [
        (e, e)
        for e in (SUBIENDO, EN_COLA, CONVIRTIENDO, PUBLICANDO, PUBLICADA, FALLO, CANCELADA, VENCIDA)
    ]
    #: el original: sin él (octree preparado o aún sin publicar) queda vacío
    EN_SERVIDOR, CONFIRMADO, EN_OFICINA, ATENCION = (
        "EN_SERVIDOR",
        "CONFIRMADO",
        "EN_OFICINA",
        "ATENCION",
    )
    ORIGINAL = [(e, e) for e in (EN_SERVIDOR, CONFIRMADO, EN_OFICINA, ATENCION)]

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    project = models.ForeignKey(
        "projects.Project", on_delete=models.PROTECT, related_name="cargas_visor"
    )
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    tipo = models.CharField(max_length=6, choices=TIPOS)
    #: ruta de la carpeta del visor; la carpeta se crea al publicar si falta
    carpeta = models.CharField(max_length=NOMBRE_MAX * NIVELES_MAX + NIVELES_MAX)
    nombre = models.CharField(max_length=NOMBRE_MAX)
    nueva_version = models.BooleanField(default=False)
    #: destino por identificador: aunque se mueva o renombre antes de publicar, se publica ahí (adenda 2, B)
    carpeta_destino = models.ForeignKey(
        Carpeta, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    archivo_destino = models.ForeignKey(
        ArchivoVisor, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    es_fixture = models.BooleanField()
    #: respuesta sobre el sistema del proyecto (ADR 0056); vacía si el proyecto no lo tenía
    en_sistema = models.BooleanField(null=True, blank=True)
    unidad_nombre = models.CharField(max_length=40, blank=True)
    unidad_factor_a_m = models.FloatField(null=True, blank=True)
    unidad_fuente = models.CharField(max_length=200, blank=True)
    estado = models.CharField(max_length=12, choices=ESTADOS, default=SUBIENDO)
    #: veces que la conversión no coincidió con el original; a la segunda ya no se reintenta
    fallos_huella = models.PositiveSmallIntegerField(default=0)
    etapa = models.CharField(max_length=16, blank=True)
    motivo = models.CharField(max_length=MENSAJE_MAX, blank=True)
    creada = models.DateTimeField(auto_now_add=True)
    #: última actividad; de aquí se cuenta el vencimiento
    actualizada = models.DateTimeField()
    paquete = models.OneToOneField(
        PaqueteVisor, null=True, blank=True, on_delete=models.PROTECT, related_name="carga"
    )
    original_estado = models.CharField(max_length=11, choices=ORIGINAL, blank=True)
    original_sha256 = models.CharField(max_length=64, blank=True)
    original_borrado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["estado", "actualizada"], name="carga_estado")]


class CargaArchivo(models.Model):
    """Cada archivo de una carga (uno, o los cuatro del octree preparado) y cuánto se ha recibido."""

    carga = models.ForeignKey(Carga, on_delete=models.CASCADE, related_name="archivos")
    ruta = models.CharField(max_length=20)  # nombre fijo que elige el servidor
    nombre_original = models.CharField(max_length=255)
    tamano = models.PositiveBigIntegerField()
    recibido = models.PositiveBigIntegerField(default=0)
    ultima_desde = models.PositiveBigIntegerField(default=0)
    ultima_sha256 = models.CharField(max_length=64, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["carga", "ruta"], name="carga_archivo_unico")
        ]
