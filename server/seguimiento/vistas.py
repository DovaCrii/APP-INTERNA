"""Pantallas de Seguimiento (encargo 30). Solo roles internos; las reglas viven en los servicios y el kernel."""

from __future__ import annotations

import re
from urllib.parse import urlencode

from accounts import roles
from accounts.models import User
from core import modulos
from design.models import Line
from django.shortcuts import render
from django.urls import NoReverseMatch, reverse
from django.views.decorators.http import require_safe
from jej_kernel import bandeja as kbandeja
from jej_kernel import seguimiento as kernel
from portal.acceso import vista_proyecto
from topografia.presentacion import en_linea

from seguimiento import consultas, presentacion, servicios

#: filas por página de la lista de incidencias (valor de interfaz, no de ingeniería)
FILAS_POR_PAGINA = 50
_PERSONA = re.compile(r"U-\d{1,12}")


def _opera(rol: str) -> bool:
    return roles.perfil_kernel(rol) in kernel.OPERAN


def _ve_avance(rol: str) -> bool:
    return roles.puede(rol, "seguimiento.ver_avance")


#: pestañas de la sección, en orden: (clave, etiqueta, ruta, quién la abre)
PESTANAS = (
    ("avance", "Avance", "seg:avance", _ve_avance),
    ("incidencias", "Incidencias", "seg:incidencias", lambda rol: True),
    ("bandeja", "Bandeja", "seg:bandeja", _opera),
    ("actividad", "Actividad", "seg:actividad", _ve_avance),
)


def nombre_persona(usuario) -> str:
    return usuario.get_full_name() or usuario.get_username()


def _url(ruta: str, codigo: str) -> str | None:
    try:
        return reverse(ruta, kwargs={"codigo": codigo})
    except NoReverseMatch:
        return None


def contexto_base(project, rol: str, pestana: str) -> dict:
    """Barra lateral y pestañas comunes a las pantallas de la sección."""
    visibles = modulos.modulos_visibles(rol, project.codigo)
    pestanas = [
        {"clave": clave, "etiqueta": etiqueta, "url": url, "actual": clave == pestana}
        for clave, etiqueta, ruta, permite in PESTANAS
        if permite(rol) and (url := _url(ruta, project.codigo))
    ]
    return {
        "project": project,
        "pestana": pestana,
        "pestana_etiqueta": next(e for c, e, *_ in PESTANAS if c == pestana),
        "pestanas": pestanas,
        "fixture": en_linea("fixture", "FIXTURE"),
        "barra": {
            "proyecto": project,
            "rol": rol,
            "rol_etiqueta": modulos.ETIQUETA_ROL.get(rol, rol),
            "modulos": visibles,
            "secciones": [m for m in visibles if m["zona"] == modulos.SECCIONES],
            "seccion": "seguimiento",
            "seccion_es_pagina": pestana == "incidencias",
            "levantamientos": None,
        },
    }


def vence_texto(inc, hoy) -> str:
    """Pendientes: «Vencida hace…»; cerradas y descartadas: solo la fecha."""
    if inc.estado in kbandeja.PENDIENTES:
        return kbandeja.texto_vencimiento(inc.vence, hoy)
    return inc.vence.strftime("%d-%m-%Y") if inc.vence else "Sin fecha"


def fila(inc, hoy) -> dict:
    return {
        "inc": inc,
        "codigo": inc.codigo,
        "tipo": presentacion.TIPOS[inc.tipo],
        "prioridad": presentacion.PRIORIDADES[inc.prioridad],
        "estado": presentacion.estado(inc.estado),
        "responsable": nombre_persona(inc.responsable),
        "vence": vence_texto(inc, hoy),
    }


def lista_incidencias(request, project, rol: str) -> dict:
    """Lista filtrada y paginada: el número de consultas no depende de las filas."""
    perfil = roles.perfil_kernel(rol)
    visibles = consultas.incidencias_visibles(project, perfil)
    lineas = list(
        Line.objects.filter(project=project).order_by("codigo").values_list("codigo", flat=True)
    )
    personas = [
        (f"U-{u.pk:04d}", nombre_persona(u))
        for u in User.objects.filter(pk__in=visibles.values("responsable_id")).order_by("username")
    ]
    opciones = {
        "estado": [(e, presentacion.ESTADOS[e][2]) for e in kernel.ESTADOS],
        "responsable": personas,
        "prioridad": list(presentacion.PRIORIDADES.items()),
        "tipo": list(presentacion.TIPOS.items()),
        "linea": [(c, c) for c in lineas],
    }
    filtros, invalido = {}, False
    for campo, validas in opciones.items():
        valor = request.GET.get(campo, "")
        if not valor:
            continue
        if valor in dict(validas) or (campo == "responsable" and _PERSONA.fullmatch(valor)):
            filtros[campo] = valor
        else:
            invalido = True
    texto = request.GET.get("q", "").strip()
    if texto:
        filtros["q"] = texto[:200]
    if invalido:
        filtros = {}  # un filtro inválido muestra todo (y lo dice), nunca una lista a medias
    total = visibles.count()
    filtrado = consultas.filtrar(visibles, **filtros)
    n = filtrado.count() if filtros else total
    paginas = max(1, -(-n // FILAS_POR_PAGINA))
    pedida = request.GET.get("pagina", "1")
    pagina = min(int(pedida), paginas) if pedida.isdigit() and len(pedida) < 9 else 1
    pagina = max(pagina, 1)
    desde = (pagina - 1) * FILAS_POR_PAGINA
    hoy = servicios.hoy_santiago()
    filas = [
        fila(i, hoy)
        for i in filtrado.select_related("responsable").order_by("numero")[
            desde : desde + FILAS_POR_PAGINA
        ]
    ]
    consulta = urlencode(filtros)
    return {
        "filas": filas,
        "filtros": filtros,
        "opciones": opciones,
        "filtro_invalido": invalido,
        "n": n,
        "total": total,
        "pagina": pagina,
        "paginas": paginas,
        "consulta": consulta,
        "consulta_pagina": urlencode({**filtros, "pagina": pagina}) if pagina > 1 else consulta,
        "consulta_previa": urlencode({**filtros, "pagina": pagina - 1}) if pagina > 1 else None,
        "consulta_siguiente": urlencode({**filtros, "pagina": pagina + 1})
        if pagina < paginas
        else None,
        "hay_fixture": any(f["inc"].es_fixture for f in filas),
    }


@require_safe
@vista_proyecto(solo_internos=True)
def incidencias(request, project, rol):
    contexto = contexto_base(project, rol, "incidencias")
    contexto.update(lista_incidencias(request, project, rol))
    return render(request, "seguimiento/incidencias.html", contexto)
