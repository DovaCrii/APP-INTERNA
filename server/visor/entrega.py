"""Entrega de los archivos de un paquete (encargo 42, T7).

Se trata como API: sin sesión responde 401, nunca redirige. No miembro, Mandante, otro proyecto, retirado o
ruta fuera del manifiesto dan el mismo 404. La ruta se busca exacta en el manifiesto: nunca se arma con lo
recibido. Todo lo demás (304, rangos, X-Accel) ocurre DESPUÉS de autorizar.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator
from pathlib import Path

from accounts import roles
from accounts.models import Membership
from core import seguridad
from django.conf import settings
from django.http import FileResponse, HttpResponse, StreamingHttpResponse
from django.utils.http import parse_etags
from django.views.decorators.http import require_safe

from visor import publicacion
from visor.models import PaqueteVisor

_RANGO = re.compile(r"bytes=(\d+)-(\d+)")
_TIPOS = {".json": "application/json", ".glb": "model/gltf-binary"}
_BLOQUE = 256 * 1024


def _simple(estado: int, texto: str) -> HttpResponse:
    return HttpResponse(texto, status=estado, content_type="text/plain; charset=utf-8")


def _no_existe() -> HttpResponse:
    return _simple(404, "No existe.")


def _denegado(request) -> HttpResponse:
    """El mismo 404, y queda en el registro de seguridad: no es miembro, sin permiso o paquete ajeno."""
    seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=404)
    return _no_existe()


def _danado() -> HttpResponse:
    return _simple(409, "El archivo no pasó la verificación.")


def _tramo(ruta: Path, desde: int, largo: int) -> Iterator[bytes]:
    with ruta.open("rb") as f:
        f.seek(desde)
        while largo and (bloque := f.read(min(_BLOQUE, largo))):
            largo -= len(bloque)
            yield bloque


def _declarado(paquete: PaqueteVisor, ruta: str) -> tuple[int | None, str] | None:
    """(tamaño, SHA-256) de `ruta` si es del paquete; el manifiesto mismo no declara su tamaño."""
    if ruta == publicacion.MANIFIESTO:
        return None, paquete.manifiesto_sha256
    for a in paquete.manifiesto["archivos"]:
        if a["ruta"] == ruta:
            return a["tamano_bytes"], a["sha256"]
    return None


@require_safe
def datos(request, codigo: str, uuid, ruta: str):
    if not request.user.is_authenticated:
        return _simple(401, "Su sesión venció.")
    membresia = Membership.objects.filter(user=request.user, project__codigo=codigo).first()
    if membresia is None or not roles.puede(membresia.rol, "visor.ver"):
        return _denegado(request)
    paquete = PaqueteVisor.objects.filter(
        uuid=uuid, archivo__project_id=membresia.project_id
    ).first()
    if paquete is None:
        return _denegado(request)
    if paquete.estado == PaqueteVisor.RETIRADO:
        return _no_existe()
    declarado = _declarado(paquete, ruta)
    if declarado is None:
        return _no_existe()
    if paquete.estado == PaqueteVisor.DANADO:
        return _danado()
    tamano, sha = declarado
    etag = f'"{sha}"'
    local = publicacion.carpeta_de(paquete) / ruta
    tipo = _TIPOS.get(local.suffix, "application/octet-stream")

    if etag in parse_etags(request.headers.get("If-None-Match", "")):
        respuesta = HttpResponse(status=304)
    elif settings.PAQUETES_ACCEL:
        respuesta = HttpResponse(content_type=tipo)
        respuesta["X-Accel-Redirect"] = f"{settings.PAQUETES_ACCEL}{paquete.uuid}/{ruta}"
    else:
        respuesta = _local(request, local, tipo, tamano, sha)
    respuesta["Cache-Control"] = "private, no-cache"
    respuesta["ETag"] = etag
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta


def _local(request, local: Path, tipo: str, tamano: int | None, sha: str) -> HttpResponse:
    try:
        total = local.stat().st_size
        if tamano is None:  # el manifiesto se comprueba entero: es la referencia de todo lo demás
            if hashlib.sha256(local.read_bytes()).hexdigest() != sha:
                return _danado()
        elif total != tamano:
            return _danado()
    except OSError:
        return _danado()
    pedido = request.headers.get("Range")
    if pedido is None:
        respuesta = FileResponse(local.open("rb"), content_type=tipo)
    else:
        m = _RANGO.fullmatch(pedido.strip())
        desde, hasta = (int(m[1]), int(m[2])) if m else (1, 0)
        if desde > hasta or desde >= total:
            respuesta = _simple(416, "Rango no admitido.")
            respuesta["Content-Range"] = f"bytes */{total}"
            return respuesta
        hasta = min(hasta, total - 1)
        largo = hasta - desde + 1
        respuesta = StreamingHttpResponse(
            _tramo(local, desde, largo), status=206, content_type=tipo
        )
        respuesta["Content-Length"] = str(largo)
        respuesta["Content-Range"] = f"bytes {desde}-{hasta}/{total}"
    respuesta["Accept-Ranges"] = "bytes"
    return respuesta


#: Sesión limitada (encargo 35): una vista de datos responde 401 y nunca redirige.
datos.codigo_restringido = 401
