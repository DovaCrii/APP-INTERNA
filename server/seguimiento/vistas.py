"""Pantallas de Seguimiento (encargo 30). Solo roles internos; las reglas viven en los servicios y el kernel."""

from __future__ import annotations

import datetime as dt
import re
from urllib.parse import urlencode

from accounts import roles
from accounts.acceso import SinPermiso
from accounts.models import Membership, User
from core import modulos
from design.models import DesignVersion, Line
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import NoReverseMatch, reverse
from django.views.decorators.http import require_http_methods, require_safe
from jej_kernel import bandeja as kbandeja
from jej_kernel import seguimiento as kernel
from portal.acceso import pagina_403, vista_proyecto
from topografia.presentacion import en_linea

from seguimiento import consultas, contrato, presentacion, servicios
from seguimiento.models import Incidencia

#: filas por página de la lista de incidencias (valor de interfaz, no de ingeniería)
FILAS_POR_PAGINA = 50
_PERSONA = re.compile(r"U-\d{1,12}")
#: acciones que ofrece la pantalla (compartir queda fuera de este encargo)
ACCIONES_PANTALLA = (
    "INICIAR",
    "RESOLVER",
    "VERIFICAR_CERRAR",
    "RECHAZAR_RESOLUCION",
    "DESCARTAR",
    "REABRIR",
    "REASIGNAR",
)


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
    contexto["puede_crear"] = _opera(rol)
    return render(request, "seguimiento/incidencias.html", contexto)


def responsables(project) -> list[tuple[str, str]]:
    """Miembros que operan incidencias: (id `U-nnnn`, nombre)."""
    ms = (
        Membership.objects.filter(project=project).select_related("user").order_by("user__username")
    )
    return [(f"U-{m.user_id:04d}", nombre_persona(m.user)) for m in ms if _opera(m.rol)]


class Rechazo(Exception):
    def __init__(self, estado: int, mensaje: str):
        super().__init__(mensaje)
        self.estado = estado
        self.mensaje = mensaje


def _relaciones(inc, user) -> frozenset:
    return kernel.relaciones_de(contrato.a_contrato(inc), f"U-{user.pk:04d}")


def _conflicto(pk: int) -> Rechazo:
    inc = Incidencia.objects.get(pk=pk)
    ultimo = inc.historial.select_related("actor").order_by("-id").first()
    return Rechazo(409, presentacion.conflicto(inc.estado, nombre_persona(ultimo.actor)))


def _fecha(valor: str) -> str | None:
    if not valor:
        return None
    try:
        return dt.date.fromisoformat(valor).isoformat()
    except ValueError:
        raise Rechazo(422, "La fecha no es válida.") from None


def _datos_de_accion(inc, accion: str, post) -> dict:
    regla = kernel.TRANSICIONES[accion]
    datos = {}
    if regla.texto:
        datos[regla.texto] = post.get("texto", "")
    if accion == "REASIGNAR":
        responsable = post.get("responsable", "")
        if responsable and responsable != f"U-{inc.responsable_id:04d}":
            datos["responsable"] = responsable
        vence = _fecha(post.get("vence", ""))
        if vence != (inc.vence.isoformat() if inc.vence else None):
            datos["vence"] = vence
    return datos


def _actuar(request, inc, rol: str) -> str:
    """Ejecuta el formulario enviado. Devuelve el aviso de éxito o lanza `Rechazo` sin cambiar nada."""
    accion = request.POST.get("accion", "")
    perfil = roles.perfil_kernel(rol)
    if accion == "COMENTAR":
        try:
            servicios.comentar(inc, request.user, request.POST.get("texto", ""))
        except SinPermiso:
            raise Rechazo(403, presentacion.MSJ_SIN_PERMISO) from None
        except servicios.DatoInvalido:
            raise Rechazo(422, presentacion.MSJ_COMENTARIO_VACIO) from None
        return f"{inc.codigo}: comentario agregado."
    if accion not in ACCIONES_PANTALLA:
        raise Rechazo(422, "Esa acción no está disponible en esta pantalla.")
    version = request.POST.get("version", "")
    if not (version.isdigit() and len(version) < 9):
        raise Rechazo(422, "Falta la versión de la incidencia. Recargue la página.")
    try:
        servicios.transicionar(
            inc, request.user, accion, int(version), _datos_de_accion(inc, accion, request.POST)
        )
    except servicios.ConflictoVersion:
        raise _conflicto(inc.pk) from None
    except servicios.TransicionNoPermitida as e:
        if e.causa == "PERMISO":
            motivo = presentacion.motivo_accion(accion, perfil, _relaciones(inc, request.user))
            raise Rechazo(403, motivo) from None
        if e.causa == "ESTADO":
            raise _conflicto(inc.pk) from None
        regla = kernel.TRANSICIONES[accion]
        mensaje = (
            presentacion.TEXTOS[regla.texto][1]
            if regla.texto
            else presentacion.MSJ_REASIGNAR_SIN_CAMBIO
        )
        raise Rechazo(422, mensaje) from None
    except servicios.DatoInvalido as e:
        raise Rechazo(422, str(e)) from None
    return f"{inc.codigo}: {presentacion.HECHOS[accion].lower()}."


