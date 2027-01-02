"""Pantallas de SOFOS Viewer (ADR 0054, tanda S5). Solo datos FIXTURE."""

from __future__ import annotations

import mimetypes
import re
from pathlib import Path

import pytest
from accounts import invitaciones, totp
from accounts.models import Membership
from core import audit
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.template.loader import get_template
from django.test import Client
from django.urls import reverse
from projects.models import Project
from visor import emisiones, publicacion
from visor.models import Emision, PaqueteVisor
from visor.servicios import MSJ_CERRADO, ErrorVisor

from tests.viewer.ayudas import armar_mundo, cliente, persona

CON_VERSION = ("emitir", "compartir", "cerrar", "reabrir", "retirar")


@pytest.fixture
def mundo(db, tmp_path, settings):
    m = armar_mundo(tmp_path, settings)
    m["membresia"] = Membership.objects.get(user=m["revisor"])
    return m


def _ruta(mundo, nombre, *extra, proyecto="FX-VIS"):
    return reverse(f"visor:{nombre}", args=[proyecto, mundo["archivo"].pk, *extra])


def _rutas(mundo, proyecto="FX-VIS") -> list[str]:
    return [
        _ruta(mundo, "detalle", proyecto=proyecto),
        *[_ruta(mundo, n, 1, proyecto=proyecto) for n in CON_VERSION],
        _ruta(mundo, "quitar", 1, mundo["membresia"].pk, proyecto=proyecto),
    ]


def _emitir(mundo):
    return emisiones.emitir(mundo["paquete"], mundo["publicador"], [mundo["membresia"]])


def _foto():
    return (
        list(Emision.objects.values_list("pk", "cerrada_en")),
        list(PaqueteVisor.objects.values_list("pk", "estado")),
        list(Emision.objects.values_list("destinatarios__membresia_id", flat=True).order_by("pk")),
    )


def test_el_ajeno_recibe_404_y_no_cambia_nada(mundo):
    _emitir(mundo)
    antes = _foto()
    ajeno = cliente(persona("fx-ajeno", mundo["ajeno"], "ADMIN"))
    for url in _rutas(mundo) + _rutas(mundo, "FX-OTRO"):  # su proyecto con archivo de otro
        assert ajeno.get(url).status_code == 404, url
        if not url.endswith("/detalle/"):  # la ficha es de solo lectura (405 a cualquiera)
            assert ajeno.post(url, {"motivo": "FIXTURE"}).status_code == 404, url
    assert _foto() == antes


def test_el_revisor_no_publica(mundo):
    _emitir(mundo)
    antes = _foto()
    c = cliente(mundo["revisor"])
    for url in _rutas(mundo):
        assert c.get(url).status_code == 403, url
        assert url.endswith("/detalle/") or (
            c.post(url, {"revisor": [mundo["membresia"].pk], "motivo": "FIXTURE"}).status_code
            == 403
        ), url
    assert _foto() == antes


def test_los_cambios_exigen_csrf(mundo):
    c = cliente(mundo["publicador"])
    c.handler.enforce_csrf_checks = True
    url = _ruta(mundo, "emitir", 1)
    assert c.post(url, {"revisor": [mundo["membresia"].pk]}).status_code == 403
    assert not Emision.objects.exists()


