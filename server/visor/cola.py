"""Cola de las cargas web (encargo 66, T7; ADR 0055): acepta, ordena, publica, limpia y vence.

La tabla `Carga` es la cola. Con el conversor (otro usuario, sin base) solo se habla por archivos, y lo que él
deja se trata como no confiable: `publicar()` revalida todo, incluido que el autor siga con permiso y el
proyecto esté abierto. Hay una sola pasada a la vez (cerrojo en disco).

Copia de originales a la oficina (lado Windows, T13; órdenes del servidor, T12):

- `CARGAS/copia/pendientes/<uuid>.json`, la escribe la cola tras publicar:
  `{formato: 1, id, sha256, tamano_bytes, proyecto, carpeta ("Nubes"|"Modelos"), nombre, ruta (relativa a CARGAS)}`;
- `CARGAS/copia/confirmadas/<uuid>`, la deja la cuenta de copia: solo el SHA-256 (64 hexadecimales); mientras la
  escribe usa `.<uuid>.parcial` (la cola ignora los nombres con punto) y luego renombra. La cola lo
  compara con el suyo y recién entonces borra el original.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import stat
import uuid
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

from core import audit
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from visor import publicacion, sistema
from visor.cargas import HUELLA_MAX, originales, recibiendo
from visor.models import MENSAJE_MAX, Carga
from visor.servicios import (
    ErrorVisor,
    buscar_carpeta,
    crear_ruta,
    exigir_abierto,
    exigir_publicador,
)

log = logging.getLogger("jej.cola")
MSJ_SIN_DESTINO = "No se sabe a qué archivo corresponde esta versión. Descártela y súbala de nuevo."
SALIDA_UNIDAD = "Descártela y suba el archivo correcto, o pida revisar la unidad del proyecto."

ETAPAS = ("MIDIENDO", "AJUSTANDO", "CREANDO_OCTREE", "COMPROBANDO")
#: motivo en lenguaje llano por cada código del conversor
MOTIVOS = {
    "ENTRADA": "No se pudo preparar el archivo",
    "HUELLA": "El resultado no coincide con el original y no se publicó",
    "CONVERTIDOR": "El convertidor se detuvo.",
    "MEMORIA": "La conversión se detuvo: probablemente faltó memoria.",
    "PLAZO": "La conversión superó el plazo máximo.",
    "DISCO": "La conversión se detuvo para no llenar el disco del servidor.",
    "INTERRUMPIDA": "La conversión se interrumpió, por ejemplo por un reinicio.",
    "CANCELADA": "La conversión se canceló.",
    "INTERNO": "Falló la conversión.",
    "LECTURA": "La lectura del archivo se detuvo: probablemente está dañado. Vuelva a exportarlo y súbalo de nuevo.",
}
#: topes de lectura de lo que escribe otro usuario (política, no valor de ingeniería)
_JSON_MAX = 64 * 1024
_HUELLA_REPETIDA = (
    " Volvió a fallar: prepare el octree en la oficina y súbalo como «Octree preparado»."
)
_CONFIRMACION = re.compile(rb"([0-9a-f]{64})\n?")
_RUTA_ABSOLUTA = re.compile(r"(?:[A-Za-z]:\\|/)[^\s:]*[/\\][^\s:]*")
_RESERVADOS_WINDOWS = {"CON", "PRN", "AUX", "NUL"} | {
    f"{p}{n}" for p in ("COM", "LPT") for n in "0123456789"
}


def _cargas() -> Path:
    return Path(settings.CARGAS_DIR)


def _conversion(carga: Carga) -> Path:
    return Path(settings.CONVERSION_DIR) / str(carga.uuid)


def _orden(carga: Carga) -> Path:
    return _cargas() / "ordenes" / f"{carga.uuid}.json"


def _pendiente(carga: Carga) -> Path:
    return _cargas() / "copia" / "pendientes" / f"{carga.uuid}.json"


def _es_id(texto: str) -> bool:
    try:
        return str(uuid.UUID(texto)) == texto
    except ValueError:
        return False


def _escribir_json(ruta: Path, datos: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    parcial = ruta.with_name(f".{ruta.name}.parcial")
    parcial.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    os.replace(parcial, ruta)


def _leer_acotado(ruta: Path, maximo: int) -> bytes:
    """Archivo regular, sin enlaces y de tamaño acotado; si no, `OSError` o `ValueError`."""
    if not stat.S_ISREG(os.lstat(ruta).st_mode):
        raise ValueError("no es un archivo")
    banderas = os.O_RDONLY
    for nombre in ("O_NOFOLLOW", "O_NONBLOCK", "O_BINARY"):
        banderas |= getattr(os, nombre, 0)
    with os.fdopen(os.open(ruta, banderas), "rb") as f:
        datos = f.read(maximo + 1)
    if len(datos) > maximo:
        raise ValueError("demasiado grande")
    return datos


def _leer_json(ruta: Path) -> dict:
    datos = json.loads(_leer_acotado(ruta, _JSON_MAX))
    if not isinstance(datos, dict):
        raise ValueError("no es un objeto")
    return datos


def _borrar(ruta: Path) -> None:
    if ruta.is_symlink() or ruta.is_junction():
        ruta.unlink()
    elif ruta.is_dir():
        shutil.rmtree(ruta, ignore_errors=True)
    else:
        ruta.unlink(missing_ok=True)


def _limpio(texto: str) -> str:
    """Detalle de otro proceso: sin rutas del servidor ni caracteres de control, y acotado."""
    texto = _RUTA_ABSOLUTA.sub("…", str(texto))
    texto = re.sub(r"[\x00-\x1f\x7f]", " ", texto)
    return texto.replace("use --nueva-version", "elija «Nueva versión»")[:MENSAJE_MAX]


def _cambiar(carga: Carga, desde: str, **cambios) -> bool:
    cambios.setdefault("actualizada", timezone.now())
    hecho = bool(Carga.objects.filter(pk=carga.pk, estado=desde).update(**cambios))
    if hecho:
        for campo, valor in cambios.items():
            setattr(carga, campo, valor)
    return hecho


def _fallar(carga: Carga, motivo: str, **cambios) -> None:
    desde = carga.estado
    if _cambiar(carga, desde, estado=Carga.FALLO, etapa="", motivo=motivo[:MENSAJE_MAX], **cambios):
        audit.registrar(
            "CARGA_FALLO", "Carga", carga.pk, origen="SISTEMA", proyecto=carga.project,
            despues={"motivo": carga.motivo},
        )  # fmt: skip


def _cargas_en(*estados):
    return Carga.objects.filter(estado__in=estados).select_related("project", "autor")


def _cada_una(consulta, funcion) -> None:
    """Una carga con problemas no detiene a las demás."""
    for carga in consulta:
        try:
            funcion(carga)
        except Exception:  # queda en el registro y la carga, como fallida
            log.exception("error en la carga %s", carga.uuid)
            _fallar(carga, "Error del servidor al procesar la carga.")


# --- vencer -------------------------------------------------------------------------------------


def _vencer() -> None:
    limite = timezone.now() - timedelta(hours=settings.CARGA_VENCE_H)
    viejas = _cargas_en(Carga.SUBIENDO, Carga.FALLO).filter(actualizada__lt=limite)
    for carga in viejas:
        previo = carga.estado
        with transaction.atomic():  # solo si nadie la movió entretanto, y con su registro
            if Carga.objects.filter(pk=carga.pk, estado=previo, actualizada__lt=limite).update(
                estado=Carga.VENCIDA, etapa=""
            ):
                audit.registrar(
                    "CARGA_VENCIDA", "Carga", carga.pk, origen="SISTEMA", proyecto=carga.project,
                    antes={"estado": previo},
                )  # fmt: skip


# --- aceptar y ordenar --------------------------------------------------------------------------


def _sha_archivo(ruta: Path) -> str:
    with ruta.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _ordenar(carga: Carga) -> None:
    """Deja el original en su sitio y escribe la orden. Repetirlo no daña nada."""
    archivo = carga.archivos.get()
    destino = originales(carga)
    if not (destino / archivo.ruta).is_file():
        if not (recibiendo(carga) / archivo.ruta).is_file():
            return _fallar(carga, "Falta el archivo recibido. Súbalo de nuevo.")
        destino.parent.mkdir(parents=True, exist_ok=True)
        os.replace(recibiendo(carga), destino)
    ruta = destino / archivo.ruta
    if ruta.stat().st_size != archivo.tamano:
        return _fallar(carga, "El archivo recibido no está completo. Súbalo de nuevo.")
    if not _cambiar(carga, Carga.CONVIRTIENDO, original_sha256=_sha_archivo(ruta)):
        return
    ident = str(carga.uuid)
    orden = {
        "id": ident,
        "tipo": carga.tipo,
        "archivo": archivo.ruta,
        "es_fixture": carga.es_fixture,
        "id_paquete": f"CARGA-{ident.upper()}",
        "nombre_origen": archivo.nombre_original,
    }
    if carga.tipo == Carga.IFC:
        orden["ifc"] = {
            "tolerancia_lineal_m": settings.IFC_TOLERANCIA_LINEAL_M,
            "tolerancia_angular_rad": settings.IFC_TOLERANCIA_ANGULAR_RAD,
            "fuente_tolerancias": settings.IFC_FUENTE_TOLERANCIAS,
            "elementos_por_bloque": settings.IFC_ELEMENTOS_POR_BLOQUE,
        }
    else:
        orden["max_puntos"] = settings.CONVERSION_MAX_PUNTOS
        orden["unidad"] = {
            "nombre": carga.unidad_nombre,
            "factor_a_m": carga.unidad_factor_a_m,
            "fuente": carga.unidad_fuente,
        }
    _escribir_json(_orden(carga), orden)


def _aceptar() -> None:
    cola = _cargas_en(Carga.EN_COLA).order_by("actualizada", "pk")
    # el octree preparado no se convierte: va directo a publicar
    for carga in cola.filter(tipo=Carga.OCTREE):
        _cambiar(carga, Carga.EN_COLA, estado=Carga.PUBLICANDO)
    if Carga.objects.filter(estado=Carga.CONVIRTIENDO).exists():
        return  # una conversión a la vez
    for carga in cola.exclude(tipo=Carga.OCTREE):
        previa = _conversion(carga)
        if previa.exists():
            if not (previa / "resultado.json").exists():
                continue  # el conversor todavía la está deteniendo
            _borrar(previa)
        if _cambiar(carga, Carga.EN_COLA, estado=Carga.CONVIRTIENDO, etapa=""):
            _cada_una([carga], _ordenar)
            return


def _revisar_conversion(carga: Carga) -> None:
    trabajo = _conversion(carga)
    if trabajo.is_symlink() or trabajo.is_junction():
        return _fallar(carga, MOTIVOS["INTERNO"])
    resultado = trabajo / "resultado.json"
    if not os.path.lexists(resultado):
        if not _orden(carga).exists():
            return _ordenar(carga)
        try:
            etapa = _leer_json(trabajo / "avance.json").get("etapa")
        except (OSError, ValueError, RecursionError):
            return
        if etapa in ETAPAS:
            _cambiar(carga, Carga.CONVIRTIENDO, etapa=etapa)
        return
    try:
        r = _leer_json(resultado)
        bien, codigo, detalle = r["ok"] is True, str(r["codigo"]), str(r["detalle"])
    except (OSError, ValueError, KeyError, RecursionError):
        bien, codigo, detalle = False, "INTERNO", ""
    _orden(carga).unlink(missing_ok=True)
    if bien:
        _cambiar(carga, Carga.CONVIRTIENDO, estado=Carga.PUBLICANDO, etapa="")
        return
    motivo = MOTIVOS.get(codigo, MOTIVOS["INTERNO"])
    if codigo in ("ENTRADA", "HUELLA"):
        motivo = f"{motivo}: {_limpio(detalle)}"
    if codigo != "HUELLA":
        return _fallar(carga, motivo)
    fallos = carga.fallos_huella + 1  # sin reintento automático: solo se cuenta
    if fallos >= HUELLA_MAX and carga.tipo == Carga.NUBE:
        motivo = motivo[: MENSAJE_MAX - len(_HUELLA_REPETIDA) - 1].rstrip(" .") + "."
        motivo += _HUELLA_REPETIDA
    _fallar(carga, motivo, fallos_huella=fallos)


# --- publicar -----------------------------------------------------------------------------------


def _origen_de(carga: Carga) -> Path:
    """Carpeta del paquete a publicar, comprobando que sea el de esta carga."""
    if carga.tipo == Carga.OCTREE:
        origen = recibiendo(carga)
    else:
        trabajo = _conversion(carga)
        if trabajo.is_symlink() or trabajo.is_junction():
            raise ErrorVisor(MOTIVOS["INTERNO"])
        origen = trabajo / "paquete"
    manifiesto, _ = publicacion._leer_origen(origen)
    tipo = "IFC" if carga.tipo == Carga.IFC else "NUBE"
    convertido = carga.tipo != Carga.OCTREE
    if manifiesto["tipo"] != tipo or (
        convertido
        and (
            manifiesto["id"] != f"CARGA-{str(carga.uuid).upper()}"
            or manifiesto["es_fixture"] != carga.es_fixture
        )
    ):
        raise ErrorVisor("El paquete no corresponde a esta carga.")
    return origen


def _publicar(carga: Carga) -> None:
    try:
        origen = _origen_de(carga)
        with transaction.atomic():  # registro y estado juntos: nunca se publica dos veces
            actual = Carga.objects.select_for_update().get(pk=carga.pk)
            if actual.estado != Carga.PUBLICANDO:
                return
            exigir_publicador(carga.autor, carga.project)
            exigir_abierto(carga.project)
            if carga.nueva_version and carga.archivo_destino is None:  # nunca crear uno de paso
                raise ErrorVisor(MSJ_SIN_DESTINO)
            archivo = carga.archivo_destino  # versión nueva: el mismo archivo, esté donde esté
            carpeta = archivo.carpeta if archivo else carga.carpeta_destino
            if carpeta is None:
                carpeta = buscar_carpeta(carga.project, carga.carpeta)
            if carpeta is None:
                carpeta, _ = crear_ruta(carga.project, carga.autor, carga.carpeta)
            paquete = publicacion.publicar(
                carga.project, carga.autor, origen, carpeta, carga.nombre,
                nueva_version=carga.nueva_version, archivo=archivo,
            )  # fmt: skip
            if actual.en_sistema is not None:  # en la misma transacción: o los dos, o ninguno
                sistema.anotar(paquete, actual.en_sistema, carga.autor)
            _cambiar(
                carga, Carga.PUBLICANDO, estado=Carga.PUBLICADA, etapa="", motivo="",
                paquete=paquete,
                original_estado="" if carga.tipo == Carga.OCTREE else Carga.EN_SERVIDOR,
            )  # fmt: skip
    except PermissionDenied:
        _fallar(carga, "Quien subió el archivo ya no puede publicar en este proyecto.")
    except publicacion.ErrorUnidad as e:  # reintentar repite la orden: se dice qué hacer
        _fallar(carga, f"{_limpio(e)} {SALIDA_UNIDAD}")
    except ErrorVisor as e:
        _fallar(carga, _limpio(e))
    except (OSError, ValidationError):
        log.exception("no se pudo publicar la carga %s", carga.uuid)
        _fallar(carga, "No se pudo publicar en el servidor.")


# --- copia de originales ------------------------------------------------------------------------


def _nombre_windows(carga: Carga) -> str:
    base = re.sub(r'[<>:"/\\|?*]', "_", carga.nombre)
    # un punto al principio tampoco: en la copia de la oficina los parciales se llaman así
    if base.startswith(".") or base.split(".")[0].strip().upper() in _RESERVADOS_WINDOWS:
        base = f"_{base}"
    extension = Path(carga.archivos.get().ruta).suffix
    return f"{base}_v{carga.paquete.version}_{str(carga.uuid)[:8]}{extension}"


def _asegurar_fichas() -> None:
    pendientes = Carga.objects.filter(
        estado=Carga.PUBLICADA, original_estado__in=(Carga.EN_SERVIDOR, Carga.ATENCION)
    ).select_related("project", "paquete")
    for carga in pendientes:
        if _pendiente(carga).exists():
            continue
        archivo = carga.archivos.get()
        _escribir_json(
            _pendiente(carga),
            {
                "formato": 1,
                "id": str(carga.uuid),
                "sha256": carga.original_sha256,
                "tamano_bytes": archivo.tamano,
                "proyecto": carga.project.codigo,
                "carpeta": "Modelos" if carga.tipo == Carga.IFC else "Nubes",
                "nombre": _nombre_windows(carga),
                "ruta": f"originales/{carga.uuid}/{archivo.ruta}",
            },
        )


def _confirmaciones() -> None:
    """Cada confirmación es un dato no confiable: se comprueba y se retira."""
    carpeta = _cargas() / "copia" / "confirmadas"
    if not carpeta.is_dir():
        return
    for ruta in sorted(carpeta.iterdir()):
        if ruta.name.startswith("."):
            continue  # un parcial a medio escribir: T12 escribe `.<uuid>.parcial` y luego renombra
        if ruta.is_dir() and not ruta.is_symlink():
            continue
        try:
            hallado = _CONFIRMACION.fullmatch(_leer_acotado(ruta, 65))
        except (OSError, ValueError):
            hallado = None
        carga = (
            Carga.objects.select_related("project")
            .filter(
                uuid=ruta.name,
                estado=Carga.PUBLICADA,
                original_estado__in=(Carga.EN_SERVIDOR, Carga.ATENCION),
            )
            .first()
            if _es_id(ruta.name)
            else None
        )
        if carga is None or hallado is None:
            log.warning("confirmación de copia rechazada: %r", ruta.name)
        else:
            coincide = hallado[1].decode() == carga.original_sha256
            nuevo = Carga.CONFIRMADO if coincide else Carga.ATENCION
            Carga.objects.filter(pk=carga.pk).update(original_estado=nuevo)
            audit.registrar(
                "COPIA_CONFIRMADA" if coincide else "COPIA_NO_COINCIDE", "Carga", carga.pk,
                origen="SISTEMA", proyecto=carga.project,
            )  # fmt: skip
        ruta.unlink(missing_ok=True)


def _borrar_confirmados() -> None:
    for carga in Carga.objects.filter(original_estado=Carga.CONFIRMADO).select_related("project"):
        _borrar(originales(carga))
        if originales(carga).exists():
            log.warning("no se pudo borrar el original de la carga %s", carga.uuid)
            continue
        Carga.objects.filter(pk=carga.pk).update(
            original_estado=Carga.EN_OFICINA, original_borrado_en=timezone.now()
        )
        _pendiente(carga).unlink(missing_ok=True)
        audit.registrar(
            "ORIGINAL_BORRADO", "Carga", carga.pk, origen="SISTEMA", proyecto=carga.project,
            despues={"sha256": carga.original_sha256},
        )  # fmt: skip


# --- limpiar ------------------------------------------------------------------------------------


def _por_id(carpeta: Path):
    """(ruta, estado de la carga) de lo que está nombrado por el id de una carga conocida."""
    if not carpeta.is_dir():
        return
    rutas = {r.name.removesuffix(".json"): r for r in carpeta.iterdir()}
    ids = [i for i in rutas if _es_id(i)]
    for ident, estado in Carga.objects.filter(uuid__in=ids).values_list("uuid", "estado"):
        yield rutas[str(ident)], estado


def _limpiar() -> None:
    cerradas = (Carga.CANCELADA, Carga.VENCIDA)
    for ruta, estado in _por_id(_cargas() / "recibiendo"):
        if estado in (*cerradas, Carga.PUBLICADA):
            _borrar(ruta)
    for ruta, estado in _por_id(_cargas() / "originales"):
        if estado in cerradas:
            _borrar(ruta)
    for ruta, estado in _por_id(_cargas() / "ordenes"):
        if estado != Carga.CONVIRTIENDO:
            _borrar(ruta)  # sin orden, el conversor detiene lo que esté haciendo
    for ruta, estado in _por_id(Path(settings.CONVERSION_DIR)):
        ocupada = estado in (Carga.CONVIRTIENDO, Carga.PUBLICANDO)
        if not ocupada and (ruta / "resultado.json").exists():
            _borrar(ruta)


# --- la pasada ----------------------------------------------------------------------------------


@contextmanager
def _unica():
    """True si nadie más está en una pasada. El sistema suelta el cerrojo si el proceso muere."""
    _cargas().mkdir(parents=True, exist_ok=True)
    with open(_cargas() / "cola.lock", "a+b") as f:
        try:
            if os.name == "posix":
                import fcntl

                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            else:
                import msvcrt

                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            if os.name != "posix":
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def pasada() -> bool:
    """Un recorrido completo. False si otra cola estaba trabajando."""
    with _unica() as libre:
        if not libre:
            return False
        _vencer()
        _confirmaciones()
        _borrar_confirmados()
        _cada_una(_cargas_en(Carga.CONVIRTIENDO), _revisar_conversion)
        _aceptar()
        _cada_una(_cargas_en(Carga.PUBLICANDO), _publicar)
        _asegurar_fichas()
        _limpiar()
    return True
