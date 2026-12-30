"""Matriz de acceso sobre TODAS las rutas de producto: 8 roles, no miembro y anónimo (encargo 31, T2).

Las rutas salen del URLconf, no de una lista: una ruta nueva sin fila en `TABLA` o sin protección hace fallar.
"""

from __future__ import annotations

import re

import pytest
from accounts import roles
from accounts.models import Membership, User
from django.conf import settings
from django.test import Client
from django.urls import URLResolver, get_resolver, reverse
from portal.urls_proyecto import CodigoProyecto
from projects.models import Project
from seguimiento import referencia, servicios
from seguimiento.management.commands.sembrar_seguimiento_fx import _linea, _parametros
from topografia.models import Levantamiento
from visor import publicacion
from visor import servicios as visor_servicios
from visor.models import MiniaturaPaquete

from tests.django.test_visor_publicar import _armar as paquete_fx

#: Fuera de la matriz: API, admin, salud y el ingreso de prueba del E2E (con sus propias pruebas).
EXCLUIDAS = ("admin/", "api/", "health/", "_e2e/")
#: Rutas de datos: sin sesión responden 401 y nunca redirigen (encargo 42).
DATOS = {"visor:datos", "visor:miniatura"}
#: Se abren sin sesión (ADR 0040 §2).
#: `codigo` es parte del ingreso: sin una contraseña ya aceptada solo devuelve a Ingresar.
PUBLICAS = {
    "portal:portada",
    "portal:ingresar",
    "portal:salir",
    "portal:codigo",
    "portal:invitacion",
}
NO_MIEMBRO = "no_miembro"
ANONIMO = "anonimo"


def _por_rol(permitidos, denegado: int = 403, ajeno: int = 404, ok: int = 200) -> dict:
    fila = {r: ok if r in permitidos else denegado for r in roles.ROLES}
    if roles.CLIENTE_OBSERVADOR not in permitidos:
        fila[roles.CLIENTE_OBSERVADOR] = 404  # el Mandante nunca recibe 403
    fila[NO_MIEMBRO] = ajeno
    return fila


INTERNOS = set(roles.ROLES) - {roles.CLIENTE_OBSERVADOR}
#: Tabla escrita a mano: código que recibe cada quien. El anónimo siempre va a ingresar.
TABLA = {
    "topografia:levantamiento": _por_rol(INTERNOS),
    # Archivos 3D (encargo 42): el Mandante recibe 404
    "visor:visor": _por_rol(INTERNOS),
    "visor:abrir": _por_rol(INTERNOS, ok=503),  # sin visor compilado; con él, `test_visor_acceso`
    "visor:datos": _por_rol(INTERNOS),
    "visor:miniatura": _por_rol(INTERNOS),
    "seg:incidencias": _por_rol(INTERNOS),
    "seg:incidencia": _por_rol(INTERNOS),
    "seg:crear": _por_rol(INTERNOS - {roles.ADMIN}),
    "seg:bandeja": _por_rol(INTERNOS - {roles.ADMIN}),
    "seg:avance": _por_rol(INTERNOS - {roles.ADMIN}),
    "seg:actividad": _por_rol(INTERNOS - {roles.ADMIN}),
    "seg:declarar": _por_rol(INTERNOS - {roles.ADMIN, roles.REVISOR}),
    "portal:inicio": {r: 200 for r in [*roles.ROLES, NO_MIEMBRO]},  # basta con tener sesión
    "portal:resumen": _por_rol(set(roles.ROLES)),  # cualquier miembro
    "portal:contrasena": {r: 200 for r in [*roles.ROLES, NO_MIEMBRO]},  # la propia cuenta
    "portal:segundo_factor": {r: 200 for r in [*roles.ROLES, NO_MIEMBRO]},
    "portal:personas": _por_rol({roles.ADMIN}),
    "portal:personas_invitar": _por_rol({roles.ADMIN}),
    "portal:personas_agregar": _por_rol({roles.ADMIN}),
    "portal:personas_rol": _por_rol({roles.ADMIN}),
    "portal:personas_quitar": _por_rol({roles.ADMIN}),
    # solo POST: quien tiene permiso recibe 405; los demás, lo mismo que en las otras
    "portal:personas_otro_enlace": {**_por_rol({roles.ADMIN}), roles.ADMIN: 405},
    "portal:personas_anular": {**_por_rol({roles.ADMIN}), roles.ADMIN: 405},
    # vista del Mandante (encargo 33): para los roles internos la ruta no existe (404, nunca 403)
    "seg:compartidas": {
        **{r: 404 for r in [*roles.ROLES, NO_MIEMBRO]},
        roles.CLIENTE_OBSERVADOR: 200,
    },
    "seg:compartida": {
        **{r: 404 for r in [*roles.ROLES, NO_MIEMBRO]},
        roles.CLIENTE_OBSERVADOR: 200,
    },
}
TABLA_DE_PRUEBA = {"solo_administracion": _por_rol({roles.ADMIN})}

_ARGUMENTO = re.compile(r"<(?:\w+:)?(\w+)>")


