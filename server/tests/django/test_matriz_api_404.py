"""Matriz actor × ruta de las API (ADR 0043 D1, errata E4 de las fichas del piloto LAN).

- Sin sesión: 401, igual con proyecto real o inexistente.
- No miembro o proyecto inexistente: 404 con cuerpo idéntico en las dos API.
- Miembro sin la acción: 403, como antes. Miembro con la acción: ni 401, ni 403, ni el 404 de no miembro
  (salvo el Mandante en `_OCULTAS_AL_MANDANTE`).

Toda ruta publicada debe estar en `RUTAS` o en `SIN_PROYECTO`: una ruta nueva sin clasificar hace fallar.
Todo FIXTURE: contenidos sintéticos, sin datos reales.
"""

from __future__ import annotations

import datetime as dt
import json

import pytest
from accounts import roles
from accounts.models import Membership, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import JsonResponse
from django.test import Client
from jej_kernel import contratos
from projects.models import Project
from registro import servicios as registro
from registro.api import api as api_registro
from seguimiento import cronograma as crono
from seguimiento import servicios as seguimiento
from seguimiento.api import api as api_seguimiento
from seguimiento.models import CorteAvance

pytestmark = pytest.mark.django_db

NO_ENCONTRADA = {"detalle": "No encontrada."}
PDF = b"%PDF-1.4\n% FIXTURE sintetico, sin datos reales\n1 0 obj<<>>endobj\n%%EOF\n"
CSV = (contratos.DIR_FIXTURES / "cronograma" / "fx_cronograma.csv").read_text(encoding="utf-8")
FECHA = "2026-01-02"  # FIXTURE


def _sin(accion: str) -> set[str]:
    return set(roles.ROLES) - roles.roles_con(accion)


_R = "/api/proyectos/{codigo}"
_S = "/api/v1/proyectos/{codigo}"
_E = _R + "/entregables/{ecodigo}/revisiones"
_I = _S + "/incidencias/{inc}"
_MANDANTE = {roles.CLIENTE_OBSERVADOR}

#: (método, ruta) -> (cuerpo o consulta, roles de miembro que reciben 403)
RUTAS: dict[tuple[str, str], tuple[dict | None, set[str]]] = {
    ("get", _R + "/entregables"): (None, _sin("registro.ver")),
    ("post", _R + "/entregables"): (
        {"codigo": "FX-E2", "titulo": "t"},
        _sin("registro.crear_entregable"),
    ),
    ("get", _E): (None, _sin("registro.ver")),
    ("post", _E): ({"correlativo": "P02"}, _sin("registro.subir_revision")),
    ("get", _E + "/{correlativo}/archivo"): (None, _sin("registro.descargar")),
    ("get", _R + "/membresias"): (None, _sin("administracion.membresias")),
    ("post", _R + "/membresias"): (
        {"usuario": "nadie", "rol": "REVISOR"},
        _sin("administracion.membresias"),
    ),
    ("get", _S + "/incidencias"): (None, set()),
    ("post", _S + "/incidencias"): (
        {
            "linea": "NO",
            "jej_id": "x",
            "tipo": "DEFECTO",
            "titulo": "t",
            "prioridad": "ALTA",
            "responsable": "U-0001",
        },
        set(),
    ),  # fmt: skip
    ("get", _I): (None, set()),
    # COMPARTIR sin confirmar: quien tiene permiso recibe 422 y nadie cambia la incidencia
    ("post", _I + "/acciones/{accion}"): (
        {"version": 1},
        set(roles.ROLES) - {roles.COORDINADOR, roles.DIRECCION} - _MANDANTE,  # Mandante: 404
    ),
    # incidencia interna: el Mandante recibe 404 (ADR 0030), no 403
    ("post", _I + "/comentarios"): ({"texto": "x"}, {roles.ADMIN}),
    ("get", _S + "/bandeja"): (None, {roles.ADMIN, roles.CLIENTE_OBSERVADOR}),
    ("post", _S + "/cronogramas"): (
        {"nombre_original": "x.csv", "contenido": "mal"},
        _sin("seguimiento.importar_cronograma"),
    ),
    ("get", _S + "/cronogramas"): (None, _sin("seguimiento.ver_avance")),
    ("post", _S + "/avance"): (
        {"linea": "FX-L1", "jej_id": "FX-NO", "completado": True, "fecha": FECHA},
        _sin("seguimiento.declarar_avance"),
    ),
    ("post", _S + "/avance/{aid}/verificar"): (
        {"fecha": FECHA},
        _sin("seguimiento.verificar_avance"),
    ),
    ("post", _S + "/avance/{aid}/anular"): ({"motivo": ""}, _sin("seguimiento.anular_avance")),
    ("post", _S + "/cortes"): (
        {"linea": "FX-L1", "cronograma_version": 1, "fecha_corte": "2099-01-01"},
        _sin("seguimiento.emitir_corte"),
    ),
    ("get", _S + "/cortes/vista-previa"): (
        {"linea": "FX-L1", "cronograma_version": 1, "fecha_corte": FECHA},
        _sin("seguimiento.ver_avance"),
    ),
    ("get", _S + "/cortes"): (None, _sin("seguimiento.ver_avance")),
    ("get", _S + "/cortes/{linea}/{fecha}"): (None, _sin("seguimiento.ver_avance")),
}

