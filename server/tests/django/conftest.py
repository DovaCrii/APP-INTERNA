import pytest
from accounts.models import Membership, User
from design.models import Line
from projects.models import GeoReference, Project, ProjectParameters

from tests.kernel import helpers as h


@pytest.fixture(autouse=True)
def _on_commit_inmediato(request, monkeypatch):
    """Dentro del test (transacción envolvente) on_commit nunca dispara: se ejecuta de inmediato.

    Las pruebas marcadas `on_commit_real` conservan el comportamiento real de Django.
    """
    if request.node.get_closest_marker("on_commit_real"):
        return
    from django.db import transaction

    monkeypatch.setattr(transaction, "on_commit", lambda func, using=None, robust=False: func())


@pytest.fixture
def proyecto(db):
    p = Project.objects.create(codigo="FX-PROY", nombre="Proyecto fixture")
    GeoReference.objects.create(project=p, gid="FX-GEO-1", datos=h.cargar("georef_fx.json"))
    ProjectParameters.objects.create(
        project=p, version=1, estado="VIGENTE", datos=h.cargar("parametros_fx.json")
    )
    return p


def _usuario(nombre, proyecto, rol):
    u = User.objects.create_user(nombre, password="x")
    if rol:
        Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


@pytest.fixture
def autor(proyecto):
    return _usuario("autor", proyecto, "MODELADOR")


@pytest.fixture
def revisor(proyecto):
    return _usuario("revisor", proyecto, "REVISOR")


@pytest.fixture
def coordinador(proyecto):
    return _usuario("coord", proyecto, "COORDINADOR")


@pytest.fixture
def externo(proyecto):
    return _usuario("externo", proyecto, None)


@pytest.fixture
def linea(proyecto):
    return Line.objects.create(project=proyecto, codigo="FX-L1", dueno="PLATAFORMA")


def op_importar(route=None):
    return [
        {
            "op": "REEMPLAZAR_MODELO",
            "route_model": route or h.route_v1(),
            "import_ref": "fixture:v1",
        }
    ]


@pytest.fixture
def dv1(linea, autor, revisor):
    """Versión de diseño VIGENTE v1 de la línea fixture (importada, aprobada y publicada)."""
    from design import services as svc

    cs = svc.crear_changeset(linea, autor, "IMPORTADO", op_importar())
    cs = svc.enviar_a_revision(cs, 1)
    cs = svc.aprobar(cs, revisor, cs.version)
    return svc.publicar(cs, revisor, cs.version)
