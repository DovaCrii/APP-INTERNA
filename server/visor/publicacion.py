"""Publicar, retirar y verificar paquetes del visor (encargo 42, T6; ADR 0048).

Publicar es todo o nada: se valida el paquete, se copia a una carpeta parcial, se verifica la COPIA, se
renombra y recién entonces se registra. Nada de aquí modifica ni borra la carpeta de origen, y solo se
borra lo que esta misma ejecución creó.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import uuid
from pathlib import Path

from core import audit, formato
from django.conf import settings
from django.db import IntegrityError, transaction
from jej_kernel import contratos
from jej_paquete.carpeta import publicar as renombrar
from projects.models import Project
from projects.unidades import mismo_factor

from visor.models import ArchivoVisor, Carpeta, PaqueteVisor, clave_nombre
from visor.servicios import ErrorVisor, exigir_abierto, exigir_publicador

#: Nombre reservado del manifiesto: no se lista en `archivos`.
MANIFIESTO = "paquete.json"
_BLOQUE = 1024 * 1024
#: Lo que puede traer cada tipo de paquete.
EXTENSIONES = {"NUBE": (".json", ".bin"), "IFC": (".json", ".glb")}
SIN_ACCESO = "No se pudo acceder a la carpeta de paquetes. No se marcó nada."


def raiz() -> Path:
    return Path(settings.PAQUETES_DIR)


def carpeta_de(paquete: PaqueteVisor) -> Path:
    return raiz() / str(paquete.uuid)


def _sha_y_tamano(ruta: Path) -> tuple[str, int]:
    h, n = hashlib.sha256(), 0
    with ruta.open("rb") as f:
        while bloque := f.read(_BLOQUE):
            h.update(bloque)
            n += len(bloque)
    return h.hexdigest(), n


def _json(ruta: Path) -> dict:
    try:
        datos = json.loads(ruta.read_bytes().decode("utf-8"))
    except (OSError, ValueError, RecursionError) as e:  # recursión: anidado en exceso
        raise ErrorVisor(f"No se pudo leer {ruta.name}: {e}") from e
    if not isinstance(datos, dict):
        raise ErrorVisor(f"{ruta.name} no es un objeto JSON")
    return datos


def _es_enlace(ruta: Path) -> bool:
    return ruta.is_symlink() or ruta.is_junction()


def _listar(carpeta: Path) -> set[str]:
    """Rutas relativas de los archivos de la carpeta; no admite enlaces ni los sigue."""
    hallados: set[str] = set()
    pendientes = [carpeta]
    while pendientes:
        with os.scandir(pendientes.pop()) as entradas:
            for entrada in entradas:
                ruta = Path(entrada.path)
                if _es_enlace(ruta):
                    raise ErrorVisor(f"No se admiten enlaces: {ruta.relative_to(carpeta)}")
                if entrada.is_dir(follow_symlinks=False):
                    pendientes.append(ruta)
                elif entrada.is_file(follow_symlinks=False):
                    hallados.add(ruta.relative_to(carpeta).as_posix())
                else:
                    raise ErrorVisor(f"Entrada no admitida: {ruta.relative_to(carpeta)}")
    return hallados


def _comprobar_manifiesto(m: dict) -> None:
    """Contrato `viewer-package-1` y lo que su `$comment` delega a este comando."""
    errores = contratos.errores("viewer-package-1", m)
    if errores:
        raise ErrorVisor("El manifiesto no cumple el contrato: " + "; ".join(errores[:5]))
    rutas = [a["ruta"] for a in m["archivos"]]
    claves = [r.casefold() for r in rutas]  # dos rutas así serían un solo archivo en Windows
    if len(set(claves)) != len(claves):
        raise ErrorVisor("El manifiesto repite rutas.")
    if MANIFIESTO in claves:
        raise ErrorVisor(f"{MANIFIESTO} es el manifiesto y no se lista en los archivos.")
    admitidas = EXTENSIONES[m["tipo"]]
    if ajenas := [r for r in rutas if Path(r).suffix not in admitidas]:
        raise ErrorVisor(f"Extensión no admitida: {ajenas[:5]}")
    if m["entrada"] not in rutas:
        raise ErrorVisor("La entrada no está entre los archivos.")
    caja = m["caja_local_m"]
    if any(a > b for a, b in zip(caja["min"], caja["max"], strict=True)):
        raise ErrorVisor("La caja local no es coherente: un mínimo supera a su máximo.")
    if m["tipo"] == "NUBE":
        if m["nube"]["puntos_publicados_adim"] != m["nube"]["puntos_validos_adim"]:
            raise ErrorVisor("Los puntos publicados no son los válidos.")
    else:
        ifc = m["ifc"]
        cuenta = ifc["elementos_publicados_adim"] + len(ifc["omitidos"])
        if cuenta != ifc["elementos_con_geometria_adim"]:
            raise ErrorVisor(
                "Elementos publicados más omitidos no dan los elementos con geometría."
            )


def _contenidos(tesela) -> list[str]:
    """Todos los `uri` de contenido de un árbol de `tileset.json`."""
    if not isinstance(tesela, dict):
        raise ErrorVisor("tileset.json no tiene la forma esperada.")
    contenidos = [tesela["content"]] if "content" in tesela else []
    contenidos += tesela.get("contents", [])
    uris = []
    for c in contenidos:
        uri = c.get("uri") if isinstance(c, dict) else None
        if not isinstance(uri, str):
            raise ErrorVisor("tileset.json tiene un contenido sin uri.")
        uris.append(uri)
    for hija in tesela.get("children", []):
        uris += _contenidos(hija)
    return uris


def _bloques_json_glb(ruta: Path) -> bytes:
    """El único bloque JSON de un GLB, tras recorrer todos sus bloques.

    El lector del navegador se queda con el último JSON que encuentre: con más de uno no se puede saber
    cuál se usaría, así que se rechaza.
    """
    malo = ErrorVisor(f"{ruta.name} no es un GLB válido.")
    total = ruta.stat().st_size
    with ruta.open("rb") as f:
        cabecera = f.read(12)
        if len(cabecera) < 12 or cabecera[:4] != b"glTF":
            raise malo
        if int.from_bytes(cabecera[8:12], "little") != total:
            raise malo
        textos: list[bytes] = []
        posicion = 12
        while posicion < total:
            bloque = f.read(8)
            if len(bloque) < 8:
                raise malo
            largo, tipo = int.from_bytes(bloque[:4], "little"), bloque[4:]
            posicion += 8 + largo
            if posicion > total or (not textos and tipo != b"JSON"):
                raise malo
            if tipo != b"JSON":
                f.seek(posicion)
                continue
            if textos:
                raise ErrorVisor(f"{ruta.name} tiene más de un bloque JSON.")
            textos.append(f.read(largo))
    if not textos:
        raise malo
    return textos[0]


def _comprobar_glb(ruta: Path) -> None:
    """Un GLB no puede pedir nada fuera de sí mismo: sus `uri` de imágenes y búferes solo `data:`."""
    texto = _bloques_json_glb(ruta)
    try:
        doc = json.loads(texto.decode("utf-8"))
        partes = [*doc.get("images", []), *doc.get("buffers", [])]
        uris = [p["uri"] for p in partes if "uri" in p]
    except (ValueError, TypeError, AttributeError) as e:
        raise ErrorVisor(f"{ruta.name} no es un GLB válido.") from e
    if any(not str(u).startswith("data:") for u in uris):
        raise ErrorVisor(f"{ruta.name} pide datos externos.")


def _comprobar_contenido(m: dict, carpeta: Path) -> None:
    """Lo que solo se ve abriendo los archivos: la nube sin comprimir y las teselas declaradas."""
    if m["tipo"] == "NUBE":
        meta = _json(carpeta / "metadata.json")
        if meta.get("encoding") != "DEFAULT":
            raise ErrorVisor(f"Codificación no admitida: {meta.get('encoding')} (solo DEFAULT).")
        if meta.get("points") != m["nube"]["puntos_publicados_adim"]:
            raise ErrorVisor("metadata.json no tiene los puntos que declara el manifiesto.")
        return
    for a in m["archivos"]:
        if a["ruta"].endswith(".glb"):
            _comprobar_glb(carpeta / a["ruta"])
    try:
        usados = set(_contenidos(_json(carpeta / "tileset.json").get("root")))
    except RecursionError as e:
        raise ErrorVisor("tileset.json está demasiado anidado.") from e
    teselas = {a["ruta"] for a in m["archivos"] if a["ruta"].endswith(".glb")}
    if usados != teselas:
        raise ErrorVisor("tileset.json no usa exactamente las teselas declaradas.")


def _diferencias(m: dict, carpeta: Path) -> list[str]:
    """Archivos que faltan, sobran o no tienen el tamaño y el SHA-256 declarados."""
    declarados = {a["ruta"]: a for a in m["archivos"]}
    hallados = _listar(carpeta) - {MANIFIESTO}
    salida = [f"sin declarar: {r}" for r in sorted(hallados - set(declarados))]
    salida += [f"falta: {r}" for r in sorted(set(declarados) - hallados)]
    for ruta in sorted(hallados & set(declarados)):
        sha, tamano = _sha_y_tamano(carpeta / ruta)
        if (sha, tamano) != (declarados[ruta]["sha256"], declarados[ruta]["tamano_bytes"]):
            salida.append(f"no coincide el tamaño o el SHA-256: {ruta}")
    return salida


def _leer_origen(origen: Path) -> tuple[dict, bytes]:
    """Manifiesto del paquete de origen, con todo lo que se puede rechazar antes de copiar."""
    if not origen.is_dir() or _es_enlace(origen):
        raise ErrorVisor(f"No es una carpeta de paquete: {origen}")
    hallados = _listar(origen)
    if MANIFIESTO not in hallados:
        raise ErrorVisor(f"La carpeta no tiene {MANIFIESTO}.")
    crudo = (origen / MANIFIESTO).read_bytes()
    manifiesto = _json(origen / MANIFIESTO)
    _comprobar_manifiesto(manifiesto)
    declarados = {a["ruta"] for a in manifiesto["archivos"]}
    sobran, faltan = sorted(hallados - declarados - {MANIFIESTO}), sorted(declarados - hallados)
    if sobran or faltan:
        raise ErrorVisor(f"Archivos sin declarar: {sobran}; declarados que faltan: {faltan}.")
    return manifiesto, crudo


def _comprobar_espacio(manifiesto: dict, crudo: bytes, origen: Path) -> None:
    """Antes de copiar: cada archivo mide lo declarado y, ya copiado, queda libre la reserva del disco."""
    total = len(crudo)
    for a in manifiesto["archivos"]:
        tamano = (origen / a["ruta"]).stat().st_size
        if tamano != a["tamano_bytes"]:
            raise ErrorVisor(f"El tamaño no coincide con el declarado: {a['ruta']}")
        total += tamano
    reserva_gb = settings.DISCO_RESERVA_GB or 0
    libre = shutil.disk_usage(raiz()).free
    if libre - total < reserva_gb * 1024**3:
        raise ErrorVisor(
            f"No hay espacio: el paquete pesa {total} bytes, hay {libre} libres y deben quedar "
            f"{reserva_gb} GB de reserva. No se copió nada."
        )


def _comprobar_entorno(manifiesto: dict, confirmo_datos_reales: bool) -> None:
    if settings.ENTORNO == "PRODUCCION":
        if manifiesto["es_fixture"]:
            raise ErrorVisor("En producción no se publican paquetes FIXTURE.")
    elif not manifiesto["es_fixture"] and not confirmo_datos_reales:
        raise ErrorVisor("Es un paquete real en un entorno de prueba: use --confirmo-datos-reales.")


class ErrorUnidad(ErrorVisor):
    """La nube está en otra unidad que el proyecto."""


def _comprobar_unidad(project: Project, manifiesto: dict) -> None:
    """La unidad declarada en una nube es la del proyecto (ADR 0055). En la plataforma, sin unidad no se exige."""
    if manifiesto["tipo"] != "NUBE":
        return
    if project.unidad is None:
        if settings.SOFOS_VIEWER:
            raise ErrorVisor("El proyecto no tiene fijada la unidad de las nubes.")
        return
    nombre, factor = project.unidad
    declarada = manifiesto["origen"]["unidad_lineal"]
    if not mismo_factor(declarada["factor_a_m"], factor):
        texto = formato.copia_tecnica(declarada["factor_a_m"]).replace(".", ",")
        raise ErrorUnidad(
            f"La nube declara {declarada['nombre']} ({texto} m por unidad) y el proyecto usa {nombre}."
        )


def _archivo_existente(carpeta: Carpeta, nombre: str, tipo: str, nueva_version: bool):
    archivo = ArchivoVisor.objects.filter(carpeta=carpeta, clave=clave_nombre(nombre)).first()
    if archivo is None:
        return None
    if not nueva_version:
        raise ErrorVisor(f"Ya existe «{archivo.nombre}» en la carpeta: use --nueva-version.")
    if archivo.tipo != tipo:
        raise ErrorVisor(f"«{archivo.nombre}» es {archivo.tipo} y el paquete es {tipo}.")
    return archivo


def _registrar(project, usuario, carpeta, nombre, nueva_version, ident, manifiesto, sha, destino):
    with transaction.atomic():
        # el proyecto bloqueado ordena publicar, mover, renombrar y cambiar la unidad
        project = Project.objects.select_for_update(no_key=True).get(pk=project.pk)
        _comprobar_unidad(project, manifiesto)
        if destino is None:
            Carpeta.objects.select_for_update().get(pk=carpeta.pk)  # serializa las versiones
            archivo = _archivo_existente(carpeta, nombre, manifiesto["tipo"], nueva_version)
        else:
            archivo = ArchivoVisor.objects.select_for_update().get(pk=destino.pk)
        if archivo is None:
            archivo = ArchivoVisor.objects.create(
                project=project, carpeta=carpeta, nombre=nombre, tipo=manifiesto["tipo"]
            )
        ultimo = archivo.paquetes.order_by("-version").first()
        paquete = PaqueteVisor.objects.create(
            archivo=archivo,
            version=ultimo.version + 1 if ultimo else 1,
            uuid=ident,
            manifiesto=manifiesto,
            manifiesto_sha256=sha,
            autor=usuario,
        )
        audit.registrar(
            "PAQUETE_PUBLICADO", "PaqueteVisor", paquete.pk, actor=usuario, proyecto=project,
            despues={
                "archivo": archivo.pk, "version": paquete.version, "uuid": str(ident),
                "manifiesto_sha256": sha, "es_fixture": manifiesto["es_fixture"],
            },
        )  # fmt: skip
    return paquete


def publicar(
    project,
    usuario,
    origen: Path,
    carpeta: Carpeta,
    nombre: str,
    *,
    nueva_version: bool = False,
    confirmo_datos_reales: bool = False,
    archivo: ArchivoVisor | None = None,
) -> PaqueteVisor:
    """Con `archivo` es una versión nueva de ese archivo (por identificador): `carpeta` y `nombre` no deciden."""
    exigir_publicador(usuario, project)
    exigir_abierto(project)
    if carpeta.project_id != project.pk:
        raise ErrorVisor("La carpeta es de otro proyecto.")
    origen = Path(origen)
    manifiesto, crudo = _leer_origen(origen)
    _comprobar_entorno(manifiesto, confirmo_datos_reales)
    _comprobar_unidad(Project.objects.get(pk=project.pk), manifiesto)
    if archivo is None:  # antes de copiar
        _archivo_existente(carpeta, nombre, manifiesto["tipo"], nueva_version)
    elif archivo.project_id != project.pk or archivo.tipo != manifiesto["tipo"]:
        raise ErrorVisor("Ese archivo no es de este proyecto o de este tipo.")

    ident = uuid.uuid4()
    raiz().mkdir(parents=True, exist_ok=True)
    _comprobar_espacio(manifiesto, crudo, origen)
    parcial, destino = raiz() / f".parcial-{ident}", raiz() / str(ident)
    parcial.mkdir()
    creada = parcial
    try:
        for ruta in [MANIFIESTO, *(a["ruta"] for a in manifiesto["archivos"])]:
            (parcial / ruta).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origen / ruta, parcial / ruta, follow_symlinks=False)
        if (parcial / MANIFIESTO).read_bytes() != crudo:
            raise ErrorVisor("El manifiesto cambió mientras se copiaba.")
        malos = _diferencias(manifiesto, parcial)
        if malos:
            raise ErrorVisor("La copia no coincide con el manifiesto: " + "; ".join(malos[:5]))
        _comprobar_contenido(manifiesto, parcial)
        renombrar(parcial, destino)
        creada = destino
        sha = hashlib.sha256(crudo).hexdigest()
        return _registrar(
            project, usuario, carpeta, nombre, nueva_version, ident, manifiesto, sha, archivo
        )
    except BaseException as e:
        shutil.rmtree(creada, ignore_errors=True)
        if isinstance(e, IntegrityError):
            raise ErrorVisor("Otra publicación usó ese nombre a la vez: repita.") from e
        raise


@transaction.atomic
def retirar(archivo: ArchivoVisor, version: int, usuario, motivo: str) -> PaqueteVisor:
    """La versión deja de mostrarse; sus archivos se conservan."""
    exigir_publicador(usuario, archivo.project)
    if not motivo.strip():
        raise ErrorVisor("Retirar exige un motivo.")
    paquete = archivo.paquetes.select_for_update().filter(version=version).first()
    if paquete is None:
        raise ErrorVisor(f"El archivo {archivo.pk} no tiene la versión {version}.")
    if paquete.estado == PaqueteVisor.RETIRADO:
        raise ErrorVisor("Esa versión ya estaba retirada.")
    antes, paquete.estado = paquete.estado, PaqueteVisor.RETIRADO
    paquete.save()
    audit.registrar(
        "PAQUETE_RETIRADO", "PaqueteVisor", paquete.pk, actor=usuario, proyecto=archivo.project,
        antes={"estado": antes}, despues={"estado": paquete.estado, "motivo": motivo.strip()},
    )  # fmt: skip
    return paquete


def _existe_como(ruta: Path, clase) -> bool:
    """¿`ruta` existe y es de esa clase? Solo «no existe» da False: otro error de lectura se propaga."""
    try:
        return clase(ruta.stat().st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return False


def problemas_de(paquete: PaqueteVisor) -> list[str]:
    """Lo que está mal en la copia. Lanza `OSError` si no se pudo leer: eso no dice que esté mal."""
    carpeta = carpeta_de(paquete)
    if _es_enlace(carpeta) or not _existe_como(carpeta, stat.S_ISDIR):
        return ["falta la carpeta"]
    manifiesto = carpeta / MANIFIESTO
    if (
        not _existe_como(manifiesto, stat.S_ISREG)
        or _sha_y_tamano(manifiesto)[0] != paquete.manifiesto_sha256
    ):
        return [f"falta {MANIFIESTO} o no coincide su SHA-256"]
    try:
        return _diferencias(paquete.manifiesto, carpeta)
    except ErrorVisor as e:  # un enlace o una entrada que no es archivo ni carpeta
        return [str(e)]


def _carpetas_en_raiz() -> list[str]:
    """Nombres dentro de PAQUETES_DIR. Si hay paquetes registrados y no se ven, no se puede juzgar nada."""
    try:
        nombres = sorted(e.name for e in raiz().iterdir())
    except FileNotFoundError:
        nombres = []
    except OSError as e:
        raise ErrorVisor(SIN_ACCESO) from e
    if not nombres and PaqueteVisor.objects.exists():
        raise ErrorVisor(SIN_ACCESO)
    return nombres


def verificar(project=None) -> tuple[list[str], int]:
    """(problemas, paquetes revisados). Marca DAÑADO; no borra ni devuelve nada a PUBLICADO."""
    nombres = _carpetas_en_raiz()
    paquetes = PaqueteVisor.objects.exclude(estado=PaqueteVisor.RETIRADO).select_related(
        "archivo__project"
    )
    if project is not None:
        paquetes = paquetes.filter(archivo__project=project)
    problemas, revisados = [], 0
    for p in paquetes.order_by("pk"):
        revisados += 1
        quien = f"archivo {p.archivo_id} versión {p.version} ({p.uuid})"
        try:
            malos = problemas_de(p)
        except OSError as e:  # falla que puede ser pasajera: se informa y no se cambia el estado
            problemas.append(f"{quien}: no se pudo leer: {e}")
            continue
        if p.estado == PaqueteVisor.DANADO:
            detalle = "; ".join(malos) if malos else "la copia ya coincide; sigue marcado"
            problemas.append(
                f"{quien}: DAÑADO: {detalle}. Retire esta versión o publique una nueva."
            )
        elif malos:
            with transaction.atomic():
                # pudo retirarse mientras se calculaban las huellas: se relee bloqueado
                actual = PaqueteVisor.objects.select_for_update().get(pk=p.pk)
                if actual.estado != PaqueteVisor.PUBLICADO:
                    continue
                p.estado = PaqueteVisor.DANADO
                p.save(update_fields=["estado"])
                audit.registrar(
                    "PAQUETE_DANADO", "PaqueteVisor", p.pk, origen="SISTEMA",
                    proyecto=p.archivo.project, antes={"estado": PaqueteVisor.PUBLICADO},
                    despues={"estado": p.estado, "problemas": malos[:20]},
                )  # fmt: skip
            problemas.append(f"{quien}: DAÑADO: " + "; ".join(malos))
    conocidas = {str(u) for u in PaqueteVisor.objects.values_list("uuid", flat=True)}
    problemas += [f"sin registro (no se borra): {n}" for n in nombres if n not in conocidas]
    return problemas, revisados
