"""Catálogo y datos de la barra lateral (encargo 28, S1). Solo datos sintéticos."""

from __future__ import annotations

import re

import pytest
from accounts import roles
from accounts.models import Membership, User
from core import modulos
from django.db import connection
from django.test.utils import CaptureQueriesContext
from projects.models import Project
from topografia import presentacion
from topografia.models import Levantamiento, MarcoLevantamiento

# Tabla escrita a mano: qué ve cada quien si TODAS las rutas con nombre fijado existieran.
TODO = ["inicio", "resumen", "topografia", "seguimiento", "visor"]
TABLA = {
    "ADMIN": [*TODO, "personas"],
    "DIRECCION": TODO,
    "COORDINADOR": TODO,
    "ESPECIALISTA": TODO,
    "MODELADOR": TODO,
    "TOPOGRAFO": TODO,
    "REVISOR": TODO,
    "CLIENTE_OBSERVADOR": ["inicio", "resumen", "compartidas"],
    None: ["inicio"],  # sin membresía y Dirección global (superusuario sin membresía)
}


def test_sin_clave_el_mandante_no_tiene_la_entrada(settings):
    settings.CLAVE_SEUDONIMO = None
    visibles = modulos.modulos_visibles("CLIENTE_OBSERVADOR", "FX-P1")
    assert [m["clave"] for m in visibles] == ["inicio", "resumen"]


def _todo(m: modulos.Modulo, codigo: str | None) -> str | None:
    return f"/x/{m.clave}/"


def test_la_tabla_cubre_los_ocho_roles():
    assert set(TABLA) == {*roles.ROLES, None}


@pytest.mark.parametrize("rol", list(TABLA), ids=str)
def test_matriz_de_roles_contra_la_tabla_escrita_a_mano(rol):
    visibles = modulos.modulos_visibles(rol, "FX", resolver=_todo)
    assert [m["clave"] for m in visibles] == TABLA[rol]


def test_orden_de_secciones():
    secciones = [m.clave for m in modulos.CATALOGO if m.zona == modulos.SECCIONES]
    assert secciones == [
        "resumen",
        "topografia",
        "seguimiento",
        "compartidas",
        "visor",
        "personas",
    ]


def test_ruta_inexistente_no_genera_enlace_ni_error():
    """Con la URLconf real existen Inicio, Resumen, Seguimiento (interno) y Archivos 3D (interno)."""
    for rol in roles.ROLES:
        visibles = modulos.modulos_visibles(rol, "FX-P1")
        esperado = ["inicio", "resumen"]
        mandante = rol == "CLIENTE_OBSERVADOR"
        esperado += ["compartidas"] if mandante else ["seguimiento", "visor"]
        if rol == "ADMIN":  # Personas (encargo 35-ext)
            esperado.append("personas")
        assert [m["clave"] for m in visibles] == esperado
    assert [m["clave"] for m in modulos.modulos_visibles(None, "FX-P1")] == ["inicio"]
    for rol in [*roles.ROLES, None]:
        assert modulos.modulos_visibles(rol, "FX-P1", resolver=lambda m, c: None) == []


def test_control_negativo_una_accion_fuera_de_la_matriz_falla(monkeypatch):
    """Un módulo ficticio con ruta resuelta y una acción inventada no aparece: lanza."""
    ficticio = modulos.Modulo("fx", modulos.SECCIONES, 9, "FX", "fx:ruta", "fx.inventada")
    monkeypatch.setattr(modulos, "CATALOGO", (*modulos.CATALOGO, ficticio))
    with pytest.raises(roles.AccionDesconocida):
        modulos.modulos_visibles("TOPOGRAFO", "FX", resolver=_todo)


# --- levantamientos -----------------------------------------------------------------------------------


@pytest.fixture
def proyecto(db):
    return Project.objects.create(codigo="FX-BARRA", nombre="Proyecto FIXTURE barra")


