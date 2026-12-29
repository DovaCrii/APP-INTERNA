"""Inicio: proyectos y levantamientos recientes (encargo 31, T5). Solo datos sintéticos."""

from __future__ import annotations

import re

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from projects.models import Project
from topografia.management.commands import sembrar_topo_fx as sem
from topografia.models import Levantamiento, MarcoLevantamiento, VinculoMarcos
from visor import publicacion, servicios

from tests.django.test_visor_publicar import _armar

SIN_PROYECTOS = "Su cuenta no tiene proyectos asignados."
SIN_LEVANTAMIENTOS = "Aún no hay levantamientos registrados en sus proyectos."
RECIENTES = "Levantamientos registrados recientemente"


@pytest.fixture
def sembrado(db):
    call_command("sembrar_topo_fx", verbosity=0)


def _proyecto(codigo: str, **extra) -> Project:
    return Project.objects.create(codigo=codigo, nombre=f"Proyecto {codigo}", **extra)


def _vincular(lev: Levantamiento) -> None:
    """Marco FIXTURE con vínculo, para que cada fila lea marco, vínculo y marco de destino."""
    destino = MarcoLevantamiento.objects.create(
        levantamiento=lev,
        version=1,
        marco_id=f"FX-D-{lev.pk}",
        estado="EPSG_DECLARADO",
        datos={},
    )
    vinculo = VinculoMarcos.objects.create(
        levantamiento=lev,
        vinculo_id=f"FX-V-{lev.pk}",
        marco_origen_id=f"FX-O-{lev.pk}",
        marco_destino=destino,
        datos={
            "residuos": [],
            "puntos": [],
            "tolerancias": {},
            "rms": {},
            "maximos": {},
        },
    )
    MarcoLevantamiento.objects.create(
        levantamiento=lev,
        version=2,
        marco_id=f"FX-O-{lev.pk}",
        estado="VINCULADO",
        datos={},
        vinculo=vinculo,
    )


def _persona(nombre: str, *membresias) -> User:
    u = User.objects.create_user(nombre, password=None)
    for project, rol in membresias:
        Membership.objects.create(user=u, project=project, rol=rol)
    return u


def _lev(project, n: int, **extra) -> Levantamiento:
    return Levantamiento.objects.create(
        project=project,
        nombre=f"Nube FX inicio {project.codigo} {n}",
        tipo="LAS",
        sha256=f"{project.pk:032x}{n:032x}",
        **extra,
    )


def _inicio(client, usuario) -> str:
    client.force_login(usuario)
    r = client.get(reverse("portal:inicio"))
    assert r.status_code == 200
    return r.content.decode()


def test_anonimo_va_a_ingresar(client, db):
    r = client.get(reverse("portal:inicio"))
    assert r.status_code == 302 and r["Location"] == "/ingresar/?next=/inicio/"


def test_rol_interno_ve_proyectos_y_levantamientos(client, sembrado):
    html = _inicio(client, User.objects.get(username="fx-topografo"))
    assert "Proyecto FIXTURE de topografía" in html and "Topógrafo" in html and "Activo" in html
    assert RECIENTES in html and "Nube FX patio norte" in html
    assert "Vinculado, NO validada" in html and "EPSG declarado, NO validada" in html
    assert "1 de 1 en tolerancia" in html and "FIXTURE" in html and "style=" not in html
    origen = Levantamiento.objects.get(nombre="Nube FX patio norte")
    assert reverse("topografia:levantamiento", args=["FX-P1", origen.pk]) in html


def test_el_epsg_de_la_cabecera_no_aparece(client, sembrado):
    html = _inicio(client, User.objects.get(username="fx-coordinador"))
    assert str(sem.EPSG_CABECERA_FX) not in html


def test_el_mandante_no_recibe_nombre_codigo_ni_conteo(client, sembrado):
    html = _inicio(client, User.objects.get(username="fx-mandante"))
    assert "Proyecto FIXTURE de topografía" in html and "Mandante" in html
    for texto in (RECIENTES, SIN_LEVANTAMIENTOS, "Nube FX", "Ortomosaico", "LEV-"):
        assert texto not in html


def test_mandante_en_uno_e_interno_en_otro_solo_ve_los_del_segundo(client, db):
    uno, dos = _proyecto("FX-UNO"), _proyecto("FX-DOS")
    _lev(uno, 1)
    _lev(dos, 1)
    html = _inicio(client, _persona("fx-mixto", (uno, "CLIENTE_OBSERVADOR"), (dos, "REVISOR")))
    assert "Nube FX inicio FX-DOS 1" in html and "Nube FX inicio FX-UNO 1" not in html


