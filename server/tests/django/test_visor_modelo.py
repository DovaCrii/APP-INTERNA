"""Archivos 3D: modelos, carpetas y permisos (encargo 42, T5). Solo datos sintéticos."""

from __future__ import annotations

import pytest
from accounts import roles
from accounts.models import Membership, User
from core.models import AuditEvent
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from jej_kernel import contratos
from projects.models import Project
from visor import servicios
from visor.models import NIVELES_MAX, ArchivoVisor, Carpeta, ErrorInmutable, PaqueteVisor

VEN = {
    "ADMIN", "DIRECCION", "COORDINADOR", "ESPECIALISTA", "MODELADOR", "TOPOGRAFO", "REVISOR",
}  # fmt: skip
PUBLICAN = {"COORDINADOR", "DIRECCION", "TOPOGRAFO"}


def _manifiesto(nombre: str) -> dict:
    return contratos.cargar_json(contratos.DIR_FIXTURES / "visor_paquete" / f"{nombre}.json")


def _persona(nombre: str, project, rol: str | None) -> User:
    u = User.objects.create_user(nombre, password=None)
    if rol:
        Membership.objects.create(user=u, project=project, rol=rol)
    return u


@pytest.fixture
def uno(db):
    return Project.objects.create(codigo="FX-V1", nombre="Proyecto FIXTURE uno")


@pytest.fixture
def otro(db):
    return Project.objects.create(codigo="FX-V2", nombre="Proyecto FIXTURE dos")


@pytest.fixture
def topografo(uno):
    return _persona("fx-topo", uno, "TOPOGRAFO")


@pytest.mark.parametrize("rol", [*roles.ROLES, None], ids=str)
def test_ver_es_igual_que_topografia_y_publicar_igual_que_subir(rol, uno):
    assert roles.puede(rol, "visor.ver") == (rol in VEN)
    assert roles.puede(rol, "topo.subir") == (rol in PUBLICAN)
    persona = _persona("fx-p", uno, rol)
    if rol in PUBLICAN:
        assert servicios.crear_carpeta(uno, persona, "Nubes").pk
    else:
        with pytest.raises(PermissionDenied):
            servicios.crear_carpeta(uno, persona, "Nubes")
        assert not Carpeta.objects.exists() and not AuditEvent.objects.exists()


def test_la_matriz_de_ver_es_la_de_topo_ver():
    assert roles.roles_con("visor.ver") == roles.roles_con("topo.ver")


def test_ruta_crea_solo_lo_que_falta_y_audita(uno, topografo):
    patio, creadas = servicios.crear_ruta(uno, topografo, "02 Nubes/Patio")
    assert creadas == 2 and patio.nivel() == 2
    assert servicios.crear_ruta(uno, topografo, "02 nubes/PATIO") == (patio, 0)
    assert servicios.buscar_carpeta(uno, "/02 Nubes/Patio/") == patio
    assert AuditEvent.objects.filter(accion="CARPETA_CREADA", proyecto=uno).count() == 2


@pytest.mark.parametrize("superior", [False, True], ids=["raiz", "nivel2"])
def test_nombre_unico_por_nivel_sin_mayusculas(superior, uno, topografo):
    base = servicios.crear_carpeta(uno, topografo, "Base") if superior else None
    servicios.crear_carpeta(uno, topografo, "Ñandú", base)
    with pytest.raises(servicios.ErrorVisor):
        servicios.crear_carpeta(uno, topografo, "ÑANDÚ", base)
    # la base de datos también lo impide, sin pasar por el servicio
    with pytest.raises(IntegrityError), transaction.atomic():
        Carpeta.objects.create(project=uno, superior=base, nombre="ñandú")
    # el mismo nombre en otro nivel sí se puede
    servicios.crear_carpeta(uno, topografo, "Ñandú", servicios.buscar_hija(uno, base, "Ñandú"))


@pytest.mark.parametrize("nombre", ["", " x", "a/b", "a\\b", "..", "a\tb", "x" * 101])
def test_nombre_no_valido(nombre, uno, topografo):
    with pytest.raises(servicios.ErrorVisor):
        servicios.crear_carpeta(uno, topografo, nombre)
    assert not Carpeta.objects.exists()