def test_emitir_cerrar_reabrir_quitar_compartir_y_retirar(mundo):
    c = cliente(mundo["publicador"])
    emitir = _ruta(mundo, "emitir", 1)
    r = c.post(emitir, {"mensaje": "FIXTURE revisar"})
    assert r.status_code == 422 and "Elija al menos un revisor." in r.content.decode()
    r = c.post(emitir, {"revisor": [mundo["membresia"].pk], "mensaje": "FIXTURE revisar"})
    assert r.status_code == 302 and "emitido=1" in r["Location"]
    detalle = c.get(r["Location"]).content.decode()
    assert "En revisión" in detalle and "Sin abrir" in detalle and "0 de 1 la abrieron" in detalle

    for nombre, texto in (("cerrar", "Dejarán de verla"), ("reabrir", "Volverán a verla")):
        url = _ruta(mundo, nombre, 1)
        antes = _foto()
        assert texto in c.get(url).content.decode()
        assert _foto() == antes  # el GET solo pide confirmación
        assert c.post(url).status_code == 302
        assert _foto() != antes
    r = c.post(_ruta(mundo, "reabrir", 1))
    assert r.status_code == 422 and "No se hizo el cambio." in r.content.decode()

    assert c.post(_ruta(mundo, "quitar", 1, mundo["membresia"].pk)).status_code == 302
    assert "Nadie tiene acceso." in c.get(_ruta(mundo, "detalle")).content.decode()
    assert c.post(_ruta(mundo, "quitar", 1, mundo["membresia"].pk)).status_code == 404
    compartir = _ruta(mundo, "compartir", 1)
    assert c.post(compartir, {"revisor": [mundo["membresia"].pk]}).status_code == 302
    assert "Todos los revisores ya tienen acceso." in c.get(compartir).content.decode()

    retirar = _ruta(mundo, "retirar", 1)
    r = c.post(retirar, {"motivo": "  "})
    assert r.status_code == 422 and "Escriba el motivo." in r.content.decode()
    r = c.post(retirar, {"motivo": "FIXTURE sector equivocado"})
    ficha = c.get(r["Location"]).content.decode()
    assert "FIXTURE sector equivocado" in ficha and "Retirada" in ficha
    assert _ruta(mundo, "abrir") not in ficha and "miniatura/" not in ficha
    assert cliente(mundo["revisor"]).get(r["Location"]).status_code == 403


def test_emitir_rechaza_membresias_de_otro_proyecto(mundo):
    de_otro = Membership.objects.get(user=persona("fx-r-otro", mundo["ajeno"], "REVISOR"))
    r = cliente(mundo["publicador"]).post(
        _ruta(mundo, "emitir", 1), {"revisor": [mundo["membresia"].pk, de_otro.pk]}
    )
    assert r.status_code == 422
    assert not Emision.objects.exists()


def test_inicio_por_rol(mundo):
    inicio = reverse("portal:inicio")
    publicador, revisor = cliente(mundo["publicador"]), cliente(mundo["revisor"])
    assert "Por emitir (1)" in publicador.get(inicio).content.decode()
    assert "Por revisar (0)" in revisor.get(inicio).content.decode()
    _emitir(mundo)
    html = revisor.get(inicio).content.decode()
    assert "Por revisar (1)" in html and "Patio norte" in html
    # abrir (lo registra `abrir` con el visor instalado) no la saca de «Por revisar»: falta responder
    audit.registrar(
        "ARCHIVO_3D_ABIERTO",
        "ArchivoVisor",
        mundo["archivo"].pk,
        actor=mundo["revisor"],
        proyecto=mundo["project"],
        despues={"version": 1},
    )
    assert "Por revisar (1)" in revisor.get(inicio).content.decode()
    emisiones.responder(mundo["paquete"], mundo["revisor"], "REVISADO")
    assert "Por revisar (0)" in revisor.get(inicio).content.decode()
    assert "Cree su primer proyecto" in cliente(persona("fx-sin")).get(inicio).content.decode()


def test_fondo_templo_solo_en_inicio_y_sin_figura(mundo):
    """E61: la imagen va siempre; el script y los datos, solo en Inicio, sin estilos en línea ni URL externas."""
    revisor = cliente(mundo["revisor"])
    inicio = revisor.get(reverse("portal:inicio")).content.decode()
    assert inicio.index('id="templo"') < inicio.index('id="mundo"')
    for nombre in ("templo.js", "templo.bin", "templo_800.webp", "templo_1600.webp"):
        assert f"viewer/{nombre}" in inicio, nombre
    assert 'aria-hidden="true"' in inicio and 'width="1600" height="1000"' in inicio
    assert " style=" not in inicio and "https://" not in inicio
    assert 'class="figura' not in inicio  # sin destacado, la ficha queda corta

    _emitir(mundo)
    con_destacado = revisor.get(reverse("portal:inicio")).content.decode()
    assert "v-inicio" in con_destacado and 'class="figura' not in con_destacado

    for url in (reverse("visor:visor", args=["FX-VIS"]), _ruta(mundo, "detalle")):
        assert "templo" not in cliente(mundo["publicador"]).get(url).content.decode(), url


