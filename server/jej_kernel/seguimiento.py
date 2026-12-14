"""Seguimiento de incidencias: estados, transiciones y permisos como DATOS. Python puro, sin Django.

Fuente: ficha de seguimiento C4D (`docs/ux/FICHA_SEGUIMIENTO_C4D.md`, «Estados y transiciones de incidencia»).
Roles del kernel (perfiles; el mapeo desde `Membership.rol` vive en `accounts.roles`, D-2):
AD Administrador (no opera incidencias) · CO Coordinador BIM · PR Proyectista · RV Revisor · MA Mandante (solo lectura).
Relaciones del actor con la incidencia: AUTOR, RESPONSABLE, RESUELTA_POR (una persona puede tener varias).

Interpretaciones donde la ficha no fija el origen (son datos en TRANSICIONES; cambiarlas es una línea):
- RESOLVER solo desde EN_CURSO; REASIGNAR solo en ABIERTA y EN_CURSO; COMPARTIR en cualquier estado.
- Reabrir, rechazar resolución y verificar limpian `resuelta_por`/`cerrada_por`/textos según corresponda;
  el rastro queda en `historial`.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

ESTADOS = ("ABIERTA", "EN_CURSO", "RESUELTA", "CERRADA", "DESCARTADA")
ROLES = ("AD", "CO", "PR", "RV", "MA")
OPERAN = frozenset({"CO", "PR", "RV"})  # AD no opera incidencias; MA solo lectura y comentar
RELACIONES = ("AUTOR", "RESPONSABLE", "RESUELTA_POR")

ACCIONES = (
    "CREAR",
    "INICIAR",
    "RESOLVER",
    "VERIFICAR_CERRAR",
    "RECHAZAR_RESOLUCION",
    "DESCARTAR",
    "REABRIR",
    "REASIGNAR",
    "COMPARTIR",
    "DEJAR_DE_COMPARTIR",
)
VISIBILIDADES = ("INTERNA", "COMPARTIDA_MANDANTE")


@dataclass(frozen=True)
class Regla:
    origenes: frozenset  # estados de partida; {None} = la incidencia aún no existe
    destino: str | None  # None = no cambia de estado
    roles: frozenset  # roles que bastan por sí solos
    relaciones: frozenset = frozenset()  # relaciones que habilitan aunque el rol no baste
    distinto_de: str | None = None  # relación que el actor NO puede tener
    texto: str | None = None  # campo de texto obligatorio: "resolucion" | "motivo"
    etiqueta: str = ""
    quien: str = ""  # texto para el motivo de denegación
    visibilidad_origen: str | None = None  # visibilidad exigida (None = cualquiera); ver ADR 0030
    extra: dict = field(default_factory=dict)


def _f(*xs):
    return frozenset(xs)


TRANSICIONES: dict[str, Regla] = {
    "CREAR": Regla(_f(None), "ABIERTA", _f("CO", "PR", "RV"), etiqueta="Crear", quien="Coordinador, Proyectista o Revisor"),
    "INICIAR": Regla(_f("ABIERTA"), "EN_CURSO", _f("CO"), _f("RESPONSABLE"), etiqueta="Iniciar", quien="el responsable o un Coordinador"),
    "RESOLVER": Regla(_f("EN_CURSO"), "RESUELTA", _f("CO"), _f("RESPONSABLE"), texto="resolucion", etiqueta="Resolver", quien="el responsable o un Coordinador"),
    "VERIFICAR_CERRAR": Regla(_f("RESUELTA"), "CERRADA", _f("RV", "CO"), _f("AUTOR"), distinto_de="RESUELTA_POR", etiqueta="Verificar y cerrar", quien="un Revisor, un Coordinador o el autor"),
    "RECHAZAR_RESOLUCION": Regla(_f("RESUELTA"), "EN_CURSO", _f("RV", "CO"), _f("AUTOR"), distinto_de="RESUELTA_POR", texto="motivo", etiqueta="Rechazar resolución", quien="un Revisor, un Coordinador o el autor"),
    "DESCARTAR": Regla(_f("ABIERTA", "EN_CURSO"), "DESCARTADA", _f("CO", "RV"), distinto_de="RESPONSABLE", texto="motivo", etiqueta="Descartar", quien="un Coordinador o un Revisor"),
    "REABRIR": Regla(_f("CERRADA", "DESCARTADA"), "ABIERTA", _f("CO", "RV"), texto="motivo", etiqueta="Reabrir", quien="un Coordinador o un Revisor"),
    "REASIGNAR": Regla(_f("ABIERTA", "EN_CURSO"), None, _f("CO"), _f("AUTOR"), etiqueta="Reasignar", quien="un Coordinador o el autor"),
    "COMPARTIR": Regla(frozenset(ESTADOS), None, _f("CO"), etiqueta="Compartir con el mandante", quien="un Coordinador", visibilidad_origen="INTERNA"),
    "DEJAR_DE_COMPARTIR": Regla(frozenset(ESTADOS), None, _f("CO"), texto="motivo", etiqueta="Dejar de compartir", quien="un Coordinador", visibilidad_origen="COMPARTIDA_MANDANTE"),
}  # fmt: skip

_ETIQUETA_ESTADO = {
    "ABIERTA": "Abierta",
    "EN_CURSO": "En curso",
    "RESUELTA": "Resuelta, por verificar",
    "CERRADA": "Cerrada (verificada)",
    "DESCARTADA": "Descartada",
}


class TransicionInvalida(ValueError):
    pass


@dataclass(frozen=True)
class Decision:
    permitido: bool
    motivo: str = ""  # texto para mostrar la acción deshabilitada


def evaluar(
    estado: str | None,
    accion: str,
    rol: str,
    relaciones=frozenset(),
    visibilidad: str | None = None,
) -> Decision:
    """¿Puede un actor con `rol` y `relaciones` ejecutar `accion` en `estado`? Ante la duda, NO.

    `visibilidad`: la de la incidencia. COMPARTIR solo desde INTERNA y DEJAR_DE_COMPARTIR solo desde
    COMPARTIDA_MANDANTE; si se omite (None), esas dos acciones se deniegan (ante la duda, NO).
    """
    if accion not in TRANSICIONES:
        return Decision(False, f"Acción desconocida: {accion}")
    if rol not in ROLES:
        return Decision(False, f"Rol desconocido: {rol}")
    r = TRANSICIONES[accion]
    if estado not in r.origenes:
        if estado is None:
            return Decision(False, "La incidencia no existe todavía")
        if None in r.origenes:
            return Decision(False, "La incidencia ya existe")
        return Decision(False, f"No disponible en estado «{_ETIQUETA_ESTADO.get(estado, estado)}»")
    if rol not in OPERAN:
        return Decision(
            False,
            "Tu rol no opera incidencias"
            if rol == "AD"
            else "Modo lectura: tu rol no opera incidencias",
        )
    if r.visibilidad_origen and visibilidad != r.visibilidad_origen:  # sin dato de visibilidad: NO
        if r.visibilidad_origen == "INTERNA":
            return Decision(False, "Ya está compartida con el mandante")
        return Decision(False, "No está compartida con el mandante")
    rel = frozenset(relaciones)
    if rol not in r.roles and not (rel & r.relaciones):
        return Decision(False, f"Solo {r.quien} puede {r.etiqueta.lower()}")
    if r.distinto_de and r.distinto_de in rel:
        quien = {"RESUELTA_POR": "quien resolvió", "RESPONSABLE": "el responsable"}[r.distinto_de]
        return Decision(False, f"No puede {r.etiqueta.lower()} {quien}")
    return Decision(True)


def acciones_permitidas(
    estado: str | None, rol: str, relaciones=frozenset(), visibilidad: str | None = None
) -> list[str]:
    return [a for a in ACCIONES if evaluar(estado, a, rol, relaciones, visibilidad).permitido]


def destinos_permitidos(
    estado: str, rol: str, relaciones=frozenset(), visibilidad: str | None = None
) -> list[str]:
    """Estados a los que «Mover a…» ofrece pasar (solo cambios de estado permitidos)."""
    out = []
    for a in acciones_permitidas(estado, rol, relaciones, visibilidad):
        d = TRANSICIONES[a].destino
        if d and d not in out:
            out.append(d)
    return out


def relaciones_de(incidencia: dict, persona: str) -> frozenset:
    p = incidencia["personas"]
    rel = set()
    if p["autor"] == persona:
        rel.add("AUTOR")
    if p["responsable"] == persona:
        rel.add("RESPONSABLE")
    if p.get("resuelta_por") == persona:
        rel.add("RESUELTA_POR")
    return frozenset(rel)


def errores_semanticos(incidencia: dict) -> list[str]:
    """Reglas que el esquema no expresa (se suman a `contratos.errores('issue-1', …)`)."""
    p, errs = incidencia["personas"], []
    if p.get("cerrada_por") and p.get("cerrada_por") == p.get("resuelta_por"):
        errs.append("cerrada_por no puede ser igual a resuelta_por")
    if incidencia["estado"] == "CERRADA" and not p.get("cerrada_por"):
        errs.append("CERRADA exige cerrada_por")
    if incidencia["estado"] in ("RESUELTA", "CERRADA") and not p.get("resuelta_por"):
        errs.append("RESUELTA/CERRADA exigen resuelta_por")
    if incidencia["estado"] not in ("RESUELTA", "CERRADA") and p.get("cerrada_por"):
        errs.append("cerrada_por solo existe en CERRADA")
    return errs


def aplicar(
    incidencia: dict, accion: str, actor: str, rol: str, ts: str, datos: dict | None = None
) -> dict:
    """Devuelve una COPIA de la incidencia tras la acción (versión +1, evento en el historial).

    `datos`: texto («resolucion» o «motivo» según la acción), `responsable`/`vence` para REASIGNAR.
    Lanza TransicionInvalida con el motivo si no está permitido o falta el texto obligatorio.
    """
    datos = datos or {}
    d = evaluar(
        incidencia["estado"],
        accion,
        rol,
        relaciones_de(incidencia, actor),
        incidencia["visibilidad"],
    )
    if not d.permitido:
        raise TransicionInvalida(d.motivo)
    r = TRANSICIONES[accion]
    texto = str(datos.get(r.texto, "")).strip() if r.texto else ""
    if r.texto and not texto:
        raise TransicionInvalida(f"Falta el texto obligatorio: {r.texto}")
    nueva = copy.deepcopy(incidencia)
    p = nueva["personas"]
    nota = texto
    if accion == "RESOLVER":
        nueva["resolucion"], p["resuelta_por"] = texto, actor
    elif accion == "VERIFICAR_CERRAR":
        p["cerrada_por"] = actor
    elif accion == "RECHAZAR_RESOLUCION":
        p["resuelta_por"], nueva["resolucion"] = None, ""
    elif accion == "DESCARTAR":
        nueva["motivo"] = texto
    elif accion == "REABRIR":
        p["resuelta_por"] = p["cerrada_por"] = None
        nueva["resolucion"] = nueva["motivo"] = ""
    elif accion == "REASIGNAR":
        nota = _reasignar(nueva, datos)
    elif accion == "COMPARTIR":
        nueva["visibilidad"] = "COMPARTIDA_MANDANTE"
    elif accion == "DEJAR_DE_COMPARTIR":
        nueva["visibilidad"] = "INTERNA"
    if r.destino:
        nueva["estado"] = r.destino
    nueva["version"] += 1
    nueva["historial"].append(
        {"ts": ts, "actor": actor, "accion": accion, "estado_nuevo": nueva["estado"], "nota": nota}
    )
    return nueva


def proyectar_para_mandante(incidencia: dict) -> dict:
    """Vista de una incidencia COMPARTIDA para el Mandante (ADR 0030). Función pura: devuelve una copia.

    Conserva los campos vigentes y SOLO los eventos del historial ocurridos mientras estuvo compartida,
    decididos por el ORDEN de los eventos (no por `ts`): desde cada COMPARTIR hasta el siguiente
    DEJAR_DE_COMPARTIR. El evento DEJAR_DE_COMPARTIR no se incluye (su nota es interna). Nada anterior al
    primer COMPARTIR. Lanza ProyeccionInvalida si la incidencia no está compartida o el resultado no cumple
    `issue/1`.
    """
    from jej_kernel import contratos  # import local: el contrato vive en el mismo paquete

    if incidencia["visibilidad"] != "COMPARTIDA_MANDANTE":
        raise ProyeccionInvalida("la incidencia no está compartida con el mandante")
    visibles, compartida = [], False
    for ev in incidencia["historial"]:
        if ev["accion"] == "COMPARTIR":
            compartida = True
        elif ev["accion"] == "DEJAR_DE_COMPARTIR":
            compartida = False
            continue
        if compartida:
            visibles.append(copy.deepcopy(ev))
    if not visibles:
        raise ProyeccionInvalida("sin eventos compartidos: la incidencia no se puede mostrar")
    vista = copy.deepcopy(incidencia)
    vista["historial"] = visibles
    _sin_coordenadas_no_validadas(vista)
    errs = contratos.errores("issue-1", vista)
    if errs:
        raise ProyeccionInvalida("la vista del mandante no cumple issue/1: " + "; ".join(errs[:3]))
    return vista


def estado_georreferencia_verificado(ancla: dict) -> str | None:
    """PUNTO DE EXTENSION (H1): estado de georreferencia del ancla, derivado en el servidor.

    El estado sale solo de `georref_estado.derivar_estado` sobre un marco persistido (ADR 0032, R2); el valor
    que trae el punto desde el cliente NO es de fiar y no se lee aqui. Mientras no exista un marco persistido
    del que derivarlo (pendiente: Topografia, rama encargo-12-topo-ui), devuelve None = NO validado, de modo
    que el Mandante no recibe coordenadas. Cuando exista el marco, esta funcion es el unico lugar a cambiar.
    """
    return None


def _sin_coordenadas_no_validadas(vista: dict) -> None:
    """Mandante: el punto y la cámara (coordenadas) solo con EPSG_VALIDADO derivado en servidor (ADR 0032);
    si no, queda el jej_id. El estado declarado por el cliente en el punto se ignora (ver
    `estado_georreferencia_verificado`)."""
    from jej_kernel import georref_estado

    ancla = vista.get("ancla", {})
    estado = estado_georreferencia_verificado(ancla)
    if not georref_estado.coordenadas_visibles_para_mandante(estado):
        ancla.pop("punto", None)
        ancla.pop("camara", None)


class ProyeccionInvalida(ValueError):
    pass


def _reasignar(nueva: dict, datos: dict) -> str:
    cambios = []
    if "responsable" in datos:
        nuevo = datos["responsable"]
        if not nuevo:
            raise TransicionInvalida("Una incidencia exige responsable")
        cambios.append(f"responsable {nueva['personas']['responsable']} -> {nuevo}")
        nueva["personas"]["responsable"] = nuevo
    if "vence" in datos:
        cambios.append(f"vence {nueva['vence']} -> {datos['vence']}")
        nueva["vence"] = datos["vence"]
    if not cambios:
        raise TransicionInvalida("Reasignar exige un nuevo responsable o una nueva fecha")
    return "; ".join(cambios)


def crear(base: dict, autor: str, rol: str, ts: str, responsable: str | None) -> dict:
    """Incidencia nueva en ABIERTA. `base` trae id, proyecto, tipo, titulo, descripcion, prioridad,
    visibilidad, ancla, vence, relojes, es_fixture. Exige responsable."""
    d = evaluar(None, "CREAR", rol)
    if not d.permitido:
        raise TransicionInvalida(d.motivo)
    if not responsable:
        raise TransicionInvalida("Una incidencia exige responsable")
    inc = copy.deepcopy(base)
    inc.update(
        schema="jej.issue/1",
        estado="ABIERTA",
        personas={
            "autor": autor,
            "responsable": responsable,
            "resuelta_por": None,
            "cerrada_por": None,
        },
        resolucion="",
        motivo="",
        version=1,
        historial=[
            {"ts": ts, "actor": autor, "accion": "CREAR", "estado_nuevo": "ABIERTA", "nota": ""}
        ],
    )
    return inc