def test_maximo_de_niveles_y_ruta_todo_o_nada(uno, topografo):
    ruta = "/".join(f"n{i}" for i in range(1, NIVELES_MAX + 2))
    with pytest.raises(servicios.ErrorVisor):
        servicios.crear_ruta(uno, topografo, ruta)
    assert not Carpeta.objects.exists() and not AuditEvent.objects.exists()
    hoja, _ = servicios.crear_ruta(uno, topografo, ruta.rsplit("/", 1)[0])
    assert hoja.nivel() == NIVELES_MAX


def test_la_superior_y_el_proyecto_no_cambian(uno, otro, topografo):
    a = servicios.crear_carpeta(uno, topografo, "A")
    b = servicios.crear_carpeta(uno, topografo, "B", a)
    a.superior = b  # un ciclo
    with pytest.raises(ErrorInmutable):
        a.save()
    b.refresh_from_db()
    b.project = otro
    with pytest.raises(ErrorInmutable):
        b.save()


def test_no_se_combinan_proyectos(uno, otro, topografo):
    carpeta = servicios.crear_carpeta(uno, topografo, "A")
    with pytest.raises(ValidationError):
        Carpeta.objects.create(project=otro, superior=carpeta, nombre="B")
    with pytest.raises(ValidationError):
        ArchivoVisor.objects.create(project=otro, carpeta=carpeta, nombre="Patio", tipo="NUBE")
    assert not ArchivoVisor.objects.exists()
    with pytest.raises(PermissionDenied):
        servicios.crear_carpeta(otro, topografo, "C")


def test_archivo_unico_en_su_carpeta(uno, topografo):
    carpeta = servicios.crear_carpeta(uno, topografo, "A")
    ArchivoVisor.objects.create(project=uno, carpeta=carpeta, nombre="Patio", tipo="NUBE")
    with pytest.raises(IntegrityError), transaction.atomic():
        ArchivoVisor.objects.create(project=uno, carpeta=carpeta, nombre="PATIO", tipo="IFC")


@pytest.fixture
def paquete(uno, topografo):
    carpeta = servicios.crear_carpeta(uno, topografo, "A")
    archivo = ArchivoVisor.objects.create(project=uno, carpeta=carpeta, nombre="Patio", tipo="NUBE")
    return PaqueteVisor.objects.create(
        archivo=archivo, version=1, manifiesto=_manifiesto("nube_laz_fx"),
        manifiesto_sha256="0" * 64, autor=topografo,
    )  # fmt: skip


def test_solo_cambia_el_estado(paquete):
    paquete.estado = PaqueteVisor.RETIRADO
    paquete.save()
    paquete.refresh_from_db()
    assert paquete.estado == "RETIRADO"
    for campo, valor in [("version", 2), ("manifiesto_sha256", "1" * 64), ("manifiesto", {})]:
        paquete.refresh_from_db()
        setattr(paquete, campo, valor)
        with pytest.raises(ErrorInmutable):
            paquete.save()
    with pytest.raises(ErrorInmutable):
        paquete.delete()
    with pytest.raises(ErrorInmutable):
        PaqueteVisor.objects.all().delete()
    with pytest.raises(ErrorInmutable):
        PaqueteVisor.objects.all().update(estado="PUBLICADO")
    paquete.refresh_from_db()
    paquete.estado = "OTRO"
    with pytest.raises(ValidationError):
        paquete.save()


@pytest.mark.parametrize("manifiesto", [{}, "ifc_fx"], ids=["vacio", "tipo_distinto"])
def test_paquete_exige_contrato_y_tipo(manifiesto, uno, topografo):
    carpeta = servicios.crear_carpeta(uno, topografo, "A")
    archivo = ArchivoVisor.objects.create(project=uno, carpeta=carpeta, nombre="Patio", tipo="NUBE")
    datos = _manifiesto(manifiesto) if manifiesto else {}
    with pytest.raises(ValidationError):
        PaqueteVisor.objects.create(
            archivo=archivo, version=1, manifiesto=datos, manifiesto_sha256="0" * 64,
            autor=topografo,
        )  # fmt: skip
    assert not PaqueteVisor.objects.exists()
