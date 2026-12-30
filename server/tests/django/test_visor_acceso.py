"""Archivos 3D: lista, página y entrega de datos (encargo 42, T7). Solo datos sintéticos."""

from __future__ import annotations

import json
import logging
import re

import pytest
from accounts.models import Membership, User
from core import formato
from core.models import AuditEvent
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from projects.models import Project
from visor import publicacion, servicios
from visor.models import PaqueteVisor

from tests.django.test_visor_publicar import _armar

OCTREE = b"FIXTURE puntos"


def _persona(nombre, project, rol):
    u = User.objects.create_user(nombre, password=None)
    Membership.objects.create(user=u, project=project, rol=rol)
    return u


def _cliente(u=None):
    c = Client()
    if u:
        c.force_login(u)
    return c


@pytest.fixture
def mundo(db, tmp_path, settings):
    settings.PAQUETES_DIR = tmp_path / "paquetes"
    settings.PAQUETES_ACCEL = None
    settings.VISOR_DIR = tmp_path / "visor"
    project = Project.objects.create(codigo="FX-ACC", nombre="Proyecto FIXTURE acceso")
    ajeno = Project.objects.create(codigo="FX-OTRO", nombre="Otro proyecto FIXTURE")
    topo = _persona("fx-topo", project, "TOPOGRAFO")
    mandante = _persona("fx-mandante", project, "CLIENTE_OBSERVADOR")
    vecino = _persona("fx-vecino", ajeno, "TOPOGRAFO")
    origen = _armar(tmp_path / "origen")
    carpeta, _ = servicios.crear_ruta(project, topo, "02 Nubes/Patio")
    paquete = publicacion.publicar(project, topo, origen, carpeta, "Patio norte")
    return {
        "project": project, "topo": topo, "mandante": mandante, "vecino": vecino,
        "carpeta": carpeta, "paquete": paquete, "origen": origen, "tmp": tmp_path,
    }  # fmt: skip


def _datos(mundo, ruta="octree.bin", codigo="FX-ACC", paquete=None):
    u = (paquete or mundo["paquete"]).uuid
    return reverse("visor:datos", args=[codigo, u, ruta])


def _cuerpo(r) -> bytes:
    return b"".join(r.streaming_content) if r.streaming else r.content


def test_archivo_completo_con_cabeceras(mundo):
    r = _cliente(mundo["topo"]).get(_datos(mundo))
    assert (r.status_code, _cuerpo(r)) == (200, OCTREE)
    assert r["Cache-Control"] == "private, no-cache"
    assert r["X-Content-Type-Options"] == "nosniff"
    assert r["ETag"].strip('"') == mundo["paquete"].manifiesto["archivos"][2]["sha256"]
    assert "Content-Encoding" not in r
    m = _cliente(mundo["topo"]).get(_datos(mundo, "paquete.json"))
    assert json.loads(_cuerpo(m)) == mundo["paquete"].manifiesto


@pytest.mark.parametrize(
    ("rango", "esperado", "tramo"),
    [
        ("bytes=0-6", 206, OCTREE[:7]),
        ("bytes=8-999", 206, OCTREE[8:]),
        ("bytes=0-1,3-4", 416, None),
        ("bytes=999-1000", 416, None),
        ("bytes=5-2", 416, None),
        ("bytes=-4", 416, None),
        ("lineas=0-1", 416, None),
    ],
)
def test_rangos(rango, esperado, tramo, mundo):
    r = _cliente(mundo["topo"]).get(_datos(mundo), HTTP_RANGE=rango)
    assert r.status_code == esperado
    if tramo is None:
        assert r["Content-Range"] == f"bytes */{len(OCTREE)}"
    else:
        assert _cuerpo(r) == tramo
        assert r["Content-Range"].endswith(f"/{len(OCTREE)}")
        assert r["Content-Length"] == str(len(tramo))


def test_sin_sesion_es_401_sin_redireccion(mundo):
    for url in [_datos(mundo), _datos(mundo, codigo="NO-EXISTE")]:
        r = _cliente().get(url)
        assert r.status_code == 401 and "Location" not in r