def _lev(project, n: int, estado: str | None = None, **extra) -> Levantamiento:
    lev = Levantamiento.objects.create(
        project=project,
        nombre=f"Nube FX {n}",
        tipo="LAS",
        sha256=f"{project.pk:032x}{n:032x}",
        **extra,
    )
    if estado:
        MarcoLevantamiento.objects.create(
            levantamiento=lev, version=1, marco_id=f"fx-{project.pk}-{n}", datos={}, estado=estado
        )
    return lev


def _nombres(datos: dict) -> dict[str, list[str]]:
    return {g["titulo"]: [f["nombre"] for f in g["filas"]] for g in datos["grupos"]}


def test_solo_epsg_validado_cae_en_validada_y_sin_marco_en_no_validada(proyecto):
    _lev(proyecto, 1, "EPSG_VALIDADO")
    _lev(proyecto, 2, "EPSG_DECLARADO")
    _lev(proyecto, 3)
    datos = presentacion.levantamientos_por_georreferencia(proyecto)
    assert _nombres(datos) == {"NO validada": ["Nube FX 3", "Nube FX 2"], "Validada": ["Nube FX 1"]}
    assert [g["conteo"] for g in datos["grupos"]] == [2, 1]


def test_manda_el_marco_de_mayor_version(proyecto):
    lev = _lev(proyecto, 1, "EPSG_VALIDADO")
    MarcoLevantamiento.objects.create(
        levantamiento=lev, version=2, marco_id="fx-v2", datos={}, estado="EPSG_DECLARADO"
    )
    assert list(_nombres(presentacion.levantamientos_por_georreferencia(proyecto))) == [
        "NO validada"
    ]


def test_grupo_vacio_no_se_muestra_y_otro_proyecto_no_aparece(proyecto):
    otro = Project.objects.create(codigo="FX-AJENO", nombre="Ajeno")
    _lev(otro, 9, "EPSG_VALIDADO")
    _lev(proyecto, 1)
    datos = presentacion.levantamientos_por_georreferencia(proyecto)
    assert _nombres(datos) == {"NO validada": ["Nube FX 1"]}
    assert datos["total"] == 1 and datos["ver_todos"] is None  # `topografia:lista` no existe


def test_seis_filas_con_el_actual_incluido_y_conteo_real(proyecto):
    levs = [_lev(proyecto, n) for n in range(1, 11)]
    datos = presentacion.levantamientos_por_georreferencia(proyecto, levs[0])  # el más antiguo
    filas = datos["grupos"][0]["filas"]
    assert len(filas) == presentacion.MAX_FILAS_BARRA == 6
    assert datos["grupos"][0]["conteo"] == 10 and datos["total"] == 10
    assert [f["nombre"] for f in filas if f["actual"]] == ["Nube FX 1"]
    assert filas[0]["nombre"] == "Nube FX 10" and filas[0]["codigo"] == f"LEV-{levs[-1].pk}"


def _grupos_sin_filas(datos: dict) -> list[str]:
    return [g["titulo"] for g in datos["grupos"] if not g["filas"]]


def _sembrar(proyecto, no_validadas: int, validadas: int) -> tuple[list, list]:
    """Cada lista va del más antiguo al más nuevo."""
    no = [_lev(proyecto, n) for n in range(1, no_validadas + 1)]
    si = [_lev(proyecto, 100 + n, "EPSG_VALIDADO") for n in range(1, validadas + 1)]
    return no, si


@pytest.mark.parametrize(
    "no_validadas, validadas, filas", [(7, 1, [5, 1]), (1, 7, [1, 5])], ids=["P1", "P2"]
)
def test_un_grupo_grande_no_deja_sin_filas_al_otro(proyecto, no_validadas, validadas, filas):
    _sembrar(proyecto, no_validadas, validadas)
    datos = presentacion.levantamientos_por_georreferencia(proyecto)
    assert _grupos_sin_filas(datos) == []
    assert [len(g["filas"]) for g in datos["grupos"]] == filas
    assert [g["conteo"] for g in datos["grupos"]] == [no_validadas, validadas]


