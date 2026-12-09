"""Servicios de diseño (sin HTTP). Cada uno audita y usa transaction.atomic().

Roles que pueden aprobar/rechazar/publicar: COORDINADOR, REVISOR, DIRECCION (ficha §7).
Desviación menor de la ficha: publicar también lo puede hacer el autor del ChangeSet aprobado
(la política de roles más allá de «revisor ≠ autor» es una decisión abierta, §9.9).
"""

from __future__ import annotations

from accounts.models import Membership
from core import audit
from django.db import transaction
from jej_kernel import canonico
from jej_kernel import changeset as kc

from design.models import ChangeSet, DesignVersion, ToolElementRef

ROLES_REVISION = {"COORDINADOR", "REVISOR", "DIRECCION"}


class ErrorDeServicio(Exception):
    pass


class ConflictoVersion(ErrorDeServicio):
    pass


class AutoAprobacionProhibida(ErrorDeServicio):
    pass


class BaseDesactualizada(ErrorDeServicio):
    pass


class RolNoHabilitado(ErrorDeServicio):
    pass


class EstadoInvalido(ErrorDeServicio):
    pass


class QaNoPublicable(ErrorDeServicio):
    pass


def _rol(user, project):
    m = Membership.objects.filter(user=user, project=project).first()
    return m.rol if m else None


def _exigir_revisor(user, cs):
    if _rol(user, cs.line.project) not in ROLES_REVISION:
        raise RolNoHabilitado(f"{user} no puede revisar en {cs.line.project}")


def _verificar_version(cs, version_esperada):
    if cs.version != version_esperada:
        raise ConflictoVersion(f"versión esperada {version_esperada}, actual {cs.version}")


def _estado(cs, esperado):
    if cs.estado != esperado:
        raise EstadoInvalido(f"estado {cs.estado}, se esperaba {esperado}")


@transaction.atomic
def crear_changeset(line, autor, tipo, operaciones, base_version=None, refs=None):
    kc.validar_operaciones(operaciones)
    es_import = any(o["op"] == "REEMPLAZAR_MODELO" for o in operaciones)
    if (tipo == "IMPORTADO") != es_import:
        raise kc.ChangeSetInvalido("tipo IMPORTADO <=> una operación REEMPLAZAR_MODELO")
    base_route = base_version.route_model if base_version else None
    nuevo = kc.aplicar(base_route, operaciones)
    n = ChangeSet.objects.filter(line=line).count() + 1
    cs = ChangeSet.objects.create(
        cid=f"CS-{line.project.codigo}-{line.codigo}-{n:04d}",
        line=line,
        base_version=base_version,
        tipo=tipo,
        autor=autor,
        operaciones=operaciones,
        route_model_resultante=nuevo,
        route_sha256=canonico.sha256_route(nuevo),
    )
    for r in refs or []:
        ToolElementRef.objects.create(
            import_changeset=cs, jej_id=r["jej_id"], tipo=r["tipo"], valor=r["valor"]
        )
    audit.registrar(
        "CHANGESET_CREADO", "ChangeSet", cs.cid, actor=autor, proyecto=line.project,
        despues={"tipo": tipo, "route_sha256": cs.route_sha256},
    )  # fmt: skip
    return cs


@transaction.atomic
def enviar_a_revision(cs, version_esperada):
    from jej_worker.tasks import qa_changeset

    _verificar_version(cs, version_esperada)
    _estado(cs, "BORRADOR")
    cs.estado = "EN_REVISION"
    cs.version += 1
    cs.save(update_fields=["estado", "version", "actualizado_en"])
    audit.registrar(
        "CHANGESET_A_REVISION", "ChangeSet", cs.cid, actor=cs.autor, proyecto=cs.line.project
    )
    qa_changeset.enqueue(cs.pk)
    cs.refresh_from_db()
    return cs


@transaction.atomic
def aprobar(cs, revisor, version_esperada):
    cs.refresh_from_db()
    _verificar_version(cs, version_esperada)
    _estado(cs, "EN_REVISION")
    _exigir_revisor(revisor, cs)
    if revisor.pk == cs.autor_id:
        raise AutoAprobacionProhibida("el revisor no puede ser el autor")
    if not cs.qa_informe or not cs.qa_informe["publicable"]:
        raise QaNoPublicable("QA ausente o con fallas")
    cs.estado = "APROBADO"
    cs.version += 1
    cs.save(update_fields=["estado", "version", "actualizado_en"])
    audit.registrar(
        "CHANGESET_APROBADO", "ChangeSet", cs.cid, actor=revisor, proyecto=cs.line.project
    )
    return cs


@transaction.atomic
def rechazar(cs, revisor, motivo, version_esperada):
    cs.refresh_from_db()
    _verificar_version(cs, version_esperada)
    _estado(cs, "EN_REVISION")
    _exigir_revisor(revisor, cs)
    cs.estado = "RECHAZADO"
    cs.version += 1
    cs.save(update_fields=["estado", "version", "actualizado_en"])
    audit.registrar(
        "CHANGESET_RECHAZADO", "ChangeSet", cs.cid, actor=revisor, proyecto=cs.line.project,
        despues={"motivo": motivo},
    )  # fmt: skip
    return cs


@transaction.atomic
def publicar(cs, usuario, version_esperada):
    cs.refresh_from_db()
    _verificar_version(cs, version_esperada)
    _estado(cs, "APROBADO")
    if usuario.pk != cs.autor_id:
        _exigir_revisor(usuario, cs)
    vigente = DesignVersion.objects.filter(line=cs.line, estado="VIGENTE").first()
    if cs.base_version_id != (vigente.pk if vigente else None):
        raise BaseDesactualizada("la base ya no es la versión vigente (sin rebase en el encargo 1)")
    ultimo = DesignVersion.objects.filter(line=cs.line).order_by("-numero").first()
    if vigente:
        vigente.estado = "OBSOLETA"
        vigente.save(update_fields=["estado"])
    dv = DesignVersion.objects.create(
        line=cs.line,
        numero=(ultimo.numero + 1) if ultimo else 1,
        estado="VIGENTE",
        route_model=cs.route_model_resultante,
        route_sha256=cs.route_sha256,
        changeset=cs,
        publicada_por=usuario,
    )
    cs.estado = "PUBLICADO"
    cs.version += 1
    cs.save(update_fields=["estado", "version", "actualizado_en"])
    audit.registrar(
        "DESIGNVERSION_PUBLICADA", "DesignVersion", f"{cs.line.codigo}-v{dv.numero}",
        actor=usuario, proyecto=cs.line.project, despues={"cs": cs.cid, "sha": dv.route_sha256},
    )  # fmt: skip
    return dv
