"""«Cargar proyecto» de SOFOS Viewer (ADR 0055): crear un proyecto y la página de carga de cada uno.

La página del proyecto solo lee; los cambios pasan por la API de `visor.vistas_cargas` (desde `carga.js`). El
mismo HTML sirve para refrescar estados: el navegador la vuelve a pedir y toma sus zonas.
"""

from __future__ import annotations

import os
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

from accounts import invitaciones, roles, servicios
from accounts.models import Membership
from core import formato
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe
from projects import services
from visor import cargas
from visor import lecturas_viewer as lecturas
from visor.models import ArchivoVisor, Carga, Carpeta, PaqueteVisor
from visor.servicios import MSJ_CERRADO, proyecto_cerrado
from visor.vistas import _arbol

from portal import consultas
from portal.acceso import con_sesion, pagina_403, vista_proyecto

MSJ_CODIGO_REPETIDO = "Ya existe un proyecto con ese código."
MSJ_CODIGO_WINDOWS = "Ese código no sirve como nombre de carpeta en Windows. Use otro."
MSJ_CODIGO = "Use mayúsculas, números, punto o guion (hasta 32), partiendo con letra o número."

#: estados en que la carga avanza sin que nadie haga nada: la página los consulta
ACTIVOS = (Carga.EN_COLA, Carga.CONVIRTIENDO, Carga.PUBLICANDO)
ETIQUETA_CARGA = {
    Carga.EN_COLA: "En cola",
    Carga.CONVIRTIENDO: "Convirtiendo",
    Carga.PUBLICANDO: "Publicando",
    Carga.FALLO: "Falló",
    Carga.CANCELADA: "Cancelada",
    Carga.VENCIDA: "Vencida",
}
HISTORIAL_MAX = 20  # cargas terminadas que se listan bajo «Cargas anteriores»
CONEXION_AVISO_H = 48  # FIXTURE de interfaz: la tarea de copia corre cada noche
ETAPAS = {
    "MIDIENDO": "Midiendo",
    "AJUSTANDO": "Ajustando",
    "CREANDO_OCTREE": "Creando octree",
    "COMPROBANDO": "Comprobando",
}


def _errores(e: ValidationError) -> dict[str, str]:
    errores = {}
    for campo, lista in e.error_dict.items():
        if campo == "codigo":
            motivo = {x.code for x in lista}
            errores[campo] = (
                MSJ_CODIGO_REPETIDO
                if "unique" in motivo
                else MSJ_CODIGO_WINDOWS
                if "windows" in motivo
                else MSJ_CODIGO
            )
        else:
            errores[campo] = " ".join(m for x in lista for m in x.messages)
    return errores


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@con_sesion
def cargar(request):
    if not servicios.cuenta_aprobada(request.user):
        return pagina_403(request)
    datos, errores, estado = {}, {}, 200
    if request.method == "POST":
        datos = {c: request.POST.get(c, "").strip() for c in ("codigo", "nombre")}
        try:
            project = services.crear(datos["codigo"], datos["nombre"], actor=request.user)
        except ValidationError as e:
            errores, estado = _errores(e), 422
        else:
            messages.success(request, f"Proyecto {project.codigo} creado.")
            return redirect("portal:cargar_proyecto", project.codigo)
    contexto = {
        "barra": {"proyecto": None, "seccion": "cargar"},
        "datos": datos,
        "errores": errores,
        "proyectos": [
            p
            for p in consultas.proyectos_de(request.user)
            if roles.puede(p["rol"], "visor.publicar")
        ],
    }
    return render(request, "viewer/cargar.html", contexto, status=estado)


def _gb(valor: int) -> str:
    return formato.formato_es_cl(valor / cargas.GB, 1)


def _extension(manifiesto: dict) -> str:
    """Medidas de la caja en metros: un error de unidad no se detecta solo y aquí se ve."""
    caja = manifiesto["caja_local_m"]
    return " × ".join(
        formato.formato_es_cl(b - a, 2) for a, b in zip(caja["min"], caja["max"], strict=True)
    )


