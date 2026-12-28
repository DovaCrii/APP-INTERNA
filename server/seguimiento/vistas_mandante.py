"""Pantallas del Mandante: incidencias compartidas (encargo 33; ADR 0040 y 0042, enmiendas 2026-12-24).

Las plantillas no reutilizan las internas y solo reciben los diccionarios de `seguimiento.mandante` (lista blanca).
Sin clave, referencia ajena, no compartida o repetida: la misma página 404.
"""

from __future__ import annotations

from urllib.parse import urlencode

from accounts.acceso import SinPermiso
from core import modulos
from core.entradas import MSJ_NULO, sin_caracteres_no_permitidos, tiene_caracter_no_permitido
from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods, require_safe
from jej_kernel import seguimiento as kernel
from portal.acceso import vista_proyecto
from topografia.presentacion import en_linea

from seguimiento import mandante, presentacion, referencia, servicios

#: filas por página (valor de interfaz, no de ingeniería)
FILAS_POR_PAGINA = 50


def _exigir_vista() -> None:
    if not referencia.disponible():
        raise Http404


def _contexto_base(project, rol: str, es_lista: bool) -> dict:
    visibles = modulos.modulos_visibles(rol, project.codigo)
    return {
        "project": project,
        "fixture": en_linea("fixture", "FIXTURE"),
        "barra": {
            "proyecto": project,
            "rol": rol,
            "rol_etiqueta": modulos.ETIQUETA_ROL.get(rol, rol),
            "modulos": visibles,
            "secciones": [m for m in visibles if m["zona"] == modulos.SECCIONES],
            "seccion": "compartidas",
            "seccion_es_pagina": es_lista,
            "levantamientos": None,
        },
    }


@require_safe
@vista_proyecto(solo_mandante=True)
def compartidas(request, project, rol):
    _exigir_vista()
    todas, ocultas = mandante.lista(project)
    estado = request.GET.get("estado", "")
    invalido = bool(estado) and estado not in kernel.ESTADOS
    if invalido:
        estado = ""
    filas = [f for f in todas if f["estado"] == presentacion.estado(estado)] if estado else todas
    paginas = max(1, -(-len(filas) // FILAS_POR_PAGINA))
    pedida = request.GET.get("pagina", "1")
    pagina = min(int(pedida), paginas) if pedida.isdecimal() and len(pedida) < 9 else 1
    pagina = max(pagina, 1)
    desde = (pagina - 1) * FILAS_POR_PAGINA
    filtro = {"estado": estado} if estado else {}
    contexto = _contexto_base(project, rol, es_lista=True)
    contexto.update(
        {
            "filas": filas[desde : desde + FILAS_POR_PAGINA],
            "n": len(filas),
            "total": len(todas),
            "ocultas": ocultas,
            "estado": estado,
            "estados": [(e, presentacion.ESTADOS[e][2]) for e in kernel.ESTADOS],
            "filtro_invalido": invalido,
            "pagina": pagina,
            "paginas": paginas,
            "consulta_previa": urlencode({**filtro, "pagina": pagina - 1}) if pagina > 1 else None,
            "consulta_siguiente": urlencode({**filtro, "pagina": pagina + 1})
            if pagina < paginas
            else None,
        }
    )
    return render(request, "seguimiento/compartidas.html", contexto)


def _comentar(request, inc) -> str:
    """Guarda el comentario; devuelve el mensaje de error (vacío si quedó). Solo se lee `texto`."""
    texto = request.POST.get("texto", "")
    if tiene_caracter_no_permitido(texto):
        return MSJ_NULO
    texto = texto.replace("\r\n", "\n").strip()
    if not texto:
        return presentacion.MSJ_COMENTARIO_VACIO
    if len(texto) > presentacion.LARGO_COMENTARIO:
        return presentacion.MSJ_COMENTARIO_LARGO
    try:
        servicios.comentar(inc, request.user, texto)
    except SinPermiso:  # dejó de estar compartida entretanto
        raise Http404 from None
    return ""


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto(solo_mandante=True)
def compartida(request, project, rol, ref: str):
    _exigir_vista()
    inc = mandante.buscar(project, ref)
    if inc is None:
        raise Http404
    datos = mandante.detalle(inc, ref, request.user)
    if datos is None:
        raise Http404
    error, estado = "", 200
    if request.method == "POST":
        error = _comentar(request, inc)
        if not error:
            messages.success(request, presentacion.MSJ_COMENTARIO_ENVIADO)
            return redirect("seg:compartida", codigo=project.codigo, ref=ref)
        estado = 422
    contexto = _contexto_base(project, rol, es_lista=False)
    contexto.update(
        {
            "d": datos,
            "error": error,
            "texto": sin_caracteres_no_permitidos(request.POST.get("texto", "")),
        }
    )
    return render(request, "seguimiento/compartida.html", contexto, status=estado)