def rutas_de_producto() -> dict[str, list[str]]:
    """{nombre con espacio de nombres: argumentos} de cada ruta del URLconf activo."""
    salida: dict[str, list[str]] = {}

    def recorrer(patrones, prefijo: str, espacios: list[str]) -> None:
        for p in patrones:
            ruta = prefijo + str(p.pattern)
            if ruta.startswith(EXCLUIDAS):
                continue
            if isinstance(p, URLResolver):
                recorrer(p.url_patterns, ruta, espacios + ([p.namespace] if p.namespace else []))
            else:
                salida[":".join([*espacios, p.name or ruta])] = _ARGUMENTO.findall(ruta)

    recorrer(get_resolver().url_patterns, "", [])
    return salida


@pytest.fixture
def mundo(db, tmp_path, settings):
    project = Project.objects.create(codigo="FX-MATRIZ", nombre="Proyecto FIXTURE de la matriz")
    lev = Levantamiento.objects.create(
        project=project, nombre="Nube FX matriz", tipo="LAS", sha256="a" * 64
    )
    actores = {}
    for rol in roles.ROLES:
        u = User.objects.create_user(f"fx-{rol.lower()}", password=None, tipo="INTERNO")
        Membership.objects.create(user=u, project=project, rol=rol)
        actores[rol] = u
    actores[NO_MIEMBRO] = User.objects.create_user("fx-ajeno", password=None)
    numero = _incidencia(project, actores)
    inc = project.incidencias.get(numero=numero)
    servicios.transicionar(inc, actores["COORDINADOR"], "COMPARTIR", 1, {"confirmar": True})
    return {
        "project": project,
        "visor": _paquete(project, actores, tmp_path, settings),
        "lev": lev,
        "actores": actores,
        "numero": numero,
        "ref": referencia.calcular(project.pk, numero),
    }


def _paquete(project, actores, tmp_path, settings) -> dict:
    """Paquete FIXTURE publicado, para las rutas de Archivos 3D."""
    settings.PAQUETES_DIR = tmp_path / "paquetes"
    settings.VISOR_DIR = tmp_path / "sin-visor"
    origen = paquete_fx(tmp_path / "origen")
    carpeta = visor_servicios.crear_carpeta(project, actores["COORDINADOR"], "FX carpeta")
    p = publicacion.publicar(project, actores["COORDINADOR"], origen, carpeta, "FX archivo")
    MiniaturaPaquete.objects.create(  # la ruta solo entrega; el PNG se comprueba en sus pruebas
        paquete=p, png=b"FIXTURE", sha256="b" * 64, autor=actores["COORDINADOR"]
    )
    return {"archivo": p.archivo_id, "uuid": p.uuid, "ruta": "metadata.json"}


def _incidencia(project, actores) -> int:
    """Incidencia FIXTURE para las rutas con `numero` (encargo 30)."""
    gente = {"modelador": actores["MODELADOR"], "revisor": actores["REVISOR"]}
    _parametros(project)
    return servicios.crear_incidencia(
        project, actores["COORDINADOR"], _linea(project, gente), "FX-L1-S01", "TAREA",
        "Caso FIXTURE matriz", "BAJA", gente["modelador"], es_fixture=True,
    ).numero  # fmt: skip


def _url(
    nombre: str, argumentos: list[str], codigo: str, pk: int, numero: int = 1, ref: str = "",
    visor: dict | None = None,
) -> str:  # fmt: skip
    valores = {"codigo": codigo, "pk": pk, "numero": numero, "ref": ref or "R-0000000000"}
    # «Personas»: la membresía de MODELADOR (la del ADMIN no tiene pantallas) y una invitación
    miembro = Membership.objects.filter(rol="MODELADOR").first()
    valores.update(mid=miembro.pk if miembro else 1, iid=1)
    valores.update(visor or {"archivo": 1, "uuid": "0" * 32, "ruta": "metadata.json"})
    return reverse(nombre, kwargs={a: valores[a] for a in argumentos})


def _cliente(usuario=None) -> Client:
    c = Client()
    if usuario:
        c.force_login(usuario)
    return c


def _problemas(mundo, tabla: dict) -> list[str]:
    project, lev = mundo["project"], mundo["lev"]
    problemas = []
    for nombre, argumentos in rutas_de_producto().items():
        if nombre in PUBLICAS:
            continue
        url = _url(
            nombre, argumentos, project.codigo, lev.pk, mundo["numero"], mundo["ref"],
            mundo["visor"],
        )  # fmt: skip
        r = _cliente().get(url)
        if nombre in DATOS:
            if r.status_code != 401 or "Location" in r:
                problemas.append(f"{nombre} {ANONIMO}: {r.status_code}")
        elif r.status_code != 302 or not r["Location"].startswith(reverse("portal:ingresar")):
            problemas.append(f"{nombre} {ANONIMO}: {r.status_code}")
        if nombre not in tabla:
            problemas.append(f"{nombre}: sin fila en la tabla")
            continue
        for actor, esperado in tabla[nombre].items():
            r = _cliente(mundo["actores"][actor]).get(url)
            if r.status_code != esperado:
                problemas.append(f"{nombre} {actor}: {r.status_code} != {esperado}")
            if r.status_code in (403, 404):
                cuerpo = r.content.decode()
                if any(t in cuerpo for t in (project.codigo, project.nombre, lev.nombre)):
                    problemas.append(f"{nombre} {actor}: la página revela datos del proyecto")
    return problemas


