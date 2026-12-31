"""Subida reanudable desde la web (encargo 66, T5; ADR 0055). Solo datos FIXTURE."""

from __future__ import annotations

import hashlib
import json

import pytest
from accounts.models import Membership
from core.models import AuditEvent
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse
from visor import cargas
from visor.models import Carga

from tests.viewer.ayudas import armar_mundo, cliente, persona

PARTE = 1000  # FIXTURE: partes chicas para recorrer la reanudación


@pytest.fixture
def mundo(db, tmp_path, settings, monkeypatch):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    settings.CARGAS_DIR = tmp_path / "cargas"
    settings.CONVERSION_DIR = tmp_path / "conversion"
    settings.DISCO_RESERVA_GB = 0
    monkeypatch.setattr(cargas, "PARTE_BYTES", PARTE)
    return armar_mundo(tmp_path, settings)


def contenido(n=2500, magia=b"LASF", semilla=b"a") -> bytes:
    cuerpo = hashlib.shake_256(semilla).digest(n)
    return magia + cuerpo[len(magia) :]


def pedido(datos: bytes, **cambios) -> dict:
    base = {
        "tipo": "NUBE", "carpeta": "02 Nubes/Patio", "nombre": "Patio sur", "datos_prueba": True,
        "unidad": "METRO", "fuente_unidad": "FIXTURE",
        "archivos": [{"nombre": "patio.laz", "tamano": len(datos)}],
    }  # fmt: skip
    base.update(cambios)
    return base


def url(nombre, mundo, carga=None, codigo=None):
    args = [codigo or mundo["project"].codigo] + ([carga] if carga else [])
    return reverse(f"visor:carga_{nombre}", args=args)


def crear(c, mundo, cuerpo, codigo=None):
    return c.post(url("crear", mundo, codigo=codigo), json.dumps(cuerpo), "application/json")


def parte(c, mundo, ident, datos, posicion, *, sha=None, anterior=None, archivo=None, trozo=None):
    trozo = datos[posicion : posicion + PARTE] if trozo is None else trozo
    if anterior is None and posicion:
        anterior = hashlib.sha256(datos[max(posicion - PARTE, 0) : posicion]).hexdigest()
    return c.post(
        url("parte", mundo, ident),
        trozo,
        "application/octet-stream",
        headers={
            "X-Archivo": archivo or "original.laz",
            "X-Posicion": str(posicion),
            "X-SHA256": sha or hashlib.sha256(trozo).hexdigest(),
            "X-SHA256-Anterior": anterior or "",
        },
    )


def subir(c, mundo, ident, datos, **kw):
    for p in range(0, len(datos), PARTE):
        r = parte(c, mundo, ident, datos, p, **kw)
        assert r.status_code == 200, r.content
    return r


def en_disco(mundo, ident, nombre="original.laz"):
    return cargas.recibiendo(Carga.objects.get(uuid=ident)) / nombre


def nueva(c, mundo, datos, **cambios) -> str:
    r = crear(c, mundo, pedido(datos, **cambios))
    assert r.status_code == 201, r.content
    return r.json()["id"]


def test_interrumpir_reanudar_y_terminar_da_el_mismo_archivo(mundo):
    datos = contenido()
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, datos)
    assert parte(c, mundo, ident, datos, 0).status_code == 200
    # otra sesión (venció la anterior): pregunta lo recibido y sigue
    c2 = cliente(mundo["publicador"])
    estado = c2.get(url("estado", mundo, ident)).json()
    archivo = estado["archivos"][0]
    assert archivo["recibido"] == PARTE and estado["parte_bytes"] == PARTE
    assert archivo["ultima"] == {"desde": 0, "sha256": hashlib.sha256(datos[:PARTE]).hexdigest()}
    assert c2.post(url("terminar", mundo, ident)).status_code == 409  # faltan datos
    for p in (1000, 2000):
        assert parte(c2, mundo, ident, datos, p).status_code == 200
    r = c2.post(url("terminar", mundo, ident))
    assert r.status_code == 200 and r.json()["estado"] == "EN_COLA"
    assert c2.post(url("terminar", mundo, ident)).status_code == 200  # repetir no cambia nada
    assert en_disco(mundo, ident).read_bytes() == datos


