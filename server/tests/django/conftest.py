import pytest
from accounts.models import Membership, User
from design.models import Line
from projects.models import GeoReference, Project, ProjectParameters

from tests.kernel import helpers as h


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
