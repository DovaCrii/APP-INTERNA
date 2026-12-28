"""Entradas hostiles (encargo 34, hallazgos 8, 9 y 11): byte NUL, usuario largo e identificadores enormes.

PostgreSQL no admite NUL en texto ni textos más largos que la columna; SQLite sí, así que aquí se exige el
rechazo explícito (422) y el largo acotado, no solo «no dar 500».
"""

from __future__ import annotations

import json

import pytest
from accounts import bloqueo
from accounts.models import Membership, User
from core.entradas import MSJ_NULO
from core.models import AuditEvent
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from registro.models import Entregable
from seguimiento import servicios
from seguimiento.models import AvanceElemento, ComentarioIncidencia, Cronograma, Incidencia

pytestmark = pytest.mark.django_db

NUL = "a\x00"
ENORME = 10**30
B = "/api/v1"


def _miembro(proyecto, nombre, rol):
    u = User.objects.create_user(nombre, password="x")
    Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


def _cliente(usuario=None) -> Client:
    c = Client(raise_request_exception=False)
    if usuario:
        c.force_login(usuario)
    return c


def _post(c, url, datos):
    return c.post(url, data=json.dumps(datos), content_type="application/json")


@pytest.fixture
def m(proyecto, linea, dv1, coordinador, autor, revisor):
    admin = _miembro(proyecto, "adm", "ADMIN")
    inc = servicios.crear_incidencia(
        proyecto, coordinador, linea, "FX-L1-S01", "DEFECTO", "t (FIXTURE)", "ALTA", autor
    )
    return {
        "p": proyecto, "inc": inc, "co": _cliente(coordinador), "pr": _cliente(autor),
        "rv": _cliente(revisor), "ad": _cliente(admin), "autor": autor,
        "S": f"{B}/proyectos/{proyecto.codigo}", "R": f"/api/proyectos/{proyecto.codigo}",
    }  # fmt: skip


def _foto():
    return (
        Incidencia.objects.count(), ComentarioIncidencia.objects.count(), Cronograma.objects.count(),
        AvanceElemento.objects.count(), Entregable.objects.count(), Membership.objects.count(),
        AuditEvent.objects.count(),
    )  # fmt: skip


def _incidencia(**cambios):
    return {
        "linea": "FX-L1", "jej_id": "FX-L1-S01", "tipo": "DEFECTO", "titulo": "t", "prioridad": "ALTA",
        "responsable": "U-0001", **cambios,
    }  # fmt: skip


#: (quién, método, ruta relativa al prefijo, cuerpo): cada campo de texto y cada ruta con NUL
CASOS_SEGUIMIENTO = [
    ("pr", "post", "/incidencias", _incidencia(**{campo: NUL}))
    for campo in ("linea", "jej_id", "tipo", "titulo", "prioridad", "responsable", "descripcion")
] + [
    ("pr", "post", "/incidencias", _incidencia(punto={"x": NUL})),
    ("pr", "post", "/incidencias", _incidencia(camara={NUL: 1})),
    ("co", "get", "/incidencias?q=%00", None),
    ("co", "get", "/incidencias?estado=%00", None),
    ("co", "get", "/incidencias?linea=%00", None),
    ("co", "get", "/incidencias?responsable=%00", None),
    ("co", "get", "/incidencias/INC-000001%00", None),
    ("pr", "post", "/incidencias/INC-000001/comentarios", {"texto": NUL}),
    ("pr", "post", "/incidencias/INC-000001/acciones/RESOLVER", {"version": 1, "resolucion": NUL}),
    ("co", "post", "/incidencias/INC-000001/acciones/DESCARTAR", {"version": 1, "motivo": NUL}),
    ("co", "post", "/incidencias/INC-000001/acciones/REASIGNAR", {"version": 1, "responsable": NUL}),
    ("co", "post", "/incidencias/INC-000001/acciones/INICIAR%00", {"version": 1}),
    ("co", "post", "/cronogramas", {"nombre_original": NUL, "contenido": "x"}),
    ("co", "post", "/cronogramas", {"nombre_original": "x.csv", "contenido": NUL}),
    ("pr", "post", "/avance", {"linea": NUL, "jej_id": "x", "completado": True, "fecha": "2026-12-01"}),
    ("pr", "post", "/avance", {"linea": "FX-L1", "jej_id": NUL, "completado": True, "fecha": "2026-12-01"}),
    ("pr", "post", "/avance",
     {"linea": "FX-L1", "jej_id": "FX-L1-S01", "completado": True, "fecha": "2026-12-01", "motivo": NUL}),
    ("rv", "post", "/avance/1/verificar", {"fecha": "2026-12-01", "motivo": NUL}),
    ("co", "post", "/avance/1/anular", {"motivo": NUL}),
    ("co", "post", "/cortes", {"linea": NUL, "cronograma_version": 1, "fecha_corte": "2026-12-04"}),
    ("co", "get", "/cortes/vista-previa?linea=%00&cronograma_version=1&fecha_corte=2026-12-04", None),
    ("co", "get", "/cortes/%00/2026-12-04", None),
    ("co", "get", "/bandeja?tramo=%00", None),
]  # fmt: skip

