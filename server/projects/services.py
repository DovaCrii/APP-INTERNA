"""Alta, parámetros y cierre de proyectos (encargo 35, T5). Sin HTTP; cada cambio queda auditado.

Quién actúa: `actor` (persona) o `usuario_so` (comando en el servidor), como en `accounts.servicios`.
"""

from __future__ import annotations

import re

from accounts import roles
from accounts import servicios as cuentas
from accounts.acceso import SinPermiso, rol_de
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from projects.models import SISTEMA_MAX, Project, ProjectParameters
from projects.unidades import FUENTE_MAX, UNIDADES, mismo_factor

#: nombres que Windows reserva (con o sin extensión) y nombres terminados en punto
_NO_ES_CARPETA = re.compile(r"(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(\..*)?|.*\.", re.DOTALL)


def _unidad_declarada(unidad: str, fuente: str, *, obligatoria: bool) -> tuple[str, str]:
    """(clave, fuente) válidas, o las dos vacías si no es obligatoria y no viene ninguna."""
    fuente = fuente.strip()
    if not unidad and not fuente and not obligatoria:
        return "", ""
    errores = {}
    if unidad not in UNIDADES:
        errores["unidad_nubes"] = ["Elija la unidad de las nubes."]
    if not fuente or len(fuente) > FUENTE_MAX or "\x00" in fuente:
        errores["unidad_nubes_fuente"] = [
            f"Indique de dónde sale la unidad (hasta {FUENTE_MAX} caracteres)."
        ]
    if errores:
        raise ValidationError(errores)
    return unidad, fuente


@transaction.atomic
def crear(
    codigo: str, nombre: str, *, unidad: str = "", fuente: str = "", actor=None, usuario_so=None
) -> Project:
    """En SOFOS Viewer (ADR 0055) deja como ADMIN a quien lo crea y a los administradores generales, y exige la
    unidad de las nubes y su fuente; en la plataforma son opcionales, las dos o ninguna."""
    if settings.SOFOS_VIEWER and actor is not None and not cuentas.cuenta_aprobada(actor):
        raise SinPermiso("crear proyecto: cuenta sin aprobar")
    if "\x00" in nombre:
        raise ValidationError({"nombre": ["El nombre tiene caracteres no válidos."]})
    errores = {}
    try:
        unidad, fuente = _unidad_declarada(unidad, fuente, obligatoria=settings.SOFOS_VIEWER)
    except ValidationError as e:
        errores = e.error_dict
    project = Project(codigo=codigo, nombre=nombre.strip())
    if not errores:
        project.unidad_nubes, project.unidad_nubes_fuente = unidad, fuente
    try:
        project.full_clean()
    except ValidationError as e:
        errores = {**e.error_dict, **errores}
    if errores:
        raise ValidationError(errores)
    # la copia de originales guarda cada proyecto en una carpeta de Windows con su código (ADR 0055)
    if settings.SOFOS_VIEWER and _NO_ES_CARPETA.fullmatch(codigo):
        raise ValidationError(
            {"codigo": [ValidationError("Windows no admite ese código.", code="windows")]}
        )
    try:
        with transaction.atomic():
            project.save()
    except IntegrityError:  # otra petición creó el mismo código a la vez
        raise ValidationError(
            {"codigo": [ValidationError("Ya existe ese código.", code="unique")]}
        ) from None
    cuentas._auditar(
        "PROYECTO_CREADO", "Project", project.pk, actor, usuario_so, proyecto=project,
        despues={
            "codigo": project.codigo, "nombre": project.nombre,
            "unidad_nubes": project.unidad_nubes, "unidad_nubes_fuente": project.unidad_nubes_fuente,
        },
    )  # fmt: skip
    if settings.SOFOS_VIEWER:
        cuentas.asignar_admins_de_proyecto_nuevo(
            project, creador=actor, actor=actor, usuario_so=usuario_so
        )
    return project


def _abierto(project) -> Project:
    project = Project.objects.select_for_update().get(pk=project.pk)
    if project.estado != "ACTIVO":
        raise ValidationError("El proyecto está cerrado.")
    return project


MSJ_CON_NUBES = "Hay nubes vigentes o cargas de nube sin terminar: primero retire esas versiones y descarte esas cargas."


