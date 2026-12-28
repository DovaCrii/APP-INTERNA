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
#: acción -> lo que lee el Mandante en «Novedades» (encargo 33); lo que no figura aquí no se le muestra
NOVEDADES = {
    "COMPARTIR": "Compartida con usted",
    "INICIAR": "En curso",
    "RESOLVER": "Resuelta, por verificar",
    "VERIFICAR_CERRAR": "Verificada y cerrada",
    "RECHAZAR_RESOLUCION": "Volvió a estar en curso",
    "DESCARTAR": "Descartada",
    "REABRIR": "Reabierta",
    "REASIGNAR": "Se actualizó el responsable o el vencimiento",
}
#: personas tal como las ve el Mandante: nunca un nombre ni un id (ADR 0042, enmienda 2026-12-24)
EQUIPO = "Equipo J.E.J."
AUTOR_USTED = "Usted"
AUTOR_MANDANTE = "Mandante"
AUTOR_ANTERIOR = "Participante anterior"
#: texto obligatorio de una acción -> (rótulo del campo, mensaje si falta)
TEXTOS = {
    "resolucion": ("Resolución", "Escriba la resolución."),
    "motivo": ("Motivo", "Escriba el motivo."),
}
MSJ_REASIGNAR_SIN_CAMBIO = "Elija un responsable o una fecha distintos."
MSJ_SIN_PERMISO = "Su rol no permite esta acción."
MSJ_COMENTARIO_VACIO = "Escriba el comentario."
MSJ_COMENTARIO_NO_COMPARTIDA = "La incidencia no está compartida: el comentario no se guardó."
MSJ_COMENTARIO_LARGO = "El comentario admite hasta 4.000 caracteres."
MSJ_COMENTARIO_ENVIADO = "Comentario enviado."
MSJ_TEXTO_LARGO = "El texto admite hasta 4.000 caracteres."
#: largo máximo de un texto libre: comentarios, descripción, resolución y motivos (valor de interfaz, no de ingeniería)
LARGO_COMENTARIO = 4000
#: visibilidad de un comentario -> contexto de `core/_estado_linea.html`
VISIBILIDAD_COMENTARIO = {
    "COMPARTIDO": {"nivel": "informacion", "icono": "users", "texto": "Visible para el Mandante"},
    "INTERNO": {"nivel": "sin-dato", "icono": "file-text", "texto": "Interno"},
}
MARCA_COMPARTIDA = {"nivel": "informacion", "icono": "users", "texto": "Compartida"}
MARCA_SIN_RESPUESTA = {
    "nivel": "advertencia",
    "icono": "alert-triangle",
    "texto": "Comentario del Mandante sin respuesta",
}

# --- visibilidad para el Mandante (encargo 33, detalle interno) ---------------------------------
MSJ_SOLO_COORDINADOR = "Solo un Coordinador o Dirección puede cambiar esta visibilidad."
MSJ_NO_DISPONIBLE = (
    "La vista del Mandante no está disponible para esta incidencia. Avise al administrador."
)
MSJ_SIN_LECTURA = "Marque que leyó lo que verá el Mandante."
MSJ_SIN_MOTIVO = "Escriba por qué deja de compartirla."
EXITO_VISIBILIDAD = {
    "COMPARTIR": "compartida con el Mandante.",
    "DEJAR_DE_COMPARTIR": "se dejó de compartir con el Mandante.",
}


# --- declarar avance (encargo 32) --------------------------------------------------------------

#: opciones de «Qué declara»: (valor enviado, etiqueta, ayuda)
QUE_DECLARA = (
    ("completado", "Completado", "El tramo quedó terminado en la fecha indicada."),
    ("no_completado", "No completado", "El tramo dejó de estar terminado desde la fecha indicada."),
)
#: tramos que se nombran en un error antes de «y {n} más»
TRAMOS_NOMBRADOS = 5
#: corte de un texto enviado que no es un tramo vigente
LARGO_TRAMO_ENVIADO = 64


def lista_tramos(tramos: list[str]) -> str:
    """Hasta 5 identificadores y luego «y {n} más»."""
    nombrados = ", ".join(tramos[:TRAMOS_NOMBRADOS])
    resto = len(tramos) - TRAMOS_NOMBRADOS
    return f"{nombrados} y {resto} más" if resto > 0 else nombrados


def tramos_inexistentes(tramos: list[str]) -> str:
    verbo = "no existe" if len(tramos) == 1 else "no existen"
    texto = lista_tramos([t[:LARGO_TRAMO_ENVIADO] for t in tramos])
    return f"{texto}: {verbo} en la versión de diseño vigente. Revise la selección."


def sin_cambio(tramos: list[str], completado: bool, fecha: str) -> str:
    uno = len(tramos) == 1
    if completado:
        verbo = "ya figura" if uno else "ya figuran"
    else:
        verbo = "no figura" if uno else "no figuran"
    quitar = "Quítelo" if uno else "Quítelos"
    return (
        f"Sin cambio: {lista_tramos(tramos)} {verbo} completado al {fecha}. "
        f"{quitar} de la selección."
    )


def declarado(linea: str, tramos: list[str], completado: bool, fecha: str) -> str:
    """Aviso de éxito."""
    falta = " Falta la verificación de un Revisor." if completado else ""
    que = "completado" if completado else "no completado"
    if len(tramos) == 1:
        return f"{tramos[0]}: declarado {que} al {fecha}.{falta}"
    que = "completados" if completado else "no completados"
    return f"{linea}: {len(tramos)} tramos declarados {que} al {fecha}.{falta}"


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
