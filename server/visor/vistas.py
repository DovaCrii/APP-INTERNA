"""Pantallas de «Archivos 3D» (encargo 42, T7): la lista por carpetas y la página del visor.

No cambian nada; abrir un archivo deja un evento de auditoría (encargo 47)."""

from __future__ import annotations

import json
from pathlib import Path

from accounts import roles
from accounts.models import Membership
from core import audit, formato, modulos
from django.apps import apps
from django.conf import settings
from django.db.models import Prefetch
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_safe
from portal.acceso import vista_proyecto

from visor import entrega, publicacion, visibilidad
from visor.consultas import TIPOS
from visor.models import (
    NIVELES_MAX,
    ArchivoVisor,
    Carpeta,
    Destinatario,
    MiniaturaPaquete,
    PaqueteVisor,
)
from visor.servicios import proyecto_cerrado

#: Lo genera Vite; ver `scripts/sync_estaticos.py`.
MANIFIESTO_VITE = "manifiesto-vite.json"
#: Ícono del sprite cuando el archivo no tiene miniatura.
ICONOS_TIPO = {"NUBE": "mountain", "IFC": "cube"}


def _tamano(n: int) -> str:
    """Tamaño legible en unidades decimales (1 kB = 1000 B)."""
    for unidad, base in (("GB", 10**9), ("MB", 10**6), ("kB", 10**3)):
        if n >= base:
            return f"{formato.formato_es_cl(n / base, 1)} {unidad}"
    return f"{n} B"


def _arbol(carpetas: list[Carpeta]) -> list[Carpeta]:
    """Las carpetas en orden de árbol, cada una con su `nivel` y su `camino` desde la raíz."""
    hijas: dict[int | None, list[Carpeta]] = {}
    for c in sorted(carpetas, key=lambda c: c.clave):
        hijas.setdefault(c.superior_id, []).append(c)
    orden: list[Carpeta] = []

    def bajar(superior: int | None, camino: list[Carpeta]) -> None:
        for c in hijas.get(superior, []):
            c.camino = [*camino, c]
            c.nivel_arbol = len(c.camino)
            orden.append(c)
            bajar(c.pk, c.camino)

    bajar(None, [])
    return orden


def _membresias(request, project):
    return Membership.objects.filter(user=request.user, project=project)


def _vigentes(project, membresias) -> list[ArchivoVisor]:
    """Archivos con alguna versión que la persona ve, con `vigente`: la mayor de ellas."""
    sin_retirar = (
        visibilidad.visibles(PaqueteVisor.objects.all(), membresias)
        .select_related("autor", "declaracion_sistema")
        .order_by("-version")
    )
    archivos = ArchivoVisor.objects.filter(project=project).prefetch_related(
        Prefetch("paquetes", queryset=sin_retirar, to_attr="activos")
    )
    salida = []
    for a in archivos.order_by("clave"):
        if a.activos:
            a.vigente = a.activos[0]
            salida.append(a)
    return salida


def _barra(project, rol: str) -> dict:
    visibles = modulos.modulos_visibles(rol, project.codigo)
    levantamientos = None
    # SOFOS Viewer no instala Topografía (ADR 0054)
    if apps.is_installed("topografia") and roles.puede(rol, "topo.ver"):
        from topografia import presentacion

        levantamientos = presentacion.levantamientos_por_georreferencia(project)
    return {
        "proyecto": project,
        "rol": rol,
        "rol_etiqueta": modulos.ETIQUETA_ROL.get(rol, rol),
        "modulos": visibles,
        "secciones": [m for m in visibles if m["zona"] == modulos.SECCIONES],
        "seccion": "visor",
        "seccion_es_pagina": True,
        "levantamientos": levantamientos,
    }


def _ruta(project, carpeta: Carpeta) -> str:
    """Código del proyecto y carpetas desde la raíz, para la cabecera del visor."""
    camino: list[str] = []
    while carpeta is not None:
        camino.insert(0, carpeta.nombre)
        carpeta = carpeta.superior
    return " / ".join([project.codigo, *camino])


def _responder(request, project, rol: str, paquete: PaqueteVisor) -> str:
    """Dirección para responder, solo a quien puede hacerlo ahora (D3); "" en otro caso."""
    if (
        not settings.VISOR_EMISIONES
        or not visibilidad.restringe(rol)
        or paquete.estado != PaqueteVisor.PUBLICADO
        or proyecto_cerrado(project)
        or not Destinatario.objects.filter(
            emision__paquete=paquete,
            emision__cerrada_en__isnull=True,
            membresia__user=request.user,
        ).exists()
    ):
        return ""
    return reverse("visor:revision", args=[project.codigo, paquete.archivo_id, paquete.version])