def test_la_tabla_cubre_los_ocho_roles_y_el_no_miembro():
    for fila in [*TABLA.values(), *TABLA_DE_PRUEBA.values()]:
        assert set(fila) == {*roles.ROLES, NO_MIEMBRO}


def test_matriz_de_rutas_reales(mundo):
    assert set(rutas_de_producto()) - PUBLICAS == set(TABLA)
    assert _problemas(mundo, TABLA) == []


def test_el_403_del_interno_sin_accion(mundo, settings):
    settings.ROOT_URLCONF = "tests.django.urls_acceso"
    problemas = _problemas(mundo, {**TABLA, **TABLA_DE_PRUEBA})
    assert [p for p in problemas if not p.startswith("sin_proteccion")] == []
    url = reverse("solo_administracion", kwargs={"codigo": mundo["project"].codigo})
    r = _cliente(mundo["actores"]["TOPOGRAFO"]).get(url)
    assert r.status_code == 403 and "barra" not in r.context
    html = r.content.decode()
    assert "Migas de pan" not in html and "barra-lateral" not in html
    assert "Su rol no permite abrir esta sección." in html
    assert "Pida acceso al coordinador del proyecto." in html


def test_control_negativo_una_vista_sin_proteccion_hace_fallar_la_matriz(mundo, settings):
    settings.ROOT_URLCONF = "tests.django.urls_acceso"
    problemas = _problemas(mundo, {**TABLA, **TABLA_DE_PRUEBA})
    assert "sin_proteccion anonimo: 200" in problemas
    assert "sin_proteccion: sin fila en la tabla" in problemas


def test_anonimo_no_distingue_un_proyecto_real_de_uno_inexistente(mundo):
    pk = mundo["lev"].pk
    real = mundo["project"].codigo
    for cabeceras in ({}, {"HTTP_HX_REQUEST": "true"}):
        respuestas = [
            _cliente().get(
                reverse("topografia:levantamiento", kwargs={"codigo": c, "pk": pk}), **cabeceras
            )
            for c in (real, "NO-EXISTE")
        ]
        a, b = respuestas
        assert a.status_code == b.status_code == (401 if cabeceras else 302)
        cabecera = "HX-Redirect" if cabeceras else "Location"
        assert a[cabecera] == b[cabecera].replace("NO-EXISTE", real)
        assert "next=" in a[cabecera]
        assert a.content == b.content


def _sin_token(html: str) -> str:
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]*"', "", html)


@pytest.mark.parametrize("debug", [False, True])
def test_404_de_no_miembro_e_inexistente_son_iguales(mundo, settings, debug):
    settings.DEBUG = debug
    c = _cliente(mundo["actores"][NO_MIEMBRO])
    pk = mundo["lev"].pk
    cuerpos = []
    for codigo in (mundo["project"].codigo, "NO-EXISTE"):
        r = c.get(reverse("topografia:levantamiento", kwargs={"codigo": codigo, "pk": pk}))
        assert r.status_code == 404
        cuerpos.append(_sin_token(r.content.decode()))
    assert cuerpos[0] == cuerpos[1]
    assert "Página no encontrada." in cuerpos[0]


@pytest.mark.parametrize("codigo", ["fx-matriz", "A" * 33])
def test_codigo_en_minusculas_o_demasiado_largo_da_404(mundo, codigo):
    url = f"/proyectos/{codigo}/topografia/{mundo['lev'].pk}/"
    assert _cliente().get(url).status_code == 404
    assert _cliente(mundo["actores"]["ADMIN"]).get(url).status_code == 404


def test_el_convertidor_usa_la_expresion_de_project_codigo():
    validadores = Project._meta.get_field("codigo").validators
    assert f"^{CodigoProyecto.regex}$" in [
        v.regex.pattern for v in validadores if hasattr(v, "regex")
    ]
    assert re.fullmatch(CodigoProyecto.regex, "A" * 32)
    assert not re.fullmatch(CodigoProyecto.regex, "A" * 33)


def test_las_paginas_con_sesion_llevan_no_store(mundo):
    c = _cliente(mundo["actores"]["ADMIN"])
    url = reverse(
        "topografia:levantamiento",
        kwargs={"codigo": mundo["project"].codigo, "pk": mundo["lev"].pk},
    )
    assert c.get(url)["Cache-Control"] == "no-store"
    assert c.get("/proyectos/NO-EXISTE/topografia/1/")["Cache-Control"] == "no-store"
    assert "Cache-Control" not in c.get("/health/")
    assert settings.DEBUG is False
