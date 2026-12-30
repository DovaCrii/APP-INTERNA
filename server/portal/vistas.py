"""Pantallas de Inicio y Resumen (encargo 31). El ingreso está en `portal.ingreso`."""

from __future__ import annotations

from accounts import roles
from core import modulos
from django.shortcuts import render
from django.views.decorators.http import require_safe
from seguimiento import mandante
from topografia import presentacion

from portal import consultas
from portal.acceso import con_sesion, vista_proyecto
from portal.ingreso import barra_de_plataforma


@require_safe
@con_sesion
def inicio(request):
    proyectos = consultas.proyectos_de(request.user)
    ids = consultas.con_topografia(proyectos)
    recientes = consultas.levantamientos_recientes(ids)
    ids_visor = consultas.con_visor(proyectos)
    contexto = {
        "barra": barra_de_plataforma("inicio"),
        "proyectos": proyectos,
        "ve_topografia": bool(ids),
        "recientes": recientes,
        "ultimo": consultas.ultimo(recientes),
        "ve_visor": bool(ids_visor),
        "archivos": consultas.archivos_recientes(ids_visor),
        "fixture": presentacion.en_linea("fixture", "FIXTURE"),
    }
    return render(request, "portal/inicio.html", contexto)


@require_safe
@vista_proyecto()
def resumen(request, project, rol):
    visibles = modulos.modulos_visibles(rol, project.codigo)
    secciones = [m for m in visibles if m["zona"] == modulos.SECCIONES]
    interno = roles.puede(rol, "topo.ver")
    compartidas, ocultas = 0, False
    if rol == roles.CLIENTE_OBSERVADOR:
        filas, ocultas = mandante.lista(project)
        compartidas = len(filas)
    contexto = {
        "compartidas": compartidas,
        "ocultas": ocultas,
        "project": project,
        "estado": consultas.ETIQUETA_ESTADO_PROYECTO.get(project.estado, project.estado),
        "rol_etiqueta": modulos.ETIQUETA_ROL.get(rol, rol),
        "mandante": rol == roles.CLIENTE_OBSERVADOR,
        "secciones": [m for m in secciones if m["clave"] != "resumen"],
        "recientes": consultas.levantamientos_recientes([project.pk]) if interno else [],
        "fixture": presentacion.en_linea("fixture", "FIXTURE"),
        "barra": {
            "proyecto": project,
            "rol": rol,
            "rol_etiqueta": modulos.ETIQUETA_ROL.get(rol, rol),
            "modulos": visibles,
            "secciones": secciones,
            "seccion": "resumen",
            "seccion_es_pagina": True,  # la sección es la página misma: `aria-current`, no solo «ramo»
            "levantamientos": presentacion.levantamientos_por_georreferencia(project)
            if interno
            else None,
        },
    }
    return render(request, "portal/resumen.html", contexto)