#: El Mandante es miembro, pero una incidencia no compartida le da el mismo 404 (ADR 0030).
_OCULTAS_AL_MANDANTE = {
    ("get", _I),
    ("post", _I + "/acciones/{accion}"),
    ("post", _I + "/comentarios"),
}

#: Actores que deben recibir el 404 de no miembro.
AJENOS = ("NO_MIEMBRO", "SUPERUSUARIO_SIN_MEMBRESIA", "MIEMBRO_DE_OTRO_PROYECTO")

#: Rutas que no reciben un proyecto: (método, ruta) -> exige sesión.
SIN_PROYECTO: dict[tuple[str, str], bool] = {
    ("get", "/api/auth/csrf"): False,
    ("post", "/api/auth/login"): False,
    ("post", "/api/auth/logout"): True,
    ("get", "/api/v1/notificaciones"): True,  # filtra por membresía vigente
    ("post", "/api/v1/notificaciones/{nid}/leer"): True,  # ajena o inexistente -> 404
    ("post", "/api/v1/notificaciones/leer_todas"): True,
}


@pytest.fixture(autouse=True)
def _almacen(settings, tmp_path):
    settings.ALMACEN_DIR = tmp_path / "almacen"


def _usuario(nombre, proyecto=None, rol=None, **extra):
    u = User.objects.create_user(nombre, password="x", **extra)
    if rol:
        Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


@pytest.fixture
def mundo(proyecto, linea, dv1, autor, coordinador):
    """Todos los subrecursos existen: así un 404 a un no miembro no puede venir de que falten."""
    e = registro.crear_entregable(proyecto, coordinador, "FX-ENT-1", "Entregable fixture")
    archivo = SimpleUploadedFile("plano.pdf", PDF, content_type="application/pdf")
    registro.subir_revision(e, coordinador, "P01", archivo)
    seguimiento.crear_incidencia(
        proyecto, autor, linea, "FX-L1-S04", "DEFECTO", "t (FIXTURE)", "ALTA", autor
    )
    cr = crono.importar_cronograma(proyecto, coordinador, CSV, "x.csv")
    avance = crono.declarar_avance(
        proyecto, autor, linea, "FX-L1-S04", True, dt.date.fromisoformat(FECHA)
    )
    CorteAvance.objects.create(
        project=proyecto, line=linea, cronograma=cr, design_version=dv1,
        fecha_corte=dt.date.fromisoformat(FECHA), resultado={"estado": "FIXTURE"},
        resultado_sha256="0" * 64, emitido_por=coordinador,
    )  # fmt: skip
    actores = {r: _usuario(f"m-{r.lower()}", proyecto, r) for r in roles.ROLES}
    actores["NO_MIEMBRO"] = _usuario("ajeno")
    actores["SUPERUSUARIO_SIN_MEMBRESIA"] = _usuario("super", is_superuser=True, is_staff=True)
    otro = Project.objects.create(codigo="FX-OTRO", nombre="Otro (FIXTURE)")
    actores["MIEMBRO_DE_OTRO_PROYECTO"] = _usuario("de-otro", otro, roles.ADMIN)
    return {
        "codigo": proyecto.codigo,
        "actores": actores,
        "params": {
            "ecodigo": "FX-ENT-1",
            "correlativo": "P01",
            "inc": "INC-000001",
            "accion": "COMPARTIR",
            "aid": avance.pk,
            "linea": linea.codigo,
            "fecha": FECHA,
            "nid": 1,
        },
    }


def _cliente(usuario=None) -> Client:
    c = Client()
    if usuario is not None:
        c.force_login(usuario)
    return c


