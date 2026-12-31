"""Unidad de las nubes fijada en el proyecto (ADR 0055, adenda 2 de la ficha E66). Solo datos FIXTURE."""

from __future__ import annotations

import pytest
from accounts import servicios
from accounts.models import Membership
from core.models import AuditEvent
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.db.models import QuerySet
from django.urls import reverse
from projects import services as proyectos
from projects.models import Project
from visor import cargas, cola, publicacion
from visor.models import Carga, PaqueteVisor
from visor.servicios import ErrorVisor, crear_ruta

from tests.django.test_visor_publicar import _armar
from tests.viewer.ayudas import armar_mundo, cliente, persona
from tests.viewer.test_cargas import contenido, crear, nueva, pedido, subir, url
from tests.viewer.test_cola import en_cola


@pytest.fixture
def mundo(db, tmp_path, settings, monkeypatch):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    settings.CARGAS_DIR = tmp_path / "cargas"
    settings.CONVERSION_DIR = tmp_path / "conversion"
    settings.DISCO_RESERVA_GB = 0
    monkeypatch.setattr(cargas, "PARTE_BYTES", 1000)
    m = armar_mundo(tmp_path, settings)
    m["general"] = persona("fx-general")
    servicios.nombrar_administrador(m["general"], usuario_so="fx-so")
    return m


def _url(nombre, codigo="FX-VIS"):
    return reverse(f"portal:{nombre}", args=[codigo])


def _sin_unidad(mundo):
    Project.objects.filter(pk=mundo["project"].pk).update(unidad_nubes="", unidad_nubes_fuente="")
    mundo["project"].refresh_from_db()


def _en_mm(m):
    m["origen"]["unidad_lineal"] = {"nombre": "milímetro", "factor_a_m": 0.001, "fuente": "FIXTURE"}


def _fijar(u, **datos):
    base = {"unidad": "MILIMETRO", "fuente_unidad": "FIXTURE acta"}
    return cliente(u).post(_url("unidad"), {**base, **datos})


# --- crear ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("datos", "campo"),
    [
        ({"fuente_unidad": "FIXTURE"}, "unidad_nubes"),
        ({"unidad": "METRO"}, "unidad_nubes_fuente"),
        ({"unidad": "VARA", "fuente_unidad": "FIXTURE"}, "unidad_nubes"),
        ({"unidad": "METRO", "fuente_unidad": "x" * 201}, "unidad_nubes_fuente"),
    ],
)
def test_crear_sin_unidad_o_sin_fuente_no_deja_proyecto(mundo, datos, campo):
    antes = Project.objects.count()
    r = cliente(mundo["revisor"]).post(
        reverse("portal:cargar"), {"codigo": "FX-U", "nombre": "U", **datos}
    )
    assert r.status_code == 422 and r.context["errores"][campo]
    assert Project.objects.count() == antes


def test_en_la_plataforma_la_unidad_es_opcional_pero_entera(mundo, settings):
    settings.SOFOS_VIEWER = False
    p = proyectos.crear("FX-PLA", "Plataforma", usuario_so="fx-so")
    assert p.unidad is None
    with pytest.raises(Exception, match="unidad"):
        proyectos.crear("FX-PLB", "Solo fuente", fuente="FIXTURE", usuario_so="fx-so")


def test_la_base_exige_unidad_y_fuente_juntas(mundo):
    with pytest.raises(IntegrityError), transaction.atomic():
        Project.objects.filter(pk=mundo["project"].pk).update(unidad_nubes_fuente="")


def test_por_comando_exige_unidad_en_el_viewer(mundo):
    with pytest.raises(CommandError, match="unidad"):
        call_command("proyecto", "crear", "FX-CMD", "--nombre", "Comando")
    call_command(
        "proyecto", "crear", "FX-CMD", "--nombre", "Comando",
        "--unidad", "PIE_INTERNACIONAL", "--fuente-unidad", "FIXTURE",
    )  # fmt: skip
    assert Project.objects.get(codigo="FX-CMD").unidad == ("pie internacional", 0.3048)


