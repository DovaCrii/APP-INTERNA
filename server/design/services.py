"""Servicios de diseño (sin HTTP). Cada uno audita y usa transaction.atomic().

Política (Opus, revisión del encargo 1; PERMISOS como datos):
- Crear EDITADO: MODELADOR, ESPECIALISTA, COORDINADOR, y solo si la línea es de la PLATAFORMA (C-7).
- Crear IMPORTADO: lo anterior más TOPOGRAFO.
- Aprobar/rechazar: REVISOR, COORDINADOR, DIRECCION, nunca el autor.
- Publicar: COORDINADOR, DIRECCION, REVISOR, o el autor si conserva membresía con rol de diseño.
Las transiciones usan UPDATE condicional (pk + versión + estado) y exigen exactamente 1 fila: no hay
actualizaciones perdidas aunque el motor de BD no serialice las transacciones.
La QA queda atada al modelo (route_sha256) y a la versión de parámetros vigente.
"""

from __future__ import annotations

from accounts import roles as matriz
from accounts.models import Membership
from core import audit
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from jej_kernel import canonico
from jej_kernel import changeset as kc
from projects.models import ProjectParameters

from design.models import ChangeSet, DesignVersion, Line, ToolElementRef

# Una sola matriz de roles: `accounts.roles.ACCIONES` (acciones `diseno.*`).
PERMISOS = {
    a: set(matriz.roles_con(f"diseno.{a}"))
    for a in ("crear_editado", "crear_importado", "revisar", "publicar")
}
ROLES_DISENO = PERMISOS["crear_editado"] | PERMISOS["crear_importado"]


class ErrorDeServicio(Exception):
    pass


class ConflictoVersion(ErrorDeServicio):
    pass


class AutoAprobacionProhibida(ErrorDeServicio):
    pass


class BaseDesactualizada(ErrorDeServicio):
    pass


class BaseInvalida(ErrorDeServicio):
    pass


class RolNoHabilitado(ErrorDeServicio):
    pass


class LineaNoEditable(ErrorDeServicio):
    pass


class EstadoInvalido(ErrorDeServicio):
    pass


class QaNoPublicable(ErrorDeServicio):
    pass


class QaObsoleta(ErrorDeServicio):
    pass


def _rol(user, project):
    m = Membership.objects.filter(user=user, project=project).first()
    return m.rol if m else None


def _exigir_rol(user, project, roles, accion):
    if _rol(user, project) not in roles:
        raise RolNoHabilitado(f"{user} no puede {accion} en {project}")


def _verificar_version(cs, version_esperada):
    if cs.version != version_esperada:
        raise ConflictoVersion(f"versión esperada {version_esperada}, actual {cs.version}")


def _estado(cs, esperado):
    if cs.estado != esperado:
        raise EstadoInvalido(f"estado {cs.estado}, se esperaba {esperado}")


def _transicionar(cs, version_esperada, estado_esperado, estado_nuevo):
    """UPDATE condicional: solo cambia si pk, versión y estado siguen siendo los esperados."""
    filas = ChangeSet.objects.filter(
        pk=cs.pk, version=version_esperada, estado=estado_esperado
    ).update(estado=estado_nuevo, version=F("version") + 1, actualizado_en=timezone.now())
    if filas != 1:
        raise ConflictoVersion("el ChangeSet cambió mientras se procesaba")
    cs.refresh_from_db()
    return cs


def _qa_vigente(cs):
    """La QA debe existir, ser publicable, corresponder al modelo actual y a los parámetros vigentes."""
    inf = cs.qa_informe
    if not inf or not inf["publicable"]:
        raise QaNoPublicable("QA ausente o con fallas")
    if inf["route_sha256"] != cs.route_sha256:
        raise QaObsoleta("la QA no corresponde al modelo actual del ChangeSet")
    vigente = ProjectParameters.objects.filter(project=cs.line.project, estado="VIGENTE").first()
    if vigente is None or vigente.version != inf["parametros_ref"]["version"]:
        raise QaObsoleta("cambiaron los parámetros de proyecto vigentes: se requiere una QA nueva")


@transaction.atomic
def crear_linea(project, codigo: str, dueno: str, *, usuario_so: str) -> Line:
    """Alta de línea desde el servidor, auditada."""
    linea = Line(project=project, codigo=codigo, dueno=dueno)
    linea.full_clean()
    linea.save()
    audit.registrar(
        "LINEA_CREADA", "Line", linea.pk, origen="SISTEMA", proyecto=project,
        despues={"codigo": codigo, "dueno": dueno, "usuario_so": usuario_so},
    )  # fmt: skip
    return linea


