"""Miniaturas de Archivos 3D (tanda M): las fija quien ya puede publicar, desde una captura del visor.

`POST` recibe el PNG como cuerpo de la petición (con CSRF) y `GET` lo entrega con las mismas reglas de acceso
que los datos del paquete. No toca el paquete ni su SHA-256.
"""

from __future__ import annotations

import hashlib
import struct
import zlib

from accounts import roles
from accounts.models import Membership
from core import audit, seguridad
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.utils.http import parse_etags
from django.views.decorators.http import require_http_methods

from visor import entrega, visibilidad
from visor.models import MiniaturaPaquete, PaqueteVisor
from visor.servicios import ErrorVisor, exigir_abierto, exigir_publicador

#: Límites de interfaz (FIXTURE, sin fuente): tamaño del PNG y dimensiones en píxeles.
TAMANO_MAX = 2 * 1024 * 1024
ANCHO_MAX = 960
ALTO_MAX = 540

_FIRMA = b"\x89PNG\r\n\x1a\n"
#: Canales por tipo de color admitido (RGB y RGBA de 8 bits, lo que produce un lienzo).
_CANALES = {2: 3, 6: 4}
NO_ES_PNG = "El contenido no es un PNG válido."
#: Trozos admitidos: los tres del formato y los auxiliares de color y resolución. Los que llevan texto, fecha,
#: metadatos o animación se rechazan.
_TROZOS = {b"IHDR", b"IDAT", b"IEND", b"cHRM", b"gAMA", b"pHYs", b"sBIT", b"sRGB"}


def _trozos(datos: bytes):
    """(tipo, contenido) de cada trozo del PNG; comprueba largo y CRC, y que nada siga a IEND."""
    if not datos.startswith(_FIRMA):
        raise ErrorVisor(NO_ES_PNG)
    i = len(_FIRMA)
    while i + 12 <= len(datos):
        largo = int.from_bytes(datos[i : i + 4])
        fin = i + 12 + largo
        if fin > len(datos):
            break
        tipo, contenido = datos[i + 4 : i + 8], datos[i + 8 : fin - 4]
        if zlib.crc32(datos[i + 4 : fin - 4]) != int.from_bytes(datos[fin - 4 : fin]):
            break
        yield tipo, contenido
        i = fin
        if tipo == b"IEND":
            if i != len(datos):
                break
            return
    raise ErrorVisor(NO_ES_PNG)


def comprobar_png(datos: bytes) -> None:
    """Lanza `ErrorVisor` si no es un PNG completo, RGB o RGBA de 8 bits, dentro de los límites."""
    if len(datos) > TAMANO_MAX:
        raise ErrorVisor(f"La miniatura supera {TAMANO_MAX} bytes.")
    trozos = list(_trozos(datos))
    tipos = [t for t, _ in trozos]
    idat = [i for i, t in enumerate(tipos) if t == b"IDAT"]
    if (
        tipos[0] != b"IHDR"
        or tipos.count(b"IHDR") != 1
        or not set(tipos) <= _TROZOS
        or not idat
        or idat != list(range(idat[0], idat[0] + len(idat)))  # contiguos
        or trozos[-1][1]  # IEND va vacío
    ):
        raise ErrorVisor(NO_ES_PNG)
    if len(trozos[0][1]) != 13:
        raise ErrorVisor(NO_ES_PNG)
    ancho, alto, bits, color, compresion, filtro, entrelazado = struct.unpack(
        ">IIBBBBB", trozos[0][1]
    )
    if not (1 <= ancho <= ANCHO_MAX and 1 <= alto <= ALTO_MAX):
        raise ErrorVisor(f"La miniatura debe medir como máximo {ANCHO_MAX} × {ALTO_MAX} píxeles.")
    if bits != 8 or color not in _CANALES or compresion or filtro or entrelazado:
        raise ErrorVisor(NO_ES_PNG)
    fila = 1 + ancho * _CANALES[color]
    descompresor = zlib.decompressobj()
    try:  # se descomprime con tope: un PNG pequeño no puede expandirse sin límite
        pixeles = descompresor.decompress(
            b"".join(c for t, c in trozos if t == b"IDAT"), fila * alto + 1
        )
    except zlib.error as e:
        raise ErrorVisor(NO_ES_PNG) from e
    if (
        len(pixeles) != fila * alto
        or not descompresor.eof
        or descompresor.unused_data  # bytes detrás del flujo comprimido
        or max(pixeles[::fila]) > 4
    ):
        raise ErrorVisor(NO_ES_PNG)


