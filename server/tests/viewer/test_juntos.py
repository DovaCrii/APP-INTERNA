"""Ver varios archivos juntos (E66 adenda 3, ADR 0056). Solo datos FIXTURE: sistema y coordenadas inventados."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from accounts.models import Membership
from core.models import AuditEvent
from django.core.exceptions import ValidationError
from django.urls import reverse
from projects import services as proyectos
from visor import emisiones, lecturas_viewer, publicacion, sistema
from visor.models import Carga, DeclaracionSistema, PaqueteVisor
from visor.servicios import ErrorVisor

from tests.django.test_visor_publicar import _armar
from tests.viewer.ayudas import armar_mundo, cliente, persona
from tests.viewer.test_cargas import contenido, crear, pedido
from tests.viewer.test_cola import publicada

SISTEMA = "Sistema FIXTURE"


@pytest.fixture
def mundo(db, tmp_path, settings, monkeypatch):
    from visor import cargas

    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    settings.CARGAS_DIR = tmp_path / "cargas"
    settings.CONVERSION_DIR = tmp_path / "conversion"
    settings.DISCO_RESERVA_GB = 0
    monkeypatch.setattr(cargas, "PARTE_BYTES", 1000)
    m = armar_mundo(tmp_path, settings)
    # el visor instalado: sin él la página responde 503 y no registra aperturas
    settings.VISOR_DIR = tmp_path / "visor-compilado"
    (settings.VISOR_DIR / "a").mkdir(parents=True)
    (settings.VISOR_DIR / "a" / "v.js").write_text("", encoding="utf-8")
    (settings.VISOR_DIR / "manifiesto-vite.json").write_text(
        json.dumps({"visor.html": {"file": "a/v.js"}}), encoding="utf-8"
    )
    return m


def con_sistema(mundo, nombre=SISTEMA):
    proyectos.fijar_sistema(
        mundo["project"], nombre, "FIXTURE", actor=mundo["admin"], motivo="FIXTURE"
    )
    mundo["project"].refresh_from_db()


def publicar(mundo, nombre, *, tipo="NUBE", origen=(500_000, 6_300_000, 500), en_sistema=True):
    def cambiar(m):
        m["origen_local_m"] = list(origen)

    carpeta = _armar(mundo["tmp"] / f"o-{nombre}", tipo, cambiar=cambiar)
    p = publicacion.publicar(
        mundo["project"], mundo["publicador"], carpeta, mundo["carpeta"], nombre
    )
    if en_sistema is not None:
        sistema.anotar(p, en_sistema, mundo["publicador"])
    return p


@pytest.fixture
def dos(mundo):
    con_sistema(mundo)
    sistema.anotar(mundo["paquete"], True, mundo["publicador"])
    mundo["b"] = publicar(mundo, "Patio sur", origen=(500_100, 6_300_050, 500))
    return mundo


def url_juntos(mundo, *paquetes):
    base = reverse("visor:juntos", args=[mundo["project"].codigo])
    return base + "?" + "&".join(f"v={p.archivo_id}:{p.version}" for p in paquetes)


def bloque(respuesta) -> dict:
    hallado = re.search(
        r'<script id="visor-conjunto" type="application/json">(.*?)</script>',
        respuesta.content.decode(),
        re.S,
    )
    return json.loads(hallado.group(1))


def aperturas() -> int:
    return AuditEvent.objects.filter(accion="ARCHIVO_3D_ABIERTO").count()


# --- la página -------------------------------------------------------------------------------------


def test_dos_archivos_declarados_se_abren_juntos_y_queda_cada_apertura(dos):
    c = cliente(dos["publicador"])
    a, b = dos["paquete"], dos["b"]
    r = c.get(url_juntos(dos, a, b))
    assert r.status_code == 200
    html = r.content.decode()
    div = html[html.index('<div id="visor"') :].split(">", 1)[0]
    for atributo in ("data-base", "data-version=", "data-miniatura", "data-responder"):
        assert atributo not in div
    d = bloque(r)
    assert d["juntos"] == reverse("visor:juntos", args=["FX-VIS"])
    assert [(x["id"], x["version"], x["tipo"]) for x in d["archivos"]] == [
        (a.archivo_id, 1, "NUBE"),
        (b.archivo_id, 1, "NUBE"),
    ]
    for x, p in zip(d["archivos"], (a, b), strict=True):
        assert x["base"] == f"/proyectos/FX-VIS/visor/datos/{p.uuid}/"
        assert x["abrir"].endswith(f"/{p.archivo_id}/?version=1")
        assert x["ultima"] is True and "responder" not in x
    assert aperturas() == 2


def test_uno_solo_va_a_su_pagina_y_sin_versiones_al_proyecto(dos):
    c = cliente(dos["publicador"])
    r = c.get(url_juntos(dos, dos["b"]))
    assert r.status_code == 302 and r.url.endswith(f"/{dos['b'].archivo_id}/?version=1")
    r = c.get(reverse("visor:juntos", args=["FX-VIS"]))
    assert r.status_code == 302 and r.url == reverse("visor:visor", args=["FX-VIS"])
    assert aperturas() == 0


@pytest.mark.parametrize("caso", ["sin_declarar", "otro_sistema", "lejos", "repetido"])
def test_el_servidor_rechaza_aunque_se_escriba_la_direccion(mundo, caso):
    con_sistema(mundo)
    sistema.anotar(mundo["paquete"], True, mundo["publicador"])
    origen = (500_000, 6_300_000, 500)
    respuesta = {"sin_declarar": None, "otro_sistema": False}.get(caso, True)
    if caso == "lejos":  # control: 8.192 m + 1 por lado
        origen = (508_193, 6_300_000, 500)
    b = publicar(mundo, "Patio sur", origen=origen, en_sistema=respuesta)
    pedidos = (mundo["paquete"], mundo["paquete"]) if caso == "repetido" else (mundo["paquete"], b)
    r = cliente(mundo["publicador"]).get(url_juntos(mundo, *pedidos))
    assert r.status_code == 422
    esperado = {
        "sin_declarar": "Sin declarar",
        "otro_sistema": "No, o no lo sé",
        "lejos": "Revise el sistema declarado",
        "repetido": "solo puede estar una vez",
    }[caso]
    assert esperado in r.content.decode()
    assert "visor-conjunto" not in r.content.decode() and aperturas() == 0


def test_justo_en_el_limite_si_se_ven(mundo):
    con_sistema(mundo)
    sistema.anotar(mundo["paquete"], True, mundo["publicador"])
    caja = mundo["paquete"].manifiesto["caja_local_m"]
    lado = caja["max"][0] - caja["min"][0]
    b = publicar(mundo, "Borde", origen=(500_000 + 8192 - lado, 6_300_000, 500))
    assert mundo["paquete"].manifiesto["origen_local_m"][0] == 500_000
    assert (
        cliente(mundo["publicador"]).get(url_juntos(mundo, mundo["paquete"], b)).status_code == 200
    )


def test_maximos_de_archivos_y_de_modelos(mundo):
    con_sistema(mundo)
    c = cliente(mundo["publicador"])
    nubes = [publicar(mundo, f"Nube {i}") for i in range(5)]
    modelos = [publicar(mundo, f"Modelo {i}", tipo="IFC") for i in range(3)]
    assert c.get(url_juntos(mundo, *nubes[:4])).status_code == 200
    assert c.get(url_juntos(mundo, *nubes)).status_code == 422
    assert c.get(url_juntos(mundo, nubes[0], *modelos[:2])).status_code == 200
    r = c.get(url_juntos(mundo, nubes[0], *modelos))
    assert r.status_code == 422 and "hasta 2 modelos" in r.content.decode()


def test_los_topes_son_los_del_visor():
    fuente = (Path(__file__).parents[3] / "web-viewer/src/visor-datos/config.ts").read_text("utf-8")
    for nombre in (
        "MAXIMO_ARCHIVOS",
        "MAXIMO_ARCHIVOS_TELEFONO",
        "MAXIMO_IFC",
        "LADO_CONJUNTO_MAX_M",
    ):
        valor = re.search(rf"export const {nombre} = ([0-9_]+);", fuente).group(1)
        assert int(valor) == getattr(lecturas_viewer, nombre), nombre


# --- permisos --------------------------------------------------------------------------------------


def test_lo_que_no_se_ve_responde_el_mismo_404_sin_auditar(dos):
    a, b = dos["paquete"], dos["b"]
    membresia = Membership.objects.get(user=dos["revisor"], project=dos["project"])
    emisiones.emitir(a, dos["publicador"], [membresia])  # b queda sin emitir
    revisor = cliente(dos["revisor"])
    base = reverse("visor:juntos", args=["FX-VIS"])
    emitido = f"v={a.archivo_id}:1"
    malos = [
        f"{base}?{emitido}&v={b.archivo_id}:1",  # no emitida
        f"{base}?{emitido}&v={b.archivo_id}:9",  # versión que no existe
        f"{base}?{emitido}&v=999999:1",  # archivo que no existe
        f"{base}?{emitido}&v=abc:1",
        f"{base}?{emitido}&v={b.archivo_id}",
        base + "?" + "&".join([emitido] * 17),
    ]
    respuestas = [revisor.get(u) for u in malos]
    assert {r.status_code for r in respuestas} == {404}
    # la página 404 solo varía en el token CSRF de la barra
    cuerpos = {re.sub(rb'value="\w{64}"', b"", r.content) for r in respuestas}
    assert len(cuerpos) == 1
    # ajeno: ni siquiera sabe que el proyecto existe
    assert cliente(dos["vecino"]).get(url_juntos(dos, a, b)).status_code == 404
    publicacion.retirar(b.archivo, 1, dos["publicador"], "FIXTURE")
    assert cliente(dos["publicador"]).get(url_juntos(dos, a, b)).status_code == 404
    assert aperturas() == 0


def test_archivo_de_otro_proyecto_responde_404(dos):
    otro = persona("fx-dos", dos["ajeno"], "ADMIN")
    c = cliente(otro)
    r = c.get(
        reverse("visor:juntos", args=["FX-OTRO"])
        + f"?v={dos['paquete'].archivo_id}:1&v={dos['b'].archivo_id}:1"
    )
    assert r.status_code == 404 and aperturas() == 0


def test_el_revisor_no_lee_nombres_de_lo_no_emitido(dos):
    a, b = dos["paquete"], dos["b"]
    secreto = publicar(dos, "Archivo reservado", en_sistema=None)
    membresia = Membership.objects.get(user=dos["revisor"], project=dos["project"])
    emisiones.emitir(a, dos["publicador"], [membresia])
    emisiones.emitir(b, dos["publicador"], [membresia])
    c = cliente(dos["revisor"])
    r = c.get(url_juntos(dos, a, b))
    assert r.status_code == 200
    d = bloque(r)
    assert d["agregables"] == [] and d["noCombinables"] == []
    assert all(x["responder"].endswith("/revision/") for x in d["archivos"])
    for url in (url_juntos(dos, a, b), f"/proyectos/FX-VIS/visor/{a.archivo_id}/"):
        html = c.get(url).content.decode()
        assert secreto.archivo.nombre not in html and 'data-marca-agua="fx-revisor' in html
    publicador = bloque(cliente(dos["publicador"]).get(url_juntos(dos, a, b)))
    assert [n["nombre"] for n in publicador["noCombinables"]] == ["Archivo reservado"]


def test_la_pagina_de_un_archivo_ofrece_agregar_solo_si_puede(mundo):
    c = cliente(mundo["publicador"])
    a = mundo["paquete"]
    pagina = reverse("visor:abrir", args=["FX-VIS", a.archivo_id])
    assert "visor-conjunto" not in c.get(pagina).content.decode()  # sin sistema
    con_sistema(mundo)
    sistema.anotar(a, True, mundo["publicador"])
    assert "visor-conjunto" not in c.get(pagina).content.decode()  # no hay con quién
    b = publicar(mundo, "Patio sur")
    lejos = publicar(mundo, "Lejos", origen=(600_000, 6_300_000, 500))
    d = bloque(c.get(pagina))
    assert [x["id"] for x in d["archivos"]] == [a.archivo_id]
    assert [x["id"] for x in d["agregables"]] == [b.archivo_id]
    assert [n["nombre"] for n in d["noCombinables"]] == [lejos.archivo.nombre]
    div = c.get(pagina).content.decode()
    assert 'data-base="/proyectos/FX-VIS/visor/datos/' in div and 'data-version="1"' in div


# --- declaración -----------------------------------------------------------------------------------


def test_fijar_el_sistema_exige_administrador_nombre_y_fuente(mundo):
    project = mundo["project"]
    for nombre, fuente in (("", "FIXTURE"), (SISTEMA, ""), ("x" * 101, "FIXTURE")):
        with pytest.raises(ValidationError):
            proyectos.fijar_sistema(project, nombre, fuente, actor=mundo["admin"])
    url = reverse("portal:sistema", args=["FX-VIS"])
    datos = {"nombre": SISTEMA, "fuente": "FIXTURE"}
    assert cliente(mundo["publicador"]).post(url, datos).status_code == 403
    assert cliente(mundo["admin"]).post(url, datos).status_code == 302
    project.refresh_from_db()
    assert (project.sistema_nombre, project.sistema_fuente) == (SISTEMA, "FIXTURE")
    assert AuditEvent.objects.filter(accion="PROYECTO_SISTEMA_FIJADO").count() == 1


def test_el_sistema_no_cambia_mientras_haya_declarados(dos):
    with pytest.raises(ValidationError):
        con_sistema(dos, "Otro FIXTURE")
    for p in (dos["paquete"], dos["b"]):
        sistema.corregir(
            PaqueteVisor.objects.select_related("archivo__project").get(pk=p.pk),
            dos["publicador"], False, "FIXTURE",
        )  # fmt: skip
    con_sistema(dos, "Otro FIXTURE")
    assert dos["project"].sistema_nombre == "Otro FIXTURE"


@pytest.mark.parametrize(("retirada", "bloquea"), [(1, True), (2, False)])
def test_el_bloqueo_mira_estado_y_declaracion_de_la_misma_version(mundo, retirada, bloquea):
    """v1 declarada «No», v2 «Sí»: se retira una y el bloqueo sigue a la que queda."""
    con_sistema(mundo)
    sistema.anotar(mundo["paquete"], False, mundo["publicador"])
    archivo = mundo["paquete"].archivo
    carpeta = _armar(mundo["tmp"] / "o-v2", archivo.tipo)
    v2 = publicacion.publicar(
        mundo["project"], mundo["publicador"], carpeta, mundo["carpeta"], archivo.nombre,
        archivo=archivo,
    )  # fmt: skip
    sistema.anotar(v2, True, mundo["publicador"])
    if retirada == 1:
        # el caso que fallaba: con v1 retirada, el archivo entero quedaba fuera de la cuenta
        sistema.anotar(mundo["paquete"], True, mundo["publicador"], "FIXTURE")
    publicacion.retirar(archivo, retirada, mundo["publicador"], "FIXTURE")
    assert proyectos.bloqueo_de_sistema(mundo["project"]) is bloquea


def test_corregir_el_sistema_del_proyecto_exige_motivo(mundo):
    con_sistema(mundo)
    url = reverse("portal:sistema", args=["FX-VIS"])
    datos = {"nombre": "Otro FIXTURE", "fuente": "FIXTURE"}
    c = cliente(mundo["admin"])
    assert c.post(url, datos).status_code == 422
    mundo["project"].refresh_from_db()
    assert mundo["project"].sistema_nombre == SISTEMA
    assert c.post(url, datos | {"motivo": "Plano FIXTURE"}).status_code == 302
    evento = AuditEvent.objects.filter(accion="PROYECTO_SISTEMA_FIJADO").order_by("pk").last()
    assert evento.despues["motivo"] == "Plano FIXTURE"


def test_corregir_desde_detalle_exige_motivo_y_queda_auditado(dos):
    a = dos["paquete"]
    url = reverse("visor:sistema_version", args=["FX-VIS", a.archivo_id, 1])
    assert cliente(dos["revisor"]).post(url, {"en_sistema": "no"}).status_code == 403
    c = cliente(dos["publicador"])
    assert c.post(url, {"en_sistema": "no", "motivo": " "}).status_code == 422
    assert c.post(url, {"motivo": "FIXTURE"}).status_code == 422
    assert DeclaracionSistema.objects.get(paquete=a).en_sistema is True
    assert c.post(url, {"en_sistema": "no", "motivo": "FIXTURE"}).status_code == 302
    assert DeclaracionSistema.objects.get(paquete=a).en_sistema is False
    evento = AuditEvent.objects.filter(accion="SISTEMA_DECLARADO").order_by("pk").last()
    assert evento.antes == {"en_sistema": True} and evento.despues["motivo"] == "FIXTURE"
    detalle = reverse("visor:detalle", args=["FX-VIS", a.archivo_id])
    assert "No, o no lo sé" in c.get(detalle).content.decode()


def test_sin_sistema_no_se_declara(mundo):
    with pytest.raises(ErrorVisor):
        sistema.corregir(mundo["paquete"], mundo["publicador"], True, "FIXTURE")


def test_una_version_nueva_no_hereda_la_respuesta(dos):
    carpeta = _armar(dos["tmp"] / "v2")
    p = publicacion.publicar(
        dos["project"], dos["publicador"], carpeta, dos["carpeta"], "Patio sur",
        nueva_version=True,
    )  # fmt: skip
    assert p.version == 2 and lecturas_viewer.declaracion_de(p) is None
    r = cliente(dos["publicador"]).get(url_juntos(dos, dos["paquete"], p))
    assert r.status_code == 422


def test_la_carga_pregunta_solo_si_el_proyecto_tiene_sistema(mundo):
    c = cliente(mundo["publicador"])
    datos = contenido(1500)
    assert crear(c, mundo, pedido(datos, en_sistema=True)).status_code == 422
    con_sistema(mundo)
    assert crear(c, mundo, pedido(datos)).status_code == 422
    assert crear(c, mundo, pedido(datos, en_sistema="si")).status_code == 422
    assert not Carga.objects.exists()


@pytest.mark.parametrize("respuesta", [True, False])
def test_la_respuesta_de_la_carga_queda_en_la_version_publicada(mundo, settings, respuesta):
    con_sistema(mundo)
    carga = publicada(mundo, settings, en_sistema=respuesta)
    declaracion = DeclaracionSistema.objects.get(paquete=carga.paquete)
    assert declaracion.en_sistema is respuesta and declaracion.autor == mundo["publicador"]


def test_una_carga_viva_con_si_bloquea_el_cambio_de_sistema(mundo):
    con_sistema(mundo)
    r = crear(cliente(mundo["publicador"]), mundo, pedido(contenido(1500), en_sistema=True))
    assert r.status_code == 201
    with pytest.raises(ValidationError):
        con_sistema(mundo, "Otro FIXTURE")


# --- Proyecto --------------------------------------------------------------------------------------


def test_proyecto_ofrece_casillas_o_dice_por_que_no(mundo):
    c = cliente(mundo["publicador"])
    url = reverse("visor:visor", args=["FX-VIS"])
    b = publicar(mundo, "Patio sur", en_sistema=None)
    html = c.get(url).content.decode()
    assert 'name="v"' not in html and "sistema de coordenadas del proyecto" in html
    con_sistema(mundo)
    sistema.anotar(mundo["paquete"], True, mundo["publicador"])
    html = c.get(url).content.decode()
    assert f'name="v" value="{mundo["paquete"].archivo_id}:1"' in html
    assert f'value="{b.archivo_id}:1"' not in html
    # la fila dice el sistema, sin el texto largo; quien publica puede declarar
    assert "No se puede ver junto" not in html and "Sin declarar" in html
    assert reverse("visor:sistema_version", args=["FX-VIS", b.archivo_id, 1]) in html
    assert "En el sistema" in html and "Georreferencia" not in html
    assert f'action="{reverse("visor:juntos", args=["FX-VIS"])}"' in html


@pytest.mark.parametrize(
    ("respuesta", "texto"), [(False, "No, o no se sabe"), (None, "Sin declarar")]
)
def test_la_columna_sistema(mundo, respuesta, texto):
    url = reverse("visor:visor", args=["FX-VIS"])
    c = cliente(mundo["publicador"])
    assert "Proyecto sin sistema" in c.get(url).content.decode()
    con_sistema(mundo)
    if respuesta is not None:
        sistema.anotar(mundo["paquete"], respuesta, mundo["publicador"])
    assert texto in c.get(url).content.decode()


def test_el_bloque_dice_el_sistema_y_la_pagina_el_tope_del_telefono(dos):
    c = cliente(dos["publicador"])
    assert bloque(c.get(url_juntos(dos, dos["paquete"], dos["b"])))["sistema"] == SISTEMA
    html = c.get(reverse("visor:visor", args=["FX-VIS"])).content.decode()
    assert 'data-maximo-telefono="2"' in html


def test_inicio_cuenta_las_cargas_con_problema_como_el_centro(mundo, settings):
    settings.CARGA_WEB = True
    r = crear(cliente(mundo["publicador"]), mundo, pedido(contenido(1500)))
    assert r.status_code == 201
    inicio = reverse("portal:inicio")
    c = cliente(mundo["publicador"])
    assert "Requiere atención" not in c.get(inicio).content.decode()
    Carga.objects.update(estado=Carga.FALLO)
    html = c.get(inicio).content.decode()
    nombre = mundo["project"].nombre
    assert "Requiere atención (1)" in html and f"{nombre}: 1 carga requiere atención" in html
    assert f"{reverse('visor:visor', args=['FX-VIS'])}?estado=atencion" in html
    centro = c.get(reverse("visor:visor", args=["FX-VIS"])).content.decode()
    assert re.search(r"<b>1</b><span>Requiere atención</span>", centro)
    # control: quien solo revisa no las ve
    assert "requiere atención" not in cliente(mundo["revisor"]).get(inicio).content.decode()


def test_detalle_ofrece_declarar_solo_sin_respuesta(mundo):
    con_sistema(mundo)
    a = mundo["paquete"]
    c = cliente(mundo["publicador"])
    url = reverse("visor:detalle", args=["FX-VIS", a.archivo_id])
    html = c.get(url).content.decode()
    assert '">Declarar<span' in html and '">Corregir<span' not in html
    sistema.anotar(a, False, mundo["publicador"])
    html = c.get(url).content.decode()
    assert '">Corregir<span' in html and '">Declarar<span' not in html


@pytest.mark.parametrize("respuesta", [True, False, None])
def test_la_pagina_del_visor_nombra_el_sistema_solo_si_la_version_esta_en_el(mundo, respuesta):
    con_sistema(mundo)
    a = mundo["paquete"]
    if respuesta is not None:
        sistema.anotar(a, respuesta, mundo["publicador"])
    html = (
        cliente(mundo["publicador"])
        .get(reverse("visor:abrir", args=["FX-VIS", a.archivo_id]))
        .content.decode()
    )
    assert (f'data-sistema="{SISTEMA}"' in html) is (respuesta is True)