CASOS_REGISTRO = [
    ("co", "post", "/entregables", {"codigo": NUL, "titulo": "t"}),
    ("co", "post", "/entregables", {"codigo": "E-1", "titulo": NUL}),
    ("co", "get", "/entregables/%00/revisiones", None),
    ("co", "get", "/entregables/E-1/revisiones/%00/archivo", None),
    ("ad", "post", "/membresias", {"usuario": NUL, "rol": "REVISOR"}),
    ("ad", "post", "/membresias", {"usuario": "autor", "rol": NUL}),
]


def _enviar(c, metodo, url, cuerpo):
    return c.get(url) if metodo == "get" else _post(c, url, cuerpo)


@pytest.mark.parametrize("quien,metodo,ruta,cuerpo", CASOS_SEGUIMIENTO)
def test_nul_en_la_api_de_seguimiento_da_422_sin_cambios(m, quien, metodo, ruta, cuerpo):
    antes = _foto()
    r = _enviar(m[quien], metodo, m["S"] + ruta, cuerpo)
    assert r.status_code == 422, (r.status_code, r.content[:300])
    assert MSJ_NULO in json.dumps(r.json(), ensure_ascii=False)
    assert _foto() == antes


@pytest.mark.parametrize("quien,metodo,ruta,cuerpo", CASOS_REGISTRO)
def test_nul_en_la_api_de_registro_da_422_sin_cambios(m, quien, metodo, ruta, cuerpo):
    antes = _foto()
    r = _enviar(m[quien], metodo, m["R"] + ruta, cuerpo)
    assert r.status_code == 422, (r.status_code, r.content[:300])
    assert MSJ_NULO in json.dumps(r.json(), ensure_ascii=False)
    assert _foto() == antes


@pytest.mark.parametrize(
    "ruta", ["/api/v1/proyectos/%00/incidencias", "/api/proyectos/%00/entregables"]
)
def test_nul_en_el_codigo_de_proyecto(m, ruta):
    assert m["co"].get(ruta).status_code == 422


def test_nul_en_el_correlativo_de_una_subida(m):
    Entregable.objects.create(project=m["p"], codigo="E-1", titulo="t", creado_por=m["autor"])
    archivo = SimpleUploadedFile("a.txt", b"texto FIXTURE", content_type="text/plain")
    r = m["co"].post(
        f"{m['R']}/entregables/E-1/revisiones", {"correlativo": NUL, "archivo": archivo}
    )
    assert r.status_code == 422 and not Entregable.objects.get().revisiones.exists()


@pytest.mark.parametrize("campo", ["username", "password"])
def test_nul_al_iniciar_sesion_da_422(m, campo):
    r = _post(_cliente(), "/api/auth/login", {"username": "autor", "password": "x", campo: NUL})
    assert r.status_code == 422


@pytest.mark.parametrize(
    "datos",
    [
        {"accion": "VERIFICAR", "declaracion": "1", "fecha": "2026-12-01", "motivo": NUL},
        {
            "accion": "EMITIR",
            "linea": NUL,
            "cronograma": "1",
            "fecha": "2026-12-04",
            "entiendo": "1",
        },
    ],
    ids=["verificar", "emitir"],
)
def test_nul_en_los_envios_de_la_pantalla_de_avance(m, datos):
    AvanceElemento.objects.create(
        line_id=m["inc"].line_id, jej_id="FX-L1-S01", completado=True,
        fecha_declaracion="2026-12-01", declarado_por=m["autor"],
    )  # fmt: skip
    datos = {**datos, "declaracion": str(AvanceElemento.objects.get().pk)}
    quien = m["rv"] if datos["accion"] == "VERIFICAR" else m["co"]
    antes = _foto()
    r = quien.post(reverse("seg:avance", kwargs={"codigo": m["p"].codigo}), datos)
    assert r.status_code == 422, r.status_code
    assert _foto() == antes