@transaction.atomic
def fijar(
    paquete: PaqueteVisor, usuario, png: bytes, solo_si_falta: bool = False
) -> MiniaturaPaquete | None:
    """Guarda o reemplaza la miniatura de una versión publicada y lo deja en la auditoría.

    Con `solo_si_falta` no pisa una imagen existente y devuelve None.
    """
    project = paquete.archivo.project
    exigir_publicador(usuario, project)
    exigir_abierto(project)  # un proyecto cerrado es de solo lectura
    comprobar_png(png)
    actual = PaqueteVisor.objects.select_for_update().get(pk=paquete.pk)
    if actual.estado != PaqueteVisor.PUBLICADO:
        raise ErrorVisor("Solo una versión publicada admite miniatura.")
    previa = (
        MiniaturaPaquete.objects.filter(paquete=actual).values_list("sha256", flat=True).first()
    )
    if previa and solo_si_falta:
        return None
    sha = hashlib.sha256(png).hexdigest()
    miniatura, _ = MiniaturaPaquete.objects.update_or_create(
        paquete=actual, defaults={"png": png, "sha256": sha, "autor": usuario}
    )
    audit.registrar(
        "MINIATURA_FIJADA", "PaqueteVisor", actual.pk, actor=usuario, proyecto=project,
        antes={"sha256": previa} if previa else None,
        despues={"sha256": sha, "tamano_bytes": len(png), "version": actual.version},
    )  # fmt: skip
    return miniatura


@require_http_methods(["GET", "HEAD", "POST"])
def miniatura(request, codigo: str, uuid):
    if not request.user.is_authenticated:
        return entrega._simple(401, "Su sesión venció.")
    membresia = Membership.objects.filter(user=request.user, project__codigo=codigo).first()
    if membresia is None or not roles.puede(membresia.rol, "visor.ver"):
        return entrega._denegado(request)
    paquete = (
        PaqueteVisor.objects.select_related("archivo__project")
        .filter(uuid=uuid, archivo__project_id=membresia.project_id)
        .first()
    )
    if paquete is None:
        return entrega._denegado(request)
    if paquete.estado == PaqueteVisor.RETIRADO:
        return entrega._no_existe()
    if not visibilidad.ve(membresia, paquete):
        return entrega._denegado(request)
    if request.method == "POST":
        return _recibir(request, codigo, membresia.rol, paquete)
    if paquete.estado == PaqueteVisor.DANADO:
        return entrega._no_existe()
    guardada = MiniaturaPaquete.objects.filter(paquete=paquete)
    sha = guardada.values_list("sha256", flat=True).first()  # sin traer la imagen
    if sha is None:
        return entrega._no_existe()
    etag = f'"{sha}"'
    if etag in parse_etags(request.headers.get("If-None-Match", "")):
        respuesta = HttpResponse(status=304)
    else:
        png, sha = guardada.values_list("png", "sha256").get()  # pudo reemplazarse entremedio
        etag = f'"{sha}"'
        respuesta = HttpResponse(bytes(png), content_type="image/png")
    respuesta["Cache-Control"] = entrega.cache_control()
    respuesta["ETag"] = etag
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta


def _recibir(request, codigo: str, rol: str, paquete: PaqueteVisor) -> HttpResponse:
    if not roles.puede(rol, "visor.publicar"):
        seguridad.registrar(seguridad.ACCESO_DENEGADO, request, estado=403)
        return entrega._simple(403, "Su rol no permite fijar la miniatura.")
    if paquete.estado == PaqueteVisor.DANADO:
        return entrega._danado()
    if request.content_type != "image/png":
        return entrega._simple(415, "Se espera un cuerpo image/png.")
    # tope propio: no depende de CONTENT_LENGTH ni del límite general de cuerpos
    png = request.read(TAMANO_MAX + 1)
    if len(png) > TAMANO_MAX:
        return entrega._simple(413, f"La miniatura supera {TAMANO_MAX} bytes.")
    try:
        guardada = fijar(paquete, request.user, png, request.headers.get("If-None-Match") == "*")
    except ErrorVisor as e:
        return entrega._simple(400, str(e))
    if guardada is None:
        return entrega._simple(412, "Esa versión ya tiene miniatura.")
    url = reverse("visor:miniatura", args=[codigo, paquete.uuid])
    return JsonResponse({"url": url, "sha256": guardada.sha256})


#: Sesión limitada (encargo 35): responde 401 y nunca redirige.
miniatura.codigo_restringido = 401
