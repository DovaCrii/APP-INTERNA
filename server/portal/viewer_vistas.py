"""Inicio, raíz de proyecto y «Accesos» de SOFOS Viewer (ADR 0054). No importa módulos de la plataforma."""

from __future__ import annotations

from accounts import invitaciones, roles, servicios
from accounts.models import Membership, User
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_safe
from visor import lecturas_viewer as lecturas
from visor import vistas_viewer

from portal import consultas
from portal.acceso import con_sesion, vista_proyecto
from portal.templatetags.viewer import rol_viewer

#: Valor del formulario que significa «Sin acceso».
SIN_ACCESO = "SIN"


def _solo_publica(proyectos) -> bool:
    """¿En todos los proyectos cuyos archivos ve, además publica?"""
    ven = [p["rol"] for p in proyectos if roles.puede(p["rol"], "visor.ver")]
    return bool(ven) and all(roles.puede(r, "visor.publicar") for r in ven)


@require_safe
@con_sesion
def inicio(request):
    proyectos = consultas.proyectos_de(request.user)
    listas = lecturas.inicio(request.user)
    # las cargas con problema se cuentan con el criterio del centro del proyecto
    cargas_atencion = [
        {**p, "cuantas": n}
        for p in proyectos
        if roles.puede(p["rol"], "visor.publicar")
        and (n := vistas_viewer.cargas_con_problema(p["pk"]))
    ]
    # el primero que exista es el destacado y no se repite abajo
    tipo = next((t for t in ("revisar", "emitir", "revision") if listas[t]), "")
    destacado = listas[tipo][0] if tipo else None
    resto = {
        t: listas[t][1:] if t == tipo else listas[t] for t in ("revisar", "emitir", "revision")
    }
    if tipo != "revisar":
        resto["revisar"] = []
    contexto = {
        "barra": {"proyecto": None, "seccion": "inicio"},
        "sin_nav": True,
        "proyectos": [{**p, "ve": roles.puede(p["rol"], "visor.ver")} for p in proyectos],
        "tipo": tipo,
        "d": destacado,
        "cuantos": len(listas[tipo]) if tipo else 0,
        "resto": resto,
        "atencion": listas["atencion"],
        "cargas_atencion": cargas_atencion,
        "total_atencion": len(listas["atencion"]) + sum(p["cuantas"] for p in cargas_atencion),
        "no_disponibles": listas["no_disponibles"],
        "solo_publica": _solo_publica(proyectos),
        "respondidas": listas["respondidas"],
        "puede_cargar": servicios.cuenta_aprobada(request.user),
    }
    return render(request, "viewer/inicio.html", contexto)


@require_safe
@vista_proyecto("visor.ver")
def resumen(request, project, rol):
    """El viewer no tiene Resumen: la raíz del proyecto lleva a sus archivos."""
    return redirect("visor:visor", codigo=project.codigo)


def _filas_de_acceso(actor, persona, marcados: dict, fallido) -> list[dict]:
    """Un proyecto por fila: los que `actor` administra. `marcados`: lo que venía en el envío rechazado."""
    administra = [
        m
        for m in Membership.objects.filter(user=actor)
        .select_related("project")
        .order_by("project__codigo")
        if roles.puede(m.rol, invitaciones.PERMISO)
    ]
    actuales = dict(
        Membership.objects.filter(user=persona).values_list("project_id", "rol"),
    )
    ofrecidos = invitaciones.roles_ofrecidos()
    filas = []
    for m in administra:
        rol = actuales.get(m.project_id)
        etiqueta = rol_viewer(rol) if rol else "Sin acceso"
        if rol is not None and rol not in ofrecidos:
            fijo = "Se administra por comando"
        elif m.project.estado != "ACTIVO":
            fijo = f"{etiqueta} · proyecto cerrado, solo lectura"
        else:
            fijo = ""
        actual = rol or SIN_ACCESO
        elegido = marcados.get(m.project_id, actual)
        filas.append(
            {
                "project": m.project,
                "fijo": fijo,
                "actual": actual,
                "elegido": elegido,
                "cambiado": elegido != actual,
                "marcada": m.project_id == fallido,
                "opciones": [(SIN_ACCESO, "Sin acceso")]
                + [(r, rol_viewer(r)) for r in ("COORDINADOR", "REVISOR") if r in ofrecidos],
            }
        )
    return filas


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto(invitaciones.PERMISO)
def accesos(request, project, rol, mid: int):
    """Accesos de una persona de este proyecto a los proyectos que administra quien mira."""
    m = (
        Membership.objects.select_related("user")
        .filter(project=project, pk=mid, user__tipo=User.INTERNO)
        .exclude(rol=roles.ADMIN)
        .first()
    )
    if m is None:
        raise Http404
    persona, marcados, fallido, error, estado = m.user, {}, None, "", 200
    if request.method == "POST":
        editables = {
            f["project"].pk: f
            for f in _filas_de_acceso(request.user, persona, {}, None)
            if not f["fijo"]
        }
        cambios = []
        try:
            for nombre, valor in request.POST.items():
                if nombre == "csrfmiddlewaretoken":
                    continue
                pk = nombre.removeprefix("p_")
                fila = editables.get(int(pk)) if pk.isascii() and pk.isdigit() else None
                if fila is None or valor not in dict(fila["opciones"]):
                    raise ValidationError("Ese acceso no se puede cambiar desde aquí.")
                marcados[fila["project"].pk] = valor
                if valor != fila["actual"]:
                    cambios.append((fila["project"], None if valor == SIN_ACCESO else valor))
            if cambios:
                invitaciones.aplicar_accesos(request.user, persona, cambios)
        except ValidationError as e:
            error, estado = " ".join(e.messages), 422
            fallido = getattr(e, "proyecto", None)
        else:
            messages.success(request, "Cambios guardados." if cambios else "Sin cambios.")
            if Membership.objects.filter(project=project, pk=mid).exists():
                return redirect("portal:personas_accesos", codigo=project.codigo, mid=mid)
            return redirect("portal:personas", codigo=project.codigo)
    filas = _filas_de_acceso(request.user, persona, marcados, fallido)
    contexto = {
        "barra": {"proyecto": project, "rol": rol, "seccion": "personas"},
        "project": project,
        "m": m,
        "nombre": persona.get_full_name() or persona.username,
        "filas": filas,
        "cambios": sum(1 for f in filas if f["cambiado"]),
        "error": error,
    }
    return render(request, "viewer/accesos.html", contexto, status=estado)