def test_todo_lo_no_permitido_es_el_mismo_404(mundo):
    topo, etag = mundo["topo"], f'"{mundo["paquete"].manifiesto["archivos"][2]["sha256"]}"'
    casos = [
        (mundo["vecino"], _datos(mundo)),  # no miembro
        (mundo["mandante"], _datos(mundo)),
        (mundo["vecino"], _datos(mundo, codigo="FX-OTRO")),  # paquete de otro proyecto
        (topo, _datos(mundo, codigo="NO-EXISTE")),
        (topo, _datos(mundo, "no-declarado.bin")),
        (topo, _datos(mundo, "../paquete.json")),
        (topo, _datos(mundo, "./octree.bin")),
        (topo, _datos(mundo, "OCTREE.BIN")),
    ]
    cuerpos = set()
    for usuario, url in casos:
        r = _cliente(usuario).get(url, HTTP_IF_NONE_MATCH=etag)  # autoriza antes del 304
        assert r.status_code == 404, url
        cuerpos.add(r.content)
    publicacion.retirar(mundo["paquete"].archivo, 1, topo, "FIXTURE: retiro")
    r = _cliente(topo).get(_datos(mundo), HTTP_IF_NONE_MATCH=etag)
    assert r.status_code == 404
    assert cuerpos == {r.content}


def test_los_404_de_permiso_quedan_en_el_registro_de_seguridad(mundo, caplog):
    caplog.set_level(logging.INFO, logger="jej.seguridad")

    def eventos():
        return [json.loads(r.getMessage()) for r in caplog.records if r.name == "jej.seguridad"]

    otro = "00000000-0000-0000-0000-000000000000"
    for usuario, url in [
        (mundo["vecino"], _datos(mundo)),
        (mundo["mandante"], _datos(mundo)),
        (mundo["vecino"], _datos(mundo, codigo="FX-OTRO")),
        (mundo["topo"], reverse("visor:datos", args=["FX-ACC", otro, "octree.bin"])),
    ]:
        c = _cliente(usuario)
        caplog.clear()  # el ingreso también se registra
        assert c.get(url).status_code == 404
        (e,) = eventos()
        assert (e["evento"], e["estado"], e["ruta"]) == ("ACCESO_DENEGADO", 404, "visor:datos")
        assert e["usuario"] == usuario.pk
    c = _cliente(mundo["topo"])
    caplog.clear()  # control negativo: una ruta no declarada o un acceso válido no se registran
    assert c.get(_datos(mundo, "no-declarado.bin")).status_code == 404
    assert c.get(_datos(mundo)).status_code == 200
    assert eventos() == []


def test_304_despues_de_autorizar(mundo):
    c = _cliente(mundo["topo"])
    etag = c.get(_datos(mundo))["ETag"]
    r = c.get(_datos(mundo), HTTP_IF_NONE_MATCH=etag)
    assert r.status_code == 304 and r["ETag"] == etag and not r.content
    Membership.objects.filter(user=mundo["topo"]).delete()
    assert c.get(_datos(mundo), HTTP_IF_NONE_MATCH=etag).status_code == 404


def _aperturas():
    return list(AuditEvent.objects.filter(accion="ARCHIVO_3D_ABIERTO").order_by("pk"))


def test_abrir_queda_en_la_auditoria_y_las_teselas_no(mundo, settings):
    _instalar_visor(settings.VISOR_DIR)
    publicacion.publicar(
        mundo["project"], mundo["topo"], mundo["origen"], mundo["carpeta"], "Patio norte",
        nueva_version=True,
    )  # fmt: skip
    archivo = mundo["paquete"].archivo_id
    url = reverse("visor:abrir", args=["FX-ACC", archivo])
    c = _cliente(mundo["topo"])
    assert c.get(url).status_code == 200
    assert c.get(url + "?version=1").status_code == 200
    for ruta in ["paquete.json", "octree.bin"]:  # datos del visor: no son aperturas
        assert c.get(_datos(mundo, ruta)).status_code == 200
    assert c.get(_datos(mundo), HTTP_RANGE="bytes=0-6").status_code == 206
    eventos = _aperturas()
    assert [e.despues for e in eventos] == [{"version": 2}, {"version": 1}]
    for e in eventos:
        assert (e.actor, e.proyecto) == (mundo["topo"], mundo["project"])
        assert (e.objeto_tipo, e.objeto_id, e.origen) == ("ArchivoVisor", str(archivo), "USUARIO")


def test_lo_que_no_se_abre_no_queda_como_apertura(mundo, settings):
    archivo = mundo["paquete"].archivo_id
    url = reverse("visor:abrir", args=["FX-ACC", archivo])
    topo = _cliente(mundo["topo"])
    assert topo.get(url).status_code == 503  # sin visor instalado
    _instalar_visor(settings.VISOR_DIR)
    casos = [
        (mundo["vecino"], url),  # no miembro
        (mundo["mandante"], url),
        (mundo["vecino"], reverse("visor:abrir", args=["FX-OTRO", archivo])),
        (mundo["topo"], reverse("visor:abrir", args=["FX-ACC", 999999])),
        (mundo["topo"], url + "?version=9"),
    ]
    for usuario, destino in casos:
        assert _cliente(usuario).get(destino).status_code == 404, destino
    assert _cliente().get(url).status_code == 302
    assert topo.head(url).status_code == 200
    publicacion.retirar(mundo["paquete"].archivo, 1, mundo["topo"], "FIXTURE: retiro")
    assert topo.get(url).status_code == 404
    assert _aperturas() == []


