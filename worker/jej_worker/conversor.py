"""Conversor de las cargas web (encargo 66, T6; ADR 0055): `python -m jej_worker.conversor`.

Proceso aparte, sin Django, sin base de datos, sin red ni claves. Solo se habla con la cola por archivos:

- lee `CARGAS/ordenes/<uuid>.json` y el original en `CARGAS/originales/<uuid>/` (solo lectura);
- escribe únicamente en `CONVERSION/<uuid>/`: `avance.json`, `resultado.json` y, si sale bien, `paquete/`.

Convierte de a una, en un proceso hijo con plazo. Si la orden desaparece (cancelada), vence el plazo o el disco
baja de la reserva, termina el grupo completo de procesos y no deja restos. Una conversión cortada por un
reinicio queda como fallida: no se repite sola. La orden trae identificadores y parámetros; el nombre que puso
la persona viaja como dato para el manifiesto y nunca forma parte de una ruta ni de un argumento.

Variables, todas obligatorias: `JEJ_CARGAS_DIR`, `JEJ_CONVERSION_DIR`, `JEJ_POTREECONVERTER`,
`JEJ_POTREECONVERTER_VERSION`, `CONVERSION_PLAZO_S` y `JEJ_DISCO_RESERVA_GB`.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

log = logging.getLogger("jej.conversor")

#: cada cuánto se revisan orden, plazo y disco (operación interna, no es un valor de ingeniería)
VIGILANCIA_S = 0.5
GB = 1024**3
_SIGKILL = -9  # salida de un proceso matado por el sistema (en Linux, el tope de memoria)
#: violación de memoria al leer (SIGSEGV, SIGBUS y los dos códigos de Windows); SIGABRT no: puede ser memoria
_CAIDA_LECTURA = (-11, -7, 0xC0000005, 0xC0000374)
_ARCHIVO = re.compile(r"original\.(las|laz|e57|ifc)", re.ASCII)
#: lo que queda en la carpeta de una conversión fallida
_QUEDA = ("avance.json", "resultado.json")
_VARIABLES = (
    "JEJ_CARGAS_DIR",
    "JEJ_CONVERSION_DIR",
    "JEJ_POTREECONVERTER",
    "JEJ_POTREECONVERTER_VERSION",
    "CONVERSION_PLAZO_S",
    "JEJ_DISCO_RESERVA_GB",
)


class SinConfiguracion(RuntimeError):
    pass


def configuracion(entorno=os.environ) -> dict:
    valores = {n: entorno.get(n, "").strip() for n in _VARIABLES}
    if faltan := [n for n, v in valores.items() if not v]:
        raise SinConfiguracion("faltan: " + ", ".join(faltan))
    for n in ("CONVERSION_PLAZO_S", "JEJ_DISCO_RESERVA_GB"):
        if not (valores[n].isascii() and valores[n].isdigit() and int(valores[n]) > 0):
            raise SinConfiguracion(f"{n} debe ser un entero mayor que 0")
    return {
        "cargas": Path(valores["JEJ_CARGAS_DIR"]),
        "conversion": Path(valores["JEJ_CONVERSION_DIR"]),
        "convertidor": Path(valores["JEJ_POTREECONVERTER"]),
        "version_convertidor": valores["JEJ_POTREECONVERTER_VERSION"],
        "plazo_s": int(valores["CONVERSION_PLAZO_S"]),
        "reserva_bytes": int(valores["JEJ_DISCO_RESERVA_GB"]) * GB,
    }


def _escribir_json(ruta: Path, datos: dict) -> None:
    parcial = ruta.with_name(f".{ruta.name}.parcial")
    parcial.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    os.replace(parcial, ruta)


def _es_id(texto: str) -> bool:
    try:
        return str(uuid.UUID(texto)) == texto
    except ValueError:
        return False


def _entero_positivo(valor) -> bool:
    return type(valor) is int and valor > 0


def leer_orden(ruta: Path) -> dict:
    orden = json.loads(ruta.read_text(encoding="utf-8"))
    ident = ruta.stem
    if (
        not _es_id(ident)
        or orden.get("id") != ident
        or orden.get("tipo") not in ("NUBE", "IFC")
        or not _ARCHIVO.fullmatch(str(orden.get("archivo")))
        or orden.get("id_paquete") != f"CARGA-{ident.upper()}"
        or (orden.get("tipo") == "NUBE" and not _entero_positivo(orden.get("max_puntos")))
    ):
        raise ValueError("orden no válida")
    return orden


def convertir_orden(orden: dict, cfg: dict, trabajo: Path, *, convertir=None, al_avanzar=None):
    """Deja el paquete en `trabajo/paquete`. `convertir` reemplaza a PotreeConverter (solo pruebas)."""
    from jej_worker.preparar import ifc, nube

    origen = cfg["cargas"] / "originales" / orden["id"] / orden["archivo"]
    comun = {
        "id_paquete": orden["id_paquete"],
        "es_fixture": orden["es_fixture"],
        "nombre_origen": orden["nombre_origen"],
        "al_avanzar": al_avanzar,
    }
    if orden["tipo"] == "IFC":
        return ifc.preparar(origen, trabajo / "paquete", **comun, **orden["ifc"])
    return nube.preparar(
        origen,
        trabajo / "paquete",
        unidad_lineal=orden["unidad"],
        convertidor=cfg["convertidor"],
        version_convertidor=cfg["version_convertidor"],
        plazo_s=cfg["plazo_s"],
        convertir=convertir,
        max_puntos=orden["max_puntos"],
        **comun,
    )


def ejecutar_hijo(ruta_orden: Path, cfg: dict, *, convertir=None) -> int:
    """El proceso que convierte: informa la etapa y, si falla, deja el motivo en `error.json`."""
    from jej_paquete.carpeta import EntradaInvalida

    trabajo = cfg["conversion"] / ruta_orden.stem

    def avanzar(etapa: str) -> None:
        _escribir_json(trabajo / "avance.json", {"etapa": etapa})

    try:
        from jej_worker.preparar.nube import ErrorConversion, ErrorConvertidor

        try:
            convertir_orden(
                leer_orden(ruta_orden), cfg, trabajo, convertir=convertir, al_avanzar=avanzar
            )
            return 0
        except EntradaInvalida as e:
            error = {"codigo": "ENTRADA", "detalle": str(e)}
        except ErrorConvertidor as e:
            error = {"codigo": e.codigo, "detalle": str(e)}
        except ErrorConversion as e:  # el resultado no coincide con el original
            error = {"codigo": "HUELLA", "detalle": str(e)}
    except MemoryError:
        error = {"codigo": "MEMORIA", "detalle": ""}
    except Exception as e:  # nada sin motivo registrado
        log.exception("falló la conversión de %s", ruta_orden.stem)
        error = {"codigo": "INTERNO", "detalle": type(e).__name__}
    _escribir_json(trabajo / "error.json", error)
    return 1


def _limpiar(trabajo: Path) -> None:
    for ruta in trabajo.iterdir():
        if ruta.name in _QUEDA:
            continue
        if ruta.is_dir() and not ruta.is_symlink():
            shutil.rmtree(ruta, ignore_errors=True)
        else:
            ruta.unlink(missing_ok=True)


def _terminar_grupo(proceso: subprocess.Popen) -> None:
    """El hijo y lo que él lanzó (PotreeConverter)."""
    if os.name == "posix":
        try:
            os.killpg(proceso.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proceso.pid)], capture_output=True, check=False
        )
    proceso.wait()


def _cayo_leyendo(salida: int, ruta_orden: Path, trabajo: Path) -> bool:
    """Caída nativa del lector de un LAZ; lo que no se pueda leer no se atribuye."""
    if salida not in _CAIDA_LECTURA:
        return False
    try:
        orden = leer_orden(ruta_orden)
        etapa = json.loads((trabajo / "avance.json").read_text(encoding="utf-8"))["etapa"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False
    return orden["tipo"] == "NUBE" and orden["archivo"].endswith(".laz") and etapa == "MIDIENDO"


def supervisar(comando: list[str], ruta_orden: Path, trabajo: Path, cfg: dict) -> dict:
    """Corre `comando` vigilando cancelación, plazo y disco. Devuelve el resultado, ya sin restos."""
    proceso = subprocess.Popen(comando, start_new_session=True, stdin=subprocess.DEVNULL)
    limite = time.monotonic() + cfg["plazo_s"]
    corte = None
    try:
        while proceso.poll() is None:
            if not ruta_orden.exists():
                corte = "CANCELADA"
            elif time.monotonic() > limite:
                corte = "PLAZO"
            elif shutil.disk_usage(trabajo).free < cfg["reserva_bytes"]:
                corte = "DISCO"
            if corte:
                break
            time.sleep(VIGILANCIA_S)
    finally:
        if proceso.poll() is None:
            _terminar_grupo(proceso)
    if corte:
        resultado = {"ok": False, "codigo": corte, "detalle": ""}
    elif proceso.returncode == 0 and (trabajo / "paquete").is_dir():
        resultado = {"ok": True, "codigo": "OK", "detalle": ""}
    else:
        try:
            error = json.loads((trabajo / "error.json").read_text(encoding="utf-8"))
            resultado = {"ok": False, "codigo": error["codigo"], "detalle": error["detalle"]}
        except (OSError, ValueError, KeyError, TypeError):
            # sin motivo registrado: solo un SIGKILL se atribuye al tope de memoria
            log.warning("%s: salió sin motivo, código %s", ruta_orden.stem, proceso.returncode)
            if proceso.returncode == _SIGKILL:
                codigo = "MEMORIA"
            elif _cayo_leyendo(proceso.returncode, ruta_orden, trabajo):
                codigo = "LECTURA"
            else:
                codigo = "INTERNO"
            resultado = {"ok": False, "codigo": codigo, "detalle": ""}
    if not resultado["ok"]:
        _limpiar(trabajo)
    _escribir_json(trabajo / "resultado.json", resultado)
    return resultado


def _comando(ruta_orden: Path) -> list[str]:
    return [sys.executable, "-m", "jej_worker.conversor", "--hijo", str(ruta_orden)]


def atender(cfg: dict, comando=_comando) -> dict | None:
    """Convierte la orden más antigua sin atender; None si no hay ninguna."""
    ordenes = cfg["cargas"] / "ordenes"
    if not ordenes.is_dir():
        return None
    for ruta in sorted(ordenes.glob("*.json"), key=lambda r: (r.stat().st_mtime, r.name)):
        trabajo = cfg["conversion"] / ruta.stem
        if not _es_id(ruta.stem) or trabajo.exists():
            continue
        trabajo.mkdir(parents=True)
        log.info("convirtiendo %s", ruta.stem)
        resultado = supervisar(comando(ruta), ruta, trabajo, cfg)
        log.info("%s: %s", ruta.stem, resultado["codigo"])
        return resultado
    return None


def recuperar(cfg: dict) -> None:
    """Al arrancar: lo que quedó a medias falla; no se repite solo."""
    if not cfg["conversion"].is_dir():
        return
    for trabajo in cfg["conversion"].iterdir():
        if (
            trabajo.is_dir()
            and not trabajo.is_symlink()
            and not (trabajo / "resultado.json").exists()
        ):
            _limpiar(trabajo)
            _escribir_json(
                trabajo / "resultado.json", {"ok": False, "codigo": "INTERRUMPIDA", "detalle": ""}
            )


def _positivo(texto: str) -> float:
    valor = float(texto)
    if not valor > 0:
        raise argparse.ArgumentTypeError("debe ser mayor que 0")
    return valor


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m jej_worker.conversor", allow_abbrev=False)
    modo = p.add_mutually_exclusive_group(required=True)
    modo.add_argument("--una-vez", action="store_true", help="atiende una orden y termina")
    modo.add_argument("--pausa-s", type=_positivo, help="atiende sin parar, con esta pausa")
    modo.add_argument("--hijo", type=Path, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    os.umask(0o007)  # la cola (mismo grupo) debe poder leer y borrar lo convertido
    try:
        cfg = configuracion()
    except SinConfiguracion as e:
        print(f"No inicia: {e}", file=sys.stderr)
        return 2
    if a.hijo:
        return ejecutar_hijo(a.hijo, cfg)
    cfg["conversion"].mkdir(parents=True, exist_ok=True)
    recuperar(cfg)
    while True:
        atendida = atender(cfg)
        if a.una_vez:
            return 0
        if atendida is None:
            time.sleep(a.pausa_s)


if __name__ == "__main__":
    sys.exit(main())