def _entero(texto: str) -> int:
    if not (texto.isascii() and texto.isdigit() and len(texto) <= 12):
        raise Http404
    return int(texto)


@require_safe
@vista_proyecto("visor.ver")
def lista(request, project, rol):
    carpetas = _arbol(list(Carpeta.objects.filter(project=project)))
    archivos = _vigentes(project, _membresias(request, project))
    if visibilidad.restringe(rol):  # sus carpetas y las superiores; las demás no se nombran
        utiles: set[int] = set()
        con_archivos = {a.carpeta_id for a in archivos}
        for c in carpetas:
            if c.pk in con_archivos:
                utiles.update(s.pk for s in c.camino)
        carpetas = [c for c in carpetas if c.pk in utiles]
    pedida = request.GET.get("carpeta")
    if pedida is not None:
        pk = _entero(pedida)
        actual = next((c for c in carpetas if c.pk == pk), None)
        if actual is None:
            raise Http404
    else:  # sin pedir carpeta: la primera que tenga archivos
        con_archivos = {a.carpeta_id for a in archivos}
        actual = next((c for c in carpetas if c.pk in con_archivos), None)
        actual = actual or (carpetas[0] if carpetas else None)
    visibles = [a for a in archivos if actual and a.carpeta_id == actual.pk]
    # una consulta y sin traer las imágenes; un paquete dañado no muestra la suya
    con_miniatura = set(
        MiniaturaPaquete.objects.filter(
            paquete__in=[a.vigente.pk for a in visibles],
            paquete__estado=PaqueteVisor.PUBLICADO,
        ).values_list("paquete_id", flat=True)
    )
    filas = [
        {
            "id": a.pk,
            "nombre": a.nombre,
            "tipo": f"{TIPOS[a.tipo]} {a.vigente.manifiesto['origen']['formato']}",
            "tamano": _tamano(a.vigente.manifiesto["origen"]["tamano_bytes"]),
            "version": a.vigente.version,
            "publicado": formato.fecha_hora_cl(a.vigente.fecha),
            "autor": a.vigente.autor.get_username(),
            "fixture": a.vigente.manifiesto["es_fixture"],
            "danado": a.vigente.estado == PaqueteVisor.DANADO,
            "url": reverse("visor:abrir", args=[project.codigo, a.pk]),
            "icono": ICONOS_TIPO[a.tipo],
            "miniatura": reverse("visor:miniatura", args=[project.codigo, a.vigente.uuid])
            if a.vigente.pk in con_miniatura
            else None,
        }
        for a in visibles
    ]
    contexto = {
        "project": project,
        "carpetas": carpetas,
        "actual": actual,
        "filas": filas,
        "vacio": not archivos,
        "barra": _barra(project, rol),
    }
    return render(request, "visor/lista.html", contexto)


def _recursos() -> dict | None:
    """Código y estilos del visor compilado, como rutas de `static`; None si no está instalado."""
    carpeta = Path(settings.VISOR_DIR)
    try:
        manifiesto = json.loads((carpeta / MANIFIESTO_VITE).read_text(encoding="utf-8"))
        entrada = manifiesto["visor.html"]
        estilos: list[str] = []
        for trozo in [*(manifiesto[k] for k in entrada.get("imports", [])), entrada]:
            estilos += [f"visor/{c}" for c in trozo.get("css", []) if f"visor/{c}" not in estilos]
        archivos = [entrada["file"], *(c.removeprefix("visor/") for c in estilos)]
        if not all((carpeta / a).is_file() for a in archivos):
            return None
    except (OSError, ValueError, KeyError):
        return None
    return {"codigo_js": f"visor/{entrada['file']}", "estilos": estilos}


def _conjunto_de_uno(request, project, rol: str, paquete: PaqueteVisor) -> dict | None:
    """El bloque `visor-conjunto` con solo este archivo; None si no admite compañía."""
    from visor import lecturas_viewer as lecturas  # solo existe en SOFOS Viewer

    if lecturas.motivo_no_combinable(project, paquete) is not None:
        return None
    vigentes = [a.vigente for a in _vigentes(project, _membresias(request, project))]
    if all(p.archivo_id == paquete.archivo_id for p in vigentes):
        return None
    return lecturas.datos_conjunto(
        project, vigentes, [paquete], lambda p: _responder(request, project, rol, p)
    )