@pytest.mark.parametrize("accel", [None, "/_paquetes/"], ids=["directo", "x-accel"])
@pytest.mark.parametrize("dano", ["marcado", "tamano", "falta", "manifiesto"])
def test_danado_es_409(dano, accel, mundo, settings):
    settings.PAQUETES_ACCEL = accel
    carpeta = publicacion.carpeta_de(mundo["paquete"])
    ruta = "octree.bin"
    if dano == "marcado":
        p = mundo["paquete"]
        p.estado = PaqueteVisor.DANADO
        p.save()
    elif dano == "tamano":
        (carpeta / ruta).write_bytes(b"corto")
    elif dano == "falta":
        (carpeta / ruta).unlink()
    else:
        ruta = "paquete.json"
        (carpeta / ruta).write_text("{}")
    r = _cliente(mundo["topo"]).get(_datos(mundo, ruta))
    assert r.status_code == 409 and "X-Accel-Redirect" not in r


def test_limite_un_cambio_de_igual_tamano_no_se_detecta_al_entregar(mundo):
    """Por rangos no se calcula la suma del archivo en cada pedido: lo detecta `verificar`."""
    octree = publicacion.carpeta_de(mundo["paquete"]) / "octree.bin"
    original = octree.read_bytes()
    octree.write_bytes(bytes(b ^ 0xFF for b in original))
    r = _cliente(mundo["topo"]).get(_datos(mundo), HTTP_RANGE="bytes=0-6")
    assert r.status_code == 206
    assert b"".join(r.streaming_content) == bytes(b ^ 0xFF for b in original[:7])
    assert publicacion.problemas_de(mundo["paquete"])


def test_produccion_entrega_por_x_accel(mundo, settings):
    settings.PAQUETES_ACCEL = "/_paquetes/"
    r = _cliente(mundo["topo"]).get(_datos(mundo), HTTP_RANGE="bytes=0-6")
    assert r.status_code == 200 and not r.content
    assert r["X-Accel-Redirect"] == f"/_paquetes/{mundo['paquete'].uuid}/octree.bin"
    assert r["Cache-Control"] == "private, no-cache" and r["ETag"]
    r = _cliente(mundo["mandante"]).get(_datos(mundo))
    assert r.status_code == 404 and "X-Accel-Redirect" not in r


def test_consultas_fijas_por_peticion(mundo):
    c = _cliente(mundo["topo"])
    with CaptureQueriesContext(connection) as q:
        c.get(_datos(mundo), HTTP_RANGE="bytes=0-6")
    assert len(q) <= 5, [x["sql"] for x in q]


# --- lista y página ------------------------------------------------------------------------------------


def _lista(mundo, consulta="", usuario=None):
    url = reverse("visor:visor", args=["FX-ACC"]) + consulta
    return _cliente(usuario or mundo["topo"]).get(url)


def test_la_lista_dice_quien_publico_y_el_vacio_quien_publica(mundo):
    html = _lista(mundo).content.decode()
    assert ">Publicado por<" in html and 'data-rotulo="Publicado por">fx-topo<' in html
    motivo = "Los publica Topografía, Coordinación o Dirección."
    assert motivo not in html  # control negativo: con archivos no hay mensaje de vacío
    publicacion.retirar(mundo["paquete"].archivo, 1, mundo["topo"], "FIXTURE: retiro")
    assert motivo in _lista(mundo).content.decode()
    assert motivo in _inicio(mundo["topo"])


def test_lista_por_carpeta(mundo):
    r = _lista(mundo)  # sin pedir carpeta: la primera con archivos
    html = r.content.decode()
    assert r.status_code == 200 and "Patio norte" in html
    fila = f'id="archivo-{mundo["paquete"].archivo_id}"'
    for texto in [
        fila,
        "Sin declarar",
        "02 Nubes",
        "FIXTURE",
        ">Abrir en SOFOS Viewer<",
        "29,2 MB",
        "LAZ",
    ]:
        assert texto in html, texto
    vacia = servicios.buscar_carpeta(mundo["project"], "02 Nubes")
    assert (
        "Esta carpeta no tiene archivos." in _lista(mundo, f"?carpeta={vacia.pk}").content.decode()
    )


