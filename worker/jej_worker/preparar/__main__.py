"""Prepara un paquete del visor desde un PC: `python -m jej_worker.preparar nube|ifc ...` (ADR 0048).

Todo se declara en cada ejecución; no hay valores por defecto. Si falta algo, no se prepara nada.
Necesita el entorno `geo` y `server` y `worker` en `PYTHONPATH`. El paquete queda en DESTINO, que no
debe existir; después se publica con el comando `visor publicar` del servidor.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from jej_worker.preparar import ifc, nube


def _entero_positivo(texto: str) -> int:
    if not (texto.isascii() and texto.isdigit() and int(texto) > 0):
        raise argparse.ArgumentTypeError(f"debe ser un entero mayor que 0: {texto!r}")
    return int(texto)


def analizador() -> argparse.ArgumentParser:
    comun = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    comun.add_argument("origen", type=Path, help="archivo original (no se modifica)")
    comun.add_argument("destino", type=Path, help="carpeta nueva para el paquete")
    comun.add_argument("--id", required=True, help="identificador del paquete")
    clase = comun.add_mutually_exclusive_group(required=True)
    clase.add_argument("--fixture", dest="es_fixture", action="store_true", default=None)
    clase.add_argument("--real", dest="es_fixture", action="store_false", default=None)

    p = argparse.ArgumentParser(
        prog="python -m jej_worker.preparar",
        description=__doc__.splitlines()[0],
        allow_abbrev=False,
    )
    tipos = p.add_subparsers(dest="tipo", required=True)

    def tipo(nombre: str, ayuda: str) -> argparse.ArgumentParser:
        return tipos.add_parser(nombre, help=ayuda, parents=[comun], allow_abbrev=False)

    n = tipo("nube", "LAS, LAZ o E57")
    n.add_argument("--unidad", required=True, help="nombre de la unidad del archivo original")
    n.add_argument("--factor-a-m", required=True, type=float, help="metros por unidad del original")
    n.add_argument("--fuente-unidad", required=True, help="de dónde sale la unidad declarada")
    n.add_argument("--convertidor", required=True, type=Path, help="ruta de PotreeConverter.exe")
    n.add_argument("--version-convertidor", required=True)
    n.add_argument(
        "--plazo-s",
        type=_entero_positivo,
        help="opcional: segundos que puede tardar el convertidor",
    )

    i = tipo("ifc", "modelo IFC (su unidad se lee del archivo)")
    i.add_argument("--tolerancia-lineal-m", required=True, type=float)
    i.add_argument("--tolerancia-angular-rad", required=True, type=float, help="en radianes")
    i.add_argument("--fuente-tolerancias", required=True, help="FIXTURE solo con --fixture")
    i.add_argument("--elementos-por-bloque", required=True, type=int)
    return p


def _preparar(a: argparse.Namespace) -> dict:
    if a.tipo == "nube":
        return nube.preparar(
            a.origen,
            a.destino,
            id_paquete=a.id,
            es_fixture=a.es_fixture,
            unidad_lineal={
                "nombre": a.unidad,
                "factor_a_m": a.factor_a_m,
                "fuente": a.fuente_unidad,
            },
            convertidor=a.convertidor,
            version_convertidor=a.version_convertidor,
            plazo_s=a.plazo_s,
        )
    return ifc.preparar(
        a.origen,
        a.destino,
        id_paquete=a.id,
        es_fixture=a.es_fixture,
        tolerancia_lineal_m=a.tolerancia_lineal_m,
        tolerancia_angular_rad=a.tolerancia_angular_rad,
        fuente_tolerancias=a.fuente_tolerancias,
        elementos_por_bloque=a.elementos_por_bloque,
    )


def main(argv: list[str] | None = None) -> int:
    a = analizador().parse_args(argv)  # lo que falte termina aquí con código 2
    try:
        if not a.origen.is_file():
            raise nube.EntradaInvalida(f"no existe el archivo de origen: {a.origen}")
        m = _preparar(a)
    except (nube.EntradaInvalida, nube.ErrorConversion) as e:
        print(f"No se preparó: {e}", file=sys.stderr)
        return 1
    except ImportError as e:
        print(f"No se preparó: falta {e.name}; use el entorno geo", file=sys.stderr)
        return 1
    print(f"Paquete {m['id']} ({m['tipo']}) preparado en {a.destino}")
    for aviso in m["que_no_demuestra"]:
        print(f"- {aviso}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