def test_webp_tiene_tipo_en_la_app_y_en_nginx():
    assert mimetypes.guess_type("templo_800.webp")[0] == "image/webp"
    raiz = Path(__file__).resolve().parents[3]
    for plantilla in (
        "deploy/nginx/plataforma.conf.plantilla",
        "deploy/sofosviewer/nginx/sofosviewer.conf.plantilla",
    ):
        assert re.search(r"image/webp\s+webp;", (raiz / plantilla).read_text(encoding="utf-8"))


def test_un_danado_no_es_destacado_ni_cuenta(mundo):
    _emitir(mundo)
    paquete = PaqueteVisor.objects.get(pk=mundo["paquete"].pk)
    paquete.estado = PaqueteVisor.DANADO
    paquete.save()
    inicio = reverse("portal:inicio")
    revisor = cliente(mundo["revisor"]).get(inicio).content.decode()
    assert "Por revisar (0)" in revisor and "No disponibles (1)" in revisor
    assert "Requiere atención (1)" in cliente(mundo["publicador"]).get(inicio).content.decode()
    detalle = cliente(mundo["publicador"]).get(_ruta(mundo, "detalle")).content.decode()
    assert "Cargue una versión nueva o retire esta." in detalle
    assert _ruta(mundo, "cerrar", 1) not in detalle and _ruta(mundo, "retirar", 1) in detalle


def test_retirada_en_la_lista_solo_con_detalle_y_fuera_de_inicio(mundo):
    publicacion.retirar(mundo["archivo"], 1, mundo["publicador"], "FIXTURE retiro")
    c = cliente(mundo["publicador"])
    lista = c.get(reverse("visor:visor", args=["FX-VIS"])).content.decode()
    assert "Patio norte" in lista and ">Detalle<" in lista and ">Abrir<" not in lista
    assert "Patio norte" not in c.get(reverse("portal:inicio")).content.decode()
    assert c.get(_ruta(mundo, "emitir", 1)).status_code == 404


def _accesos(mundo, mid=None, codigo="FX-VIS"):
    return reverse("portal:personas_accesos", args=[codigo, mid or mundo["membresia"].pk])


def test_accesos_todo_o_nada_y_solo_donde_administra(mundo):
    admin, revisor = mundo["admin"], mundo["revisor"]
    otro = Project.objects.create(codigo="FX-DOS", nombre="Galpón FX")
    cerrado = Project.objects.create(codigo="FX-CER", nombre="Bodega FX", estado="CERRADO")
    for p in (otro, cerrado):
        Membership.objects.create(user=admin, project=p, rol="ADMIN")
    c = cliente(admin)
    html = c.get(_accesos(mundo)).content.decode()
    assert "Galpón FX" in html and mundo["ajeno"].nombre not in html
    assert "proyecto cerrado, solo lectura" in html

    def roles():
        return dict(Membership.objects.filter(user=revisor).values_list("project__codigo", "rol"))

    # una fila de un proyecto que no administra, o cerrado: nada se guarda
    for ajena in (mundo["ajeno"], cerrado):
        r = c.post(
            _accesos(mundo),
            {f"p_{otro.pk}": "REVISOR", f"p_{ajena.pk}": "REVISOR"},
        )
        assert r.status_code == 422 and "No se guardó ningún cambio." in r.content.decode()
        assert roles() == {"FX-VIS": "REVISOR"}
    assert c.post(_accesos(mundo), {f"p_{otro.pk}": "ADMIN"}).status_code == 422
    assert roles() == {"FX-VIS": "REVISOR"}

    r = c.post(
        _accesos(mundo), {f"p_{mundo['project'].pk}": "REVISOR", f"p_{otro.pk}": "COORDINADOR"}
    )
    assert r.status_code == 302 and roles() == {"FX-VIS": "REVISOR", "FX-DOS": "COORDINADOR"}
    r = c.post(_accesos(mundo), {f"p_{mundo['project'].pk}": "SIN"})
    assert r.status_code == 302 and r["Location"] == reverse("portal:personas", args=["FX-VIS"])
    assert roles() == {"FX-DOS": "COORDINADOR"}


