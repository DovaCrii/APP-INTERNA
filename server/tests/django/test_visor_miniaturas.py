"""Miniaturas de Archivos 3D (tanda M). Solo datos sintéticos."""

from __future__ import annotations

import hashlib
import struct
import zlib
from io import BytesIO

import pytest
from accounts.models import Membership
from core.models import AuditEvent
from django.core.handlers.asgi import ASGIRequest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from visor import miniaturas, publicacion
from visor.models import MiniaturaPaquete, PaqueteVisor
from visor.servicios import ErrorVisor

from tests.django import test_visor_acceso as acceso
from tests.django.test_visor_acceso import _cliente, _lista, _persona

FIRMA = b"\x89PNG\r\n\x1a\n"
mundo = acceso.mundo  # el mismo proyecto FIXTURE de las pruebas de acceso


def _trozo(tipo: bytes, datos: bytes) -> bytes:
    return (
        struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))
    )


def _png(
    ancho=4, alto=3, *, color=6, bits=8, entrelazado=0, filas=None, tono=0x7F, extra=(), idat=None
) -> bytes:
    """PNG FIXTURE de un color. `extra`: trozos (tipo, datos) antes de IDAT; `idat`: trozos ya armados."""
    canales = {0: 1, 2: 3, 6: 4}[color]
    cuerpo = (b"\x00" + bytes([tono]) * ancho * canales) * alto if filas is None else filas
    cabecera = struct.pack(">IIBBBBB", ancho, alto, bits, color, 0, 0, entrelazado)
    if idat is None:
        idat = [(b"IDAT", zlib.compress(cuerpo))]
    trozos = [(b"IHDR", cabecera), *extra, *idat, (b"IEND", b"")]
    return FIRMA + b"".join(_trozo(t, d) for t, d in trozos)


def test_el_limite_es_960_por_540_y_2_mib():
    """Valores de la ficha E59 B1 (FIXTURE): 961 px de ancho o más de 2 MiB se rechazan."""
    assert (miniaturas.ANCHO_MAX, miniaturas.ALTO_MAX) == (960, 540)
    assert miniaturas.TAMANO_MAX == 2 * 1024 * 1024
    miniaturas.comprobar_png(_png(960, 540))
    for malo in (_png(961, 540), _png(extra=[(b"pHYs", b"x" * (2 * 1024 * 1024))])):
        with pytest.raises(ErrorVisor):
            miniaturas.comprobar_png(malo)


def _partido(*entremedio):
    """El mismo contenido en dos IDAT, con `entremedio` entre ambos."""
    z = zlib.compress((b"\x00" + b"\x7f" * 16) * 3)
    return [(b"IDAT", z[:5]), *entremedio, (b"IDAT", z[5:])]


def _url(mundo, codigo="FX-ACC", paquete=None):
    return reverse("visor:miniatura", args=[codigo, (paquete or mundo["paquete"]).uuid])


def _enviar(usuario, url, datos, tipo="image/png", **extra):
    return _cliente(usuario).post(url, data=datos, content_type=tipo, **extra)


def _eventos():
    return list(AuditEvent.objects.filter(accion="MINIATURA_FIJADA").order_by("pk"))


@pytest.mark.parametrize("color", [2, 6])
def test_fijar_entregar_y_reemplazar_queda_auditado(color, mundo):
    topo, url, paquete = mundo["topo"], _url(mundo), mundo["paquete"]
    primera, segunda = _png(color=color), _png(color=color, tono=0x10)
    sha_paquete = paquete.manifiesto_sha256
    assert _cliente(topo).get(url).status_code == 404  # control: sin miniatura todavía
    r = _enviar(topo, url, primera)
    assert r.status_code == 200
    assert r.json() == {"url": url, "sha256": hashlib.sha256(primera).hexdigest()}
    r = _cliente(topo).get(url)
    assert (r.status_code, r.content, r["Content-Type"]) == (200, primera, "image/png")
    assert r["Cache-Control"] == "private, no-cache"
    assert r["X-Content-Type-Options"] == "nosniff"
    assert _cliente(topo).get(url, HTTP_IF_NONE_MATCH=r["ETag"]).status_code == 304
    assert _enviar(topo, url, segunda).status_code == 200
    assert _cliente(topo).get(url).content == segunda
    assert MiniaturaPaquete.objects.count() == 1
    a, b = _eventos()
    assert (a.actor, a.proyecto, a.objeto_tipo) == (topo, mundo["project"], "PaqueteVisor")
    assert a.objeto_id == str(paquete.pk) and a.antes is None
    assert b.antes == {"sha256": a.despues["sha256"]}
    assert b.despues["sha256"] == hashlib.sha256(segunda).hexdigest()
    paquete.refresh_from_db()
    assert paquete.manifiesto_sha256 == sha_paquete
    assert publicacion.verificar() == ([], 1)


