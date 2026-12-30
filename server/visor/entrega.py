"""Entrega de los archivos de un paquete (encargo 42, T7).

Se trata como API: sin sesión responde 401, nunca redirige. No miembro, Mandante, otro proyecto, retirado o
ruta fuera del manifiesto dan el mismo 404. La ruta se busca exacta en el manifiesto: nunca se arma con lo
recibido. Todo lo demás (304, rangos, X-Accel) ocurre DESPUÉS de autorizar.

SOFOS Viewer (`VISOR_SIN_BAJAR`, ADR 0054) agrega «ver sin bajar»: es disuasión, no una barrera, porque el
navegador de quien está autorizado recibe los datos igual.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator
from pathlib import Path

from accounts import roles
from accounts.models import Membership
from core import audit, seguridad
from django.conf import settings
from django.core.cache import cache
from django.http import FileResponse, HttpResponse, StreamingHttpResponse
from django.utils.http import parse_etags
from django.views.decorators.http import require_safe

from visor import publicacion, visibilidad
from visor.models import PaqueteVisor

_RANGO = re.compile(r"bytes=(\d+)-(\d+)")
_TIPOS = {".json": "application/json", ".glb": "model/gltf-binary"}
_BLOQUE = 256 * 1024
#: el archivo con todos los puntos de la nube (nombre fijo en `viewer-package-1`)
_PUNTOS = "octree.bin"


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


def marcar_abierto(request, paquete: PaqueteVisor) -> bool:
    """Anota que esta sesión abrió este paquete; True si no estaba anotado. No escribe en la sesión."""
    sesion = hashlib.sha256((request.session.session_key or "").encode()).hexdigest()
    return cache.add(f"visor-abierto:{sesion}:{paquete.pk}", True, settings.SESSION_COOKIE_AGE)


def _registrar_sin_abrir(request, membresia, paquete: PaqueteVisor) -> None:
    """SOFOS Viewer: datos pedidos por una sesión que no abrió la página. Una vez por sesión y paquete.

    Es un registro, no un bloqueo, y no cuenta como apertura. La marca vive en la caché del proceso: si se
    reinicia o la descarta, una página ya abierta puede dejar este evento.
    """
    if marcar_abierto(request, paquete):
        audit.registrar(
            "DATOS_3D_SIN_ABRIR",
            "ArchivoVisor",
            paquete.archivo_id,
            actor=request.user,
            proyecto=membresia.project,
            despues={"version": paquete.version},
        )


def cache_control() -> str:
    """De los datos y la miniatura. Sin bajar, el navegador no los guarda."""
    return "private, no-store" if settings.VISOR_SIN_BAJAR else "private, no-cache"


def _bajada_suelta(request, ruta: str) -> bool:
    """¿Pide datos de una forma que el visor no usa? Abrir la dirección de cualquiera o reanudar una
    descarga con `If-Range`; los puntos, además, sin un rango cerrado."""
    if not settings.VISOR_SIN_BAJAR:
        return False
    if "If-Range" in request.headers:  # lo mandan los gestores de descarga, no el visor
        return True
    if request.headers.get("Sec-Fetch-Dest", "empty") != "empty":  # sin la cabecera no se sabe
        return True
    return ruta == _PUNTOS and _RANGO.fullmatch(request.headers.get("Range", "").strip()) is None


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
    if not visibilidad.ve(membresia, paquete):
        return _denegado(request)
    declarado = _declarado(paquete, ruta)
    if declarado is None:
        return _no_existe()
    if paquete.estado == PaqueteVisor.DANADO:
        return _danado()
    if _bajada_suelta(request, ruta):
        seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=403)
        return _simple(403, "Este archivo solo se ve en el visor.")
    tamano, sha = declarado
    etag = f'"{sha}"'
    local = publicacion.carpeta_de(paquete) / ruta
    tipo = _TIPOS.get(local.suffix, "application/octet-stream")

    if etag in parse_etags(request.headers.get("If-None-Match", "")):
        respuesta = HttpResponse(status=304)
    elif settings.PAQUETES_ACCEL:
        if _largo_integro(local, tamano, sha) is None:  # el proxy entrega sin mirar el contenido
            return _danado()
        respuesta = HttpResponse(content_type=tipo)
        respuesta["X-Accel-Redirect"] = f"{settings.PAQUETES_ACCEL}{paquete.uuid}/{ruta}"
    else:
        respuesta = _local(request, local, tipo, tamano, sha)
    respuesta["Cache-Control"] = cache_control()
    respuesta["ETag"] = etag
    respuesta["X-Content-Type-Options"] = "nosniff"
    entregado = request.method == "GET" and respuesta.status_code in (200, 206, 304)
    if settings.SOFOS_VIEWER and entregado:
        _registrar_sin_abrir(request, membresia, paquete)
    return respuesta


def _largo_integro(local: Path, tamano: int | None, sha: str) -> int | None:
    """Tamaño de `local` si sirve para entregarlo; None si no.

    El manifiesto se comprueba por SHA-256 (es la referencia de todo lo demás); del resto solo existencia y
    tamaño: un cambio de igual tamaño no se ve aquí (lo ven `verificar` y el navegador al leer entero).
    """
    try:
        total = local.stat().st_size
        if tamano is None:
            return total if hashlib.sha256(local.read_bytes()).hexdigest() == sha else None
        return total if total == tamano else None
    except OSError:
        return None


def _local(request, local: Path, tipo: str, tamano: int | None, sha: str) -> HttpResponse:
    total = _largo_integro(local, tamano, sha)
    if total is None:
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