def test_ajeno_y_archivado_no_aparecen_y_quitar_la_membresia_retira(client, db):
    propio, ajeno = _proyecto("FX-PROPIO"), _proyecto("FX-AJENO")
    _lev(propio, 1)
    _lev(propio, 2, archivado=True, motivo_archivo="FIXTURE")
    _lev(ajeno, 1)
    u = _persona("fx-interno", (propio, "TOPOGRAFO"))
    html = _inicio(client, u)
    assert "Nube FX inicio FX-PROPIO 1" in html
    assert "FX-PROPIO 2" not in html and "FX-AJENO" not in html
    Membership.objects.filter(user=u).delete()
    html = _inicio(client, u)
    assert SIN_PROYECTOS in html and "Nube FX inicio" not in html


def test_interno_sin_levantamientos_y_sin_proyectos(client, db):
    p = _proyecto("FX-VACIO")
    html = _inicio(client, _persona("fx-solo", (p, "REVISOR")))
    assert SIN_LEVANTAMIENTOS in html and "Proyecto FX-VACIO" in html
    for usuario in (
        _persona("fx-nada"),
        User.objects.create_superuser("fx-direccion-global", password=None),
    ):
        html = _inicio(client, usuario)
        assert SIN_PROYECTOS in html and "FX-VACIO" not in html


def test_activos_primero_y_seis_recientes_como_maximo(client, db):
    cerrado = _proyecto("AA-CERRADO", estado="CERRADO")
    activo = _proyecto("ZZ-ACTIVO")
    for n in range(1, 9):
        _lev(activo, n)
    html = _inicio(client, _persona("fx-orden", (cerrado, "REVISOR"), (activo, "REVISOR")))
    assert html.index("ZZ-ACTIVO") < html.index("AA-CERRADO")
    assert [n for n in range(1, 9) if f"ZZ-ACTIVO {n}<" in html] == [3, 4, 5, 6, 7, 8]


def test_caso_a_con_puntos_muestra_el_numero(client, db):
    p = _proyecto("FX-CASOA")
    lev = _lev(p, 1)
    MarcoLevantamiento.objects.create(
        levantamiento=lev,
        version=1,
        marco_id="FX-MARCO-A",
        estado="EPSG_DECLARADO",
        datos={
            "puntos_comprobacion": [
                {"id": "CK-A", "residuo_mm": 1.0, "fuente": "FIXTURE: prueba"},
                {"id": "CK-B", "residuo_mm": 2.0, "fuente": "FIXTURE: prueba"},
            ],
            "tolerancias": {"residuo_mm": {"valor": 5.0, "fuente": "FIXTURE: prueba"}},
        },
    )
    html = _inicio(client, _persona("fx-casoa", (p, "TOPOGRAFO")))
    assert "2 puntos" in html and not re.search(r"\d+ de \d+ en tolerancia", html)


def _consultas(client, usuario) -> int:
    client.force_login(usuario)
    with CaptureQueriesContext(connection) as c:
        assert client.get(reverse("portal:inicio")).status_code == 200
    return len(c)


def test_mismas_consultas_con_1_y_con_10_proyectos(client, db):
    def persona(prefijo: str, n: int) -> User:
        proyectos = [_proyecto(f"{prefijo}-{i}") for i in range(n)]
        for p in proyectos:
            _vincular(_lev(p, 1))
        return _persona(f"fx-{prefijo}", *[(p, "TOPOGRAFO") for p in proyectos])

    assert _consultas(client, persona("UNO", 1)) == _consultas(client, persona("DIEZ", 10))


def test_mismas_consultas_con_1_y_con_6_levantamientos(client, db):
    p = _proyecto("FX-CONSULTAS")
    u = _persona("fx-consultas", (p, "TOPOGRAFO"))
    _vincular(_lev(p, 1))
    con_uno = _consultas(client, u)
    for n in range(2, 7):
        _vincular(_lev(p, n))
    assert _consultas(client, u) == con_uno


def test_archivo_3d_de_otro_proyecto_no_aparece(client, db, tmp_path, settings):
    settings.PAQUETES_DIR = tmp_path / "paquetes"
    propio, ajeno = _proyecto("FX-PROPIO3D"), _proyecto("FX-AJENO3D")
    u = _persona("fx-3d", (propio, "TOPOGRAFO"))
    otro = _persona("fx-3d-ajeno", (ajeno, "TOPOGRAFO"))
    origen = _armar(tmp_path / "origen")
    for project, autor, nombre in ((propio, u, "Patio propio"), (ajeno, otro, "Patio ajeno")):
        carpeta, _ = servicios.crear_ruta(project, autor, "Nubes")
        publicacion.publicar(project, autor, origen, carpeta, nombre)
    html = _inicio(client, u)
    assert "Patio propio" in html
    assert "Patio ajeno" not in html and "FX-AJENO3D" not in html
    # control negativo: el archivo ajeno sí está publicado y aparece al darle acceso
    Membership.objects.create(user=u, project=ajeno, rol="TOPOGRAFO")
    assert "Patio ajeno" in _inicio(client, u)