@pytest.mark.parametrize(
    "datos",
    [
        b"GIF89a FIXTURE",
        FIRMA,
        _png()[:-1],
        _png() + b"x",
        _png().replace(b"IEND\xae", b"IEND\x00"),
        _png(color=0),
        _png(bits=16),
        _png(entrelazado=1),
        _png(filas=b"\x00"),
        _png(filas=(b"\x00" + b"\x00" * 16) * 4),
        _png(filas=(b"\x09" + b"\x00" * 16) * 3),
        _png(miniaturas.ANCHO_MAX + 1, 1),
        _png(1, miniaturas.ALTO_MAX + 1),
        _png(0, 1),
        _png(extra=[(b"teXt", b"FIXTURE")]),
        _png(extra=[(b"eXIf", b"FIXTURE")]),
        _png(extra=[(b"acTL", b"FIXTURE!")]),
        _png(extra=[(b"ABCD", b"")]),
        _png(idat=[(b"IDAT", zlib.compress((b"\x00" + b"\x7f" * 16) * 3) + b"sobra")]),
        _png(idat=_partido((b"pHYs", b"\x00" * 9))),
        _png(idat=[]),
    ],
)
def test_lo_que_no_es_un_png_admitido_se_rechaza(datos, mundo):
    r = _enviar(mundo["topo"], _url(mundo), datos)
    assert r.status_code == 400
    with pytest.raises(ErrorVisor):
        miniaturas.comprobar_png(b"")  # el cliente de prueba no envía tipo con un cuerpo vacío
    assert not MiniaturaPaquete.objects.exists() and not _eventos()


def test_limites_de_tamano_y_tipo(mundo):
    topo, url = mundo["topo"], _url(mundo)
    maximo = _png(miniaturas.ANCHO_MAX, miniaturas.ALTO_MAX)
    assert _enviar(topo, url, maximo).status_code == 200  # control: en el límite se admite
    admitidos = _png(extra=[(b"sRGB", b"\x00"), (b"pHYs", b"\x00" * 9)], idat=_partido())
    assert (
        _enviar(topo, url, admitidos).status_code == 200
    )  # IDAT contiguos y auxiliares de la lista
    assert _enviar(topo, url, maximo).status_code == 200
    grande = _png(extra=[(b"pHYs", b"x" * miniaturas.TAMANO_MAX)])
    assert _enviar(topo, url, grande).status_code == 413
    with pytest.raises(ErrorVisor):
        miniaturas.fijar(mundo["paquete"], topo, grande)
    assert _enviar(topo, url, _png(), "image/jpeg").status_code == 415
    assert MiniaturaPaquete.objects.get().png == maximo


@pytest.mark.parametrize(("exceso", "estado"), [(False, 200), (True, 413)])
def test_sin_content_length_el_cuerpo_se_lee_con_tope(exceso, estado, mundo):
    """Como lo entrega un servidor ASGI con envío por trozos: sin largo declarado."""
    datos = b"x" * (4 * miniaturas.TAMANO_MAX) if exceso else _png()
    cuerpo = BytesIO(datos)
    request = ASGIRequest(
        {
            "type": "http",
            "method": "POST",
            "path": _url(mundo),
            "query_string": b"",
            "headers": [(b"content-type", b"image/png")],
        },
        cuerpo,
    )
    request.user = mundo["topo"]
    assert "CONTENT_LENGTH" not in request.META
    r = miniaturas.miniatura(request, codigo="FX-ACC", uuid=mundo["paquete"].uuid)
    assert r.status_code == estado
    assert cuerpo.tell() == min(len(datos), miniaturas.TAMANO_MAX + 1)