def bloqueo_de_unidad(project) -> bool:
    """¿Hay nubes vigentes o cargas de nube u octree vivas (incluye «Falló»)? Entonces nadie cambia la unidad."""
    return (
        project.archivos_visor.filter(
            tipo="NUBE", paquetes__estado__in=("PUBLICADO", "DAÑADO")
        ).exists()
        or project.cargas_visor.filter(
            tipo__in=("NUBE", "OCTREE"),
            estado__in=("SUBIENDO", "EN_COLA", "CONVIRTIENDO", "PUBLICANDO", "FALLO"),
        ).exists()
    )


def _exigir_la_de_las_nubes(project, unidad: str) -> None:
    """Al fijarla: ninguna versión de nube vigente (no solo la última) puede estar en otra unidad."""
    from visor.lecturas_viewer import nombre_unidad  # `visor` importa este módulo

    factor = UNIDADES[unidad][1]
    manifiestos = project.archivos_visor.filter(
        tipo="NUBE", paquetes__estado__in=("PUBLICADO", "DAÑADO")
    ).values_list("paquetes__manifiesto", flat=True)
    for manifiesto in manifiestos:
        declarada = manifiesto["origen"]["unidad_lineal"]
        if not mismo_factor(declarada["factor_a_m"], factor):
            raise ValidationError(
                f"Hay nubes publicadas en otra unidad ({nombre_unidad(declarada)}). "
                "Elija esa unidad o retire esas versiones."
            )


@transaction.atomic
def fijar_unidad(project, unidad: str, fuente: str, *, actor, motivo: str = "") -> Project:
    """Sin unidad la fija un administrador del proyecto, una vez; cambiarla, solo el administrador general, con
    motivo y sin nubes vigentes ni cargas vivas (ADR 0055)."""
    project = _abierto(project)
    general = cuentas.es_administrador_general(actor)
    antes = (project.unidad_nubes, project.unidad_nubes_fuente)
    motivo = motivo.strip()
    if not (
        general
        or (not antes[0] and roles.puede(rol_de(actor, project), "administracion.membresias"))
    ):
        raise SinPermiso("fijar la unidad del proyecto")
    unidad, fuente = _unidad_declarada(unidad, fuente, obligatoria=True)
    if not antes[0]:
        _exigir_la_de_las_nubes(project, unidad)
    if antes[0]:
        if bloqueo_de_unidad(project):
            raise ValidationError(MSJ_CON_NUBES)
        if not motivo or len(motivo) > FUENTE_MAX or "\x00" in motivo:
            raise ValidationError(
                {"motivo": [f"Escriba el motivo (hasta {FUENTE_MAX} caracteres)."]}
            )
    project.unidad_nubes, project.unidad_nubes_fuente = unidad, fuente
    project.save(update_fields=["unidad_nubes", "unidad_nubes_fuente"])
    cuentas._auditar(
        "PROYECTO_UNIDAD_FIJADA", "Project", project.pk, actor, None, proyecto=project,
        antes={"unidad_nubes": antes[0], "unidad_nubes_fuente": antes[1]},
        despues={"unidad_nubes": unidad, "unidad_nubes_fuente": fuente, "motivo": motivo},
    )  # fmt: skip
    return project


MSJ_CON_DECLARADOS = (
    "Hay archivos declarados en el sistema actual: primero corrija su declaración en Detalle, retire esas "
    "versiones o descarte esas cargas."
)


def bloqueo_de_sistema(project) -> bool:
    """¿Hay versiones sin retirar o cargas vivas declaradas en el sistema del proyecto? Entonces no se cambia."""
    # las dos condiciones van en un mismo `filter`: tienen que cumplirse sobre la misma versión
    return (
        project.archivos_visor.filter(
            paquetes__declaracion_sistema__en_sistema=True,
            paquetes__estado__in=("PUBLICADO", "DAÑADO"),
        ).exists()
        or project.cargas_visor.filter(
            en_sistema=True,
            estado__in=("SUBIENDO", "EN_COLA", "CONVIRTIENDO", "PUBLICANDO", "FALLO"),
        ).exists()
    )


