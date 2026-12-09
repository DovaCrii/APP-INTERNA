import pytest
from core.models import AuditEvent
from design import services as svc
from design.models import ChangeSet, DesignVersion, ToolElementRef
from django.db import IntegrityError, transaction
from jej_kernel import changeset as kc

from tests.kernel import helpers as h

from .conftest import op_importar


def _cs_importado(linea, autor, route=None, refs=None):
    return svc.crear_changeset(linea, autor, "IMPORTADO", op_importar(route), refs=refs)


@pytest.mark.django_db
def test_crear_importado_calcula_sha_y_audita(linea, autor):
    cs = _cs_importado(
        linea, autor, refs=[{"jej_id": "FX-L1-V1", "tipo": "HANDLE_DWG", "valor": "2A"}]
    )
    assert cs.estado == "BORRADOR" and cs.version == 1 and cs.tipo == "IMPORTADO"
    assert len(cs.route_sha256) == 64
    assert ToolElementRef.objects.filter(import_changeset=cs).count() == 1
    assert AuditEvent.objects.filter(accion="CHANGESET_CREADO", objeto_id=cs.cid).count() == 1


@pytest.mark.django_db
def test_tipo_debe_coincidir_con_operaciones(linea, autor):
    with pytest.raises(kc.ChangeSetInvalido):
        svc.crear_changeset(linea, autor, "EDITADO", op_importar())
    with pytest.raises(kc.ChangeSetInvalido):
        svc.crear_changeset(
            linea,
            autor,
            "IMPORTADO",
            [{"op": "FIJAR_EL_NODO", "nodo_id": "FX-L1-N02", "el_m": 99.9}],
        )


@pytest.mark.django_db
def test_enviar_a_revision_ejecuta_qa_y_409_logico(linea, autor):
    cs = _cs_importado(linea, autor)
    with pytest.raises(svc.ConflictoVersion):
        svc.enviar_a_revision(cs, version_esperada=99)
    cs = svc.enviar_a_revision(cs, version_esperada=1)
    assert cs.estado == "EN_REVISION" and cs.version == 2
    assert cs.qa_informe is not None and cs.qa_informe["publicable"] is True  # ImmediateBackend
    assert cs.qa_informe["resumen"]["ok"] == 44
    assert AuditEvent.objects.filter(accion="QA_EJECUTADO").count() == 1


@pytest.mark.django_db
def test_auto_aprobacion_prohibida_y_rol_requerido(linea, autor, revisor, externo, coordinador):
    cs = svc.enviar_a_revision(_cs_importado(linea, autor), 1)
    with pytest.raises(svc.RolNoHabilitado):
        svc.aprobar(cs, externo, cs.version)
    with pytest.raises(svc.RolNoHabilitado):
        svc.aprobar(cs, autor, cs.version)  # el autor (MODELADOR) tampoco tiene rol de revisión
    # autor con rol de coordinador: sigue prohibido aprobar lo propio
    from accounts.models import Membership

    Membership.objects.filter(user=autor).update(rol="COORDINADOR")
    with pytest.raises(svc.AutoAprobacionProhibida):
        svc.aprobar(cs, autor, cs.version)
    cs = svc.aprobar(cs, revisor, cs.version)
    assert cs.estado == "APROBADO"


@pytest.mark.django_db
def test_qa_con_fallas_bloquea_aprobacion(linea, autor, revisor):
    malo = h.aplicar_mods(
        h.route_v1(),
        [{"op": "set", "coleccion": "nodos", "id": "FX-L1-N08", "campo": "el_m", "valor": 99.52}],
    )
    cs = svc.enviar_a_revision(_cs_importado(linea, autor, route=malo), 1)
    assert cs.qa_informe["publicable"] is False
    with pytest.raises(svc.QaNoPublicable):
        svc.aprobar(cs, revisor, cs.version)


@pytest.mark.django_db
def test_sin_parametros_vigentes_no_hay_qa(linea, autor, revisor, proyecto):
    from projects.models import ProjectParameters

    ProjectParameters.objects.filter(project=proyecto).delete()
    cs = svc.enviar_a_revision(_cs_importado(linea, autor), 1)
    assert cs.qa_informe is None
    assert AuditEvent.objects.filter(accion="QA_SIN_PARAMETROS").count() == 1
    with pytest.raises(svc.QaNoPublicable):
        svc.aprobar(cs, revisor, cs.version)