# --- la carga web --------------------------------------------------------------------------------


@pytest.mark.parametrize("campo", ["unidad", "fuente_unidad"])
def test_enviar_la_unidad_por_la_api_da_422_sin_carga(mundo, campo):
    r = crear(cliente(mundo["publicador"]), mundo, pedido(contenido(), **{campo: "METRO"}))
    assert r.status_code == 422 and r.json()["error"] == "La unidad se fija en el proyecto."
    assert not Carga.objects.exists()


def test_la_carga_copia_la_unidad_del_proyecto(mundo):
    Project.objects.filter(pk=mundo["project"].pk).update(unidad_nubes="PIE_INTERNACIONAL")
    ident = nueva(cliente(mundo["publicador"]), mundo, contenido())
    c = Carga.objects.get(uuid=ident)
    assert (c.unidad_nombre, c.unidad_factor_a_m, c.unidad_fuente) == (
        "pie internacional",
        0.3048,
        "FIXTURE",
    )


def test_sin_unidad_se_bloquean_nube_y_octree_pero_no_ifc(mundo):
    _sin_unidad(mundo)
    c = cliente(mundo["publicador"])
    for cambios in (
        {},
        {"tipo": "OCTREE", "archivos": [{"nombre": n, "tamano": 1} for n in cargas.OCTREE]},
    ):
        r = crear(c, mundo, pedido(contenido(), **cambios))
        assert r.status_code == 422 and "unidad" in r.json()["error"]
    nueva(
        c, mundo, contenido(magia=b"ISO-10303-21"), tipo="IFC",
        archivos=[{"nombre": "m.ifc", "tamano": 2500}],
    )  # fmt: skip


def test_la_pagina_de_carga_segun_la_unidad(mundo):
    html = cliente(mundo["publicador"]).get(_url("cargar_proyecto")).content.decode()
    assert "Unidad del proyecto: <b>metro</b>. Fuente: FIXTURE." in html
    assert 'id="unidad"' not in html and 'value="NUBE"' in html
    _sin_unidad(mundo)
    html = cliente(mundo["publicador"]).get(_url("cargar_proyecto")).content.decode()
    assert "Pida al administrador que fije la unidad." in html and "Fijar unidad" not in html
    assert 'value="NUBE"' not in html and 'value="OCTREE"' not in html and 'value="IFC"' in html
    html = cliente(mundo["admin"]).get(_url("cargar_proyecto")).content.decode()
    assert f'href="{_url("unidad")}">Fijar unidad</a>' in html


def test_por_emitir_muestra_extension_y_unidad(mundo):
    html = cliente(mundo["publicador"]).get(_url("cargar_proyecto")).content.decode()
    assert "Extensión: " in html and "Unidad: metro" in html


# --- publicar ------------------------------------------------------------------------------------


def test_octree_con_otro_factor_se_rechaza_en_la_web(mundo, settings):
    origen = _armar(mundo["tmp"] / "octree", cambiar=_en_mm)
    archivos = {p.name: p.read_bytes() for p in origen.iterdir()}
    c = cliente(mundo["publicador"])
    ident = nueva(
        c, mundo, b"", tipo="OCTREE",
        archivos=[{"nombre": n, "tamano": len(b)} for n, b in archivos.items()],
    )  # fmt: skip
    for nombre, datos in archivos.items():
        subir(c, mundo, ident, datos, archivo=nombre)
    c.post(url("terminar", mundo, ident))
    antes = PaqueteVisor.objects.count()
    cola.pasada()
    carga = Carga.objects.get(uuid=ident)
    assert carga.estado == "FALLO" and "usa metro" in carga.motivo, carga.motivo
    assert "(0,001 m por unidad)" in carga.motivo
    assert carga.motivo.endswith("pida revisar la unidad del proyecto."), carga.motivo
    assert PaqueteVisor.objects.count() == antes