def _fila_carga(carga: Carga, usuario, administra: bool) -> dict:
    archivos = list(carga.archivos.all())
    total = sum(a.tamano for a in archivos)
    recibido = sum(a.recibido for a in archivos)
    paquete = carga.paquete
    version = lecturas.estado_de(paquete) if paquete else ""
    if carga.estado == Carga.SUBIENDO:  # «Subiendo» lo escribe `carga.js` solo mientras sube
        texto = f"Subida incompleta: {recibido * 100 // total} %"
    else:
        texto = ETIQUETA_CARGA.get(carga.estado, "")
        if carga.estado == Carga.CONVIRTIENDO and carga.etapa in ETAPAS:
            texto = f"{texto}: {ETAPAS[carga.etapa]}"
    original = ""
    if carga.estado == Carga.PUBLICADA:
        if carga.tipo == Carga.OCTREE:
            original = "Original: en la oficina, no subido"
        elif carga.original_estado == Carga.EN_OFICINA:
            original = (
                f"Original guardado en la oficina el {lecturas.fecha(carga.original_borrado_en)}"
            )
        else:
            original = {
                Carga.EN_SERVIDOR: "Original en el servidor, pendiente de copia",
                Carga.CONFIRMADO: "Copia comprobada, liberando espacio",
                Carga.ATENCION: "No se pudo copiar el original. Avise al administrador",
            }.get(carga.original_estado, "")
    limite = cargas.vence(carga)
    return {
        "id": str(carga.uuid),
        "nombre": carga.nombre,
        "tipo": carga.tipo,
        "tipo_texto": dict(Carga.TIPOS)[carga.tipo],
        "carpeta": carga.carpeta,
        "autor": lecturas.nombre_de(carga.autor),
        "fecha": lecturas.fecha(carga.creada),
        "estado": carga.estado,
        "version": version,
        "version_numero": paquete.version if paquete else None,
        "texto": texto,
        "firma": "|".join((carga.estado, carga.etapa, carga.original_estado, version)),
        "activo": carga.estado in ACTIVOS,
        "total": total,
        "recibido": recibido,
        "motivo": carga.motivo,
        "vence": lecturas.fecha(limite) if limite else "",
        "original": original,
        "aviso_original": carga.original_estado == Carga.ATENCION,
        "extension": _extension(paquete.manifiesto) if paquete else "",
        "autor_es_usted": cargas.es_autor(usuario, carga),
        "puede_quitar": administra or cargas.es_autor(usuario, carga),
        "reintentable": carga.fallos_huella < cargas.HUELLA_MAX
        and (carga.tipo != Carga.NUBE or settings.CONVERSION_NUBES),
    }


def _por_emitir(project) -> list[dict]:
    """La misma regla de Inicio: la versión más alta sin retirar de cada archivo, si no se emitió."""
    filas, vistos = [], set()
    paquetes = list(
        lecturas.paquetes_de(
            PaqueteVisor.objects.filter(archivo__project=project).exclude(
                estado=PaqueteVisor.RETIRADO
            )
        )
    )
    con = lecturas.con_miniatura(paquetes)
    for p in paquetes:  # de la mayor versión a la menor
        if p.archivo_id in vistos:
            continue
        vistos.add(p.archivo_id)
        if lecturas.estado_de(p) != lecturas.EMITIR:
            continue
        filas.append(
            {
                "nombre": p.archivo.nombre,
                "version": p.version,
                "fecha": lecturas.fecha(p.fecha),
                "autor": lecturas.nombre_de(p.autor),
                "icono": lecturas.icono_de(p.archivo.tipo),
                "miniatura": lecturas.url_miniatura(p, con),
                "abrir": lecturas.url_abrir(p),
                "emitir": reverse("visor:emitir", args=[project.codigo, p.archivo_id, p.version]),
            }
        )
    return filas


def _carpetas_y_archivos(project) -> tuple[list[str], list[dict]]:
    """Rutas de las carpetas existentes y archivos a los que se puede sumar una versión."""
    rutas = {}
    for c in _arbol(list(Carpeta.objects.filter(project=project))):
        rutas[c.pk] = "/".join(s.nombre for s in c.camino)
    archivos = [
        {
            "carpeta": rutas[a.carpeta_id],
            "nombre": a.nombre,
            "tipo": a.tipo,
        }
        for a in ArchivoVisor.objects.filter(project=project).order_by("carpeta_id", "clave")
    ]
    return list(rutas.values()), archivos