@pytest.mark.parametrize("consulta", ["?carpeta=999999", "?carpeta=x", "?carpeta=-1", "?carpeta="])
def test_carpeta_inexistente_404(consulta, mundo):
    assert _lista(mundo, consulta).status_code == 404


def test_carpeta_de_otro_proyecto_404(mundo):
    otro = Project.objects.get(codigo="FX-OTRO")
    ajena = servicios.crear_carpeta(otro, mundo["vecino"], "Ajena")
    assert _lista(mundo, f"?carpeta={ajena.pk}").status_code == 404


def test_retirado_no_aparece_y_su_enlace_da_404(mundo):
    archivo = mundo["paquete"].archivo_id
    publicacion.retirar(mundo["paquete"].archivo, 1, mundo["topo"], "FIXTURE: retiro")
    html = _lista(mundo).content.decode()
    assert "Todavía no hay archivos publicados." in html and "Patio norte" not in html
    url = reverse("visor:abrir", args=["FX-ACC", archivo])
    assert _cliente(mundo["topo"]).get(url).status_code == 404
    assert _cliente(mundo["topo"]).get(url + "?version=1").status_code == 404


def test_danado_se_informa_sin_abrir(mundo):
    p = mundo["paquete"]
    enlace = f'href="{reverse("visor:abrir", args=["FX-ACC", p.archivo_id])}"'
    assert enlace in _lista(mundo).content.decode()  # control: antes del daño se puede abrir
    p.estado = PaqueteVisor.DANADO
    p.save()
    html = _lista(mundo).content.decode()
    assert "No disponible: falló la verificación." in html
    assert enlace not in html and "Abrir en SOFOS Viewer" not in html


def _instalar_visor(carpeta):
    (carpeta / "assets").mkdir(parents=True)
    for nombre in ["a.js", "a.css", "f.css"]:
        (carpeta / "assets" / nombre).write_text("")
    manifiesto = {
        "_f.js": {"file": "assets/f.js", "css": ["assets/f.css"]},
        "visor.html": {"file": "assets/a.js", "css": ["assets/a.css"], "imports": ["_f.js"]},
    }
    (carpeta / "manifiesto-vite.json").write_text(json.dumps(manifiesto))


def test_pagina_sin_visor_instalado_503(mundo):
    url = reverse("visor:abrir", args=["FX-ACC", mundo["paquete"].archivo_id])
    r = _cliente(mundo["topo"]).get(url)
    assert r.status_code == 503 and "El visor no está instalado." in r.content.decode()


def test_pagina_entrega_los_datos_del_visor(mundo, settings):
    _instalar_visor(settings.VISOR_DIR)
    archivo = mundo["paquete"].archivo_id
    publicacion.publicar(
        mundo["project"], mundo["topo"], mundo["origen"], mundo["carpeta"], "Patio norte",
        nueva_version=True,
    )  # fmt: skip
    url = reverse("visor:abrir", args=["FX-ACC", archivo])
    html = _cliente(mundo["topo"]).get(url).content.decode()
    ultimo = PaqueteVisor.objects.get(archivo_id=archivo, version=2)
    atributos = dict(re.findall(r'data-([a-z]+)="([^"]*)"', html))
    assert atributos == {
        "base": f"/proyectos/FX-ACC/visor/datos/{ultimo.uuid}/",
        "volver": f"/proyectos/FX-ACC/visor/?carpeta={mundo['carpeta'].pk}#archivo-{archivo}",
        "carpeta": "Patio",
        "nombre": "Patio norte",
        "version": "2",
        "usuario": "fx-topo",
        "ingreso": reverse("portal:ingresar"),
        "ruta": "FX-ACC / 02 Nubes / Patio",
        "publicado": formato.fecha_hora_cl(ultimo.fecha)[:10],
        "ultima": "true",
        "tipo": f"Nube {ultimo.manifiesto['origen']['formato']}",
        "fixture": "true",
        "logo": "/static/ui/marca/sofos_atlas_horizontal_oscuro.svg",
        # SOFOS Viewer (ADR 0050): marca del visor y símbolo para teléfono
        "simbolo": "/static/ui/marca/sofos_atlas_16px_oscuro.svg",
        "producto": "sofos-viewer",
    }
    for recurso in ["/static/visor/assets/a.js", "/static/visor/assets/a.css", "f.css"]:
        assert recurso in html
    # un enlace con ?version=1 sigue abriendo la 1, que ya no es la última
    anterior = _cliente(mundo["topo"]).get(url + "?version=1").content.decode()
    assert f"datos/{mundo['paquete'].uuid}/" in anterior
    assert 'data-version="1"' in anterior and 'data-ultima="false"' in anterior
    assert _cliente(mundo["topo"]).get(url + "?version=3").status_code == 404


