import pytest
from accounts.models import Membership
from core.models import AuditEvent, AuditoriaInmutable, SourceFile
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from projects.models import GeoReference, Project, ProjectParameters

from tests.kernel import helpers as h


@pytest.mark.django_db
def test_auditevent_no_se_puede_editar_ni_borrar():
    e = AuditEvent.objects.create(origen="SISTEMA", accion="X", objeto_tipo="T", objeto_id="1")
    e.accion = "Y"
    with pytest.raises(AuditoriaInmutable):
        e.save()
    with pytest.raises(AuditoriaInmutable):
        e.delete()
    with pytest.raises(AuditoriaInmutable):
        AuditEvent.objects.filter(pk=e.pk).update(accion="Z")
    with pytest.raises(AuditoriaInmutable):
        AuditEvent.objects.all().delete()
    assert AuditEvent.objects.get(pk=e.pk).accion == "X"


@pytest.mark.django_db
def test_sourcefile_inmutable(externo):
    f = SourceFile.objects.create(
        sha256="a" * 64,
        tamano_bytes=10,
        tipo_verificado="dxf",
        nombre_original="x.dxf",
        ruta_relativa="fuentes/" + "a" * 64,
        subido_por=externo,
    )
    f.tamano_bytes = 11
    with pytest.raises(AuditoriaInmutable):
        f.save()
    with pytest.raises(AuditoriaInmutable):
        f.delete()


@pytest.mark.django_db
def test_membresia_unica(proyecto, autor):
    with pytest.raises(IntegrityError), transaction.atomic():
        Membership.objects.create(user=autor, project=proyecto, rol="REVISOR")


@pytest.mark.django_db
def test_georeference_invalida_se_rechaza(proyecto):
    datos = h.cargar("georef_fx.json")
    datos["factor_escala"] = 5.0  # fuera de (0.9, 1.1)
    with pytest.raises(ValidationError):
        GeoReference.objects.create(project=proyecto, gid="FX-GEO-2", datos=datos)
    datos = h.cargar("georef_fx.json")
    with pytest.raises(ValidationError):  # gid distinto de datos.id
        GeoReference.objects.create(project=proyecto, gid="OTRO", datos=datos)


@pytest.mark.django_db
def test_parametros_un_solo_vigente_por_proyecto(proyecto):
    datos = h.cargar("parametros_fx.json")
    datos["version"] = 2
    with pytest.raises(IntegrityError), transaction.atomic():
        ProjectParameters.objects.create(project=proyecto, version=2, estado="VIGENTE", datos=datos)
    datos["estado"] = "BORRADOR"
    ProjectParameters.objects.create(project=proyecto, version=2, estado="BORRADOR", datos=datos)


@pytest.mark.django_db
def test_parametros_inconsistentes_o_json_invalido(proyecto):
    datos = h.cargar("parametros_fx.json")
    datos["version"] = 3
    datos["estado"] = "BORRADOR"
    datos["parametros"]["pend_min_pct"]["valor"] = 0.0  # min > max (-0.3)
    with pytest.raises(ValidationError):
        ProjectParameters.objects.create(
            project=proyecto, version=3, estado="BORRADOR", datos=datos
        )
    datos = h.cargar("parametros_fx.json")
    datos["version"] = 4
    datos["estado"] = "BORRADOR"
    del datos["parametros"]["vano_max_m"]
    with pytest.raises(ValidationError):
        ProjectParameters.objects.create(
            project=proyecto, version=4, estado="BORRADOR", datos=datos
        )


@pytest.mark.django_db
def test_codigo_de_proyecto_con_formato():
    p = Project(codigo="minusculas malas", nombre="x")
    with pytest.raises(ValidationError):
        p.full_clean()