def test_por_comando_otro_factor_se_rechaza_y_un_ifc_en_milimetros_se_publica(mundo, settings):
    settings.ENTORNO = "PRUEBA"
    malo = _armar(mundo["tmp"] / "mm", cambiar=_en_mm)
    en = ["--proyecto", "FX-VIS", "--carpeta", "02 Nubes/Patio", "--usuario", "fx-publicador"]
    with pytest.raises(CommandError, match="usa metro"):
        call_command("visor", "publicar", str(malo), *en, "--nombre", "Mala")
    ifc = _armar(mundo["tmp"] / "ifc", "IFC", cambiar=_en_mm)
    call_command("visor", "publicar", str(ifc), *en, "--nombre", "Modelo")
    assert PaqueteVisor.objects.filter(archivo__nombre="Modelo").exists()


def test_sin_unidad_no_se_publica_una_nube(mundo, settings):
    _sin_unidad(mundo)
    with pytest.raises(ErrorVisor, match="unidad"):
        publicacion.publicar(
            mundo["project"], mundo["publicador"], mundo["origen"], mundo["carpeta"], "Otra"
        )
    settings.SOFOS_VIEWER = False  # la plataforma no cambia
    publicacion.publicar(
        mundo["project"], mundo["publicador"], mundo["origen"], mundo["carpeta"], "Otra"
    )


# --- fijar y corregir ----------------------------------------------------------------------------


def test_el_administrador_fija_una_vez_y_queda_auditado(mundo):
    _sin_unidad(mundo)
    publicacion.retirar(
        mundo["archivo"], 1, mundo["publicador"], "FIXTURE"
    )  # sin nubes en otra unidad
    assert _fijar(mundo["publicador"]).status_code == 403
    assert _fijar(mundo["admin"]).status_code == 302
    mundo["project"].refresh_from_db()
    assert mundo["project"].unidad_nubes == "MILIMETRO"
    ev = AuditEvent.objects.get(accion="PROYECTO_UNIDAD_FIJADA")
    assert ev.antes["unidad_nubes"] == "" and ev.despues["unidad_nubes"] == "MILIMETRO"
    assert _fijar(mundo["admin"], unidad="METRO", motivo="x").status_code == 403


def test_corregir_solo_el_general_con_motivo_y_sin_nubes(mundo):
    assert _fijar(mundo["admin"], motivo="x").status_code == 403
    # hay una nube vigente: nadie
    r = _fijar(mundo["general"], motivo="FIXTURE")
    assert r.status_code == 422 and "retire" in r.content.decode()
    publicacion.retirar(mundo["archivo"], 1, mundo["publicador"], "FIXTURE")
    # una carga de nube fallida también bloquea
    carga = en_cola(mundo, nombre="Otra")
    Carga.objects.filter(pk=carga.pk).update(estado="FALLO")
    assert _fijar(mundo["general"], motivo="FIXTURE").status_code == 422
    assert cliente(mundo["publicador"]).post(url("cancelar", mundo, carga.uuid)).status_code == 200
    assert _fijar(mundo["general"]).status_code == 422  # sin motivo
    assert _fijar(mundo["general"], motivo="FIXTURE").status_code == 302
    mundo["project"].refresh_from_db()
    assert mundo["project"].unidad_nubes == "MILIMETRO"
    # la versión retirada conserva su unidad
    assert mundo["paquete"].manifiesto["origen"]["unidad_lineal"]["factor_a_m"] == 1.0


def test_un_ifc_publicado_no_bloquea_la_correccion(mundo, settings):
    publicacion.retirar(mundo["archivo"], 1, mundo["publicador"], "FIXTURE")
    settings.ENTORNO = "PRUEBA"
    carpeta, _ = crear_ruta(mundo["project"], mundo["publicador"], "Modelos")
    ifc = _armar(mundo["tmp"] / "ifc", "IFC")
    publicacion.publicar(mundo["project"], mundo["publicador"], ifc, carpeta, "Modelo")
    assert _fijar(mundo["general"], motivo="FIXTURE").status_code == 302


