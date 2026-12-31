"""«Cargar proyecto» de SOFOS Viewer (ADR 0055): crear un proyecto, la página de carga de cada uno y sus datos
(nombre y unidad de las nubes).

La página de carga solo lee; los cambios pasan por la API de `visor.vistas_cargas` (desde `carga.js`). El
mismo HTML sirve para refrescar estados: el navegador la vuelve a pedir y toma sus zonas.
"""

from __future__ import annotations

import os
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

from accounts import invitaciones, roles, servicios
from accounts.acceso import SinPermiso
from accounts.models import Membership
from core import formato
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Max
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe
from projects import services
from projects.models import SISTEMA_MAX
from projects.unidades import FUENTE_MAX, UNIDADES
from visor import cargas
from visor import lecturas_viewer as lecturas
from visor.models import ArchivoVisor, Carga, Carpeta, PaqueteVisor
from visor.servicios import MSJ_CERRADO, proyecto_cerrado
from visor.vistas import _arbol, _entero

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
        campos = ("codigo", "nombre", "unidad", "fuente_unidad")
        datos = {c: request.POST.get(c, "").strip() for c in campos}
        try:
            project = services.crear(
                datos["codigo"], datos["nombre"], unidad=datos["unidad"],
                fuente=datos["fuente_unidad"], actor=request.user,
            )  # fmt: skip
        except ValidationError as e:
            errores, estado = _errores(e), 422
        else:
            messages.success(request, f"Proyecto {project.codigo} creado.")
            return redirect("portal:cargar_proyecto", project.codigo)
    contexto = {
        "barra": {"proyecto": None, "seccion": "cargar"},
        "datos": datos,
        "errores": errores,
        "unidades": [(k, v[0]) for k, v in UNIDADES.items()],
        "fuente_max": FUENTE_MAX,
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
                "extension": _extension(p.manifiesto),
                "unidad": lecturas.nombre_unidad(p.manifiesto["origen"]["unidad_lineal"]),
                "icono": lecturas.icono_de(p.archivo.tipo),
                "miniatura": lecturas.url_miniatura(p, con),
                "abrir": lecturas.url_abrir(p),
                "emitir": reverse("visor:emitir", args=[project.codigo, p.archivo_id, p.version]),
            }
        )
    return filas


def rutas_de_carpetas(project) -> dict[int, str]:
    """Ruta «a/b/c» de cada carpeta, en orden de árbol."""
    return {
        c.pk: "/".join(s.nombre for s in c.camino)
        for c in _arbol(list(Carpeta.objects.filter(project=project)))
    }


def _archivos_para_versionar(project) -> list[dict]:
    """Archivos a los que se puede sumar una versión, con la que hoy está vigente (la mayor sin retirar)."""
    rutas = rutas_de_carpetas(project)
    vigentes = dict(
        PaqueteVisor.objects.filter(archivo__project=project)
        .exclude(estado=PaqueteVisor.RETIRADO)
        .values("archivo_id")
        .annotate(mayor=Max("version"))
        .values_list("archivo_id", "mayor")
    )
    return [
        {
            "carpeta": rutas[a.carpeta_id],
            "nombre": a.nombre,
            "tipo": a.tipo,
            "version": vigentes.get(a.pk),
        }
        for a in ArchivoVisor.objects.filter(project=project).order_by("carpeta_id", "clave")
    ]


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
    carpeta_fija = ""
    if "carpeta" in request.GET:  # «Cargar aquí» del proyecto
        carpeta_fija = rutas_de_carpetas(project).get(_entero(request.GET["carpeta"]))
        if carpeta_fija is None:
            raise Http404
    contexto = {
        "barra": {"proyecto": project, "rol": rol, "seccion": "cargar"},
        "project": project,
        "personas": Membership.objects.filter(project=project).count(),
        "administra": administra,
        "por_emitir": _por_emitir(project),
        "cerrado": MSJ_CERRADO if proyecto_cerrado(project) else "",
        "habilitada": settings.CARGA_WEB,
        "unidad": project.unidad[0] if project.unidad else "",
        "carpeta_fija": carpeta_fija,
    }
    if settings.CARGA_WEB:
        lista = (
            Carga.objects.filter(project=project)
            .select_related("autor", "paquete", "paquete__emision")
            .prefetch_related("archivos")
            .order_by("-creada", "-pk")
        )
        archivos = _archivos_para_versionar(project)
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
                "archivos": archivos,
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