def test_accesos_solo_para_quien_administra(mundo):
    assert cliente(mundo["publicador"]).get(_accesos(mundo)).status_code == 403
    assert cliente(mundo["revisor"]).post(_accesos(mundo), {}).status_code == 403
    ajeno = cliente(persona("fx-ajeno-adm", mundo["ajeno"], "ADMIN"))
    assert ajeno.get(_accesos(mundo)).status_code == 404
    admin = cliente(mundo["admin"])
    assert admin.get(_accesos(mundo, codigo="FX-OTRO")).status_code == 404
    propia = Membership.objects.get(user=mundo["admin"], project=mundo["project"])
    assert admin.get(_accesos(mundo, propia.pk)).status_code == 404


def _marca_de_ingreso(html):
    """Marca SOFOS arriba y Levantamiento Digital al final del panel (ADR 0050, enmienda de ingreso)."""
    assert html.count("Levantamiento Digital") == 1
    assert "ui/marca/LD_icono_oscuro.svg" in html and "sofos_atlas_horizontal_oscuro.svg" in html
    assert 'alt="SOFOS"' in html and html.count("<h1") == 1
    assert html.index('class="marca"') < html.index("<h1")
    assert html.index('class="area"') > html.rindex("</form>")


def test_ingreso_404_y_recursos_propios(mundo, client):
    ingreso = client.get(reverse("portal:ingresar")).content.decode()
    assert "viewer/inicio_sofos_v04.png" in ingreso
    _marca_de_ingreso(ingreso)
    assert 'class="arte-nombre"' in ingreso
    r = cliente(mundo["revisor"]).get("/proyectos/FX-VIS/visor/999999/detalle-no/")
    assert r.status_code == 404
    html = r.content.decode()
    assert "Página no encontrada." in html and "999999" not in html
    for pagina in (ingreso, html):
        assert "http://" not in pagina.replace("http://www.w3.org", "")
        assert "https://" not in pagina and " style=" not in pagina


def _cerrar_proyecto(mundo):
    Project.objects.filter(pk=mundo["project"].pk).update(estado="CERRADO")


def test_proyecto_cerrado_no_emite_comparte_reabre_ni_carga(mundo, tmp_path):
    e = _emitir(mundo)
    c = cliente(mundo["publicador"])
    _cerrar_proyecto(mundo)
    antes = _foto()
    detalle = c.get(_ruta(mundo, "detalle")).content.decode()
    assert _ruta(mundo, "compartir", 1) not in detalle and _ruta(mundo, "cerrar", 1) in detalle
    assert c.get(_ruta(mundo, "compartir", 1)).status_code == 302
    with pytest.raises(ErrorVisor, match=MSJ_CERRADO):
        emisiones.compartir(e, mundo["publicador"], [mundo["membresia"]])
    with pytest.raises(ErrorVisor, match=MSJ_CERRADO):
        publicacion.publicar(
            mundo["project"],
            mundo["publicador"],
            tmp_path,
            mundo["archivo"].carpeta,
            "FIXTURE nuevo",
        )
    assert _foto() == antes
    # control: cerrar la revisión sigue permitido; reabrirla, no
    assert c.post(_ruta(mundo, "cerrar", 1)).status_code == 302
    r = c.post(_ruta(mundo, "reabrir", 1))
    assert r.status_code == 422 and MSJ_CERRADO in r.content.decode()
    assert Emision.objects.get(pk=e.pk).cerrada_en is not None


def test_proyecto_cerrado_no_emite_una_nueva(mundo):
    _cerrar_proyecto(mundo)
    r = cliente(mundo["publicador"]).post(
        _ruta(mundo, "emitir", 1), {"revisor": [mundo["membresia"].pk]}
    )
    assert r.status_code == 422 and MSJ_CERRADO in r.content.decode()
    assert not Emision.objects.exists()