def test_sesion_limitada_recibe_401_y_nunca_redireccion(mundo):
    """Clave temporal sin cambiar: el visor debe poder pedir que se vuelva a ingresar."""
    topo = mundo["topo"]
    assert _cliente(topo).get(_datos(mundo)).status_code == 200  # control: sin restricción, entrega
    topo.debe_cambiar_clave = True
    topo.save(update_fields=["debe_cambiar_clave"])
    r = _cliente(topo).get(_datos(mundo))
    assert r.status_code == 401
    assert "Location" not in r


# --- Inicio: «Archivos 3D publicados recientemente» -----------------------------------------------------

SECCION = "Archivos 3D publicados recientemente"


def _inicio(usuario) -> str:
    return _cliente(usuario).get(reverse("portal:inicio")).content.decode()


def test_inicio_lista_lo_publicado_con_abrir(mundo):
    html = _inicio(mundo["topo"])
    url = reverse("visor:abrir", args=["FX-ACC", mundo["paquete"].archivo_id])
    for texto in [
        SECCION,
        "Patio norte",
        f'href="{url}"',
        ">Abrir en SOFOS Viewer<",
        "Nube LAZ",
        "FIXTURE",
    ]:
        assert texto in html, texto


def test_inicio_mandante_no_ve_la_seccion(mundo):
    html = _inicio(mundo["mandante"])
    assert SECCION not in html and "Patio norte" not in html


def test_inicio_aisla_por_proyecto_y_muestra_vacio(mundo):
    html = _inicio(mundo["vecino"])  # ve el visor de FX-OTRO, donde no hay nada
    assert SECCION in html and "Todavía no hay archivos publicados." in html
    assert "Patio norte" not in html
    # Mandante en el proyecto con archivos y con acceso en el otro: sigue sin ver los archivos
    Membership.objects.create(
        user=mundo["vecino"], project=mundo["project"], rol="CLIENTE_OBSERVADOR"
    )
    assert "Patio norte" not in _inicio(mundo["vecino"])


def test_inicio_no_muestra_lo_retirado(mundo):
    publicacion.retirar(mundo["paquete"].archivo, 1, mundo["topo"], "FIXTURE: retiro")
    html = _inicio(mundo["topo"])
    assert "Patio norte" not in html and "Todavía no hay archivos publicados." in html


def test_inicio_consultas_no_crecen_con_los_archivos(mundo):
    def consultas():
        c = _cliente(mundo["topo"])
        with CaptureQueriesContext(connection) as q:
            c.get(reverse("portal:inicio"))
        return len(q)

    una = consultas()
    publicacion.publicar(
        mundo["project"], mundo["topo"], mundo["origen"], mundo["carpeta"], "Patio sur"
    )
    assert consultas() == una


def test_la_pagina_trae_el_menu_del_portal(mundo, settings):
    _instalar_visor(settings.VISOR_DIR)
    url = reverse("visor:abrir", args=["FX-ACC", mundo["paquete"].archivo_id])
    html = _cliente(mundo["topo"]).get(url).content.decode()
    plantilla = html.split('<template id="plantilla-usuario">')[1].split("</template>")[0]
    assert "Usuario: fx-topo" in plantilla and "Cerrar sesión" in plantilla
    assert f'action="{reverse("portal:salir")}"' in plantilla and "csrfmiddlewaretoken" in plantilla
    cabeza = html.split("</head>")[0]
    # el tema va antes que los estilos y sin código en línea (CSP)
    assert cabeza.index("ui/tema.js") < cabeza.index('rel="stylesheet"')
    assert "<script>" not in html


def test_la_cabecera_describe_la_version_abierta_y_no_la_vigente(mundo, settings, tmp_path):
    _instalar_visor(settings.VISOR_DIR)
    origen = _armar(tmp_path / "real", cambiar=lambda m: m.update(es_fixture=False))
    publicacion.publicar(
        mundo["project"], mundo["topo"], origen, mundo["carpeta"], "Patio norte",
        nueva_version=True, confirmo_datos_reales=True,
    )  # fmt: skip
    url = reverse("visor:abrir", args=["FX-ACC", mundo["paquete"].archivo_id])
    cliente = _cliente(mundo["topo"])
    vigente, anterior = [cliente.get(url + q).content.decode() for q in ("", "?version=1")]
    assert 'data-fixture="false"' in vigente and 'data-fixture="true"' in anterior
    formato_abierto = mundo["paquete"].manifiesto["origen"]["formato"]
    assert f'data-tipo="Nube {formato_abierto}"' in anterior