def _acciones(inc, project, rol: str, user, enviado: dict) -> list[dict]:
    """Acciones del estado actual, con su motivo cuando no se permiten. ADMIN y Mandante: ninguna."""
    perfil = roles.perfil_kernel(rol)
    if perfil not in kernel.OPERAN:
        return []
    datos = contrato.a_contrato(inc)
    rel = kernel.relaciones_de(datos, f"U-{user.pk:04d}")
    salida = []
    for a in consultas.acciones(datos, perfil, f"U-{user.pk:04d}"):
        clave = a["accion"]
        if clave not in ACCIONES_PANTALLA:
            continue
        regla = kernel.TRANSICIONES[clave]
        previo = enviado if enviado.get("accion") == clave else {}
        salida.append(
            {
                "accion": clave,
                "etiqueta": regla.etiqueta,
                "permitida": a["permitida"],
                "motivo": "" if a["permitida"] else presentacion.motivo_accion(clave, perfil, rel),
                "rotulo": presentacion.TEXTOS[regla.texto][0] if regla.texto else "",
                "reasignar": clave == "REASIGNAR",
                "abierta": bool(previo),
                "texto": previo.get("texto", ""),
                "responsable": previo.get("responsable") or f"U-{inc.responsable_id:04d}",
                "vence": previo.get("vence", inc.vence.isoformat() if inc.vence else ""),
            }
        )
    return salida


def contexto_detalle(request, project, rol: str, inc, enviado: dict) -> dict:
    eventos = [
        {
            "hecho": presentacion.HECHOS[e.accion],
            "quien": nombre_persona(e.actor),
            "ts": e.ts,
            "nota": e.nota,
        }
        for e in inc.historial.select_related("actor").order_by("id")
    ]
    acciones = _acciones(inc, project, rol, request.user, enviado)
    return {
        "inc": inc,
        "f": fila(inc, servicios.hoy_santiago()),
        "tiene_punto": bool(inc.punto or inc.camara),
        "autor": nombre_persona(inc.autor),
        "historial": eventos,
        "comentarios": [
            {"quien": nombre_persona(c.autor), "ts": c.creado_en, "texto": c.texto}
            for c in inc.comentarios.select_related("autor").order_by("id")
        ],
        "acciones": acciones,
        "opera": _opera(rol),
        "responsables": responsables(project) if any(a["reasignar"] for a in acciones) else [],
        "comentario": enviado.get("texto", "") if enviado.get("accion") == "COMENTAR" else "",
    }


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto(solo_internos=True)
def incidencia(request, project, rol, numero: int):
    consulta = Incidencia.objects.select_related(
        "project", "line", "design_version", "autor", "responsable"
    )
    inc = get_object_or_404(consulta, project=project, numero=numero)
    error, estado, enviado = "", 200, {}
    if request.method == "POST":
        try:
            aviso = _actuar(request, inc, rol)
        except Rechazo as r:
            error, estado, enviado = r.mensaje, r.estado, request.POST.dict()
            inc = consulta.get(pk=inc.pk)
        else:
            messages.success(request, aviso)
            return redirect(request.get_full_path())
    contexto = contexto_base(project, rol, "incidencias")
    contexto["barra"]["seccion_es_pagina"] = False
    contexto.update(lista_incidencias(request, project, rol))
    contexto.update(contexto_detalle(request, project, rol, inc, enviado))
    contexto["error"] = error
    contexto["puede_crear"] = _opera(rol)
    contexto["hay_fixture"] = contexto["hay_fixture"] or inc.es_fixture
    return render(request, "seguimiento/incidencia.html", contexto, status=estado)


def _exigir(condicion, mensaje: str) -> None:
    if not condicion:
        raise Rechazo(422, mensaje)