def test_el_304_no_trae_la_imagen_de_la_base(mundo):
    topo, url = _cliente(mundo["topo"]), _url(mundo)
    _enviar(mundo["topo"], url, _png())

    def pedir(**cabeceras):
        with CaptureQueriesContext(connection) as q:
            r = topo.get(url, **cabeceras)
        return r, any('"png"' in c["sql"] for c in q)

    completa, con_imagen = pedir()
    assert (completa.status_code, con_imagen) == (200, True)  # control: el 200 sí la lee
    r, con_imagen = pedir(HTTP_IF_NONE_MATCH=completa["ETag"])
    assert (r.status_code, con_imagen) == (304, False)


def test_permisos_y_aislamiento(mundo):
    topo, url, png = mundo["topo"], _url(mundo), _png()
    etag = _enviar(topo, url, png) and f'"{hashlib.sha256(png).hexdigest()}"'
    anonimo = _cliente().get(url)
    assert anonimo.status_code == 401 and "Location" not in anonimo
    assert _cliente().post(url, data=png, content_type="image/png").status_code == 401
    cuerpos = set()
    for usuario, destino in [
        (mundo["vecino"], url),
        (mundo["mandante"], url),
        (mundo["vecino"], _url(mundo, "FX-OTRO")),
        (topo, _url(mundo, "NO-EXISTE")),
    ]:
        for r in [
            _cliente(usuario).get(destino, HTTP_IF_NONE_MATCH=etag),
            _enviar(usuario, destino, png),
        ]:
            assert r.status_code == 404, destino
            cuerpos.add(r.content)
    assert len(cuerpos) == 1
    lector = _persona("fx-revisor", mundo["project"], "REVISOR")  # ve, pero no publica
    assert _cliente(lector).get(url).status_code == 200
    assert _enviar(lector, url, png).status_code == 403
    assert len(_eventos()) == 1
    Membership.objects.filter(user=topo).delete()
    assert _cliente(topo).get(url).status_code == 404


def test_post_exige_csrf(mundo):
    c = Client(enforce_csrf_checks=True)
    c.force_login(mundo["topo"])
    assert c.post(_url(mundo), data=_png(), content_type="image/png").status_code == 403
    assert not MiniaturaPaquete.objects.exists()
    token = "a" * 32  # secreto FIXTURE
    c.cookies["csrftoken"] = token
    r = c.post(_url(mundo), data=_png(), content_type="image/png", HTTP_X_CSRFTOKEN=token)
    assert r.status_code == 200


def test_la_lista_muestra_la_miniatura_o_dice_que_no_hay(mundo):
    url = _url(mundo)
    html = _lista(mundo).content.decode()
    assert "Sin miniatura" in html and "iconos.svg#mountain" in html and url not in html
    assert "Versión 1" in html and 'data-rotulo="Miniatura"' not in html
    _enviar(mundo["topo"], url, _png())
    html = _lista(mundo).content.decode()
    assert f'src="{url}"' in html and 'alt="Miniatura de Patio norte"' in html
    assert "Sin miniatura" not in html


def test_una_version_nueva_no_hereda(mundo):
    anterior = _url(mundo)
    _enviar(mundo["topo"], anterior, _png())
    publicacion.publicar(
        mundo["project"], mundo["topo"], mundo["origen"], mundo["carpeta"], "Patio norte",
        nueva_version=True,
    )  # fmt: skip
    nueva = PaqueteVisor.objects.get(version=2)
    assert _cliente(mundo["topo"]).get(_url(mundo, paquete=nueva)).status_code == 404
    html = _lista(mundo).content.decode()
    assert "Sin miniatura" in html and anterior not in html


@pytest.mark.parametrize(("estado", "envio"), [("RETIRADO", 404), ("DAÑADO", 409)])
def test_retirado_o_danado_no_muestra_ni_admite(estado, envio, mundo):
    url = _url(mundo)
    _enviar(mundo["topo"], url, _png())
    p = mundo["paquete"]
    p.estado = estado
    p.save()
    assert _cliente(mundo["topo"]).get(url).status_code == 404
    assert _enviar(mundo["topo"], url, _png(tono=0x10)).status_code == envio
    assert url not in _lista(mundo).content.decode()
    with pytest.raises(ErrorVisor):
        miniaturas.fijar(p, mundo["topo"], _png())
    assert len(_eventos()) == 1
