"""Respaldo y restauración de la base y del almacén de documentos (encargo 36).

Un respaldo es una carpeta `respaldo-<fecha UTC>` con la base, el almacén y `manifiesto.json` (SHA-256 de cada
archivo, filas por tabla y `route_sha256` de cada versión de diseño). Se arma en una carpeta parcial y se renombra al
final. Restaurar exige base y almacén vacíos y comprueba todos los SHA ANTES de escribir. Los paquetes de Archivos 3D
no van aquí: se conservan en la oficina y `manage.py visor verificar` comprueba la copia repuesta (ficha E42).

PostgreSQL usa `pg_dump`/`pg_restore` del sistema; la contraseña va por entorno, nunca en los argumentos.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import subprocess
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from django.apps import apps
from django.conf import settings
from django.db import connection, transaction

log = logging.getLogger(__name__)

MANIFIESTO = "manifiesto.json"
FORMATO = 1
_NOMBRE = re.compile(r"respaldo-\d{8}T\d{12}Z")
_BASE = {"postgresql": "base.dump", "sqlite": "base.sqlite3"}


class ErrorRespaldo(Exception):
    pass


class IntegridadRota(ErrorRespaldo):
    def __init__(self, detalle: str):
        super().__init__(f"INTEGRIDAD_ROTA: {detalle}")


def _motor() -> str:
    return connection.vendor


def _sha(ruta: Path) -> str:
    with ruta.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _almacen() -> Path:
    return Path(settings.ALMACEN_DIR)


def _archivos_del_almacen(raiz: Path) -> list[str]:
    """Rutas relativas; sin los temporales de una subida en curso. Un enlace detiene el respaldo."""
    if not raiz.exists():
        return []
    salida = []
    for actual, carpetas, archivos in os.walk(raiz):
        for nombre in [*carpetas, *archivos]:
            ruta = Path(actual) / nombre
            if ruta.is_symlink() or ruta.is_junction():
                raise ErrorRespaldo(f"El almacén tiene un enlace: {ruta.relative_to(raiz)}")
        salida += [
            (Path(actual) / n).relative_to(raiz).as_posix()
            for n in archivos
            if not n.endswith(".parcial")
        ]
    return sorted(salida)


def _con_diseno() -> bool:
    return apps.is_installed("design")  # SOFOS Viewer no lo instala (ADR 0054)


def _rutas_sha256() -> dict[str, str]:
    if not _con_diseno():
        return {}
    from design.models import DesignVersion

    return {str(pk): sha for pk, sha in DesignVersion.objects.values_list("pk", "route_sha256")}


def _contar(cursor, tablas: list[str]) -> dict[str, int]:
    filas = {}
    for tabla in sorted(tablas):
        cursor.execute(f"SELECT COUNT(*) FROM {connection.ops.quote_name(tabla)}")
        filas[tabla] = cursor.fetchone()[0]
    return filas


def _filas() -> dict[str, int]:
    with connection.cursor() as c:
        return _contar(c, connection.introspection.table_names(c))


def _pg(programa: str, *args: str) -> None:
    """Ejecuta `pg_dump`/`pg_restore` contra la base configurada."""
    bd = settings.DATABASES["default"]
    env = {
        **os.environ,
        "PGHOST": bd["HOST"],
        "PGPORT": str(bd.get("PORT") or ""),
        "PGUSER": bd["USER"],
        "PGPASSWORD": bd["PASSWORD"],
        "PGSSLMODE": bd["OPTIONS"]["sslmode"],
    }
    if not env["PGPORT"]:
        del env["PGPORT"]
    plazo = settings.RESPALDO_PLAZO_S
    if plazo is None:
        log.warning("%s sin plazo declarado (JEJ_RESPALDO_PLAZO_S)", programa)
    try:
        r = subprocess.run(
            [programa, *args], env=env, capture_output=True, text=True, timeout=plazo
        )
    except subprocess.TimeoutExpired as e:
        raise ErrorRespaldo(f"{programa} superó el plazo de {plazo} s y se detuvo") from e
    except FileNotFoundError as e:
        raise ErrorRespaldo(f"No se encontró {programa} en el PATH") from e
    if r.returncode:
        raise ErrorRespaldo(f"{programa} terminó con {r.returncode}: {r.stderr.strip()}")


def _volcar_base(destino: Path) -> tuple[dict[str, int], dict[str, str]]:
    """Vuelca la base y devuelve (filas por tabla, route_sha256) del MISMO instante que el volcado."""
    nombre = str(settings.DATABASES["default"]["NAME"])
    if _motor() == "postgresql":
        with transaction.atomic(), connection.cursor() as c:
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            c.execute("SELECT pg_export_snapshot()")
            foto = c.fetchone()[0]
            filas, rutas = _filas(), _rutas_sha256()
            _pg("pg_dump", "--format=custom", f"--snapshot={foto}", f"--file={destino}", nombre)
        return filas, rutas
    with closing(sqlite3.connect(nombre)) as origen, closing(sqlite3.connect(destino)) as copia:
        origen.backup(copia)
    with closing(sqlite3.connect(destino)) as copia:
        c = copia.cursor()
        c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        filas = _contar(c, [n for (n,) in c.fetchall()])
        rutas = {}
        if _con_diseno():
            c.execute("SELECT id, route_sha256 FROM design_designversion")
            rutas = {str(pk): sha for pk, sha in c.fetchall()}
    return filas, rutas


def respaldar(destino: Path) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    ahora = datetime.now(UTC)
    final = destino / f"respaldo-{ahora:%Y%m%dT%H%M%S%f}Z"
    parcial = destino / f".parcial-{final.name}"
    parcial.mkdir(mode=0o700)
    try:
        # primero la base y después el almacén: lo que la base referencia ya está en disco
        base = _BASE[_motor()]
        filas, rutas = _volcar_base(parcial / base)
        archivos = {base: _sha(parcial / base)}
        origen = _almacen()
        for relativa in _archivos_del_almacen(origen):
            copia = parcial / "almacen" / relativa
            copia.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origen / relativa, copia)
            archivos[f"almacen/{relativa}"] = _sha(copia)
        manifiesto = {
            "formato": FORMATO,
            "creado": ahora.isoformat(),
            "motor": _motor(),
            "archivos": archivos,
            "filas": filas,
            "route_sha256": rutas,
        }
        (parcial / MANIFIESTO).write_text(json.dumps(manifiesto, indent=1), encoding="utf-8")
        parcial.rename(final)
    except BaseException:
        shutil.rmtree(parcial, ignore_errors=True)
        raise
    return final


def depurar(destino: Path, conservar: int) -> list[Path]:
    """Borra los respaldos completos más antiguos; solo carpetas `respaldo-<fecha>` con manifiesto."""
    if conservar < 1:
        raise ErrorRespaldo("Se debe conservar al menos un respaldo")
    completos = sorted(
        p
        for p in destino.iterdir()
        if _NOMBRE.fullmatch(p.name) and not p.is_symlink() and (p / MANIFIESTO).is_file()
    )
    sobran = completos[:-conservar]
    for p in sobran:
        shutil.rmtree(p)
    return sobran


def comprobar(respaldo: Path) -> dict:
    """Manifiesto de un respaldo cuyos archivos coinciden todos con su SHA-256."""
    try:
        m = json.loads((respaldo / MANIFIESTO).read_text(encoding="utf-8"))
        archivos = m["archivos"]
        if m["formato"] != FORMATO or m["motor"] not in _BASE or _BASE[m["motor"]] not in archivos:
            raise IntegridadRota("manifiesto no reconocido")
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise IntegridadRota(f"no se pudo leer el manifiesto: {e}") from e
    for relativa, sha in archivos.items():
        partes = PurePosixPath(relativa)
        if partes.is_absolute() or ".." in partes.parts or "\\" in relativa or ":" in relativa:
            raise IntegridadRota(f"ruta no admitida: {relativa}")
        ruta = respaldo / relativa
        if not ruta.is_file() or _sha(ruta) != sha:
            raise IntegridadRota(f"falta o no coincide: {relativa}")
    return m


def _exigir_vacios() -> None:
    with connection.cursor() as c:
        if connection.introspection.table_names(c):
            raise ErrorRespaldo("La base no está vacía: no se restaura")
    raiz = _almacen()
    if raiz.exists() and any(raiz.iterdir()):
        raise ErrorRespaldo("La carpeta del almacén no está vacía: no se restaura")


def _fuentes_rotas() -> list[str]:
    from core.models import SourceFile

    rotas = []
    for f in SourceFile.objects.all().iterator():
        ruta = _almacen() / f.ruta_relativa
        if not ruta.is_file() or _sha(ruta) != f.sha256:
            rotas.append(f.ruta_relativa)
    return rotas


def restaurar(respaldo: Path) -> dict:
    m = comprobar(respaldo)
    if m["motor"] != _motor():
        raise ErrorRespaldo(f"El respaldo es de {m['motor']} y la base es {_motor()}")
    _exigir_vacios()
    origen = respaldo / _BASE[_motor()]
    nombre = str(settings.DATABASES["default"]["NAME"])
    if _motor() == "postgresql":
        _pg(
            "pg_restore",
            "--single-transaction",
            "--exit-on-error",
            "--no-owner",
            f"--dbname={nombre}",
            str(origen),
        )
    else:
        with closing(sqlite3.connect(origen)) as copia, closing(sqlite3.connect(nombre)) as base:
            copia.backup(base)
    connection.close()

    raiz = _almacen()
    raiz.mkdir(parents=True, exist_ok=True)
    for relativa in m["archivos"]:
        if relativa.startswith("almacen/"):
            destino = raiz / relativa.removeprefix("almacen/")
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(respaldo / relativa, destino)

    filas = _filas()
    if filas != m["filas"]:
        distintas = sorted(
            t for t in {*filas, *m["filas"]} if filas.get(t) != m["filas"].get(t)
        )  # fmt: skip
        raise IntegridadRota(f"filas distintas en: {', '.join(distintas)}")
    if _rutas_sha256() != m["route_sha256"]:
        raise IntegridadRota("route_sha256 distinto en alguna versión de diseño")
    if rotas := _fuentes_rotas():
        raise IntegridadRota(f"{len(rotas)} documentos faltan o no coinciden, p. ej. {rotas[0]}")
    return m