def test_proyecto_cerrado_no_cambia_la_unidad(mundo):
    Project.objects.filter(pk=mundo["project"].pk).update(estado="CERRADO")
    assert _fijar(mundo["general"], motivo="FIXTURE").status_code == 422


# --- datos del proyecto --------------------------------------------------------------------------


def test_datos_solo_administra_y_audita_el_nombre(mundo):
    for u in (mundo["publicador"], mundo["revisor"]):
        assert cliente(u).post(_url("datos"), {"nombre": "Otro"}).status_code == 403
    assert cliente(mundo["vecino"]).get(_url("datos")).status_code == 404
    r = cliente(mundo["admin"]).post(_url("datos"), {"nombre": "Nombre nuevo FIXTURE"})
    assert r.status_code == 302
    p = Project.objects.get(pk=mundo["project"].pk)
    assert (p.nombre, p.codigo) == ("Nombre nuevo FIXTURE", "FX-VIS")
    ev = AuditEvent.objects.get(accion="PROYECTO_RENOMBRADO")
    assert ev.antes == {"nombre": "Proyecto FIXTURE viewer"}
    assert cliente(mundo["admin"]).post(_url("datos"), {"nombre": "  "}).status_code == 422


def test_el_corregir_unidad_solo_se_ofrece_al_general(mundo):
    assert "Corregir unidad" not in cliente(mundo["admin"]).get(_url("datos")).content.decode()
    Membership.objects.get_or_create(
        user=mundo["general"], project=mundo["project"], defaults={"rol": "ADMIN"}
    )
    assert "Corregir unidad" in cliente(mundo["general"]).get(_url("datos")).content.decode()


# --- revisión de diseño ---------------------------------------------------------------------------


def _con_unidad_del_manifiesto(paquete, nombre, factor):
    m = paquete.manifiesto
    m["origen"]["unidad_lineal"] = {"nombre": nombre, "factor_a_m": factor, "fuente": "FIXTURE"}
    # la versión es inmutable: la prueba escribe el caso heredado por debajo del modelo
    QuerySet(PaqueteVisor).filter(pk=paquete.pk).update(manifiesto=m)


def test_al_fijar_no_se_contradice_ninguna_nube_vigente(mundo):
    publicacion.publicar(  # la versión 2 queda en metros y la 1, en pies
        mundo["project"], mundo["publicador"], mundo["origen"], mundo["carpeta"], "Patio norte",
        nueva_version=True,
    )  # fmt: skip
    _con_unidad_del_manifiesto(mundo["paquete"], "foot", 0.3048)
    _sin_unidad(mundo)
    r = _fijar(mundo["admin"], unidad="METRO")
    assert r.status_code == 422 and "otra unidad (pie internacional)" in r.content.decode()
    mundo["project"].refresh_from_db()
    assert mundo["project"].unidad is None
    assert not AuditEvent.objects.filter(accion="PROYECTO_UNIDAD_FIJADA").exists()
    publicacion.retirar(mundo["archivo"], 1, mundo["publicador"], "FIXTURE")  # retirada no bloquea
    assert _fijar(mundo["admin"], unidad="METRO").status_code == 302


@pytest.mark.parametrize(
    ("unidad", "texto"),
    [
        ({"nombre": "METRE", "factor_a_m": 1.0}, "metro"),
        ({"nombre": "MILLIMETRE", "factor_a_m": 0.001}, "milímetro"),
        ({"nombre": "centímetro", "factor_a_m": 0.01}, "centímetro (0,01 m por unidad)"),
    ],
)
def test_nombre_de_la_unidad_segun_el_factor(mundo, unidad, texto):
    _con_unidad_del_manifiesto(mundo["paquete"], unidad["nombre"], unidad["factor_a_m"])
    for url_pagina in (_url("cargar_proyecto"), reverse("visor:visor", args=["FX-VIS"])):
        html = cliente(mundo["publicador"]).get(url_pagina).content.decode()
        assert f"Unidad: {texto}<" in html, url_pagina