@pytest.mark.parametrize("largo", [65, 100, 150, 200])
def test_usuario_largo_se_bloquea_y_su_auditoria_cabe(largo):
    nombre = "u" * largo
    c = _cliente()
    for _ in range(5):
        assert (
            _post(c, "/api/auth/login", {"username": nombre, "password": "mala"}).status_code == 401
        )
    assert _post(c, "/api/auth/login", {"username": nombre, "password": "mala"}).status_code == 429
    assert bloqueo.esta_bloqueado(nombre)
    evento = AuditEvent.objects.get(accion="LOGIN_BLOQUEADO")
    assert len(evento.objeto_id) <= AuditEvent._meta.get_field("objeto_id").max_length


@pytest.mark.parametrize(
    "quien,metodo,ruta,cuerpo",
    [
        ("co", "get", f"/incidencias?responsable=U-{ENORME}", None),
        ("co", "get", f"/incidencias/INC-{ENORME}", None),
        ("pr", "post", "/incidencias", _incidencia(responsable=f"U-{ENORME}")),
        ("co", "post", "/incidencias/INC-000001/acciones/REASIGNAR",
         {"version": 1, "responsable": f"U-{ENORME}"}),
        ("co", "post", "/incidencias/INC-000001/acciones/INICIAR", {"version": ENORME}),
        ("rv", "post", f"/avance/{ENORME}/verificar", {"fecha": "2026-12-01"}),
        ("co", "post", f"/avance/{ENORME}/anular", {"motivo": "x"}),
        ("co", "post", "/cortes", {"linea": "FX-L1", "cronograma_version": ENORME, "fecha_corte": "2026-12-04"}),
        ("co", "get", f"/cortes/vista-previa?linea=FX-L1&cronograma_version={ENORME}&fecha_corte=2026-12-04", None),
        ("pr", "get", f"/bandeja?desde={ENORME}&limite={ENORME}", None),
    ],
)  # fmt: skip
def test_identificador_enorme_no_da_500(m, quien, metodo, ruta, cuerpo):
    antes = _foto()
    r = _enviar(m[quien], metodo, m["S"] + ruta, cuerpo)
    assert r.status_code < 500, (r.status_code, r.content[:300])
    assert _foto() == antes


@pytest.mark.parametrize("ruta", [f"/api/v1/notificaciones/{ENORME}/leer"])
def test_notificacion_enorme_no_da_500(m, ruta):
    assert m["co"].post(ruta).status_code < 500


@pytest.mark.parametrize("consulta", ["", f"?responsable=U-{ENORME}", f"?pagina={ENORME}"])
def test_pantallas_con_identificador_enorme_no_dan_500(m, consulta):
    base = f"/proyectos/{m['p'].codigo}/seguimiento/incidencias/"
    assert m["co"].get(base + consulta).status_code < 500
    assert m["co"].get(f"{base}{ENORME}/").status_code < 500


# --- sustitutos Unicode sueltos (E41 T4, hallazgo A-05): U+D800 a U+DFFF no se pueden guardar ni mostrar ------

SUSTITUTO = "a\ud800"
#: texto válido que no debe rechazarse (tildes, ñ, emoji y plano suplementario)
VALIDO = "ñandú á é \U0001f600 \U00010348"


def _cambiar(valor, nuevo):
    if isinstance(valor, dict):
        return {k: _cambiar(v, nuevo) for k, v in valor.items()}
    return nuevo if valor == NUL else valor


def _casos_con_cuerpo(casos):
    return [c for c in casos if c[3] is not None and _cambiar(c[3], None) != c[3]]


@pytest.mark.parametrize(
    "prefijo,quien,metodo,ruta,cuerpo",
    [("S", *c) for c in _casos_con_cuerpo(CASOS_SEGUIMIENTO)]
    + [("R", *c) for c in _casos_con_cuerpo(CASOS_REGISTRO)],
)
def test_un_sustituto_suelto_da_422_sin_cambios(m, prefijo, quien, metodo, ruta, cuerpo):
    antes = _foto()
    r = _enviar(m[quien], metodo, m[prefijo] + ruta, _cambiar(cuerpo, SUSTITUTO))
    assert r.status_code == 422, (r.status_code, r.content[:300])
    assert _foto() == antes


@pytest.mark.parametrize("campo", ["username", "password"])
def test_un_sustituto_al_iniciar_sesion_por_la_api_da_422(m, campo):
    datos = {"username": "autor", "password": "x", campo: SUSTITUTO}
    assert _post(_cliente(), "/api/auth/login", datos).status_code == 422


def test_el_texto_valido_se_acepta_igual(m):
    r = _post(m["co"], m["R"] + "/entregables", {"codigo": "FX-E9", "titulo": VALIDO})
    assert r.status_code == 201, r.content[:300]
    assert Entregable.objects.get(codigo="FX-E9").titulo == VALIDO