@transaction.atomic
def crear_changeset(line, autor, tipo, operaciones, base_version=None, refs=None):
    kc.validar_operaciones(operaciones)
    es_import = any(o["op"] == "REEMPLAZAR_MODELO" for o in operaciones)
    if (tipo == "IMPORTADO") != es_import:
        raise kc.ChangeSetInvalido("tipo IMPORTADO <=> una operación REEMPLAZAR_MODELO")
    clave = "crear_importado" if tipo == "IMPORTADO" else "crear_editado"
    _exigir_rol(autor, line.project, PERMISOS[clave], "crear ChangeSet")
    if tipo == "EDITADO" and line.dueno != "PLATAFORMA":
        raise LineaNoEditable(f"la línea {line} pertenece a {line.dueno}: solo se importa")
    if base_version is not None and base_version.line_id != line.pk:
        raise BaseInvalida("la versión base pertenece a otra línea")
    base_route = base_version.route_model if base_version else None
    nuevo = kc.aplicar(base_route, operaciones)
    # Contador por línea bajo bloqueo: el cid no colisiona ni se reutiliza aunque se borren ChangeSets.
    ln = Line.objects.select_for_update().get(pk=line.pk)
    ln.contador_cs += 1
    ln.save(update_fields=["contador_cs"])
    cs = ChangeSet.objects.create(
        cid=f"CS-{line.project.codigo}-{line.codigo}-{ln.contador_cs:04d}",
        line=line,
        base_version=base_version,
        tipo=tipo,
        autor=autor,
        operaciones=operaciones,
        route_model_resultante=nuevo,
        route_sha256=canonico.sha256_route(nuevo),
        canonico_version=canonico.CANONICO_VERSION,
    )
    for r in refs or []:
        ToolElementRef.objects.create(
            import_changeset=cs, jej_id=r["jej_id"], tipo=r["tipo"], valor=r["valor"]
        )
    audit.registrar(
        "CHANGESET_CREADO",
        "ChangeSet",
        cs.cid,
        actor=autor,
        proyecto=line.project,
        despues={"tipo": tipo, "route_sha256": cs.route_sha256},
    )
    return cs


@transaction.atomic
def enviar_a_revision(cs, version_esperada):
    from jej_worker.tasks import qa_changeset

    cs.refresh_from_db()
    _verificar_version(cs, version_esperada)
    _estado(cs, "BORRADOR")
    _transicionar(cs, version_esperada, "BORRADOR", "EN_REVISION")
    audit.registrar(
        "CHANGESET_A_REVISION", "ChangeSet", cs.cid, actor=cs.autor, proyecto=cs.line.project
    )
    pk = cs.pk
    transaction.on_commit(lambda: qa_changeset.enqueue(pk))
    cs.refresh_from_db()
    return cs


@transaction.atomic
def aprobar(cs, revisor, version_esperada):
    cs.refresh_from_db()
    _verificar_version(cs, version_esperada)
    _estado(cs, "EN_REVISION")
    _exigir_rol(revisor, cs.line.project, PERMISOS["revisar"], "revisar")
    if matriz.mismo_actor(revisor.pk, cs.autor_id):
        raise AutoAprobacionProhibida("el revisor no puede ser el autor")
    _qa_vigente(cs)
    _transicionar(cs, version_esperada, "EN_REVISION", "APROBADO")
    audit.registrar(
        "CHANGESET_APROBADO", "ChangeSet", cs.cid, actor=revisor, proyecto=cs.line.project
    )
    return cs


@transaction.atomic
def rechazar(cs, revisor, motivo, version_esperada):
    cs.refresh_from_db()
    _verificar_version(cs, version_esperada)
    _estado(cs, "EN_REVISION")
    _exigir_rol(revisor, cs.line.project, PERMISOS["revisar"], "revisar")
    _transicionar(cs, version_esperada, "EN_REVISION", "RECHAZADO")
    audit.registrar(
        "CHANGESET_RECHAZADO",
        "ChangeSet",
        cs.cid,
        actor=revisor,
        proyecto=cs.line.project,
        despues={"motivo": motivo},
    )
    return cs


def _bloquear_linea(line_id):
    """Serializa las publicaciones de una línea (SELECT ... FOR UPDATE). En SQLite no hace nada
    (el bloqueo de escritura de la BD ya serializa); en PostgreSQL evita el IntegrityError (S1b)."""
    Line.objects.select_for_update().get(pk=line_id)


@transaction.atomic
def publicar(cs, usuario, version_esperada):
    cs.refresh_from_db()
    _verificar_version(cs, version_esperada)
    _estado(cs, "APROBADO")
    if usuario.pk == cs.autor_id:
        _exigir_rol(usuario, cs.line.project, ROLES_DISENO, "publicar su ChangeSet")
    else:
        _exigir_rol(usuario, cs.line.project, PERMISOS["publicar"], "publicar")
    _qa_vigente(cs)
    _bloquear_linea(cs.line_id)
    vigente = DesignVersion.objects.filter(line=cs.line, estado="VIGENTE").first()
    if cs.base_version_id != (vigente.pk if vigente else None):
        raise BaseDesactualizada("la base ya no es la versión vigente (sin rebase en el encargo 1)")
    _transicionar(cs, version_esperada, "APROBADO", "PUBLICADO")
    ultimo = DesignVersion.objects.filter(line=cs.line).order_by("-numero").first()
    try:
        # Savepoint propio: un IntegrityError residual no deja rota la transacción envolvente.
        with transaction.atomic():
            if vigente:
                vigente.estado = "OBSOLETA"
                vigente.save(update_fields=["estado"])
            dv = DesignVersion.objects.create(
                line=cs.line,
                numero=(ultimo.numero + 1) if ultimo else 1,
                estado="VIGENTE",
                route_model=cs.route_model_resultante,
                route_sha256=cs.route_sha256,
                canonico_version=cs.canonico_version,
                changeset=cs,
                publicada_por=usuario,
            )
    except IntegrityError as e:
        raise BaseDesactualizada("otra publicación simultánea ganó sobre la misma línea") from e
    audit.registrar(
        "DESIGNVERSION_PUBLICADA",
        "DesignVersion",
        f"{cs.line.codigo}-v{dv.numero}",
        actor=usuario,
        proyecto=cs.line.project,
        despues={"cs": cs.cid, "sha": dv.route_sha256},
    )
    return dv
