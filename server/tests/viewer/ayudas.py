"""Mundo FIXTURE del viewer: un proyecto, sus personas y una nube publicada."""

from __future__ import annotations

from accounts.models import Membership, User
from django.test import Client
from django.urls import reverse
from projects.models import Project
from visor import publicacion, servicios

from tests.django.test_visor_publicar import _armar

CLAVE = "frase FIXTURE del visor 2026"  # FIXTURE
#: como pide los puntos el visor; `_armar` deja un octree de 14 bytes
TRAMO = {"HTTP_RANGE": "bytes=0-6"}


def persona(nombre, project=None, rol=None, tipo=User.INTERNO) -> User:
    u = User.objects.create_user(nombre, password=CLAVE, tipo=tipo)
    if project is not None:
        Membership.objects.create(user=u, project=project, rol=rol)
    return u


def cliente(u=None) -> Client:
    c = Client()
    if u is not None:
        c.force_login(u)
    return c


def armar_mundo(tmp_path, settings) -> dict:
    settings.PAQUETES_DIR = tmp_path / "paquetes"
    settings.PAQUETES_ACCEL = None
    settings.VISOR_DIR = tmp_path / "visor"
    project = Project.objects.create(
        codigo="FX-VIS", nombre="Proyecto FIXTURE viewer",
        unidad_nubes="METRO", unidad_nubes_fuente="FIXTURE",
    )  # fmt: skip
    ajeno = Project.objects.create(codigo="FX-OTRO", nombre="Otro proyecto FIXTURE")
    admin = persona("fx-admin", project, "ADMIN")
    publicador = persona("fx-publicador", project, "COORDINADOR")
    revisor = persona("fx-revisor", project, "REVISOR")
    vecino = persona("fx-vecino", ajeno, "COORDINADOR")
    origen = _armar(tmp_path / "origen")
    carpeta, _ = servicios.crear_ruta(project, publicador, "02 Nubes/Patio")
    paquete = publicacion.publicar(project, publicador, origen, carpeta, "Patio norte")
    return {
        "project": project, "ajeno": ajeno, "admin": admin, "publicador": publicador,
        "revisor": revisor, "vecino": vecino, "origen": origen, "carpeta": carpeta,
        "paquete": paquete, "archivo": paquete.archivo, "tmp": tmp_path,
    }  # fmt: skip


def urls(mundo, paquete=None) -> dict:
    """Las cuatro direcciones de un paquete (la quinta vista, Inicio, no depende de él)."""
    p = paquete or mundo["paquete"]
    codigo = mundo["project"].codigo
    return {
        "lista": reverse("visor:visor", args=[codigo]),
        "pagina": reverse("visor:abrir", args=[codigo, p.archivo_id]),
        "datos": reverse("visor:datos", args=[codigo, p.uuid, "octree.bin"]),
        "miniatura": reverse("visor:miniatura", args=[codigo, p.uuid]),
    }
