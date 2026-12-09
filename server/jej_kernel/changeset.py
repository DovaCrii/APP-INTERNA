"""Aplicación de operaciones semánticas de un ChangeSet sobre un route-model (Python puro).

Operaciones: MOVER_NODO, FIJAR_EL_NODO, AGREGAR_SOPORTE, QUITAR_SOPORTE, FIJAR_ATRIBUTO_COMPONENTE,
REEMPLAZAR_MODELO (importación; debe ser la única operación). PARTIR_TRAMO solo existe en el esquema:
aquí lanza OperacionNoImplementada (decisión abierta, ficha §9.4).
"""

from __future__ import annotations

import copy

from jej_kernel import contratos


class OperacionNoImplementada(NotImplementedError):
    pass


class ElementoInexistente(KeyError):
    pass


class ChangeSetInvalido(ValueError):
    pass


def _buscar(col: list[dict], id_: str, tipo: str) -> dict:
    for e in col:
        if e["id"] == id_:
            return e
    raise ElementoInexistente(f"{tipo} {id_}")


def validar_operaciones(operaciones: list[dict]) -> None:
    for op in operaciones:
        errs = contratos.errores_ref("urn:jej:schema:changeset:1#/$defs/operacion", op)
        if errs:
            raise ChangeSetInvalido("; ".join(errs[:3]))


def aplicar(base: dict | None, operaciones: list[dict], validar: bool = True) -> dict:
    """Devuelve un route-model nuevo (la base no se modifica)."""
    if not operaciones:
        raise ChangeSetInvalido("sin operaciones")
    reemplazos = [o for o in operaciones if o["op"] == "REEMPLAZAR_MODELO"]
    if reemplazos:
        if len(operaciones) != 1:
            raise ChangeSetInvalido("REEMPLAZAR_MODELO debe ser la única operación")
        r = copy.deepcopy(operaciones[0]["route_model"])
        if validar:
            contratos.validar("route-model-1", r)
        return r
    if base is None:
        raise ChangeSetInvalido("se requiere un modelo base")
    r = copy.deepcopy(base)
    for op in operaciones:
        nombre = op["op"]
        if nombre == "MOVER_NODO":
            n = _buscar(r["nodos"], op["nodo_id"], "nodo")
            n["e_m"], n["n_m"], n["el_m"] = op["e_m"], op["n_m"], op["el_m"]
        elif nombre == "FIJAR_EL_NODO":
            _buscar(r["nodos"], op["nodo_id"], "nodo")["el_m"] = op["el_m"]
        elif nombre == "AGREGAR_SOPORTE":
            if any(s["id"] == op["soporte"]["id"] for s in r["soportes"]):
                raise ChangeSetInvalido(f"soporte ya existe: {op['soporte']['id']}")
            r["soportes"].append(copy.deepcopy(op["soporte"]))
        elif nombre == "QUITAR_SOPORTE":
            _buscar(r["soportes"], op["soporte_id"], "soporte")
            r["soportes"] = [s for s in r["soportes"] if s["id"] != op["soporte_id"]]
        elif nombre == "FIJAR_ATRIBUTO_COMPONENTE":
            _buscar(r["componentes"], op["componente_id"], "componente")[op["atributo"]] = op[
                "valor"
            ]
        elif nombre == "PARTIR_TRAMO":
            raise OperacionNoImplementada("PARTIR_TRAMO (decisión abierta: devolver a Opus)")
        else:
            raise ChangeSetInvalido(f"operación desconocida: {nombre}")
    if validar:
        contratos.validar("route-model-1", r)
    return r
