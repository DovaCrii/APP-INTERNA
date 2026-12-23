"""Textos de las pantallas de seguimiento (encargo 30, T2). Solo presentación: no calcula ni decide permisos.

Las pantallas tratan de «usted». Los textos del kernel y de los servicios que tutean no se muestran: aquí se
redactan de nuevo a partir de los mismos datos (reglas de transición, causa del rechazo, estado actual).
"""

from __future__ import annotations

from jej_kernel import seguimiento as kernel

#: estado -> (nivel de `.estado--linea`, ícono del sprite, palabra del glosario)
ESTADOS = {
    "ABIERTA": ("informacion", "rombo-info", "Abierta"),
    "EN_CURSO": ("informacion", "clock", "En curso"),
    "RESUELTA": ("advertencia", "alert-triangle", "Resuelta, por verificar"),
    "CERRADA": ("correcto", "circle-check", "Cerrada (verificada)"),
    "DESCARTADA": ("sin-dato", "circulo-sin-dato", "Descartada"),
}
TIPOS = {
    "DEFECTO": "Defecto",
    "CONSULTA": "Consulta",
    "OBSERVACION": "Observación",
    "TAREA": "Tarea",
}
PRIORIDADES = {"ALTA": "Alta", "MEDIA": "Media", "BAJA": "Baja"}
#: acción del historial -> lo que pasó
HECHOS = {
    "CREAR": "Creada",
    "INICIAR": "Iniciada",
    "RESOLVER": "Resuelta",
    "VERIFICAR_CERRAR": "Verificada y cerrada",
    "RECHAZAR_RESOLUCION": "Resolución rechazada",
    "DESCARTAR": "Descartada",
    "REABRIR": "Reabierta",
    "REASIGNAR": "Reasignada",
    "COMPARTIR": "Compartida con el Mandante",
    "DEJAR_DE_COMPARTIR": "Se dejó de compartir con el Mandante",
}
#: texto obligatorio de una acción -> (rótulo del campo, mensaje si falta)
TEXTOS = {
    "resolucion": ("Resolución", "Escriba la resolución."),
    "motivo": ("Motivo", "Escriba el motivo."),
}
MSJ_REASIGNAR_SIN_CAMBIO = "Elija un responsable o una fecha distintos."
MSJ_SIN_PERMISO = "Su rol no permite esta acción."
MSJ_COMENTARIO_VACIO = "Escriba el comentario."


def estado(clave: str) -> dict:
    """Contexto de `core/_estado_linea.html`."""
    nivel, icono, texto = ESTADOS[clave]
    return {"nivel": nivel, "icono": icono, "texto": texto}


def motivo_accion(accion: str, rol: str, relaciones=frozenset()) -> str:
    """Por qué no se puede ejecutar `accion` (rol del kernel y relaciones de la persona con la incidencia)."""
    r = kernel.TRANSICIONES[accion]
    if rol == "AD":
        return "Su rol no opera incidencias."
    if rol not in kernel.OPERAN:
        return "Modo lectura: su rol no opera incidencias."
    rel = frozenset(relaciones)
    if rol not in r.roles and not (rel & r.relaciones):
        return f"Solo {r.quien} puede {r.etiqueta.lower()}."
    if r.distinto_de and r.distinto_de in rel:
        quien = {"RESUELTA_POR": "quien resolvió", "RESPONSABLE": "el responsable"}[r.distinto_de]
        return f"No puede {r.etiqueta.lower()} {quien}."
    return MSJ_SIN_PERMISO


def conflicto(estado_actual: str, persona: str) -> str:
    """Texto del 409: estado actual y quién lo cambió."""
    return (
        f"La incidencia cambió mientras la editaba: ahora está {ESTADOS[estado_actual][2]} "
        f"(cambio de {persona}). Recargue la página para ver el cambio."
    )


_CAMBIOS = {"QUITADO": "quitado", "MODIFICADO": "modificado", "DESPLAZADO": "desplazado"}


def aviso_ancla(aviso: dict | None) -> str:
    """Texto del aviso por versión nueva; vacío si no hay."""
    if not aviso:
        return ""
    if aviso["categoria"] == "NO_EVALUADO":
        return "Cambio no evaluado: el proyecto no tiene una tolerancia de comparación vigente."
    return (
        f"El elemento cambió en la versión de diseño {aviso['version_vigente']} "
        f"({_CAMBIOS.get(aviso['categoria'], 'cambió')})."
    )


def aviso_ancla_marca(aviso: dict | None) -> dict | None:
    """Marca de las tablas (`core/_estado_linea.html`): nunca afirma un cambio que no se evaluó."""
    if not aviso:
        return None
    if aviso["categoria"] == "NO_EVALUADO":
        return {"nivel": "sin-dato", "icono": "circulo-sin-dato", "texto": "Cambio no evaluado"}
    return {"nivel": "advertencia", "icono": "alert-triangle", "texto": "El elemento cambió"}


def nota_reasignacion(nota: str, nombres: dict[str, str]) -> str:
    """La nota del kernel (`responsable U-0002 -> U-0003; vence None -> 2026-12-30`) en texto de pantalla."""

    def fecha(v: str) -> str:
        partes = v.split("-")
        return "sin fecha" if v == "None" else "-".join(reversed(partes))

    def persona(v: str) -> str:
        return nombres.get(v, v)

    salida = []
    for parte in nota.split("; "):
        campo, _, cambio = parte.partition(" ")
        antes, flecha, ahora = cambio.partition(" -> ")
        if flecha and campo == "responsable":
            salida.append(f"Responsable: antes {persona(antes)}, ahora {persona(ahora)}.")
        elif flecha and campo == "vence":
            salida.append(f"Vencimiento: antes {fecha(antes)}, ahora {fecha(ahora)}.")
        else:
            salida.append(parte)
    return " ".join(salida)