def _pedir(cliente, mundo, ruta, codigo=None):
    metodo, plantilla = ruta
    url = plantilla.format(codigo=codigo or mundo["codigo"], **mundo["params"])
    datos = RUTAS[ruta][0] if ruta in RUTAS else None
    if metodo == "get":
        return cliente.get(url, datos or {})
    if ruta == ("post", _E):  # multipart
        archivo = SimpleUploadedFile("plano.pdf", PDF, content_type="application/pdf")
        return cliente.post(url, {**datos, "archivo": archivo})
    return cliente.post(url, json.dumps(datos or {}), content_type="application/json")


def _verificar_aislamiento(mundo, ruta, actor):
    cliente = _cliente(mundo["actores"][actor])
    real = _pedir(cliente, mundo, ruta)
    falso = _pedir(cliente, mundo, ruta, codigo="NO-EXISTE")
    for r in (real, falso):
        assert r.status_code == 404, f"{actor} {ruta}: {r.status_code}"
        assert r.json() == NO_ENCONTRADA, f"{actor} {ruta}: {r.json()}"


def test_toda_ruta_publicada_esta_clasificada():
    publicadas = {
        (metodo, ruta)
        for api in (api_registro, api_seguimiento)
        for ruta, ops in api.get_openapi_schema()["paths"].items()
        for metodo in ops
    }
    assert publicadas == set(RUTAS) | set(SIN_PROYECTO)


@pytest.mark.parametrize("ruta", list(RUTAS), ids=lambda r: f"{r[0]} {r[1]}")
def test_sin_sesion_401_sin_mirar_el_proyecto(mundo, ruta):
    real = _pedir(_cliente(), mundo, ruta)
    falso = _pedir(_cliente(), mundo, ruta, codigo="NO-EXISTE")
    assert real.status_code == falso.status_code == 401
    assert real.json() == falso.json()


@pytest.mark.parametrize("ruta", list(RUTAS), ids=lambda r: f"{r[0]} {r[1]}")
def test_no_miembro_404_igual_a_proyecto_inexistente(mundo, ruta):
    for actor in AJENOS:
        _verificar_aislamiento(mundo, ruta, actor)


@pytest.mark.parametrize("ruta", list(RUTAS), ids=lambda r: f"{r[0]} {r[1]}")
def test_miembro_403_solo_sin_la_accion(mundo, ruta):
    denegados = RUTAS[ruta][1]
    for rol in roles.ROLES:
        cliente = _cliente(mundo["actores"][rol])
        real = _pedir(cliente, mundo, ruta)
        estado = real.status_code
        if rol in denegados:
            assert estado == 403, f"{rol} {ruta}: {estado}"
        else:
            assert estado not in (401, 403), f"{rol} {ruta}: {estado}"
            no_encontrada = estado == 404 and real.json() == NO_ENCONTRADA
            oculta = rol == roles.CLIENTE_OBSERVADOR and ruta in _OCULTAS_AL_MANDANTE
            assert no_encontrada == oculta, f"{rol} {ruta}: {estado}"
        # miembro que pide un proyecto inexistente: 404, tenga o no la acción en el suyo
        falso = _pedir(cliente, mundo, ruta, codigo="NO-EXISTE")
        assert falso.status_code == 404 and falso.json() == NO_ENCONTRADA, f"{rol} {ruta}"


@pytest.mark.parametrize("ruta", [r for r, sesion in SIN_PROYECTO.items() if sesion], ids=str)
def test_sin_proyecto_exige_sesion(mundo, ruta):
    assert _pedir(_cliente(), mundo, ruta).status_code == 401


def _operacion(ruta):
    """Operación que atiende la ruta (ninja clona las de cada router al publicar las URL)."""
    metodo, plantilla = ruta
    api, prefijo = (
        (api_seguimiento, "/api/v1") if plantilla.startswith("/api/v1/") else (api_registro, "/api")
    )
    for router in api._get_bound_routers():
        for camino, vista in router.path_operations.items():
            completo = "/".join(
                p.strip("/") for p in (prefijo, router.prefix, camino) if p.strip("/")
            )
            for op in vista.operations:
                if "/" + completo == plantilla and metodo.upper() in op.methods:
                    return op
    raise LookupError(ruta)


@pytest.mark.parametrize("ruta", list(RUTAS), ids=lambda r: f"{r[0]} {r[1]}")
def test_control_negativo_una_ruta_sin_proteccion_hace_fallar(mundo, ruta, monkeypatch):
    monkeypatch.setattr(_operacion(ruta), "view_func", lambda request, **kw: JsonResponse({}))
    with pytest.raises(AssertionError):
        _verificar_aislamiento(mundo, ruta, "NO_MIEMBRO")
