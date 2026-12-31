"""Mover, renombrar y destino estable (adenda 2 de la ficha E66, etapa B). Solo datos FIXTURE."""

from __future__ import annotations

import pytest
from core.models import AuditEvent
from django.urls import reverse
from projects.models import Project
from visor import cargas, cola, servicios
from visor.models import ArchivoVisor, Carga, Carpeta, PaqueteVisor
from visor.servicios import ErrorVisor

from tests.viewer.ayudas import armar_mundo, cliente
from tests.viewer.test_cargas import contenido, crear, pedido
from tests.viewer.test_cola import convertir, en_cola


@pytest.fixture
def mundo(db, tmp_path, settings, monkeypatch):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    settings.CARGAS_DIR = tmp_path / "cargas"
    settings.CONVERSION_DIR = tmp_path / "conversion"
    settings.DISCO_RESERVA_GB = 0
    monkeypatch.setattr(cargas, "PARTE_BYTES", 1000)
    return armar_mundo(tmp_path, settings)


def _ruta(mundo, nombre, *args):
    return reverse(f"visor:{nombre}", args=["FX-VIS", *args])


def _organizar(mundo, u, nombre, carpeta):
    datos = {"nombre": nombre, "carpeta": carpeta.pk}
    return cliente(u).post(_ruta(mundo, "organizar", mundo["archivo"].pk), datos)


def _otra(mundo, nombre="Destino"):
    return servicios.crear_carpeta(mundo["project"], mundo["publicador"], nombre)


def test_mover_y_renombrar_mientras_se_convierte_da_la_version_2_sin_duplicado(mundo, settings):
    carga = en_cola(mundo, carpeta="02 Nubes/Patio", nombre="Patio norte", nueva_version=True)
    assert carga.archivo_destino == mundo["archivo"]
    cola.pasada()
    assert (
        _organizar(mundo, mundo["publicador"], "Patio renombrado", _otra(mundo)).status_code == 302
    )
    convertir(carga, settings)
    cola.pasada()
    carga.refresh_from_db()
    assert carga.estado == "PUBLICADA", carga.motivo
    assert ArchivoVisor.objects.count() == 1
    a = ArchivoVisor.objects.get()
    assert (a.nombre, a.carpeta.nombre) == ("Patio renombrado", "Destino")
    assert [p.version for p in a.paquetes.order_by("version")] == [1, 2]


def test_version_nueva_sin_destino_falla_y_no_crea_nada(mundo, settings):
    carga = en_cola(mundo, carpeta="02 Nubes/Patio", nombre="Patio norte", nueva_version=True)
    Carga.objects.filter(pk=carga.pk).update(
        archivo_destino=None
    )  # como una anterior a la migración
    cola.pasada()
    _organizar(mundo, mundo["publicador"], "Patio renombrado", mundo["carpeta"])
    antes = (ArchivoVisor.objects.count(), PaqueteVisor.objects.count())
    convertir(carga, settings)
    cola.pasada()
    carga.refresh_from_db()
    assert carga.estado == "FALLO" and "Descártela y súbala de nuevo." in carga.motivo, carga.motivo
    assert (ArchivoVisor.objects.count(), PaqueteVisor.objects.count()) == antes


def test_la_carga_repetida_se_detecta_aunque_renombren_la_carpeta(mundo):
    en_cola(mundo, carpeta="02 Nubes/Patio", nombre="Gemela")
    servicios.renombrar_carpeta(mundo["carpeta"], mundo["publicador"], "Patio 2026")
    c = cliente(mundo["publicador"])
    r = crear(c, mundo, pedido(contenido(), carpeta="02 Nubes/Patio 2026", nombre="Gemela"))
    assert r.status_code == 409, r.content
    r = crear(c, mundo, pedido(contenido(), carpeta="02 Nubes/Otra", nombre="Gemela"))
    assert r.status_code == 201, r.content  # control: otra carpeta sí


def test_renombrar_la_carpeta_de_una_carga_nueva_no_la_duplica(mundo, settings):
    carga = en_cola(mundo, nombre="Patio sur")
    assert carga.carpeta_destino == mundo["carpeta"]
    cola.pasada()
    servicios.renombrar_carpeta(mundo["carpeta"], mundo["publicador"], "Patio 2026")
    n = Carpeta.objects.count()
    convertir(carga, settings)
    cola.pasada()
    assert Carpeta.objects.count() == n
    assert ArchivoVisor.objects.get(nombre="Patio sur").carpeta.nombre == "Patio 2026"


def test_sin_carpeta_se_guarda_en_nubes_o_modelos(mundo, settings):
    carga = en_cola(mundo, carpeta="", nombre="Sola")
    assert carga.carpeta == "Nubes"