@transaction.atomic
def fijar_sistema(project, nombre: str, fuente: str, *, actor, motivo: str = "") -> Project:
    """Nombre y fuente del sistema de coordenadas (ADR 0056). Lo fija un administrador del proyecto y no cambia
    mientras haya archivos declarados en él; corregir uno ya fijado exige motivo, que queda en la auditoría.
    No valida EPSG, datum ni zona (C-15 sigue abierta)."""
    project = _abierto(project)
    if not roles.puede(rol_de(actor, project), "administracion.membresias"):
        raise SinPermiso("fijar el sistema de coordenadas del proyecto")
    nombre, fuente, motivo = nombre.strip(), fuente.strip(), motivo.strip()
    errores = {}
    if not nombre or len(nombre) > SISTEMA_MAX or "\x00" in nombre:
        errores["sistema_nombre"] = [
            f"Indique el nombre del sistema (hasta {SISTEMA_MAX} caracteres)."
        ]
    if not fuente or len(fuente) > FUENTE_MAX or "\x00" in fuente:
        errores["sistema_fuente"] = [f"Indique de dónde sale (hasta {FUENTE_MAX} caracteres)."]
    if errores:
        raise ValidationError(errores)
    antes = (project.sistema_nombre, project.sistema_fuente)
    if antes == (nombre, fuente):
        return project
    if antes[0] and bloqueo_de_sistema(project):
        raise ValidationError(MSJ_CON_DECLARADOS)
    if antes[0] and (not motivo or len(motivo) > FUENTE_MAX or "\x00" in motivo):
        raise ValidationError(
            {"motivo": [f"Escriba el motivo (hasta {FUENTE_MAX} caracteres)."]}
        )
    project.sistema_nombre, project.sistema_fuente = nombre, fuente
    project.save(update_fields=["sistema_nombre", "sistema_fuente"])
    cuentas._auditar(
        "PROYECTO_SISTEMA_FIJADO", "Project", project.pk, actor, None, proyecto=project,
        antes={"sistema_nombre": antes[0], "sistema_fuente": antes[1]},
        despues={"sistema_nombre": nombre, "sistema_fuente": fuente}
        | ({"motivo": motivo} if antes[0] else {}),
    )  # fmt: skip
    return project


@transaction.atomic
def renombrar(project, nombre: str, *, actor) -> Project:
    """Solo cambia el nombre que se muestra: el código no cambia nunca."""
    project = _abierto(project)
    if not roles.puede(rol_de(actor, project), "administracion.membresias"):
        raise SinPermiso("renombrar proyecto")
    antes, project.nombre = project.nombre, nombre.strip()
    if "\x00" in project.nombre:
        raise ValidationError({"nombre": ["El nombre tiene caracteres no válidos."]})
    project.full_clean(validate_constraints=False)
    if project.nombre != antes:
        project.save(update_fields=["nombre"])
        cuentas._auditar(
            "PROYECTO_RENOMBRADO", "Project", project.pk, actor, None, proyecto=project,
            antes={"nombre": antes}, despues={"nombre": project.nombre},
        )  # fmt: skip
    return project


@transaction.atomic
def cerrar(project, *, actor=None, usuario_so=None) -> None:
    """Cierra el proyecto y anula sus invitaciones pendientes."""
    project = _abierto(project)
    cuentas.anular_invitaciones(project=project, actor=actor, usuario_so=usuario_so)
    project.estado = "CERRADO"
    project.save(update_fields=["estado"])
    cuentas._auditar(
        "PROYECTO_CERRADO", "Project", project.pk, actor, usuario_so, proyecto=project,
        antes={"estado": "ACTIVO"}, despues={"estado": "CERRADO"},
    )  # fmt: skip


@transaction.atomic
def cargar_parametros(project, datos, *, actor=None, usuario_so=None) -> ProjectParameters:
    """`datos` cumple `project-parameters-1`. No reemplaza un VIGENTE: esa regla no está definida."""
    project = _abierto(project)
    if not isinstance(datos, dict) or datos.get("proyecto") != project.codigo:
        otro = datos.get("proyecto") if isinstance(datos, dict) else None
        raise ValidationError(f"El archivo es de «{otro}», no de «{project.codigo}».")
    version, estado = datos.get("version"), datos.get("estado")
    if not isinstance(version, int) or estado not in ("BORRADOR", "VIGENTE"):
        raise ValidationError("datos: faltan `version` o `estado` válidos.")
    previos = ProjectParameters.objects.filter(project=project)
    if previos.filter(version=version).exists():
        raise ValidationError(f"La versión {version} ya existe.")
    if estado == "VIGENTE" and previos.filter(estado="VIGENTE").exists():
        raise ValidationError("Ya hay parámetros VIGENTE: no se reemplazan por este comando.")
    p = ProjectParameters.objects.create(
        project=project, version=version, estado=estado, datos=datos
    )
    cuentas._auditar(
        "PROYECTO_PARAMETROS_CARGADOS", "ProjectParameters", p.pk, actor, usuario_so,
        proyecto=project, despues={"version": version, "estado": estado},
    )  # fmt: skip
    return p