def _ultima_conexion() -> datetime | None:
    """La fecha de `copia/conexion/ultima` (la toca la tarea de copia). No se abre el archivo."""
    try:
        info = os.lstat(Path(settings.CARGAS_DIR) / "copia" / "conexion" / "ultima")
    except OSError:
        return None
    if not stat.S_ISREG(info.st_mode):
        return None
    momento = datetime.fromtimestamp(info.st_mtime, UTC)
    return momento if momento <= timezone.now() else None  # una fecha futura no se muestra


def _originales_en_espera() -> dict:
    """Solo para el administrador general: originales que aún ocupan el servidor, en todos los proyectos."""
    espera = Carga.objects.filter(
        original_estado__in=(Carga.EN_SERVIDOR, Carga.CONFIRMADO, Carga.ATENCION)
    )
    antiguo = espera.order_by("creada").first()
    conexion = _ultima_conexion()
    limite = timezone.now() - timedelta(hours=CONEXION_AVISO_H)
    return {
        "cuantos": espera.count(),
        "antiguo": lecturas.fecha(antiguo.creada) if antiguo else "",
        "conexion": f"Última conexión de la tarea de copia: {formato.fecha_hora_cl(conexion)}"
        if conexion
        else "La tarea de copia todavía no se ha conectado",
        # sin conexión nunca, el plazo se cuenta desde el original que más lleva esperando
        "conexion_vieja": antiguo is not None and (conexion or antiguo.creada) < limite,
    }


@never_cache
@require_safe
@vista_proyecto("visor.publicar")
def proyecto(request, project, rol):
    if not servicios.cuenta_aprobada(request.user):
        return pagina_403(request)
    administra = roles.puede(rol, invitaciones.PERMISO)
    contexto = {
        "barra": {"proyecto": project, "rol": rol, "seccion": "cargar"},
        "project": project,
        "personas": Membership.objects.filter(project=project).count(),
        "administra": administra,
        "por_emitir": _por_emitir(project),
        "cerrado": MSJ_CERRADO if proyecto_cerrado(project) else "",
        "habilitada": settings.CARGA_WEB,
    }
    if settings.CARGA_WEB:
        lista = (
            Carga.objects.filter(project=project)
            .select_related("autor", "paquete", "paquete__emision")
            .prefetch_related("archivos")
            .order_by("-creada", "-pk")
        )
        carpetas, archivos = _carpetas_y_archivos(project)
        visibles, anteriores = [], []
        for fila in (_fila_carga(c, request.user, administra) for c in lista):
            vigente = fila["estado"] in (Carga.SUBIENDO, *ACTIVOS, Carga.FALLO) or (
                fila["version"] == lecturas.EMITIR
            )
            (visibles if vigente else anteriores).append(fila)
        uso = cargas.uso_proyecto(project)
        disponible = cargas.disponible_bytes()
        resto = max(settings.CARGA_CUOTA_PROYECTO_GB * cargas.GB - uso, 0)
        contexto.update(
            {
                "cargas": visibles,
                "anteriores": anteriores[:HISTORIAL_MAX],
                "carpetas": carpetas,
                "archivos": archivos,
                "unidades": [(k, v[0]) for k, v in cargas.UNIDADES.items()],
                "fuente_max": cargas.FUENTE_MAX,
                "nubes": settings.CONVERSION_NUBES,
                "maximo_gb": settings.CARGA_MAX_GB,
                "puede": _gb(min(disponible, resto)),
                "disponible": _gb(disponible),
                "usado": _gb(uso),
                "cuota": settings.CARGA_CUOTA_PROYECTO_GB,
                "general": _originales_en_espera()
                if servicios.es_administrador_general(request.user)
                else None,
            }
        )
    return render(request, "viewer/cargar_proyecto.html", contexto)
