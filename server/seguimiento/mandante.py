"""Lo que ve el Mandante de una incidencia compartida (encargo 33, T2; ADR 0030 y 0042).

Lista blanca: la plantilla recibe SOLO diccionarios armados aquí, nunca un modelo ni un `User`. La pantalla del
Mandante y la vista previa interna usan la misma función (`campos`), sobre `proyectar_para_mandante`.
"""

from __future__ import annotations

import datetime as dt

from accounts import roles
from accounts.models import Membership
from django.utils import timezone
from jej_kernel import seguimiento as kernel

from seguimiento import consultas, contrato, presentacion, referencia

SIN_FECHA = "Sin fecha"


def _fecha(valor: str | None) -> str:
    return dt.date.fromisoformat(valor).strftime("%d-%m-%Y") if valor else SIN_FECHA


def _dia_local(ts: str) -> str:
    """Fecha en la hora de Chile de un instante ISO 8601 con «Z»."""
    instante = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return timezone.localtime(instante).strftime("%d-%m-%Y")


def campos(datos: dict, ref: str) -> dict:
    """Campos visibles de una incidencia `issue/1` compartida. Lanza `ProyeccionInvalida`."""
    vista = kernel.proyectar_para_mandante(datos)
    historial = vista["historial"]
    compartidas = [e["ts"] for e in historial if e["accion"] == "COMPARTIR"]
    estado = vista["estado"]
    return {
        "referencia": ref,
        "titulo": vista["titulo"],
        "descripcion": vista["descripcion"],
        "tipo": presentacion.TIPOS[vista["tipo"]],
        "prioridad": presentacion.PRIORIDADES[vista["prioridad"]],
        "alta": vista["prioridad"] == "ALTA",
        "estado": presentacion.estado(estado),
        "vence": _fecha(vista["vence"]),
        "linea": vista["ancla"]["linea"],
        "elemento": vista["ancla"]["jej_id"],
        "responsable": presentacion.EQUIPO,
        "resolucion": vista["resolucion"] if estado in ("RESUELTA", "CERRADA") else "",
        "motivo": vista["motivo"] if estado == "DESCARTADA" else "",
        "compartida_el": _dia_local(compartidas[-1]) if compartidas else SIN_FECHA,
        "novedades": [
            {"hecho": presentacion.NOVEDADES[e["accion"]], "fecha": _dia_local(e["ts"])}
            for e in reversed(historial)  # lo último primero
            if e["accion"] in presentacion.NOVEDADES
        ],
    }


def comentarios(inc, visor=None) -> list[dict]:
    """Comentarios compartidos, con el autor en palabras según su rol VIGENTE (M5)."""
    filas = list(inc.comentarios.filter(visibilidad="COMPARTIDO").order_by("id"))
    rol_de = dict(
        Membership.objects.filter(
            project_id=inc.project_id, user_id__in={c.autor_id for c in filas}
        ).values_list("user_id", "rol")
    )

    def autor(user_id: int) -> str:
        if visor is not None and user_id == visor.pk:
            return presentacion.AUTOR_USTED
        rol = rol_de.get(user_id)
        if rol is None:
            return presentacion.AUTOR_ANTERIOR
        if rol == roles.CLIENTE_OBSERVADOR:
            return presentacion.AUTOR_MANDANTE
        return presentacion.EQUIPO

    return [{"quien": autor(c.autor_id), "ts": c.creado_en, "texto": c.texto} for c in filas]


def lista(project, estado: str | None = None) -> tuple[list[dict], bool]:
    """(filas visibles, ¿hay algo que no se pudo mostrar?). Lo último creado primero, sin mostrar el número."""
    refs = referencia.mapa(project)
    consulta = consultas.compartidas(project)
    if estado:
        consulta = consulta.filter(estado=estado)
    filas, ocultas = [], False
    for inc in consulta.order_by("-numero"):
        ref = refs.get(inc.numero)
        if ref is None:
            ocultas = True
            continue
        try:
            filas.append(campos(contrato.a_contrato(inc), ref))
        except kernel.ProyeccionInvalida:
            ocultas = True
    return filas, ocultas


def buscar(project, ref: str):
    """La incidencia compartida con esa referencia; None si no existe, no está compartida o colisiona."""
    numero = next((n for n, r in referencia.mapa(project).items() if r == ref), None)
    if numero is None:
        return None
    return consultas.compartidas(project).filter(numero=numero).first()


def detalle(inc, ref: str, visor=None) -> dict | None:
    """Campos y comentarios de una incidencia compartida; None si no se puede mostrar con seguridad."""
    try:
        datos = campos(contrato.a_contrato(inc), ref)
    except kernel.ProyeccionInvalida:
        return None
    return {**datos, "comentarios": comentarios(inc, visor)}


def vista_previa(inc, ref: str) -> dict | None:
    """Lo que verá el Mandante si se comparte ahora (o lo que ya ve). No guarda nada."""
    datos = contrato.a_contrato(inc)
    if datos["visibilidad"] != "COMPARTIDA_MANDANTE":
        ahora = timezone.now().astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        datos = kernel.aplicar(datos, "COMPARTIR", "U-0000", "CO", ahora)  # copia, sin guardar
    try:
        visibles = campos(datos, ref)
    except kernel.ProyeccionInvalida:
        return None
    return {**visibles, "comentarios": comentarios(inc)}
