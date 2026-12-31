"""Subida reanudable desde la web (encargo 66, T5; ADR 0055).

Los archivos llegan por partes a `CARGAS_DIR/recibiendo/<uuid>/`, bajo un nombre que elige el servidor: el
nombre que puso la persona nunca forma parte de una ruta. Aquí se comprueban permisos, límites, tipo por
contenido y la huella de cada parte; la conversión y la publicación son de `visor.cola`.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from datetime import timedelta
from pathlib import Path

from accounts import roles
from accounts.acceso import rol_de
from accounts.models import User
from core import audit
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from projects.models import Project

from visor import publicacion, sistema
from visor.models import (
    NIVELES_MAX,
    Carga,
    CargaArchivo,
    PaqueteVisor,
    clave_nombre,
    validar_nombre,
)
from visor.servicios import (
    ErrorVisor,
    buscar_carpeta,
    exigir_abierto,
    exigir_publicador,
    partes_de_ruta,
)

#: Tamaño de cada parte: política de transporte (cabe en el límite de cuerpo de Django y de nginx).
PARTE_BYTES = 4 * 1024 * 1024
#: Carpeta de una carga que no dice otra (se puede mover después desde el proyecto).
CARPETA_DE = {Carga.NUBE: "Nubes", Carga.OCTREE: "Nubes", Carga.IFC: "Modelos"}
#: Exactamente estos archivos forman un octree preparado.
OCTREE = (publicacion.MANIFIESTO, "metadata.json", "hierarchy.bin", "octree.bin")
EXTENSIONES = {Carga.NUBE: (".las", ".laz", ".e57"), Carga.IFC: (".ifc",)}
#: Comienzo que debe traer el contenido: la extensión sola no basta.
MAGIA = {".las": b"LASF", ".laz": b"LASF", ".e57": b"ASTM-E57", ".ifc": b"ISO-10303-21"}
#: fallos de la comprobación contra el original tras los cuales ya no se reintenta
HUELLA_MAX = 2
MSJ_SIN_NUBES = "Este servidor no convierte nubes: suba el octree preparado."
GB = 1024**3
_SHA = re.compile(r"[0-9a-f]{64}", re.ASCII)
#: estados que conservan el original en el servidor mientras la carga está viva
_CON_ORIGINAL = (Carga.EN_COLA, Carga.CONVIRTIENDO, Carga.PUBLICANDO, Carga.FALLO)
_ORIGINAL_EN_DISCO = (Carga.EN_SERVIDOR, Carga.CONFIRMADO, Carga.ATENCION)


class ErrorCarga(ErrorVisor):
    """Lo pedido no se puede hacer: `estado` es el código HTTP y `datos` lo que ayuda a seguir."""

    def __init__(self, mensaje: str, estado: int = 422, **datos):
        super().__init__(mensaje)
        self.estado = estado
        self.datos = datos


def recibiendo(carga: Carga) -> Path:
    return Path(settings.CARGAS_DIR) / "recibiendo" / str(carga.uuid)


def originales(carga: Carga) -> Path:
    return Path(settings.CARGAS_DIR) / "originales" / str(carga.uuid)


def parte_bytes() -> int:
    return min(PARTE_BYTES, settings.DATA_UPLOAD_MAX_MEMORY_SIZE)


def _paquetes_bytes(project) -> int:
    total = 0
    for m in PaqueteVisor.objects.filter(archivo__project=project).values_list(
        "manifiesto", flat=True
    ):  # incluidos los retirados: sus archivos se conservan
        total += sum(a["tamano_bytes"] for a in m["archivos"])
    return total


def uso_proyecto(project) -> int:
    """Lo que el proyecto ocupa de su cuota: paquetes, originales guardados y cargas en curso."""
    total = _paquetes_bytes(project)
    vivas = Carga.objects.filter(project=project, estado__in=(Carga.SUBIENDO, *_CON_ORIGINAL))
    con_original = Carga.objects.filter(project=project, original_estado__in=_ORIGINAL_EN_DISCO)
    for a in CargaArchivo.objects.filter(carga__in=vivas | con_original):
        total += a.tamano
    return total


def _pendiente_de_otras() -> int:
    filas = CargaArchivo.objects.filter(carga__estado=Carga.SUBIENDO).values_list(
        "tamano", "recibido"
    )
    return sum(t - r for t, r in filas)


def libre_bytes() -> int:
    raiz = Path(settings.CARGAS_DIR) / "recibiendo"
    raiz.mkdir(parents=True, exist_ok=True)
    return shutil.disk_usage(raiz).free


def disponible_bytes() -> int:
    """Lo que hoy se puede cargar: libre, menos la reserva y lo comprometido por cargas abiertas."""
    reserva = (settings.DISCO_RESERVA_GB or 0) * GB
    return max(libre_bytes() - reserva - _pendiente_de_otras(), 0)


def _texto(datos: dict, clave: str) -> str:
    valor = datos.get(clave, "")
    if not isinstance(valor, str):
        raise ErrorCarga(f"Valor no válido: {clave}.")
    return valor.strip()


def _limpiar_nombre(nombre: str) -> str:
    """Nombre original para mostrar y para el manifiesto: sin barras ni caracteres de control."""
    return re.sub(r"[/\\\x00-\x1f\x7f]", "_", nombre)[:255] or "archivo"


def _ruta_carpeta(texto: str) -> str:
    partes = partes_de_ruta(texto)
    if len(partes) > NIVELES_MAX:
        raise ErrorCarga(f"Máximo {NIVELES_MAX} niveles de carpetas.")
    try:
        for p in partes:
            validar_nombre(p)
    except ValidationError as e:
        raise ErrorCarga(" ".join(e.messages)) from e
    return "/".join(partes)


def _archivos_declarados(tipo: str, lista) -> list[tuple[str, str, int]]:
    """(ruta del servidor, nombre original, tamaño) de cada archivo declarado."""
    if not isinstance(lista, list) or not lista:
        raise ErrorCarga("Falta el archivo.")
    filas = []
    for a in lista:
        if not isinstance(a, dict):
            raise ErrorCarga("Lista de archivos no válida.")
        nombre, tamano = a.get("nombre"), a.get("tamano")
        if not isinstance(nombre, str) or type(tamano) is not int or tamano < 1:
            raise ErrorCarga("Lista de archivos no válida.")
        if tamano > settings.CARGA_MAX_GB * GB:
            raise ErrorCarga(f"El máximo por archivo es {settings.CARGA_MAX_GB} GB.")
        filas.append((nombre, tamano))
    if tipo == Carga.OCTREE:
        if sorted(n for n, _ in filas) != sorted(OCTREE):
            raise ErrorCarga("El octree preparado son exactamente: " + ", ".join(OCTREE) + ".")
        return [(n, n, t) for n, t in filas]
    if len(filas) != 1:
        raise ErrorCarga("Suba un solo archivo.")
    nombre, tamano = filas[0]
    extension = Path(nombre).suffix.lower()
    if extension not in EXTENSIONES[tipo]:
        raise ErrorCarga("Extensión no admitida: use " + ", ".join(EXTENSIONES[tipo]) + ".")
    return [(f"original{extension}", _limpiar_nombre(nombre), tamano)]


MSJ_UNIDAD_FIJA = "La unidad se fija en el proyecto."
MSJ_SIN_UNIDAD = (
    "El proyecto no tiene fijada la unidad de las nubes: pida al administrador que la fije."
)


@transaction.atomic
def crear(project, usuario, datos: dict) -> Carga:
    exigir_publicador(usuario, project)
    exigir_abierto(project)
    if "unidad" in datos or "fuente_unidad" in datos:
        raise ErrorCarga(MSJ_UNIDAD_FIJA)
    tipo = _texto(datos, "tipo")
    if tipo not in dict(Carga.TIPOS):
        raise ErrorCarga("Elija el tipo de archivo.")
    if tipo == Carga.NUBE and not settings.CONVERSION_NUBES:
        raise ErrorCarga(MSJ_SIN_NUBES)
    destino = _texto(datos, "carpeta") or CARPETA_DE[tipo]
    carpeta = _ruta_carpeta(destino)
    nombre = _texto(datos, "nombre")
    try:
        validar_nombre(nombre)
    except ValidationError as e:
        raise ErrorCarga(" ".join(e.messages)) from e
    nueva_version = datos.get("nueva_version", False)
    if type(nueva_version) is not bool:
        raise ErrorCarga("Valor no válido: nueva_version.")
    es_fixture = settings.ENTORNO != "PRODUCCION"
    if es_fixture and datos.get("datos_prueba") is not True:
        raise ErrorCarga("En este entorno de prueba, confirme que son datos de prueba.")
    archivos = _archivos_declarados(tipo, datos.get("archivos"))
    en_sistema = datos.get("en_sistema")
    if en_sistema is not None and type(en_sistema) is not bool:
        raise ErrorCarga("Valor no válido: en_sistema.")
    # las dos filas bloqueadas ordenan las creaciones a la vez (cuota, cargas abiertas y unidad del proyecto)
    project = Project.objects.select_for_update(no_key=True).get(pk=project.pk)
    User.objects.select_for_update().get(pk=usuario.pk)
    # el sistema se mira con el proyecto bloqueado: no cambia entre la respuesta y la carga (ADR 0056)
    if project.sistema_nombre and en_sistema is None:
        raise ErrorCarga(sistema.MSJ_ELIJA)
    if en_sistema is not None and not project.sistema_nombre:
        raise ErrorCarga(sistema.MSJ_SIN_SISTEMA)
    existente = buscar_carpeta(project, carpeta)
    archivo_destino = None
    if existente is not None:  # el choque de nombre se avisa antes de subir
        try:
            archivo_destino = publicacion._archivo_existente(
                existente, nombre, "IFC" if tipo == Carga.IFC else "NUBE", nueva_version
            )
        except ErrorVisor as e:
            mensaje = str(e).replace("use --nueva-version", "elija «Nueva versión»")
            raise ErrorCarga(mensaje) from e
    if (
        nueva_version and archivo_destino is None
    ):  # lo movieron o renombraron desde que abrió la página
        raise ErrorCarga("Ese archivo ya no está ahí: actualice la página y vuelva a elegirlo.")
    unidad = {}
    if tipo != Carga.IFC:
        if project.unidad is None:
            raise ErrorCarga(MSJ_SIN_UNIDAD)
        if tipo == Carga.NUBE:
            nombre_u, factor = project.unidad
            unidad = {
                "unidad_nombre": nombre_u,
                "unidad_factor_a_m": factor,
                "unidad_fuente": project.unidad_nubes_fuente,
            }
    if not nueva_version and _repetida(project, carpeta, nombre):
        raise ErrorCarga(
            "Ya hay otra carga con ese nombre en la carpeta: espere a que termine o descártela.",
            409,
        )
    abiertas = Carga.objects.filter(autor=usuario, estado=Carga.SUBIENDO).count()
    if abiertas >= settings.CARGA_ABIERTAS_MAX:
        raise ErrorCarga(
            f"Tiene {abiertas} subidas sin terminar (máximo {settings.CARGA_ABIERTAS_MAX}). "
            "Termine o cancele una.",
            409,
        )
    total = sum(t for _, _, t in archivos)
    if uso_proyecto(project) + total > settings.CARGA_CUOTA_PROYECTO_GB * GB:
        raise ErrorCarga(f"Supera el espacio del proyecto ({settings.CARGA_CUOTA_PROYECTO_GB} GB).")
    if total > disponible_bytes():
        raise ErrorCarga("No hay espacio suficiente en el servidor.", 507)

    carga = Carga.objects.create(
        project=project, autor=usuario, tipo=tipo, carpeta=carpeta, nombre=nombre,
        nueva_version=nueva_version, es_fixture=es_fixture, actualizada=timezone.now(),
        carpeta_destino=existente, archivo_destino=archivo_destino, en_sistema=en_sistema, **unidad,
    )  # fmt: skip
    CargaArchivo.objects.bulk_create(
        CargaArchivo(carga=carga, ruta=r, nombre_original=n, tamano=t) for r, n, t in archivos
    )
    audit.registrar(
        "CARGA_CREADA", "Carga", carga.pk, actor=usuario, proyecto=project,
        despues={"tipo": tipo, "nombre": nombre, "tamano_bytes": total},
    )  # fmt: skip
    return carga


def _repetida(project, carpeta: str, nombre: str) -> bool:
    """Otra carga viva de la misma carpeta y nombre: subiría completa para fallar al publicar. La carpeta se
    compara por identificador (pudo cambiar de nombre); si ninguna existe todavía, por el texto."""

    def destino(ruta: str, ident: int | None = None):
        if ident is None:
            c = buscar_carpeta(project, ruta)
            ident = c.pk if c else None
        return ident if ident is not None else [clave_nombre(p) for p in partes_de_ruta(ruta)]

    buscado, clave = destino(carpeta), clave_nombre(nombre)
    vivas = Carga.objects.filter(  # una versión nueva no ocupa el nombre que pudo quedar libre
        project=project, estado__in=(Carga.SUBIENDO, *_CON_ORIGINAL), archivo_destino=None
    )
    return any(
        clave_nombre(n) == clave and destino(c, ident) == buscado
        for c, ident, n in vivas.values_list("carpeta", "carpeta_destino_id", "nombre")
    )


def _contenido_valido(carga: Carga, archivo: CargaArchivo, datos: bytes) -> bool:
    """Primera parte: el contenido debe ser de lo que dice la extensión."""
    if carga.tipo == Carga.OCTREE:
        return True  # `publicar()` revisa el paquete completo
    return datos.startswith(MAGIA[Path(archivo.ruta).suffix])


def es_autor(usuario, carga: Carga) -> bool:
    return carga.autor_id == usuario.pk


def puede_quitar(usuario, carga: Carga) -> bool:
    """Cancelar, descartar o reintentar: quien subió o un administrador del proyecto."""
    return es_autor(usuario, carga) or roles.puede(
        rol_de(usuario, carga.project), "administracion.membresias"
    )


def _exigir_autor(usuario, carga: Carga) -> None:
    """Continuar la subida: solo quien la inició, porque el archivo queda a su nombre."""
    if not es_autor(usuario, carga):
        raise ErrorCarga("Solo quien inició la subida puede continuarla.", 403)


def _exigir_quitar(usuario, carga: Carga) -> None:
    if not puede_quitar(usuario, carga):
        raise ErrorCarga("Solo quien subió el archivo o un administrador puede hacerlo.", 403)


def _bloqueada(carga: Carga) -> Carga:
    return Carga.objects.select_for_update().get(pk=carga.pk)


def recibir_parte(
    carga: Carga, usuario, ruta: str, posicion: int, datos: bytes, sha: str, sha_anterior: str
) -> CargaArchivo:
    """Escribe una parte al final de lo recibido. Cualquier rechazo deja el archivo como estaba."""
    exigir_publicador(usuario, carga.project)
    _exigir_autor(usuario, carga)
    exigir_abierto(carga.project)
    rechazo = ""
    with transaction.atomic():
        carga = _bloqueada(carga)
        if carga.estado != Carga.SUBIENDO:
            raise ErrorCarga("Esta carga ya no admite datos.", 409)
        archivo = CargaArchivo.objects.select_for_update().filter(carga=carga, ruta=ruta).first()
        if archivo is None:
            raise ErrorCarga("Ese archivo no es de esta carga.", 404)
        if posicion != archivo.recibido:
            raise ErrorCarga(
                "La posición no corresponde a lo recibido.", 409, recibido=archivo.recibido
            )
        esperado = min(parte_bytes(), archivo.tamano - archivo.recibido)
        if not esperado or len(datos) != esperado:
            raise ErrorCarga("La parte no tiene el tamaño esperado.", recibido=archivo.recibido)
        if not _SHA.fullmatch(sha) or hashlib.sha256(datos).hexdigest() != sha:
            raise ErrorCarga("La parte llegó alterada.", recibido=archivo.recibido)
        if posicion and sha_anterior != archivo.ultima_sha256:
            raise ErrorCarga(
                "No es el mismo archivo que se estaba subiendo.", recibido=archivo.recibido
            )
        if not posicion and not _contenido_valido(carga, archivo, datos):
            # la carga queda cancelada (no ocupa una subida abierta): se confirma y después se informa
            rechazo = "El contenido no corresponde a ese tipo de archivo."
            _cambiar(carga, (Carga.SUBIENDO,), estado=Carga.CANCELADA, motivo=rechazo)
            audit.registrar(
                "CARGA_RECHAZADA", "Carga", carga.pk, actor=usuario, proyecto=carga.project,
                despues={"motivo": rechazo},
            )  # fmt: skip
        else:
            _escribir(recibiendo(carga) / archivo.ruta, posicion, datos)
            archivo.ultima_desde, archivo.ultima_sha256 = posicion, sha
            archivo.recibido = posicion + len(datos)
            archivo.save(update_fields=["recibido", "ultima_desde", "ultima_sha256"])
            Carga.objects.filter(pk=carga.pk).update(actualizada=timezone.now())
    if rechazo:
        raise ErrorCarga(rechazo)
    return archivo


def _escribir(ruta: Path, posicion: int, datos: bytes) -> None:
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(ruta, os.O_RDWR | os.O_CREAT | getattr(os, "O_BINARY", 0), 0o640)
        with os.fdopen(descriptor, "r+b") as f:
            f.truncate(posicion)  # restos de un corte anterior
            f.seek(posicion)
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
    except OSError as e:
        raise ErrorCarga("No se pudo guardar en el servidor. Intente más tarde.", 507) from e


def _cambiar(carga: Carga, desde: tuple, **cambios) -> bool:
    """Cambia el estado solo si sigue en `desde` (la cola puede haberlo movido)."""
    return bool(
        Carga.objects.filter(pk=carga.pk, estado__in=desde).update(
            actualizada=timezone.now(), **cambios
        )
    )


@transaction.atomic
def terminar(carga: Carga, usuario) -> None:
    """Todo recibido: pasa a la cola. Repetirlo no hace nada."""
    exigir_publicador(usuario, carga.project)
    _exigir_autor(usuario, carga)
    exigir_abierto(carga.project)
    carga = _bloqueada(carga)
    if carga.estado == Carga.EN_COLA:
        return
    if carga.estado != Carga.SUBIENDO:
        raise ErrorCarga("Esta carga no está subiendo.", 409)
    if any(a.recibido != a.tamano for a in carga.archivos.all()):
        raise ErrorCarga("Todavía faltan datos por subir.", 409)
    _cambiar(carga, (Carga.SUBIENDO,), estado=Carga.EN_COLA)


@transaction.atomic
def cancelar(carga: Carga, usuario) -> None:
    """La cola borra lo recibido y detiene la conversión. Sobre una fallida, la descarta."""
    exigir_publicador(usuario, carga.project)
    _exigir_quitar(usuario, carga)
    abiertos = (Carga.SUBIENDO, Carga.EN_COLA, Carga.CONVIRTIENDO, Carga.FALLO)
    if not _cambiar(carga, abiertos, estado=Carga.CANCELADA, etapa="", motivo=""):
        raise ErrorCarga("Esta carga ya no se puede cancelar.", 409)
    audit.registrar("CARGA_CANCELADA", "Carga", carga.pk, actor=usuario, proyecto=carga.project)


@transaction.atomic
def reintentar(carga: Carga, usuario) -> None:
    """Vuelve a la cola sin subir de nuevo."""
    exigir_publicador(usuario, carga.project)
    _exigir_quitar(usuario, carga)
    exigir_abierto(carga.project)
    carga = _bloqueada(carga)
    hay = all(
        (recibiendo(carga) / a.ruta).is_file() or (originales(carga) / a.ruta).is_file()
        for a in carga.archivos.all()
    )
    if carga.estado != Carga.FALLO or not hay or carga.fallos_huella >= HUELLA_MAX:
        raise ErrorCarga("Esta carga no se puede reintentar.", 409)
    if carga.tipo == Carga.NUBE and not settings.CONVERSION_NUBES:
        raise ErrorCarga(MSJ_SIN_NUBES)
    _cambiar(carga, (Carga.FALLO,), estado=Carga.EN_COLA, etapa="", motivo="")
    audit.registrar(
        "CARGA_REINTENTADA", "Carga", carga.pk, actor=usuario, proyecto=carga.project,
        despues={"fallos_huella": carga.fallos_huella},
    )  # fmt: skip


def vence(carga: Carga):
    """Cuándo se borra lo recibido si nadie hace nada, o None si no vence."""
    if carga.estado not in (Carga.SUBIENDO, Carga.FALLO):
        return None
    return carga.actualizada + timedelta(hours=settings.CARGA_VENCE_H)


def estado_de(carga: Carga) -> dict:
    """Lo que la página necesita para mostrar avance y reanudar."""
    limite = vence(carga)
    return {
        "id": str(carga.uuid),
        "tipo": carga.tipo,
        "nombre": carga.nombre,
        "estado": carga.estado,
        "etapa": carga.etapa,
        "motivo": carga.motivo,
        "parte_bytes": parte_bytes(),
        "vence": limite.isoformat() if limite else None,
        "original": carga.original_estado,
        "archivos": [
            {
                "ruta": a.ruta,
                "nombre": a.nombre_original,
                "tamano": a.tamano,
                "recibido": a.recibido,
                "ultima": {"desde": a.ultima_desde, "sha256": a.ultima_sha256}
                if a.recibido
                else None,
            }
            for a in carga.archivos.order_by("pk")
        ],
    }


def leer_pedido(cuerpo: bytes) -> dict:
    try:
        datos = json.loads(cuerpo.decode("utf-8"))
    except (ValueError, RecursionError) as e:
        raise ErrorCarga("Pedido no válido.", 400) from e
    if not isinstance(datos, dict):
        raise ErrorCarga("Pedido no válido.", 400)
    return datos