def test_parte_alterada_repetida_o_fuera_de_orden_no_cambia_el_archivo(mundo):
    datos = contenido()
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, datos)
    assert parte(c, mundo, ident, datos, 0).status_code == 200
    casos = [
        (parte(c, mundo, ident, datos, 1000, sha="0" * 64), 422),  # alterada
        (parte(c, mundo, ident, datos, 0), 409),  # repetida
        (parte(c, mundo, ident, datos, 2000), 409),  # fuera de orden
        (parte(c, mundo, ident, datos, 1000, trozo=datos[1000:1500]), 422),  # corta
        (parte(c, mundo, ident, datos, 1000, archivo="otro.bin"), 404),
    ]
    for r, codigo in casos:
        assert r.status_code == codigo, r.content
        assert en_disco(mundo, ident).read_bytes() == datos[:PARTE]
    assert casos[1][0].json()["recibido"] == PARTE
    assert Carga.objects.get(uuid=ident).archivos.get().recibido == PARTE


def test_reanudar_con_otro_archivo_del_mismo_nombre_y_tamano_se_rechaza(mundo):
    datos, otro = contenido(), contenido(semilla=b"b")
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, datos)
    assert parte(c, mundo, ident, datos, 0).status_code == 200
    r = parte(c, mundo, ident, otro, 1000)
    assert r.status_code == 422 and "mismo archivo" in r.json()["error"]
    assert en_disco(mundo, ident).read_bytes() == datos[:PARTE]


@pytest.mark.parametrize(
    ("nombre", "tipo", "comienzo"),
    [
        ("foto.laz", "NUBE", b"\x89PNG\r\n"),
        ("caja.las", "NUBE", b"PK\x03\x04"),
        ("foto.e57", "NUBE", b"LASF"),
        ("caja.ifc", "IFC", b"PK\x03\x04"),
    ],
)
def test_archivo_renombrado_se_rechaza_en_la_primera_parte(mundo, nombre, tipo, comienzo):
    datos = contenido(magia=comienzo)
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, datos, tipo=tipo, archivos=[{"nombre": nombre, "tamano": len(datos)}])
    fijo = "original" + nombre[nombre.index(".") :]
    r = parte(c, mundo, ident, datos, 0, archivo=fijo)
    assert r.status_code == 422 and not en_disco(mundo, ident, fijo).exists()


def test_contenido_falso_queda_cancelada_y_no_cuenta_como_abierta(mundo, settings):
    settings.CARGA_ABIERTAS_MAX = 1
    datos = contenido(magia=b"PK\x03\x04")
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, datos)
    r = parte(c, mundo, ident, datos, 0)
    assert r.status_code == 422 and "no corresponde" in r.json()["error"]
    carga = Carga.objects.get(uuid=ident)
    assert carga.estado == "CANCELADA" and "no corresponde" in carga.motivo
    assert not en_disco(mundo, ident).exists()
    assert crear(c, mundo, pedido(contenido(), nombre="Otra")).status_code == 201
    assert AuditEvent.objects.filter(accion="CARGA_RECHAZADA").count() == 1


def test_solo_el_autor_continua_y_el_administrador_puede_quitar(mundo):
    datos = contenido()
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, datos)
    assert parte(c, mundo, ident, datos, 0).status_code == 200
    otro = persona("fx-otro-publica")
    Membership.objects.create(user=otro, project=mundo["project"], rol="COORDINADOR")
    admin = cliente(mundo["admin"])
    for quien in (cliente(otro), admin):  # nadie continúa la subida de otra persona
        assert parte(quien, mundo, ident, datos, PARTE).status_code == 403
        assert quien.post(url("terminar", mundo, ident)).status_code == 403
    for accion in ("cancelar", "reintentar"):
        assert cliente(otro).post(url(accion, mundo, ident)).status_code == 403
    carga = Carga.objects.get(uuid=ident)
    assert carga.estado == "SUBIENDO" and en_disco(mundo, ident).read_bytes() == datos[:PARTE]
    assert admin.post(url("cancelar", mundo, ident)).status_code == 200


