"""Guardar un archivo que llega de fuera, tratándolo como entrada hostil.

Portado de AeroBim b7ded835434255c1bff86dbffa71ec873d92495e services/api/apps/documents/storage.py — MIT © 2026 Cristóbal Muñoz — DovaCrii

Reglas (las mismas de AeroBim, cuyo storage.py las describe como heredadas de AeroControl;
de AeroControl no se copió código aquí, solo el criterio):
- La extensión no basta: se comprueba la FIRMA real de los primeros bytes y el MIME declarado.
- El nombre del cliente nunca toca el disco: la clave se construye con el SHA-256 del contenido.
- El SHA-256 hace idempotente volver a subir lo mismo y prueba que lo descargado es lo guardado.
- La subida se recorre por tramos: la memoria no depende del tamaño del archivo.
- Escritura atómica (temporal en la misma carpeta + os.replace).
Adaptaciones: sin gettext ni Django en la validación; sin ifczip/IDS; lista de formatos reducida;
validación de MIME declarado (nueva); la raíz es `settings.ALMACEN_DIR`.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import uuid
from pathlib import Path

from django.conf import settings


class CargaRechazada(Exception):
    """El archivo es el problema. `codigo` es estable (para código y logs); el mensaje, para personas."""

    def __init__(self, mensaje: str, codigo: str):
        super().__init__(mensaje)
        self.codigo = codigo


FIRMAS: dict[str, tuple[bytes, ...]] = {
    "pdf": (b"%PDF-",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "docx": (b"PK\x03\x04", b"PK\x05\x06"),
    "xlsx": (b"PK\x03\x04", b"PK\x05\x06"),
    "pptx": (b"PK\x03\x04", b"PK\x05\x06"),
    "zip": (b"PK\x03\x04", b"PK\x05\x06"),
    "dwg": (b"AC10", b"AC1"),
    "dgn": (b"\xd0\xcf\x11\xe0", b"\x08\x09\xfe"),
    "las": (b"LASF",),
    "laz": (b"LASF",),
}
# Texto sin firma: se valida que el primer bloque sea texto legible (sin bytes nulos).
SIN_FIRMA = {"dxf", "ifc", "csv", "txt", "md"}
EXTENSIONES_ACEPTADAS = frozenset(FIRMAS) | SIN_FIRMA

_OOXML = "application/vnd.openxmlformats-officedocument."
MIME_ACEPTADOS: dict[str, frozenset[str]] = {
    "pdf": frozenset({"application/pdf"}),
    "png": frozenset({"image/png"}),
    "jpg": frozenset({"image/jpeg"}),
    "jpeg": frozenset({"image/jpeg"}),
    "docx": frozenset({_OOXML + "wordprocessingml.document"}),
    "xlsx": frozenset({_OOXML + "spreadsheetml.sheet"}),
    "pptx": frozenset({_OOXML + "presentationml.presentation"}),
    "zip": frozenset({"application/zip", "application/x-zip-compressed"}),
    "dwg": frozenset(
        {"image/vnd.dwg", "application/acad", "application/x-acad", "application/dwg"}
    ),
    "dgn": frozenset({"application/x-dgn", "image/vnd.dgn"}),
    "las": frozenset({"application/vnd.las", "application/x-las"}),
    "laz": frozenset({"application/vnd.laszip", "application/x-laz"}),
    "dxf": frozenset({"image/vnd.dxf", "application/dxf", "application/x-dxf"}),
    "ifc": frozenset({"application/x-step", "application/ifc", "model/ifc"}),
    "csv": frozenset({"text/csv", "application/csv"}),
    "txt": frozenset({"text/plain"}),
    "md": frozenset({"text/markdown", "text/plain"}),
}
# Los navegadores mandan esto cuando no conocen el tipo; la firma es la defensa real.
MIME_GENERICOS = frozenset({"", "application/octet-stream"})

TROZO = 1024 * 1024
CABECERA = 4096


def extension_de(nombre: str) -> str:
    return Path(nombre).suffix.lower().lstrip(".")


def tamano_maximo() -> int:
    return int(settings.REGISTRO_TAMANO_MAX_BYTES)


def normalize_storage_key(clave: str) -> str:
    """Rechaza (no limpia) claves que puedan salirse de su carpeta."""
    if not clave or clave != clave.strip():
        raise CargaRechazada("La clave de almacenamiento está vacía o con espacios.", "clave-vacia")
    if clave.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", clave):
        raise CargaRechazada("La clave de almacenamiento no puede ser absoluta.", "clave-absoluta")
    partes = re.split(r"[/\\]", clave)
    if any(p in {"", ".", ".."} for p in partes):
        raise CargaRechazada("La clave de almacenamiento sale de su carpeta.", "clave-fuera")
    return "/".join(partes)


def validar_tamano(tamano: int) -> None:
    if tamano > tamano_maximo():
        raise CargaRechazada(
            f"El archivo supera el tope de {tamano_maximo() // (1024 * 1024)} MiB.",
            "demasiado-grande",
        )


def validar_extension(nombre_original: str) -> str:
    ext = extension_de(nombre_original)
    if ext not in EXTENSIONES_ACEPTADAS:
        raise CargaRechazada(
            f"No se aceptan archivos con extensión «{ext or '—'}».", "extension-no-aceptada"
        )
    return ext


def validar_mime(extension: str, declarado: str | None) -> None:
    mime = (declarado or "").split(";", 1)[0].strip().lower()
    if mime in MIME_GENERICOS or mime in MIME_ACEPTADOS[extension]:
        return
    raise CargaRechazada(
        f"El tipo declarado «{mime}» no corresponde a un archivo «{extension}».", "mime-no-coincide"
    )


def parece_texto(bloque: bytes) -> bool:
    """Sin bytes nulos y casi todo imprimible. (Decodificar en latin-1 no sirve: nunca falla.)"""
    if not bloque or b"\x00" in bloque:
        return False
    imprimibles = sum(1 for b in bloque if 32 <= b < 127 or b in (9, 10, 13) or b >= 160)
    return imprimibles / len(bloque) >= 0.9


def validar_cabecera(extension: str, cabecera: bytes) -> None:
    if extension in FIRMAS:
        if not any(cabecera[:16].startswith(f) for f in FIRMAS[extension]):
            raise CargaRechazada(
                f"El contenido no corresponde a un archivo «{extension}».", "firma-no-coincide"
            )
    elif not parece_texto(cabecera[:CABECERA]):
        raise CargaRechazada(f"Un archivo «{extension}» debe ser texto.", "no-es-texto")


def validar_subida(archivo) -> tuple[str, str, int]:
    """Valida un archivo subido recorriéndolo por tramos. Devuelve (extension, sha256, tamano).

    Se fía del tamaño LEÍDO, no del declarado. El `seek(0)` final deja el archivo listo para guardar.
    """
    validar_tamano(archivo.size)  # primero el declarado: evita leer un archivo enorme para nada
    extension = validar_extension(archivo.name)
    validar_mime(extension, getattr(archivo, "content_type", ""))
    archivo.seek(0)
    digest = hashlib.sha256()
    cabecera = b""
    total = 0
    for trozo in iter(lambda: archivo.read(TROZO), b""):
        if not cabecera:
            cabecera = trozo[:CABECERA]
        total += len(trozo)
        validar_tamano(total)
        digest.update(trozo)
    archivo.seek(0)
    if total == 0:
        raise CargaRechazada("El archivo está vacío.", "vacio")
    validar_cabecera(extension, cabecera)
    return extension, digest.hexdigest(), total


def clave_para(sha256: str, extension: str) -> str:
    """Clave en disco: se CONSTRUYE (sha y extensión validados), nunca se recibe."""
    if not re.fullmatch(r"[0-9a-f]{64}", sha256) or extension not in EXTENSIONES_ACEPTADAS:
        raise CargaRechazada("Datos de clave inválidos.", "clave-invalida")
    return normalize_storage_key(f"fuentes/{sha256[:2]}/{sha256}.{extension}")


def ruta_de(clave: str) -> Path:
    return Path(settings.ALMACEN_DIR) / normalize_storage_key(clave)


def _escribir_de_una_pieza(destino: Path, volcar) -> None:
    """Temporal en la misma carpeta + os.replace: o está el archivo entero o no está."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    # nombre único por escritura: dos subidas iguales a la vez no comparten temporal
    temporal = destino.with_name(f".{destino.name}.{uuid.uuid4().hex[:12]}.parcial")
    try:
        with temporal.open("wb") as salida:
            volcar(salida)
        os.replace(temporal, destino)
    finally:
        temporal.unlink(missing_ok=True)