# --- datos del proyecto y unidad de las nubes -----------------------------------------------------


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto(invitaciones.PERMISO)
def datos(request, project, rol):
    """El administrador cambia el nombre; el código no cambia. Aquí se ve la unidad de las nubes."""
    nombre, error, estado = project.nombre, "", 200
    cerrado = proyecto_cerrado(project)
    if request.method == "POST":
        nombre = request.POST.get("nombre", "").strip()
        try:
            if cerrado:
                raise ValidationError(MSJ_CERRADO)
            services.renombrar(project, nombre, actor=request.user)
        except ValidationError as e:
            error, estado = " ".join(e.messages), 422
        else:
            messages.success(request, "Nombre guardado.")
            return redirect("portal:datos", project.codigo)
    contexto = {
        "barra": {"proyecto": project, "rol": rol, "seccion": "visor"},
        "project": project,
        "nombre": nombre,
        "error": error,
        "cerrado": MSJ_CERRADO if cerrado else "",
        "unidad": project.unidad[0] if project.unidad else "",
        "general": servicios.es_administrador_general(request.user),
    }
    return render(request, "viewer/datos.html", contexto, status=estado)


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto(invitaciones.PERMISO)
def unidad(request, project, rol):
    """Fijar la unidad (una vez, cualquier administrador) o corregirla (solo el general, sin nubes)."""
    general = servicios.es_administrador_general(request.user)
    cerrado = proyecto_cerrado(project)
    errores, error, estado = {}, "", 200
    enviado = {c: "" for c in ("unidad", "fuente_unidad", "motivo")}
    if request.method == "POST":
        enviado = {c: request.POST.get(c, "").strip() for c in enviado}
        try:
            if cerrado:
                raise ValidationError(MSJ_CERRADO)
            services.fijar_unidad(
                project, enviado["unidad"], enviado["fuente_unidad"], actor=request.user,
                motivo=enviado["motivo"],
            )  # fmt: skip
        except SinPermiso:
            return pagina_403(request)
        except ValidationError as e:
            estado = 422
            if hasattr(e, "error_dict"):
                errores = {k: " ".join(v) for k, v in e.message_dict.items()}
            else:
                error = " ".join(e.messages)
        else:
            messages.success(request, "Unidad guardada.")
            return redirect("portal:datos", project.codigo)
    fijada = project.unidad
    contexto = {
        "barra": {"proyecto": project, "rol": rol, "seccion": "visor"},
        "project": project,
        "unidad": fijada[0] if fijada else "",
        "fuente": project.unidad_nubes_fuente,
        "puede": not cerrado and (general or not fijada),
        "bloqueada": bool(fijada) and services.bloqueo_de_unidad(project),
        "mensaje_bloqueo": services.MSJ_CON_NUBES,
        "cerrado": MSJ_CERRADO if cerrado else "",
        "unidades": [(k, v[0]) for k, v in UNIDADES.items()],
        "fuente_max": FUENTE_MAX,
        "enviado": enviado,
        "errores": errores,
        "error": error,
    }
    return render(request, "viewer/unidad.html", contexto, status=estado)


@never_cache
@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto(invitaciones.PERMISO)
def sistema(request, project, rol):
    """Nombre y fuente del sistema de coordenadas del proyecto (ADR 0056)."""
    cerrado = proyecto_cerrado(project)
    errores, error, estado = {}, "", 200
    enviado = {"nombre": project.sistema_nombre, "fuente": project.sistema_fuente, "motivo": ""}
    if request.method == "POST":
        enviado = {c: request.POST.get(c, "").strip() for c in enviado}
        try:
            if cerrado:
                raise ValidationError(MSJ_CERRADO)
            services.fijar_sistema(
                project,
                enviado["nombre"],
                enviado["fuente"],
                actor=request.user,
                motivo=enviado["motivo"],
            )
        except ValidationError as e:
            estado = 422
            if hasattr(e, "error_dict"):
                errores = {k: " ".join(v) for k, v in e.message_dict.items()}
            else:
                error = " ".join(e.messages)
        else:
            messages.success(request, "Sistema guardado.")
            return redirect("portal:datos", project.codigo)
    contexto = {
        "barra": {"proyecto": project, "rol": rol, "seccion": "visor"},
        "project": project,
        "fijado": bool(project.sistema_nombre),
        "bloqueado": bool(project.sistema_nombre) and services.bloqueo_de_sistema(project),
        "mensaje_bloqueo": services.MSJ_CON_DECLARADOS,
        "cerrado": MSJ_CERRADO if cerrado else "",
        "nombre_max": SISTEMA_MAX,
        "fuente_max": FUENTE_MAX,
        "enviado": enviado,
        "errores": errores,
        "error": error,
    }
    return render(request, "viewer/sistema.html", contexto, status=estado)