def test_el_nombre_de_la_persona_no_llega_a_una_ruta(mundo, tmp_path):
    datos = contenido(500)
    c = cliente(mundo["publicador"])
    malo = "../../fuera\n<b>.laz"
    ident = nueva(c, mundo, datos, archivos=[{"nombre": malo, "tamano": len(datos)}])
    subir(c, mundo, ident, datos)
    archivo = Carga.objects.get(uuid=ident).archivos.get()
    assert archivo.ruta == "original.laz" and archivo.nombre_original == ".._.._fuera_<b>.laz"
    hechos = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.laz"))
    assert hechos == [f"cargas/recibiendo/{ident}/original.laz"]


@pytest.mark.parametrize(
    "cambios",
    [
        {"nombre": "a/b"},
        {"carpeta": "../x"},
        {"carpeta": "1/2/3/4/5/6"},
        {"unidad": ""},
        {"fuente_unidad": ""},
        {"datos_prueba": False},
        {"tipo": "ZIP"},
        {"nueva_version": "si"},
        {"archivos": []},
        {"archivos": [{"nombre": "a.zip", "tamano": 10}]},
        {"archivos": [{"nombre": "a.laz", "tamano": 2 * cargas.GB}]},  # sobre el máximo (1 GB)
        {"archivos": [{"nombre": "a.laz", "tamano": True}]},
        {"tipo": "OCTREE", "archivos": [{"nombre": "octree.bin", "tamano": 1}]},
        {
            "tipo": "OCTREE",
            "archivos": [{"nombre": n, "tamano": 1} for n in (*cargas.OCTREE, "extra.bin")],
        },
        {"nombre": "Patio norte", "carpeta": "02 Nubes/Patio"},  # ya existe y no es nueva versión
    ],
)
def test_pedido_no_valido_no_deja_filas(mundo, cambios):
    r = crear(cliente(mundo["publicador"]), mundo, pedido(contenido(), **cambios))
    assert r.status_code == 422, r.content
    assert not Carga.objects.exists()


def test_limites_de_cargas_abiertas_cuota_y_disco(mundo, settings):
    c = cliente(mundo["publicador"])
    datos = contenido(500)
    primera = nueva(c, mundo, datos)
    nueva(c, mundo, datos, nombre="Dos")
    assert crear(c, mundo, pedido(datos, nombre="Tres")).status_code == 409  # máximo 2 abiertas
    assert c.post(url("cancelar", mundo, primera)).status_code == 200
    settings.CARGA_CUOTA_PROYECTO_GB = 0
    r = crear(c, mundo, pedido(datos, nombre="Tres"))
    assert r.status_code == 422 and "espacio del proyecto" in r.json()["error"]
    settings.CARGA_CUOTA_PROYECTO_GB = 2
    settings.DISCO_RESERVA_GB = 10**9
    assert crear(c, mundo, pedido(datos, nombre="Tres")).status_code == 507
    assert Carga.objects.count() == 2


def test_nombre_repetido_de_una_carga_viva_se_rechaza(mundo):
    datos = contenido(500)
    c = cliente(mundo["publicador"])
    primera = nueva(c, mundo, datos)
    r = crear(c, mundo, pedido(datos, carpeta="02 nubes/PATIO", nombre="patio SUR"))
    assert r.status_code == 409 and "Ya hay otra carga" in r.json()["error"]
    assert Carga.objects.count() == 1
    assert c.post(url("cancelar", mundo, primera)).status_code == 200
    nueva(c, mundo, datos)  # ya no está viva


def test_sin_conversion_de_nubes_se_rechaza_en_la_api(mundo, settings):
    settings.CONVERSION_NUBES = False
    c = cliente(mundo["publicador"])
    r = crear(c, mundo, pedido(contenido(500)))
    assert r.status_code == 422 and "no convierte nubes" in r.json()["error"]
    assert not Carga.objects.exists()
    octree = [{"nombre": n, "tamano": 1} for n in cargas.OCTREE]
    assert crear(c, mundo, pedido(b"", tipo="OCTREE", archivos=octree)).status_code == 201