def test_compartir_una_revision_cerrada_vuelve_a_detalle(mundo):
    e = _emitir(mundo)
    emisiones.cerrar(e, mundo["publicador"])
    c = cliente(mundo["publicador"])
    for r in (
        c.get(_ruta(mundo, "compartir", 1)),
        c.post(_ruta(mundo, "compartir", 1), {"revisor": [mundo["membresia"].pk]}),
    ):
        assert r.status_code == 302 and "/detalle/" in r["Location"]


def test_cuenta_con_las_pantallas_del_viewer(mundo):
    c = cliente(mundo["publicador"])
    for nombre in ("contrasena", "segundo_factor"):
        html = c.get(reverse(f"portal:{nombre}")).content.decode()
        assert "viewer/inicio_sofos_v04.png" in html
        _marca_de_ingreso(html)
    # control negativo: Inicio no nombra a Levantamiento Digital
    assert "Levantamiento Digital" not in c.get(reverse("portal:inicio")).content.decode()


def test_crear_cuenta_marca_y_orden_de_notas(mundo, settings):
    settings.REGISTRO_LIBRE = True
    settings.REGISTRO_DOMINIO = "oficina.invalid"  # FIXTURE: dominio reservado
    html = Client().get(reverse("portal:crear_cuenta")).content.decode()
    _marca_de_ingreso(html)
    assert html.index("Un Administrador le escribirá") < html.index("Ya tengo cuenta")


def test_la_pagina_500_es_la_del_viewer():
    html = get_template("500.html").render()
    assert "No se pudo completar la solicitud." in html and "SOFOS Viewer" in html
    assert "Levantamiento Digital" not in html


def test_errores_y_emisor_propios(mundo):
    c = cliente(mundo["revisor"])
    r = c.get(_ruta(mundo, "detalle"))
    assert r.status_code == 403
    paginas = [r.content.decode()]
    assert "Su rol no permite abrir esta página." in paginas[0]
    for quien, boton in ((mundo["publicador"], "Ir a Inicio"), (None, "Ir a Ingresar")):
        c = cliente(quien)
        c.handler.enforce_csrf_checks = True
        url = _ruta(mundo, "emitir", 1) if quien else reverse("portal:ingresar")
        r = c.post(url, {})
        paginas.append(r.content.decode())
        assert r.status_code == 403 and "No se envió el formulario." in paginas[-1]
        assert boton in paginas[-1]
    for nombre in ("400.html", "500.html"):
        paginas.append(get_template(nombre).render())
    assert "La solicitud no es válida." in paginas[-2]
    assert all("Levantamiento Digital" not in p and " style=" not in p for p in paginas)
    assert totp.uri("FIXTURE", "u").endswith("&issuer=SOFOS%20Viewer")


def test_la_contrasena_del_viewer_pide_10():
    """El viewer pide 10 caracteres; 9 no bastan (control negativo)."""
    validate_password("Zq7-mesa!k")
    with pytest.raises(ValidationError, match="10 caracteres"):
        validate_password("Zq7-mesa!")


@pytest.mark.parametrize("obligatorio", [True, False])
def test_la_invitacion_anuncia_el_segundo_factor_solo_si_es_obligatorio(
    mundo, settings, obligatorio
):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = obligatorio
    # invita solo el administrador general (ADR 0055)
    type(mundo["admin"]).objects.filter(pk=mundo["admin"].pk).update(administra_viewer=True)
    mundo["admin"].refresh_from_db()
    _, token = invitaciones.crear(
        mundo["project"], mundo["admin"], nombre="Invitada FIXTURE", usuario="fx-invitada",
        rol="REVISOR",
    )  # fmt: skip
    html = Client().get(reverse("portal:invitacion"), {"t": token}, follow=True).content.decode()
    assert "fx-invitada" in html  # control: es el formulario, no «este enlace no sirve»
    assert ("Después activará el segundo factor" in html) is obligatorio
