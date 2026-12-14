"""Job `aerogeo_ingerir` (T10, ADR 0034, D-T1/D-T2/D-T9): adaptador de AeroGeo por MANIFIESTO y HUELLA, no por código.

AeroGeo (herramienta externa, MIT) es un motor GNSS/CRS/geoetiquetado: no procesa nubes ni terreno. Este módulo
solo LEE dos documentos que AeroGeo escribe (`aerogeo/manifiesto@1` y `aerogeo/plano_local@1`) y los registra como
CANDIDATOS:

- No importa ni porta código de AeroGeo; no reproduce su catálogo CRS (D-T9) ni valida EPSG ni datum: lo que el
  documento declara se copia como texto con su fuente.
- Lo ingerido nunca sube el estado de georreferencia: siempre `PENDIENTE_DECLARAR` (ADR 0032 R1). Una confirmación
  que traiga el documento es texto de AeroGeo, no una declaración G1 de persona de la plataforma.
- Procedencia (D-T2): versión + SHA-256 del árbol (`sha256_arbol`) o del wheel, entregados por quien invoca.
- La `huella_sha256` de un plano local NO autentica y aquí NO se recalcula (requeriría su canonización): se informa
  como declarada; la identidad verificable es el SHA-256 del archivo leído.
- Sin valores numéricos por omisión: todo se copia del documento o se omite.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path, PurePosixPath

ESQUEMA_MANIFIESTO = "aerogeo/manifiesto@1"
ESQUEMA_PLANO = "aerogeo/plano_local@1"
ESTADO_CANDIDATO = "CANDIDATO"
ESTADO_GEORREF = "PENDIENTE_DECLARAR"
_SHA = re.compile(r"^[0-9a-f]{64}$")
_EXCLUIDOS = {"__pycache__", ".git", ".venv", "node_modules", ".pytest_cache", ".ruff_cache"}

QUE_NO_DEMUESTRA = (
    "AeroGeo no procesa nubes ni terreno: esto solo registra lo que su manifiesto o su plano local declaran.",
    "No es una declaración: el estado de georreferencia sigue PENDIENTE_DECLARAR hasta que una persona declare.",
    "No valida EPSG, datum ni marco: los textos se copian tal como los declara el documento.",
    "La huella del plano local y las confirmaciones del documento no autentican a nadie.",
)


class ErrorIngesta(ValueError):
    """El documento no es un manifiesto o plano local de AeroGeo ingerible."""


def sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def sha256_arbol(carpeta: Path | str) -> str:
    """SHA-256 de las líneas «ruta<TAB>sha256<LF>» de los archivos del árbol, ordenadas por ruta (UTF-8).

    Excluye cachés y `.git` (AeroGeo no tiene `.git`: la huella del árbol es su única identidad citable)."""
    raiz = Path(carpeta)
    lineas = []
    for f in sorted(raiz.rglob("*")):
        rel = f.relative_to(raiz)
        if not f.is_file() or _EXCLUIDOS & set(rel.parts) or f.suffix == ".pyc":
            continue
        lineas.append(f"{rel.as_posix()}\t{sha256_bytes(f.read_bytes())}\n")
    if not lineas:
        raise ErrorIngesta("el árbol no tiene archivos")
    return sha256_bytes("".join(lineas).encode("utf-8"))


def _procedencia(p: dict) -> dict:
    tipo = p.get("tipo")
    if tipo not in ("ARBOL", "WHEEL"):
        raise ErrorIngesta("procedencia.tipo debe ser ARBOL o WHEEL")
    if not str(p.get("version") or "").strip():
        raise ErrorIngesta("procedencia sin versión de AeroGeo")
    if not _SHA.match(str(p.get("sha256") or "")):
        raise ErrorIngesta("procedencia sin SHA-256 del árbol o del wheel")
    return {
        "herramienta": "AeroGeo",
        "version": p["version"],
        "tipo": tipo,
        "sha256": p["sha256"],
        "licencia": "MIT",
    }


def _nombre(ruta: str) -> str:
    return re.split(r"[\\/]", str(ruta))[-1]


def _ruta_segura(ruta: str) -> str:
    p = PurePosixPath(str(ruta))
    if p.is_absolute() or "\\" in ruta or ".." in p.parts or re.match(r"^[A-Za-z]:", ruta):
        raise ErrorIngesta(f"ruta de salida no relativa o insegura: {ruta!r}")
    return p.as_posix()


def _requerir(doc: dict, campos: tuple[str, ...], donde: str) -> None:
    faltan = [c for c in campos if c not in doc]
    if faltan:
        raise ErrorIngesta(f"{donde}: faltan campos {', '.join(faltan)}")


def _ingerir_manifiesto(doc: dict, carpeta_salida: Path | None) -> tuple[dict, dict, list[str]]:
    _requerir(
        doc,
        (
            "id_trabajo",
            "herramienta",
            "version",
            "estado",
            "entradas",
            "archivos_salida",
            "referencia",
        ),
        "manifiesto",
    )
    avisos: list[str] = []
    salidas = []
    for a in doc["archivos_salida"]:
        if not _SHA.match(str(a.get("sha256") or "")):
            raise ErrorIngesta("archivos_salida con sha256 mal formado")
        salidas.append({"ruta": _ruta_segura(a["ruta"]), "sha256": a["sha256"]})
    verificacion: dict = {"estado": "NO_VERIFICADO", "discrepancias": []}
    if carpeta_salida is not None:
        for a in salidas:
            f = carpeta_salida / a["ruta"]
            if not f.is_file():
                verificacion["discrepancias"].append({"ruta": a["ruta"], "motivo": "AUSENTE"})
            elif sha256_bytes(f.read_bytes()) != a["sha256"]:
                verificacion["discrepancias"].append({"ruta": a["ruta"], "motivo": "SHA_DISTINTO"})
        if verificacion["discrepancias"]:
            raise ErrorIngesta(
                "los archivos de salida no coinciden con el manifiesto: "
                + "; ".join(
                    f"{d['ruta']} ({d['motivo']})" for d in verificacion["discrepancias"][:5]
                )
            )
        verificacion["estado"] = "COINCIDE"
    ref = doc["referencia"]
    referencia = None
    if doc["estado"] == "rechazado":
        avisos.append("El manifiesto es un rechazo de AeroGeo: no entrega referencia ni salidas")
    elif isinstance(ref, dict):
        referencia = {
            k: ref.get(k)
            for k in ("marco", "realizacion", "epoca", "epsg_geografico", "altura", "origen")
        }
    else:
        avisos.append("El manifiesto no trae referencia (marco, realización y época)")
    if doc.get("confirmaciones"):
        avisos.append("Las confirmaciones del manifiesto son texto de AeroGeo, no declaración G1")
    candidato = {
        "id_trabajo": doc["id_trabajo"],
        "herramienta": doc["herramienta"],
        "version_herramienta": doc["version"],
        "estado_manifiesto": doc["estado"],
        "referencia_candidata": referencia,
        "entradas": [
            {"rol": e.get("rol"), "nombre": _nombre(e.get("ruta", "")), "sha256": e.get("sha256")}
            for e in doc["entradas"]
        ],
        "archivos_salida": salidas,
        "planos_locales_huellas": [
            pl.get("huella_sha256") for pl in doc.get("planos_locales", []) if isinstance(pl, dict)
        ],
    }
    return candidato, verificacion, avisos


def _ingerir_plano(doc: dict, sha_archivo: str) -> tuple[dict, list[str]]:
    _requerir(
        doc,
        ("definicion", "marco", "realizacion", "epoca", "huella_sha256", "estado"),
        "plano_local",
    )
    if not _SHA.match(str(doc["huella_sha256"])):
        raise ErrorIngesta("plano_local: huella_sha256 mal formada")
    d = doc["definicion"]
    if not str(d.get("nombre") or "").strip():
        raise ErrorIngesta("plano_local: definición sin nombre")
    avisos = ["La huella del plano no se recalcula aquí: se informa como declarada por AeroGeo"]
    conf = doc.get("confirmacion")
    if doc["estado"] != "confirmado" or not conf:
        avisos.append("El plano está en borrador en AeroGeo: sin confirmar allá, menos aún aquí")
        conf = None
    candidato = {
        "caso_sugerido": "C",
        "nombre": d["nombre"],
        "marco": doc["marco"],
        "realizacion": doc["realizacion"],
        "epoca": doc["epoca"],
        "base_2d": doc.get("base_2d"),
        "k0": doc.get("k0"),
        "radio_validez_m": doc.get("radio_validez_m"),
        "estado_en_aerogeo": doc["estado"],
        "confirmacion_aerogeo": (
            {k: conf.get(k) for k in ("confirmado_por", "fecha", "canal")} if conf else None
        ),
        "sistema_local": {
            "nombre": d["nombre"],
            "fuente": f"AeroGeo plano_local@1, archivo sha256 {sha_archivo}",
            "plano_local_huella_sha256": doc["huella_sha256"],
        },
    }
    return candidato, avisos


def ingerir(
    ruta: Path | str, *, procedencia: dict, carpeta_salida: Path | str | None = None
) -> dict:
    """Ingiere un manifiesto o plano local de AeroGeo como candidato (estado georreferencia PENDIENTE_DECLARAR).

    `procedencia`: `{"tipo": "ARBOL"|"WHEEL", "version": str, "sha256": hex}`. `carpeta_salida`: si se entrega,
    se contrastan los SHA-256 de `archivos_salida` del manifiesto con lo que hay en disco (discrepancia = rechazo).
    """
    ruta = Path(ruta)
    datos = ruta.read_bytes()
    proc = _procedencia(procedencia)
    try:
        doc = json.loads(datos.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise ErrorIngesta(f"{ruta.name}: no es JSON") from e
    if not isinstance(doc, dict):
        raise ErrorIngesta(f"{ruta.name}: se esperaba un objeto JSON")
    esquema = doc.get("esquema")
    sha = sha256_bytes(datos)
    out = {
        "esquema_origen": esquema,
        "archivo": {"nombre": ruta.name, "sha256": sha},
        "procedencia": proc,
        "estado": ESTADO_CANDIDATO,
        "estado_georreferencia": ESTADO_GEORREF,
        "verificacion": {"estado": "NO_APLICA", "discrepancias": []},
    }
    if esquema == ESQUEMA_MANIFIESTO:
        out["tipo"] = "MANIFIESTO_AEROGEO"
        out["candidato"], out["verificacion"], avisos = _ingerir_manifiesto(
            doc, Path(carpeta_salida) if carpeta_salida is not None else None
        )
    elif esquema == ESQUEMA_PLANO:
        out["tipo"] = "PLANO_LOCAL_AEROGEO"
        out["candidato"], avisos = _ingerir_plano(doc, sha)
    else:
        raise ErrorIngesta(
            f"{ruta.name}: esquema {esquema!r} no admitido (solo {ESQUEMA_MANIFIESTO} y {ESQUEMA_PLANO})"
        )
    out["avisos"] = avisos
    out["que_no_demuestra"] = list(QUE_NO_DEMUESTRA)
    return out