def test_la_cuota_suma_paquetes_originales_y_cargas(mundo):
    base = cargas.uso_proyecto(mundo["project"])
    assert base == sum(a["tamano_bytes"] for a in mundo["paquete"].manifiesto["archivos"])
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, contenido(500))
    assert cargas.uso_proyecto(mundo["project"]) == base + 500
    c.post(url("cancelar", mundo, ident))
    assert cargas.uso_proyecto(mundo["project"]) == base


def test_permisos_de_toda_ruta(mundo, settings):
    datos = contenido(500)
    ident = nueva(cliente(mundo["publicador"]), mundo, datos)
    sin_aprobar = get_user_model().objects.create_user("fx-nuevo", password="x", tipo=None)
    nuevas = [("estado", "get"), ("terminar", "post"), ("cancelar", "post"), ("reintentar", "post")]
    casos = [
        (Client(), 401),
        (cliente(sin_aprobar), 404),  # no es miembro: no se revela el proyecto (ADR 0043)
        (cliente(mundo["revisor"]), 403),
        (cliente(mundo["vecino"]), 404),
        (cliente(persona("fx-suelto")), 404),
    ]
    for c, codigo in casos:
        assert crear(c, mundo, pedido(datos, nombre="X")).status_code == codigo
        assert parte(c, mundo, ident, datos, 0).status_code == codigo
        for nombre, metodo in nuevas:
            assert getattr(c, metodo)(url(nombre, mundo, ident)).status_code == codigo, nombre
    # con membresía pero sin aprobar (tipo sin asignar): 403
    Membership.objects.create(user=sin_aprobar, project=mundo["project"], rol="COORDINADOR")
    assert crear(cliente(sin_aprobar), mundo, pedido(datos, nombre="X")).status_code == 403
    carga = Carga.objects.get()
    assert carga.estado == "SUBIENDO" and carga.archivos.get().recibido == 0
    # el vecino publica en SU proyecto, pero la carga de otro no existe ahí
    vecino = cliente(mundo["vecino"])
    r = vecino.get(url("estado", mundo, ident, codigo=mundo["ajeno"].codigo))
    assert r.status_code == 404
    settings.CARGA_WEB = False
    assert crear(cliente(mundo["publicador"]), mundo, pedido(datos)).status_code == 404


def test_sin_csrf_no_se_crea(mundo):
    c = Client(enforce_csrf_checks=True)
    c.force_login(mundo["publicador"])
    assert crear(c, mundo, pedido(contenido())).status_code == 403
    assert not Carga.objects.exists()


def test_proyecto_cerrado_no_recibe(mundo):
    datos = contenido(500)
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, datos)
    mundo["project"].estado = "CERRADO"
    mundo["project"].save()
    assert crear(c, mundo, pedido(datos, nombre="X")).status_code == 422
    assert parte(c, mundo, ident, datos, 0).status_code == 422
    assert not en_disco(mundo, ident).exists()


def test_cancelar_y_reintentar_solo_desde_su_estado(mundo):
    datos = contenido(500)
    c = cliente(mundo["publicador"])
    ident = nueva(c, mundo, datos)
    assert c.post(url("reintentar", mundo, ident)).status_code == 409
    subir(c, mundo, ident, datos)
    c.post(url("terminar", mundo, ident))
    Carga.objects.filter(uuid=ident).update(estado="FALLO", motivo="FIXTURE")
    r = c.post(url("reintentar", mundo, ident))
    assert r.status_code == 200 and r.json()["estado"] == "EN_COLA" and r.json()["motivo"] == ""
    Carga.objects.filter(uuid=ident).update(estado="PUBLICADA")
    assert c.post(url("cancelar", mundo, ident)).status_code == 409
    assert parte(c, mundo, ident, datos, 0).status_code == 409