@pytest.mark.django_db
def test_rechazar(linea, autor, revisor):
    cs = svc.enviar_a_revision(_cs_importado(linea, autor), 1)
    cs = svc.rechazar(cs, revisor, "falta documentación", cs.version)
    assert cs.estado == "RECHAZADO"
    with pytest.raises(svc.EstadoInvalido):
        svc.aprobar(cs, revisor, cs.version)


@pytest.mark.django_db
def test_publicar_crea_version_y_obsoleta_la_anterior(linea, autor, revisor):
    cs1 = svc.enviar_a_revision(_cs_importado(linea, autor), 1)
    cs1 = svc.aprobar(cs1, revisor, cs1.version)
    dv1 = svc.publicar(cs1, revisor, cs1.version)
    assert (dv1.numero, dv1.estado) == (1, "VIGENTE")
    assert dv1.route_sha256 == cs1.route_sha256
    # v2 editado sobre v1
    ops = [{"op": "FIJAR_EL_NODO", "nodo_id": "FX-L1-N05", "el_m": 99.65}]
    cs2 = svc.crear_changeset(linea, autor, "EDITADO", ops, base_version=dv1)
    cs2 = svc.enviar_a_revision(cs2, 1)
    cs2 = svc.aprobar(cs2, revisor, cs2.version)
    dv2 = svc.publicar(cs2, autor, cs2.version)  # el autor puede publicar lo aprobado
    dv1.refresh_from_db()
    assert (dv1.estado, dv2.numero, dv2.estado) == ("OBSOLETA", 2, "VIGENTE")
    assert DesignVersion.objects.filter(line=linea, estado="VIGENTE").count() == 1
    assert ChangeSet.objects.get(pk=cs2.pk).estado == "PUBLICADO"


@pytest.mark.django_db
def test_base_desactualizada(linea, autor, revisor):
    cs1 = svc.enviar_a_revision(_cs_importado(linea, autor), 1)
    cs1 = svc.aprobar(cs1, revisor, cs1.version)
    dv1 = svc.publicar(cs1, revisor, cs1.version)
    ops = [{"op": "FIJAR_EL_NODO", "nodo_id": "FX-L1-N05", "el_m": 99.65}]
    a = svc.crear_changeset(linea, autor, "EDITADO", ops, base_version=dv1)
    b = svc.crear_changeset(linea, autor, "EDITADO", ops, base_version=dv1)
    for cs in (a, b):
        cs = svc.enviar_a_revision(cs, 1)
        svc.aprobar(cs, revisor, cs.version)
    a = ChangeSet.objects.get(pk=a.pk)
    b = ChangeSet.objects.get(pk=b.pk)
    svc.publicar(a, revisor, a.version)
    with pytest.raises(svc.BaseDesactualizada):
        svc.publicar(b, revisor, b.version)


@pytest.mark.django_db
def test_doble_vigente_por_linea_falla(linea, autor, revisor):
    cs = svc.enviar_a_revision(_cs_importado(linea, autor), 1)
    cs = svc.aprobar(cs, revisor, cs.version)
    dv = svc.publicar(cs, revisor, cs.version)
    cs_b = _cs_importado(linea, autor)
    with pytest.raises(IntegrityError), transaction.atomic():
        DesignVersion.objects.create(
            line=linea,
            numero=2,
            estado="VIGENTE",
            route_model=dv.route_model,
            route_sha256=dv.route_sha256,
            changeset=cs_b,
            publicada_por=autor,
        )


@pytest.mark.django_db
def test_json_invalido_en_changeset_se_rechaza(linea, autor):
    from django.core.exceptions import ValidationError

    cs = _cs_importado(linea, autor)
    cs.qa_informe = {"basura": True}
    with pytest.raises(ValidationError):
        cs.save()
    cs.refresh_from_db()
    cs.operaciones = [{"op": "MOVER_NODO"}]
    with pytest.raises(ValidationError):
        cs.save()


@pytest.mark.django_db
def test_auditoria_cubre_el_ciclo_completo(linea, autor, revisor):
    cs = svc.enviar_a_revision(_cs_importado(linea, autor), 1)
    cs = svc.aprobar(cs, revisor, cs.version)
    svc.publicar(cs, revisor, cs.version)
    acciones = set(AuditEvent.objects.values_list("accion", flat=True))
    assert {
        "CHANGESET_CREADO",
        "CHANGESET_A_REVISION",
        "QA_EJECUTADO",
        "CHANGESET_APROBADO",
        "DESIGNVERSION_PUBLICADA",
    } <= acciones