def _crear(request, project) -> Incidencia:
    """Valida el formulario y crea por el servicio; un error no consume correlativo."""
    p = request.POST
    titulo = p.get("titulo", "").strip()
    linea = Line.objects.filter(project=project, codigo=p.get("linea", "")).first()
    _exigir(linea, "Elija la línea.")
    jej_id = p.get("jej_id", "").strip()
    _exigir(jej_id, "Indique el elemento.")
    _exigir(p.get("tipo") in presentacion.TIPOS, "Elija el tipo.")
    _exigir(titulo, "Escriba el título.")
    _exigir(len(titulo) <= 200, "El título admite hasta 200 caracteres.")
    _exigir(p.get("prioridad") in presentacion.PRIORIDADES, "Elija la prioridad.")
    _exigir(p.get("responsable"), "Elija el responsable.")
    vence = _fecha(p.get("vence", ""))
    try:
        return servicios.crear_incidencia(
            project, request.user, linea, jej_id, p["tipo"], titulo, p["prioridad"],
            p["responsable"], descripcion=p.get("descripcion", "").strip(),
            vence=dt.date.fromisoformat(vence) if vence else None,
        )  # fmt: skip
    except servicios.TransicionNoPermitida:
        raise Rechazo(403, presentacion.MSJ_SIN_PERMISO) from None
    except servicios.DatoInvalido as e:
        mensaje = str(e)
        raise Rechazo(422, mensaje[:1].upper() + mensaje[1:].rstrip(".") + ".") from None


def _elementos(project) -> list[str]:
    """Identificadores de las versiones vigentes, para sugerir en el formulario."""
    ids = set()
    for dv in DesignVersion.objects.filter(line__project=project, estado="VIGENTE"):
        for coleccion in ("nodos", "tramos", "componentes", "soportes"):
            ids.update(e["id"] for e in dv.route_model.get(coleccion, []))
    return sorted(ids)


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto(solo_internos=True)
def crear(request, project, rol):
    if not _opera(rol):
        return pagina_403(request)
    error, estado = "", 200
    if request.method == "POST":
        try:
            inc = _crear(request, project)
        except Rechazo as r:
            error, estado = r.mensaje, r.estado
        else:
            messages.success(request, f"{inc.codigo}: creada.")
            return redirect("seg:incidencia", codigo=project.codigo, numero=inc.numero)
    contexto = contexto_base(project, rol, "incidencias")
    contexto["barra"]["seccion_es_pagina"] = False
    lineas = list(
        Line.objects.filter(project=project).order_by("codigo").values_list("codigo", flat=True)
    )
    contexto.update(
        {
            "lineas": lineas,
            "elementos": _elementos(project),
            "tipos": presentacion.TIPOS.items(),
            "prioridades": presentacion.PRIORIDADES.items(),
            "responsables": responsables(project),
            "v": request.POST,
            "error": error,
        }
    )
    return render(request, "seguimiento/crear.html", contexto, status=estado)


#: orden de la pantalla (lo que espera una decisión va primero)
ORDEN_BANDEJA = (
    "POR_VERIFICAR",
    "VENCIDAS",
    "VENCE_HOY",
    "PROXIMOS_7",
    "MAS_ADELANTE",
    "SIN_FECHA",
)


@require_safe
@vista_proyecto(solo_internos=True)
def bandeja(request, project, rol):
    if not _opera(rol):
        return pagina_403(request)
    hoy = servicios.hoy_santiago()
    res, datos = consultas.bandeja(project, request.user, roles.perfil_kernel(rol), hoy)
    numeros = [int(i.removeprefix("INC-")) for i in datos]
    filas = {
        i.codigo: fila(i, hoy)
        for i in Incidencia.objects.filter(project=project, numero__in=numeros).select_related(
            "project", "responsable"
        )
    }
    tramos = [
        {
            "clave": t,
            "etiqueta": kbandeja.ETIQUETAS[t],
            "n": res["tramos"][t]["n"],
            "filas": [filas[i] for i in res["tramos"][t]["ids"]],
        }
        for t in ORDEN_BANDEJA
    ]
    contexto = contexto_base(project, rol, "bandeja")
    contexto.update(
        {
            "tramos": tramos,
            "total": res["total"],
            "puede_crear": True,
            "hay_fixture": any(f["inc"].es_fixture for f in filas.values()),
        }
    )
    return render(request, "seguimiento/bandeja.html", contexto)