def guardar_subida(clave: str, archivo, tamano_esperado: int, sha256_esperado: str) -> Path:
    """Copia el archivo subido al almacén sin cargarlo en memoria. Idempotente por clave.

    Si ya hay un archivo con esa clave NO se confía en él por el tamaño: se calcula su SHA-256 y solo se
    reutiliza si coincide; si no (archivo corrupto o manipulado) se reemplaza con la subida ya validada.
    """
    destino = ruta_de(clave)
    if destino.is_file() and destino.stat().st_size == tamano_esperado:
        if sha256_de_archivo(destino) == sha256_esperado:
            return destino
    archivo.seek(0)
    _escribir_de_una_pieza(destino, lambda salida: shutil.copyfileobj(archivo, salida, TROZO))
    return destino


def sha256_de_descriptor(f) -> str:
    """SHA-256 de un archivo ya abierto (desde la posición 0); deja el puntero al inicio."""
    f.seek(0)
    digest = hashlib.sha256()
    for trozo in iter(lambda: f.read(TROZO), b""):
        digest.update(trozo)
    f.seek(0)
    return digest.hexdigest()


def sha256_de_archivo(ruta: Path) -> str:
    digest = hashlib.sha256()
    with ruta.open("rb") as f:
        for trozo in iter(lambda: f.read(TROZO), b""):
            digest.update(trozo)
    return digest.hexdigest()