@require_safe
@vista_proyecto("visor.ver")
def abrir(request, project, rol, archivo: int):
    padres = "carpeta" + "__superior" * (NIVELES_MAX - 1)
    a = ArchivoVisor.objects.select_related(padres).filter(pk=archivo, project=project).first()
    if a is None:
        raise Http404
    versiones = visibilidad.visibles(a.paquetes.all(), _membresias(request, project))
    ultima = versiones.order_by("-version").values_list("version", flat=True).first()
    pedida = request.GET.get("version")
    if pedida is not None:
        versiones = versiones.filter(version=_entero(pedida))
    paquete = versiones.order_by("-version").first()
    if paquete is None:
        raise Http404
    lista_url = reverse("visor:visor", args=[project.codigo])
    base = reverse("visor:datos", args=[project.codigo, paquete.uuid, publicacion.MANIFIESTO])
    recursos = _recursos()
    # Solo cuenta lo que entrega la página: ni HEAD ni el 503 sin visor instalado.
    if recursos and request.method == "GET":
        audit.registrar(
            "ARCHIVO_3D_ABIERTO",
            "ArchivoVisor",
            a.pk,
            actor=request.user,
            proyecto=project,
            despues={"version": paquete.version},
        )
        if settings.SOFOS_VIEWER:  # sus datos ya no son «sin abrir» en esta sesión
            entrega.marcar_abierto(request, paquete)
    # miniatura: la fija quien publica, en proyecto abierto (R8); la primera se guarda sola (D1)
    miniatura = ""
    if (
        settings.VISOR_EMISIONES
        and roles.puede(rol, "visor.publicar")
        and paquete.estado == PaqueteVisor.PUBLICADO
        and not proyecto_cerrado(project)
    ):
        miniatura = reverse("visor:miniatura", args=[project.codigo, paquete.uuid])
    contexto = {
        "nombre": a.nombre,
        "version": paquete.version,
        "carpeta": a.carpeta.nombre,
        "ruta": _ruta(project, a.carpeta),
        # primer tramo de la ruta superior; vacío en la plataforma, que conserva el suyo
        "raiz": "Proyecto" if settings.VISOR_EMISIONES else "",
        "publicado": formato.fecha_hora_cl(paquete.fecha)[:10],  # solo la fecha
        # del paquete que se abre, no del vigente: se pintan antes de leer el manifiesto
        "tipo": f"{TIPOS[a.tipo]} {paquete.manifiesto['origen']['formato']}",
        "fixture": "true" if paquete.manifiesto["es_fixture"] else "false",
        "ultima": "true" if paquete.version == ultima else "false",
        "usuario": request.user.get_username(),
        # solo en SOFOS Viewer: marca de agua para quien revisa y «Usar como miniatura» para quien publica
        "marca_agua": f"{request.user.get_username()} · {formato.fecha_hora_cl(timezone.now())[:10]}"
        if visibilidad.restringe(rol)
        else "",
        "miniatura": miniatura,
        "miniatura_falta": bool(miniatura)
        and not MiniaturaPaquete.objects.filter(paquete=paquete).exists(),
        "responder": _responder(request, project, rol, paquete),
        "base": base.removesuffix(publicacion.MANIFIESTO),
        "volver": f"{lista_url}?carpeta={a.carpeta_id}#archivo-{a.pk}",
        "ingreso": reverse("portal:ingresar"),
        "recursos": recursos,
    }
    # notas (ADR 0057): solo SOFOS Viewer y una versión disponible
    if settings.SOFOS_VIEWER and paquete.estado == PaqueteVisor.PUBLICADO:
        contexto["notas"] = reverse("visor:notas", args=[project.codigo, a.pk, paquete.version])
    if settings.VISOR_EMISIONES:  # «Agregar» otro archivo al que se está viendo (ADR 0056)
        contexto["conjunto"] = _conjunto_de_uno(request, project, rol, paquete)
        # el sistema del proyecto, solo si esta versión se declaró en él
        from visor import lecturas_viewer as lecturas  # solo existe en SOFOS Viewer

        if project.sistema_nombre and lecturas.declaracion_de(paquete):
            contexto["sistema"] = project.sistema_nombre
    return render(request, "visor/pagina.html", contexto, status=200 if recursos else 503)