def test_nueva_version_de_un_archivo_que_ya_no_esta_ahi_se_rechaza(mundo):
    _organizar(mundo, mundo["publicador"], "Otro nombre", mundo["carpeta"])
    r = crear(
        cliente(mundo["publicador"]), mundo,
        pedido(contenido(), nombre="Patio norte", nueva_version=True),
    )  # fmt: skip
    assert r.status_code == 422 and "ya no está ahí" in r.json()["error"]
    assert not Carga.objects.exists()


def test_organizar_audita_y_no_toca_versiones(mundo):
    destino = _otra(mundo)
    uuids = list(PaqueteVisor.objects.values_list("uuid", flat=True))
    assert _organizar(mundo, mundo["publicador"], "Nuevo", destino).status_code == 302
    ev = AuditEvent.objects.get(accion="ARCHIVO_ORGANIZADO")
    assert ev.antes == {"nombre": "Patio norte", "carpeta": mundo["carpeta"].pk}
    assert ev.despues == {"nombre": "Nuevo", "carpeta": destino.pk}
    assert list(PaqueteVisor.objects.values_list("uuid", flat=True)) == uuids


def test_nombre_repetido_da_422_y_no_cambia(mundo, settings):
    destino = _otra(mundo)
    otro = ArchivoVisor.objects.create(
        project=mundo["project"], carpeta=destino, nombre="PATIO NORTE", tipo="NUBE"
    )
    r = _organizar(mundo, mundo["publicador"], "patio norte", destino)
    assert r.status_code == 422 and "Ya existe" in r.content.decode()
    otro.refresh_from_db()
    assert mundo["archivo"].carpeta_id == mundo["carpeta"].pk
    with pytest.raises(ErrorVisor, match="Ya existe"):
        servicios.renombrar_carpeta(destino, mundo["publicador"], "02 NUBES")


def test_nombre_con_nul_da_422(mundo):
    assert _organizar(mundo, mundo["publicador"], "a\x00b", mundo["carpeta"]).status_code == 422
    with pytest.raises(ErrorVisor):
        servicios.renombrar_carpeta(mundo["carpeta"], mundo["publicador"], "a\x00b")


def test_carpeta_de_otro_proyecto_404_y_sin_permiso_403(mundo):
    ajena = Carpeta.objects.create(project=mundo["ajeno"], nombre="Ajena")
    assert _organizar(mundo, mundo["publicador"], "X", ajena).status_code == 404
    assert _organizar(mundo, mundo["revisor"], "X", mundo["carpeta"]).status_code == 403
    r = cliente(mundo["publicador"]).get(_ruta(mundo, "carpeta_renombrar", ajena.pk))
    assert r.status_code == 404
    assert cliente(mundo["vecino"]).get(_ruta(mundo, "carpeta_nueva")).status_code == 404


def test_carpetas_crear_y_renombrar_por_formulario(mundo):
    c = cliente(mundo["publicador"])
    r = c.post(_ruta(mundo, "carpeta_nueva"), {"nombre": "Hija", "superior": mundo["carpeta"].pk})
    assert r.status_code == 302
    hija = Carpeta.objects.get(nombre="Hija")
    assert hija.superior == mundo["carpeta"]
    assert r["Location"].endswith(f"?carpeta={hija.pk}")
    r = c.post(_ruta(mundo, "carpeta_renombrar", hija.pk), {"nombre": "Nieta"})
    assert r.status_code == 302 and Carpeta.objects.get(pk=hija.pk).nombre == "Nieta"
    assert r["Location"].endswith(f"?carpeta={hija.pk}")
    assert c.post(_ruta(mundo, "carpeta_nueva"), {"nombre": "a/b"}).status_code == 422


def test_proyecto_cerrado_no_se_organiza(mundo):
    destino = _otra(mundo)
    Project.objects.filter(pk=mundo["project"].pk).update(estado="CERRADO")
    assert _organizar(mundo, mundo["publicador"], "X", destino).status_code == 422
    with pytest.raises(ErrorVisor, match="cerrado"):
        servicios.crear_carpeta(mundo["project"], mundo["publicador"], "Nueva")
    with pytest.raises(ErrorVisor, match="cerrado"):
        servicios.renombrar_carpeta(destino, mundo["publicador"], "Otra")
    assert cliente(mundo["publicador"]).get(_ruta(mundo, "carpeta_nueva")).status_code == 302


def test_mover_un_emitido_conserva_destinatarios_y_respuestas(mundo):
    from accounts.models import Membership
    from visor import emisiones
    from visor.models import Destinatario, Respuesta

    m = Membership.objects.get(user=mundo["revisor"], project=mundo["project"])
    emisiones.emitir(mundo["paquete"], mundo["publicador"], [m], "")
    emisiones.responder(mundo["paquete"], mundo["revisor"], "REVISADO", "")
    destino = _otra(mundo)
    assert _organizar(mundo, mundo["publicador"], "Movida", destino).status_code == 302
    assert Destinatario.objects.count() == 1 and Respuesta.objects.count() == 1
