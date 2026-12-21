"""Ingesta de una salida de vuelo de AeroGeo (`vuelo-ppk`) como CANDIDATO (ADR 0045, Encargo 21, T5).

Lee `manifiesto.json` (`aerogeo/manifiesto@1`) y `fotos.csv` de una carpeta de salida y produce un documento
`jej.aerogeo-flight/1`. Reglas (ADR 0045):

- V1: solo por manifiesto y SHA-256 de cada archivo listado; no se importa código de AeroGeo. Todo o nada: ante
  cualquier discrepancia se lanza `ErrorVuelo` y no queda candidato parcial.
- V2: estado `CANDIDATO`, georreferencia `PENDIENTE_DECLARAR`.
- V3: sin reproyección ni conversión de altura: E, N y H se copian como float64 en metros; EPSG y `tipo_altura` son
  texto declarado.
- V7 (D-A2): sin `referencia.entrega_proyectada` el candidato queda `SIN_ENTREGA_PROYECTADA`, sin E/N.
- V8 (D-A3): `vuelo.gpkg` y `fotos.geojson` solo por SHA; la fuente de E, N y H es `fotos.csv`, leído por nombre
  de columna (una columna aditiva o un orden distinto no cambian el resultado).

Reutiliza (importa, no copia) de `aerogeo_ingerir`: `ErrorIngesta`, `sha256_bytes`, `_procedencia`, `_ruta_segura`,
`_requerir`, los textos `QUE_NO_DEMUESTRA` y las constantes de estado. Sin valores numéricos por omisión.

    python -m jej_worker.aerogeo_vuelo <carpeta> --version V --sha256 H [--tipo ARBOL|WHEEL] [--salida doc.json]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path

from jej_kernel import contratos

from jej_worker.aerogeo_ingerir import (
    ESQUEMA_MANIFIESTO,
    ESTADO_CANDIDATO,
    ESTADO_GEORREF,
    QUE_NO_DEMUESTRA,
    ErrorIngesta,
    _procedencia,
    _requerir,
    _ruta_segura,
    sha256_bytes,
)

ESQUEMA_VUELO = "jej.aerogeo-flight/1"
HERRAMIENTA_VUELO = "vuelo-ppk"
ESTADO_CON = "CON_ENTREGA_PROYECTADA"
ESTADO_SIN = "SIN_ENTREGA_PROYECTADA"
COLUMNAS_PROYECTADAS = (
    "este_m",
    "norte_m",
    "epsg_proyectado",
)  # manifiesto: entrega_proyectada.columnas
DECIMALES_METROS = (
    4  # AeroGeo escribe E, N y altura con 4 decimales (docs/topo/VUELO_AEROGEO_COLUMNAS.md)
)

# Calidad de `fotos.csv` (docs/topo/VUELO_AEROGEO_COLUMNAS.md §3; decisión D-A5 del usuario, 2026-12-17/21):
# los 9 textos fijos de AeroGeo se aceptan tal cual (`calidad_listada` = true); las dos formas abiertas que AeroGeo
# escribe para un código que no publica, solo por patrón exacto (`calidad_listada` = false); cualquier otro texto se
# rechaza. Celda vacía: rechazada en una foto con posición, aceptada en una sin posición.
CALIDADES_FIJAS = frozenset(
    {
        "no informada",
        "fija",
        "flotante",
        "SBAS",
        "DGPS",
        "simple",
        "PPP",
        "fija con razón bajo el umbral",
        "sin solución",
    }
)
PATRONES_CALIDAD = (
    re.compile(r"código (0|[1-9][0-9]*)"),
    re.compile(r"no reconocida \(código (0|[1-9][0-9]*)\)"),
)  # se usan con fullmatch: sin `$`, que acepta un salto de línea final

_METROS = re.compile(r"-?(?:0|[1-9][0-9]*)\.[0-9]{4}")
_DISPARO = re.compile(r"[0-9]+")
_SHA = re.compile(r"[0-9a-f]{64}")

QUE_NO_DEMUESTRA_VUELO = (
    *QUE_NO_DEMUESTRA,
    "No reproyecta ni convierte alturas: E, N y H son los que AeroGeo declara, en su CRS y su tipo de altura.",
    "Que el vuelo sea compatible con un marco se decide solo por igualdad declarada de EPSG, no por geometría.",
    "vuelo.gpkg y fotos.geojson se registran por SHA-256 sin leerlos.",
)


class ErrorVuelo(ErrorIngesta):
    """La salida de vuelo no es ingerible. `codigo` es estable (ADR 0045)."""

    def __init__(self, codigo: str, mensaje: str) -> None:
        super().__init__(f"{codigo}: {mensaje}")
        self.codigo = codigo


def _error(codigo: str, mensaje: str) -> ErrorVuelo:
    return ErrorVuelo(codigo, mensaje)


def texto_en_metros(v: float) -> str:
    """Vuelta float64 → texto con 4 decimales (la misma forma que escribe AeroGeo; nunca `-0.0000`)."""
    t = f"{v:.{DECIMALES_METROS}f}"
    return t[1:] if t.startswith("-") and float(t) == 0.0 else t


def _metros(texto: str, campo: str, foto: str) -> float:
    """Lee una celda en metros: 4 decimales, punto, sin miles ni `-0.0000`; reproduce el texto byte a byte."""
    if not _METROS.fullmatch(texto) or texto == "-0.0000":
        raise _error(
            "numero-invalido", f"{foto}: {campo} no es un número en metros con 4 decimales y punto"
        )
    v = float(texto)
    if texto_en_metros(v) != texto:
        raise _error("numero-no-reproduce", f"{foto}: {campo} no se reproduce en float64")
    return v


def _calidad_valida(texto: str) -> bool:
    return texto in CALIDADES_FIJAS or any(p.fullmatch(texto) for p in PATRONES_CALIDAD)


def _tipo_altura(altura: object) -> str:
    if altura == "elipsoidal":
        return "elipsoidal"
    if altura == "no declarada":
        return "no declarada"
    if isinstance(altura, str) and re.fullmatch(r"ortométrica \([^()\s][^()]*\)", altura):
        return "ortométrica"
    raise _error(
        "altura-no-reconocida",
        "referencia.altura debe ser elipsoidal, ortométrica (<modelo>) o no declarada",
    )


def _leer_manifiesto(carpeta: Path) -> tuple[dict, str]:
    ruta = carpeta / "manifiesto.json"
    if not ruta.is_file():
        raise _error("manifiesto-ausente", "la carpeta no trae manifiesto.json")
    datos = ruta.read_bytes()
    try:
        doc = json.loads(datos.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise _error("manifiesto-ilegible", "manifiesto.json no es JSON") from e
    if not isinstance(doc, dict):
        raise _error("manifiesto-ilegible", "se esperaba un objeto JSON")
    if doc.get("esquema") != ESQUEMA_MANIFIESTO:
        raise _error("esquema-no-admitido", f"esquema distinto de {ESQUEMA_MANIFIESTO}")
    if doc.get("herramienta") != HERRAMIENTA_VUELO:
        raise _error("herramienta-no-admitida", f"herramienta distinta de {HERRAMIENTA_VUELO}")
    try:
        _requerir(
            doc, ("id_trabajo", "version", "estado", "archivos_salida", "referencia"), "manifiesto"
        )
    except ErrorIngesta as e:
        raise _error("manifiesto-incompleto", str(e)) from e
    if doc["estado"] not in ("ok", "con_avisos"):
        raise _error(
            "manifiesto-rechazado", "el manifiesto es un rechazo de AeroGeo: no entrega salidas"
        )
    if not isinstance(doc["referencia"], dict):
        raise _error("referencia-incompleta", "el manifiesto no trae referencia")
    return doc, sha256_bytes(datos)


def _archivos(doc: dict, carpeta: Path) -> tuple[list[dict], bytes]:
    """Contrasta cada archivo listado con su SHA-256 (todo o nada). Devuelve el registro y los bytes de fotos.csv."""
    if not isinstance(doc["archivos_salida"], list) or not doc["archivos_salida"]:
        raise _error("manifiesto-incompleto", "archivos_salida vacío")
    registro: list[dict] = []
    csv_bytes: bytes | None = None
    vistas: set[str] = set()
    raiz = carpeta.resolve()
    for a in doc["archivos_salida"]:
        if not isinstance(a, dict) or not _SHA.fullmatch(str(a.get("sha256") or "")):
            raise _error("sha-mal-formado", "archivos_salida con sha256 mal formado")
        try:
            ruta = _ruta_segura(str(a.get("ruta")))
        except ErrorIngesta as e:
            raise _error("ruta-insegura", str(e)) from e
        if ruta in vistas:
            raise _error("ruta-repetida", f"{ruta}: aparece más de una vez en archivos_salida")
        vistas.add(ruta)
        f = carpeta / ruta
        if f.is_file() and not f.resolve().is_relative_to(raiz):
            raise _error("ruta-insegura", f"{ruta}: resuelve fuera de la carpeta de salida")
        if not f.is_file():
            raise _error("archivo-ausente", f"{ruta}: listado en el manifiesto y ausente")
        datos = f.read_bytes()
        if sha256_bytes(datos) != a["sha256"]:
            raise _error("sha-no-coincide", f"{ruta}: el SHA-256 no coincide con el manifiesto")
        leido = ruta == "fotos.csv"
        if leido:
            csv_bytes = datos
        registro.append(
            {"ruta": ruta, "tamano_bytes": len(datos), "sha256": a["sha256"], "leido": leido}
        )
    if csv_bytes is None:
        raise _error("fotos-csv-no-listado", "fotos.csv no figura en archivos_salida")
    return sorted(registro, key=lambda r: r["ruta"]), csv_bytes


def _referencia(ref: dict) -> tuple[dict, str, str | None, dict | None]:
    try:
        _requerir(ref, ("marco", "realizacion", "epoca", "epsg_geografico", "altura"), "referencia")
    except ErrorIngesta as e:
        raise _error("referencia-incompleta", str(e)) from e
    if isinstance(ref["epsg_geografico"], bool) or not isinstance(ref["epsg_geografico"], int):
        raise _error("referencia-incompleta", "epsg_geografico debe ser entero")
    if isinstance(ref["epoca"], bool) or not isinstance(ref["epoca"], (int, float)):
        raise _error("referencia-incompleta", "epoca debe ser número")
    tipo = _tipo_altura(ref["altura"])
    modelo = ref.get("modelo_geoide") or None
    ep = ref.get("entrega_proyectada")
    proyectada = None
    if ep is not None:
        if (
            not isinstance(ep, dict)
            or isinstance(ep.get("epsg"), bool)
            or not isinstance(ep.get("epsg"), int)
        ):
            raise _error("entrega-proyectada-invalida", "entrega_proyectada.epsg debe ser entero")
        if list(ep.get("columnas") or []) != list(COLUMNAS_PROYECTADAS) or "fotos.csv" not in (
            ep.get("archivos") or []
        ):
            raise _error(
                "entrega-proyectada-invalida",
                "columnas o archivos de entrega_proyectada inesperados",
            )
        ev = ep.get("epsg_vertical")
        if ev is not None and (isinstance(ev, bool) or not isinstance(ev, int)):
            raise _error("entrega-proyectada-invalida", "epsg_vertical debe ser entero o nulo")
        proyectada = {"epsg": ep["epsg"], "crs_vertical": {"epsg": ev}}
    epoca_texto = f"{float(ref['epoca']):.4f}"
    return (
        {
            "marco": ref["marco"],
            "realizacion": ref["realizacion"],
            "epoca_texto": epoca_texto,
            "crs_geografico": {"epsg": ref["epsg_geografico"]},
            "altura": {
                "texto_declarado": ref["altura"],
                "tipo_altura": tipo,
                "modelo_geoide": modelo,
                "unidad": "m",
            },
            "entrega_proyectada": proyectada,
        },
        tipo,
        modelo,
        proyectada,
    )


def _fotos(
    csv_bytes: bytes, referencia: dict, tipo: str, modelo: str | None, proyectada: dict | None
) -> list[dict]:
    try:
        texto = csv_bytes.decode("utf-8")
    except UnicodeDecodeError as e:
        raise _error("csv-ilegible", "fotos.csv no es UTF-8") from e
    lector = csv.DictReader(io.StringIO(texto))
    columnas = list(lector.fieldnames or [])
    if len(set(columnas)) != len(columnas):
        raise _error("csv-ilegible", "fotos.csv con columnas repetidas")
    exigidas = ["foto", "disparo", "altura_m", "calidad", "tipo_altura", "modelo_geoide"]
    if proyectada is not None:
        exigidas += list(COLUMNAS_PROYECTADAS)
    faltan = [c for c in exigidas if c not in columnas]
    if faltan:
        raise _error("columna-faltante", f"fotos.csv sin columnas {', '.join(faltan)}")
    esperado_ref = {
        "marco": referencia["marco"],
        "realizacion": referencia["realizacion"],
        "epsg_geografico": str(referencia["crs_geografico"]["epsg"]),
        "epoca": referencia["epoca_texto"],
    }
    fotos: list[dict] = []
    vistas: set[str] = set()
    for fila in lector:
        if None in fila or any(v is None for v in fila.values()):
            raise _error(
                "csv-ilegible", "fila de fotos.csv con distinto número de celdas que la cabecera"
            )
        nombre = fila["foto"]
        if any(ord(c) < 32 for c in nombre):
            raise _error("texto-con-control", "el nombre de la foto trae caracteres de control")
        if not nombre or re.search(r"[\\/]", nombre) or nombre in vistas:
            raise _error("foto-invalida", f"nombre de foto vacío, con ruta o repetido: {nombre!r}")
        vistas.add(nombre)
        if not _DISPARO.fullmatch(fila["disparo"]):
            raise _error("numero-invalido", f"{nombre}: disparo no es un entero")
        for c, v in esperado_ref.items():
            if c in fila and fila[c] != v:
                raise _error(
                    "referencia-no-coincide", f"{nombre}: {c} de la fila distinto del manifiesto"
                )
        # Nunca se mezclan alturas: cada fila declara el mismo tipo y modelo que la referencia.
        if fila["tipo_altura"] != tipo or (fila["modelo_geoide"] or None) != modelo:
            raise _error(
                "altura-mezclada",
                f"{nombre}: tipo_altura o modelo_geoide distinto de la referencia",
            )
        if proyectada is not None and fila["epsg_proyectado"] != str(proyectada["epsg"]):
            raise _error(
                "epsg-proyectado-no-coincide",
                f"{nombre}: epsg_proyectado distinto de la entrega declarada",
            )
        e = n = h = None
        if proyectada is not None:
            ce, cn = fila["este_m"], fila["norte_m"]
            if (ce == "") != (cn == ""):
                raise _error(
                    "posicion-inconsistente", f"{nombre}: solo una de este_m y norte_m está vacía"
                )
            if ce != "":
                e, n = _metros(ce, "este_m", nombre), _metros(cn, "norte_m", nombre)
        if fila["altura_m"] != "":
            h = _metros(fila["altura_m"], "altura_m", nombre)
        if proyectada is not None and (e is None) != (h is None):
            raise _error("posicion-inconsistente", f"{nombre}: altura_m y posición no concuerdan")
        calidad = fila["calidad"]
        con_posicion = h is not None
        if con_posicion and not _calidad_valida(calidad):
            raise _error("calidad-invalida", f"{nombre}: calidad fuera de la lista admitida")
        if not con_posicion and calidad != "" and not _calidad_valida(calidad):
            raise _error("calidad-invalida", f"{nombre}: calidad fuera de la lista admitida")
        fotos.append(
            {
                "foto": nombre,
                "disparo": fila["disparo"],
                "este_m": e,
                "norte_m": n,
                "altura_m": h,
                "calidad": calidad,
                "calidad_listada": calidad in CALIDADES_FIJAS,
            }
        )
    if not fotos:
        raise _error("csv-ilegible", "fotos.csv sin filas")
    return fotos


def ingerir_vuelo(carpeta: Path | str, *, procedencia: dict, es_fixture: bool = False) -> dict:
    """Ingiere una carpeta de salida `vuelo-ppk` como candidato `jej.aerogeo-flight/1`. Todo o nada."""
    carpeta = Path(carpeta)
    try:
        proc = _procedencia(procedencia)
    except ErrorIngesta as e:
        raise _error("procedencia-invalida", str(e)) from e
    doc, sha_manifiesto = _leer_manifiesto(carpeta)
    archivos, csv_bytes = _archivos(doc, carpeta)
    referencia, tipo, modelo, proyectada = _referencia(doc["referencia"])
    fotos = _fotos(csv_bytes, referencia, tipo, modelo, proyectada)
    avisos = []
    if proyectada is None:
        avisos.append(
            "La salida no trae entrega proyectada: las fotos quedan sin E/N (SIN_ENTREGA_PROYECTADA)."
        )
    if doc["estado"] == "con_avisos":
        avisos.append(
            "El manifiesto de AeroGeo trae avisos (con_avisos): revisar hallazgos.json en AeroGeo."
        )
    salida = {
        "schema": ESQUEMA_VUELO,
        "id": f"AGV-{sha_manifiesto[:12].upper()}",
        "es_fixture": bool(es_fixture),
        "estado": ESTADO_CANDIDATO,
        "estado_georreferencia": ESTADO_GEORREF,
        "estado_entrega": ESTADO_CON if proyectada is not None else ESTADO_SIN,
        "origen": {
            "esquema": ESQUEMA_MANIFIESTO,
            "herramienta": HERRAMIENTA_VUELO,
            "id_trabajo": doc["id_trabajo"],
            "version_herramienta": doc["version"],
            "estado_manifiesto": doc["estado"],
            "manifiesto_sha256": sha_manifiesto,
        },
        "procedencia": proc,
        "archivos": archivos,
        "referencia": referencia,
        "fotos": fotos,
        "avisos": avisos,
        "que_no_demuestra": list(QUE_NO_DEMUESTRA_VUELO),
    }
    errs = contratos.errores("aerogeo-flight-1", salida)
    if errs:
        raise _error("contrato-invalido", "; ".join(errs[:3]))
    return salida


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m jej_worker.aerogeo_vuelo", description=__doc__.splitlines()[0]
    )
    p.add_argument("carpeta", type=Path)
    p.add_argument("--version", required=True, help="versión de AeroGeo (procedencia)")
    p.add_argument("--sha256", required=True, help="SHA-256 del árbol o del wheel de AeroGeo")
    p.add_argument("--tipo", default="ARBOL", choices=("ARBOL", "WHEEL"))
    p.add_argument("--salida", type=Path, help="archivo JSON de salida (por omisión, stdout)")
    a = p.parse_args(argv)
    if a.salida and a.salida.exists():
        print(
            f"RECHAZADO: salida-existe: {a.salida} ya existe (no se sobrescribe)", file=sys.stderr
        )
        return 1
    try:
        doc = ingerir_vuelo(
            a.carpeta, procedencia={"tipo": a.tipo, "version": a.version, "sha256": a.sha256}
        )
    except ErrorIngesta as e:
        print(f"RECHAZADO: {e}", file=sys.stderr)
        return 1
    texto = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    if a.salida:
        a.salida.write_text(texto, encoding="utf-8")
    else:
        sys.stdout.write(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