@pytest.mark.parametrize("grupo", [0, 1], ids=["actual-no-validada", "actual-validada"])
def test_con_el_actual_mas_antiguo_ningun_grupo_queda_vacio(proyecto, grupo):
    actual = _sembrar(proyecto, 7, 7)[grupo][0]
    datos = presentacion.levantamientos_por_georreferencia(proyecto, actual)
    assert _grupos_sin_filas(datos) == []
    assert sum(len(g["filas"]) for g in datos["grupos"]) == presentacion.MAX_FILAS_BARRA
    assert [f["nombre"] for g in datos["grupos"] for f in g["filas"] if f["actual"]] == [
        actual.nombre
    ]


def test_la_pagina_muestra_filas_en_cada_grupo(client, proyecto):
    usuario = User.objects.create_user("fx-grupos", password=None)
    Membership.objects.create(user=usuario, project=proyecto, rol="TOPOGRAFO")
    client.force_login(usuario)
    no, _ = _sembrar(proyecto, 7, 1)
    r = client.get(f"/proyectos/{proyecto.codigo}/topografia/{no[-1].pk}/")
    assert r.status_code == 200
    listas = re.findall(
        r'<ul class="barra-lateral__filas" aria-labelledby="menu-grupo-([a-z-]+)">(.*?)</ul>',
        r.content.decode(),
        re.S,
    )
    assert [clave for clave, _ in listas] == ["no-validada", "validada"]
    assert all("<li>" in cuerpo for _, cuerpo in listas)


def test_control_negativo_cortar_la_lista_unida_deja_validada_sin_filas(proyecto, monkeypatch):
    _sembrar(proyecto, 7, 1)
    monkeypatch.setattr(presentacion, "MAX_FILAS_BARRA", 100)
    datos = presentacion.levantamientos_por_georreferencia(proyecto)
    antiguos = [f for g in datos["grupos"] for f in g["filas"]][:6]  # la selección antigua
    for g in datos["grupos"]:
        g["filas"] = [f for f in g["filas"] if f in antiguos]
    assert _grupos_sin_filas(datos) == ["Validada"]


def test_archivados_solo_aparece_el_actual_y_marcado(proyecto):
    archivado = _lev(proyecto, 1, archivado=True, motivo_archivo="FIXTURE")
    _lev(proyecto, 2, archivado=True, motivo_archivo="FIXTURE")
    assert presentacion.levantamientos_por_georreferencia(proyecto)["grupos"] == []
    datos = presentacion.levantamientos_por_georreferencia(proyecto, archivado)
    (fila,) = datos["grupos"][0]["filas"]
    assert fila["nombre"] == "Nube FX 1" and fila["archivado"] and fila["actual"]


def _consultas_de_la_pagina(client, lev) -> int:
    with CaptureQueriesContext(connection) as c:
        r = client.get(f"/proyectos/{lev.project.codigo}/topografia/{lev.pk}/")
    assert r.status_code == 200
    assert r.context["barra"]["levantamientos"]["total"] == Levantamiento.objects.count()
    return len(c.captured_queries)


def test_mismas_consultas_con_1_y_con_10_levantamientos(client, proyecto):
    usuario = User.objects.create_user("fx-barra", password=None)
    Membership.objects.create(user=usuario, project=proyecto, rol="TOPOGRAFO")
    client.force_login(usuario)
    primero = _lev(proyecto, 1, "EPSG_DECLARADO")
    con_uno = _consultas_de_la_pagina(client, primero)
    for n in range(2, 11):
        _lev(proyecto, n, "EPSG_DECLARADO")
    assert _consultas_de_la_pagina(client, primero) == con_uno


def test_404_del_mandante_no_entrega_datos_de_la_barra(client, proyecto):
    usuario = User.objects.create_user("fx-ma", password=None)
    Membership.objects.create(user=usuario, project=proyecto, rol="CLIENTE_OBSERVADOR")
    client.force_login(usuario)
    lev = _lev(proyecto, 1)
    r = client.get(f"/proyectos/{proyecto.codigo}/topografia/{lev.pk}/")
    assert r.status_code == 404 and "barra" not in r.context
