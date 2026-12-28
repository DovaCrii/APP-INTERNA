"""Pantallas internas de Seguimiento (encargo 30); las del Mandante están en `vistas_mandante` (encargo 33).

Las reglas viven en los servicios y el kernel."""

from __future__ import annotations

import datetime as dt
import re
from collections import Counter
from itertools import groupby
from urllib.parse import urlencode

from accounts import roles
from accounts.acceso import SinPermiso
from accounts.models import Membership, User
from core import modulos
from core.entradas import MSJ_NULO, sin_caracteres_no_permitidos, tiene_caracter_no_permitido
from core.formato import formato_es_cl
from design.models import DesignVersion, Line
from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_http_methods, require_safe
from jej_kernel import avance as kavance
from jej_kernel import bandeja as kbandeja
from jej_kernel import contratos
from jej_kernel import seguimiento as kernel
from portal.acceso import pagina_403, vista_proyecto
from projects.models import ProjectParameters
from topografia.presentacion import en_linea

from seguimiento import (
    consultas,
    contrato,
    curva,
    historia,
    mandante,
    presentacion,
    referencia,
    servicios,
)
from seguimiento import cronograma as crono
from seguimiento.models import (
    AvanceElemento,
    CorteAvance,
    Cronograma,
    Incidencia,
    VinculoTareaElemento,
)

#: filas por página de la lista de incidencias (valor de interfaz, no de ingeniería)
FILAS_POR_PAGINA = 50
_PERSONA = re.compile(r"U-\d{1,12}")
#: acciones del bloque «Acciones»; compartir y dejar de compartir van en su propio panel (encargo 33)
ACCIONES_PANTALLA = (
    "INICIAR",
    "RESOLVER",
    "VERIFICAR_CERRAR",
    "RECHAZAR_RESOLUCION",
    "DESCARTAR",
    "REABRIR",
    "REASIGNAR",
)
ACCIONES_VISIBILIDAD = ("COMPARTIR", "DEJAR_DE_COMPARTIR")
#: acciones que avanzan la incidencia: botón primario
ACCIONES_PRINCIPALES = ("INICIAR", "RESOLVER", "VERIFICAR_CERRAR")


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
    # la fecha entre paréntesis va aparte para que no se parta en dos líneas
    vence, abre, fecha = vence_texto(inc, hoy).partition(" (")
    return {
        "inc": inc,
        "codigo": inc.codigo,
        "tipo": presentacion.TIPOS[inc.tipo],
        "prioridad": presentacion.PRIORIDADES[inc.prioridad],
        "estado": presentacion.estado(inc.estado),
        "responsable": nombre_persona(inc.responsable),
        "vence": vence,
        "vence_fecha": abre.strip() + fecha,
        # «Vence: » solo cuando el texto no empieza ya por «Vence» o «Vencida»
        "vence_rotulo": not (inc.estado in kbandeja.PENDIENTES and inc.vence),
        "vencida": inc.estado in kbandeja.PENDIENTES and bool(inc.vence) and inc.vence < hoy,
        "alta": inc.prioridad == "ALTA",
    }


def _con_avisos(project, filas: list[dict]) -> list[dict]:
    """Agrega a cada fila el aviso por versión nueva (una comparación por par de versiones)."""
    avisos = consultas.avisos_ancla(project, [f["inc"] for f in filas])
    for f in filas:
        aviso = avisos.get(f["inc"].pk)
        f["aviso"] = presentacion.aviso_ancla(aviso)
        f["aviso_sin_evaluar"] = bool(aviso) and aviso["categoria"] == "NO_EVALUADO"
        f["aviso_marca"] = presentacion.aviso_ancla_marca(aviso)
    return filas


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
        "mandante": list(consultas.FILTRO_MANDANTE),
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
    texto = sin_caracteres_no_permitidos(request.GET.get("q", "")).strip()
    if texto:
        filtros["q"] = texto[:200]
    if invalido:
        filtros = {}  # un filtro inválido muestra todo (y lo dice), nunca una lista a medias
    total = visibles.count()
    filtrado = consultas.filtrar(visibles, **filtros)
    n = filtrado.count() if filtros else total
    paginas = max(1, -(-n // FILAS_POR_PAGINA))
    pedida = request.GET.get("pagina", "1")
    pagina = min(int(pedida), paginas) if pedida.isdecimal() and len(pedida) < 9 else 1
    pagina = max(pagina, 1)
    desde = (pagina - 1) * FILAS_POR_PAGINA
    hoy = servicios.hoy_santiago()
    if filtros.get("mandante") != "sin_respuesta":  # ese filtro ya trae la anotación
        filtrado = consultas.con_sin_respuesta(filtrado)
    pagina_de_incidencias = list(
        filtrado.select_related("responsable").order_by("numero")[desde : desde + FILAS_POR_PAGINA]
    )
    filas = _con_avisos(project, [fila(i, hoy) for i in pagina_de_incidencias])
    for f in filas:
        f["marcas"] = [
            marca
            for vale, marca in (
                (f["inc"].visibilidad == "COMPARTIDA_MANDANTE", presentacion.MARCA_COMPARTIDA),
                (f["inc"].sin_respuesta, presentacion.MARCA_SIN_RESPUESTA),
            )
            if vale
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
    def __init__(self, estado: int, mensaje: str, campo: str = ""):
        super().__init__(mensaje)
        self.estado = estado
        self.mensaje = mensaje
        self.campo = campo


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


def _sin_nulos(post) -> None:
    """Byte NUL y sustitutos sueltos se rechazan antes de llegar a la base."""
    _exigir(not tiene_caracter_no_permitido(list(post.values())), MSJ_NULO)


def _limpio(datos) -> dict:
    """Lo enviado, listo para volver a la pantalla: un sustituto suelto no se puede escribir en la respuesta."""
    return {k: sin_caracteres_no_permitidos(v) for k, v in datos.items()}


def _cambiar_visibilidad(request, inc, rol: str, accion: str) -> str:
    """Compartir o dejar de compartir con el Mandante; lanza `Rechazo` sin cambiar nada."""
    if roles.perfil_kernel(rol) != "CO":
        raise Rechazo(403, presentacion.MSJ_SOLO_COORDINADOR)
    compartida = inc.visibilidad == "COMPARTIDA_MANDANTE"
    datos = {}
    if accion == "COMPARTIR":
        # `servicios.compartir` lo vuelve a exigir; aquí va antes por el orden de los avisos
        _exigir(servicios.compartible(inc), presentacion.MSJ_NO_DISPONIBLE)
        _exigir(request.POST.get("leido"), presentacion.MSJ_SIN_LECTURA)
        datos["confirmar"] = True
    else:
        datos["motivo"] = request.POST.get("texto", "")
    version = request.POST.get("version", "")
    if not (version.isdecimal() and len(version) < 9):
        raise Rechazo(422, "Falta la versión de la incidencia. Recargue la página.")
    if compartida == (accion == "COMPARTIR"):  # alguien cambió la visibilidad entretanto
        raise _conflicto(inc.pk)
    try:
        if accion == "COMPARTIR":
            servicios.compartir(inc, request.user, int(version), datos)
        else:
            servicios.transicionar(inc, request.user, accion, int(version), datos)
    except servicios.TextoDemasiadoLargo as e:
        raise Rechazo(422, str(e)) from None
    except servicios.ConflictoVersion:
        raise _conflicto(inc.pk) from None
    except servicios.TransicionNoPermitida as e:
        if e.causa == "PERMISO":
            raise Rechazo(403, presentacion.MSJ_SOLO_COORDINADOR) from None
        if e.causa == "ESTADO":
            raise _conflicto(inc.pk) from None
        raise Rechazo(422, presentacion.MSJ_SIN_MOTIVO) from None
    return f"{inc.codigo}: {presentacion.EXITO_VISIBILIDAD[accion]}"


def _actuar(request, inc, rol: str) -> str:
    """Ejecuta el formulario enviado. Devuelve el aviso de éxito o lanza `Rechazo` sin cambiar nada."""
    _sin_nulos(request.POST)
    accion = request.POST.get("accion", "")
    perfil = roles.perfil_kernel(rol)
    if accion == "COMENTAR":
        texto = request.POST.get("texto", "")
        _exigir(texto.strip(), presentacion.MSJ_COMENTARIO_VACIO)
        visible = bool(request.POST.get("visible_mandante"))
        try:
            servicios.comentar(inc, request.user, texto, visible)
        except SinPermiso:
            raise Rechazo(403, presentacion.MSJ_SIN_PERMISO) from None
        except servicios.TextoDemasiadoLargo as e:
            raise Rechazo(422, str(e)) from None
        except servicios.DatoInvalido:
            raise Rechazo(422, presentacion.MSJ_COMENTARIO_NO_COMPARTIDA) from None
        return f"{inc.codigo}: comentario agregado."
    if accion in ACCIONES_VISIBILIDAD:
        return _cambiar_visibilidad(request, inc, rol, accion)
    if accion not in ACCIONES_PANTALLA:
        raise Rechazo(422, "Esa acción no está disponible en esta pantalla.")
    version = request.POST.get("version", "")
    if not (version.isdecimal() and len(version) < 9):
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
                # el texto de la resolución y el del descarte lo lee el Mandante si está compartida
                "lo_vera": inc.visibilidad == "COMPARTIDA_MANDANTE"
                and clave in ("RESOLVER", "DESCARTAR"),
                "principal": clave in ACCIONES_PRINCIPALES,
                "abierta": bool(previo),
                "texto": previo.get("texto", ""),
                "responsable": previo.get("responsable") or f"U-{inc.responsable_id:04d}",
                "vence": previo.get("vence", inc.vence.isoformat() if inc.vence else ""),
            }
        )
    return salida


def _nombres_en_notas(historial) -> dict[str, str]:
    """{id `U-nnnn`: nombre} de las personas citadas en las notas de reasignación."""
    ids = {int(n) for e in historial for n in re.findall(r"U-(\d+)", e.nota or "")}
    return {f"U-{u.pk:04d}": nombre_persona(u) for u in User.objects.filter(pk__in=ids)}


def _visibilidad(rol: str, inc, historial, enviado: dict) -> dict:
    """Panel «Visibilidad para el Mandante»: estado, referencia y, para quien puede compartir, la vista previa."""
    compartida = inc.visibilidad == "COMPARTIDA_MANDANTE"
    perfil = roles.perfil_kernel(rol)
    puede = perfil == "CO"
    ref = referencia.de(inc) or ""
    # si la proyección falla, el Mandante recibe 404: no se afirma que la ve
    if compartida and ref and mandante.vista_previa(inc, ref) is None:
        ref = ""
    previa = mandante.vista_previa(inc, ref) if puede and ref and not compartida else None
    desde = next((e.ts for e in historial if e.accion == "COMPARTIR"), None)
    envio = enviado if enviado.get("accion") in ACCIONES_VISIBILIDAD else {}
    return {
        "compartida": compartida,
        "puede": puede,
        "opera": perfil in kernel.OPERAN,
        "referencia": ref,
        "desde": timezone.localtime(desde).strftime("%d-%m-%Y") if desde else "sin dato",
        "previa": previa,
        "fixture": en_linea("fixture", "FIXTURE"),
        "sin_respuesta": compartida
        and consultas.con_sin_respuesta(Incidencia.objects.filter(pk=inc.pk))
        .filter(sin_respuesta=True)
        .exists(),
        "abierta": bool(envio),
        "leido": bool(envio.get("leido")),
        "texto": envio.get("texto", ""),
        "motivo_rol": presentacion.MSJ_SOLO_COORDINADOR,
        "no_disponible": presentacion.MSJ_NO_DISPONIBLE,
    }


def contexto_detalle(request, project, rol: str, inc, enviado: dict) -> dict:
    historial = list(inc.historial.select_related("actor").order_by("-id"))  # lo último primero
    nombres = _nombres_en_notas([e for e in historial if e.accion == "REASIGNAR"])
    eventos = [
        {
            "hecho": presentacion.HECHOS[e.accion],
            "quien": nombre_persona(e.actor),
            "ts": e.ts,
            "nota": presentacion.nota_reasignacion(e.nota, nombres)
            if e.accion == "REASIGNAR"
            else e.nota,
        }
        for e in historial
    ]
    acciones = _acciones(inc, project, rol, request.user, enviado)
    personas = responsables(project) if any(a["reasignar"] for a in acciones) else []
    actual = f"U-{inc.responsable_id:04d}"
    if personas and actual not in dict(personas):
        # sin esta opción el navegador enviaría la primera y reasignaría sin que se pida
        personas.append((actual, f"{nombre_persona(inc.responsable)} (ya no opera incidencias)"))
    ofrecidas = {a["accion"] for a in acciones if a["permitida"]}
    if roles.perfil_kernel(rol) == "CO" and inc.visibilidad == "COMPARTIDA_MANDANTE":
        ofrecidas.add("DEJAR_DE_COMPARTIR")
    con_texto = (*ACCIONES_PANTALLA, "DEJAR_DE_COMPARTIR")
    perdido = enviado.get("texto", "") if enviado.get("accion") in con_texto else ""
    return {
        "visibilidad": _visibilidad(rol, inc, historial, enviado),
        "texto_perdido": "" if enviado.get("accion") in ofrecidas else perdido,
        "inc": inc,
        "f": _con_avisos(project, [fila(inc, servicios.hoy_santiago())])[0],
        "tiene_punto": bool(inc.punto or inc.camara),
        "autor": nombre_persona(inc.autor),
        "historial": eventos,
        "comentarios": [
            {
                "quien": nombre_persona(c.autor),
                "ts": c.creado_en,
                "texto": c.texto,
                "visibilidad": presentacion.VISIBILIDAD_COMENTARIO[c.visibilidad],
            }
            for c in inc.comentarios.select_related("autor").order_by("id")
        ],
        "acciones": acciones,
        "opera": _opera(rol),
        "responsables": personas,
        "comentario": enviado.get("texto", "") if enviado.get("accion") == "COMENTAR" else "",
        "comentario_visible": enviado.get("accion") == "COMENTAR"
        and bool(enviado.get("visible_mandante")),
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
            error, estado, enviado = r.mensaje, r.estado, _limpio(request.POST)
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


def _exigir(condicion, mensaje: str, campo: str = "") -> None:
    if not condicion:
        raise Rechazo(422, mensaje, campo)


def _campo_del_error(e: servicios.DatoInvalido) -> str:
    """Campo del formulario de crear al que corresponde un error del servicio; vacío si es general."""
    if isinstance(e, servicios.TextoDemasiadoLargo):
        return "descripcion"
    if str(e) == servicios.MSJ_RESPONSABLE:
        return "responsable"
    if str(e).startswith("el elemento "):
        return "jej_id"
    return "linea" if str(e).startswith("la línea ") else ""


def _crear(request, project) -> Incidencia:
    """Valida el formulario y crea por el servicio; un error no consume correlativo."""
    p = request.POST
    _sin_nulos(p)
    titulo = p.get("titulo", "").strip()
    linea = Line.objects.filter(project=project, codigo=p.get("linea", "")).first()
    _exigir(linea, "Elija la línea.", "linea")
    jej_id = p.get("jej_id", "").strip()
    _exigir(jej_id, "Indique el elemento.", "jej_id")
    _exigir(p.get("tipo") in presentacion.TIPOS, "Elija el tipo.", "tipo")
    _exigir(titulo, "Escriba el título.", "titulo")
    _exigir(len(titulo) <= 200, "El título admite hasta 200 caracteres.", "titulo")
    _exigir(p.get("prioridad") in presentacion.PRIORIDADES, "Elija la prioridad.", "prioridad")
    _exigir(p.get("responsable"), "Elija el responsable.", "responsable")
    try:
        vence = _fecha(p.get("vence", ""))
    except Rechazo as r:
        raise Rechazo(r.estado, r.mensaje, "vence") from None
    try:
        return servicios.crear_incidencia(
            project, request.user, linea, jej_id, p["tipo"], titulo, p["prioridad"],
            p["responsable"], descripcion=p.get("descripcion", "").strip(),
            vence=dt.date.fromisoformat(vence) if vence else None,
        )  # fmt: skip
    except servicios.TransicionNoPermitida:
        raise Rechazo(403, presentacion.MSJ_SIN_PERMISO) from None
    except contratos.ContratoInvalido:
        raise Rechazo(422, "No se pudo crear la incidencia con esos datos.") from None
    except servicios.DatoInvalido as e:
        mensaje = str(e)
        raise Rechazo(
            422, mensaje[:1].upper() + mensaje[1:].rstrip(".") + ".", _campo_del_error(e)
        ) from None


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
    error, estado, campo = "", 200, ""
    if request.method == "POST":
        try:
            inc = _crear(request, project)
        except Rechazo as r:
            error, estado, campo = r.mensaje, r.estado, r.campo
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
            "v": _limpio(request.POST),
            "error": error,
            "campo": campo,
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
    _con_avisos(project, list(filas.values()))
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


# --- avance -------------------------------------------------------------------------------------

#: estado de un tramo (0, 1, 2) en texto; el dibujo nunca es la única señal
ESTADOS_TRAMO = ("pendiente", "declarado, sin evidencia", "declarado y verificado por revisor")
#: cuarta forma: tramo de una tarea que la lectura no evaluó (identificadores tomados de la lectura base)
SIN_EVALUAR = 3
_SEVERIDAD = {"ERROR": "Error", "AVISO": "Advertencia"}


def _dmy(iso: str) -> str:
    return dt.date.fromisoformat(iso).strftime("%d-%m-%Y")


def _pct(v, sin: str = "sin dato") -> str:
    return sin if v is None else f"{formato_es_cl(v, 1)} %"


def _pp(v, sin: str = "sin dato") -> str:
    return sin if v is None else f"{formato_es_cl(v, 1)} pp"


def _cortes(project, linea):
    return list(
        CorteAvance.objects.filter(project=project, line=linea)
        .select_related("cronograma", "design_version")
        .order_by("fecha_corte")
    )


def _fecha_param(valor: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(valor)
    except ValueError:
        return None


def parametros_avance(request, project) -> dict:
    """Línea, cronograma, lectura y base pedidos; lo que no es válido vuelve a su valor por defecto."""
    q = request.GET
    invalido = False
    lineas = list(Line.objects.filter(project=project).order_by("codigo"))
    linea = next((x for x in lineas if x.codigo == q.get("linea")), None)
    invalido |= bool(q.get("linea")) and linea is None
    linea = linea or (lineas[0] if lineas else None)
    cronogramas = list(Cronograma.objects.filter(project=project).order_by("-version"))
    cron = next((c for c in cronogramas if str(c.version) == q.get("cronograma")), None)
    invalido |= bool(q.get("cronograma")) and cron is None
    cron = cron or (cronogramas[0] if cronogramas else None)
    cortes = _cortes(project, linea) if linea else []
    por_fecha = {c.fecha_corte.isoformat(): c for c in cortes}
    ver = q.get("ver", "")
    if ver and ver != "previa" and ver not in por_fecha:
        ver, invalido = "", True
    fecha = _fecha_param(q.get("fecha", ""))
    invalido |= bool(q.get("fecha")) and fecha is None
    fecha = fecha or servicios.hoy_santiago()
    if not ver:
        ver = next(reversed(por_fecha), "previa")
    previa = ver == "previa"
    mostrada = fecha.isoformat() if previa else ver
    anteriores = [f for f in por_fecha if f < mostrada]
    base = q.get("base", "")
    if base and base not in anteriores:
        base, invalido = "", bool(base not in por_fecha) or invalido
    base = base or (anteriores[-1] if anteriores else "")
    return {
        "lineas": lineas, "linea": linea, "cronogramas": cronogramas, "cron": cron,
        "cortes": cortes, "por_fecha": por_fecha, "ver": ver, "previa": previa,
        "fecha": fecha, "mostrada": mostrada, "anteriores": anteriores, "base": base,
        "invalido": invalido,
    }  # fmt: skip


def _resultado(request, project, p: dict) -> tuple[dict | None, str]:
    """(resultado `progress-cut/1`, motivo cuando no hay). Un corte emitido se lee tal cual se guardó."""
    if p["linea"] is None:
        return None, "Este proyecto aún no tiene líneas."
    if not p["previa"]:
        return p["por_fecha"][p["ver"]].resultado, ""
    if p["cron"] is None:
        return None, (
            "Sin cronograma. Un coordinador debe importar un CSV J.E.J. (schedule-csv/1) para calcular el avance."
        )
    if not DesignVersion.objects.filter(line=p["linea"], estado="VIGENTE").exists():
        return None, f"La línea {p['linea'].codigo} no tiene una versión de diseño vigente."
    try:
        return crono.vista_previa(project, request.user, p["linea"], p["cron"], p["fecha"]), ""
    except (crono.DatoInvalido, contratos.ContratoInvalido):
        return None, "No se pudo calcular la vista previa con los datos actuales."


def _url_avance(project, p: dict, **cambios) -> str:
    datos = {
        "linea": p["linea"].codigo if p["linea"] else "",
        "cronograma": p["cron"].version if p["cron"] else "",
        "ver": p["ver"],
        "fecha": p["fecha"].isoformat() if p["previa"] else "",
        "base": p["base"],
        **cambios,
    }
    base = reverse("seg:avance", kwargs={"codigo": project.codigo})
    return f"{base}?{urlencode({k: v for k, v in datos.items() if v != ''})}"


def _pendientes_por_elemento(project, linea) -> dict:
    qs = Incidencia.objects.filter(
        project=project, line=linea, estado__in=kbandeja.PENDIENTES
    ).values_list("jej_id", flat=True)
    return Counter(qs)


def _alza(v: float) -> str:
    """Diferencia entre lecturas: con signo + solo si es positiva."""
    return f"+{_pp(v)}" if round(v, 1) > 0 else _pp(v)


def _lecturas(res: dict, comp: dict | None, base: str) -> list[dict]:
    g = res.get("global")
    if not g:
        return []
    metodo = g["programado_pct"] is not None
    sin_metodo = "sin método declarado"
    filas = []
    for campo, titulo in (
        ("programado_pct", "Programado"),
        ("real_declarado_pct", "Real declarado"),
        ("real_verificado_pct", "De ello, verificado"),
        ("desviacion_pct", "Desviación"),
    ):
        desviacion = campo == "desviacion_pct"
        sin = sin_metodo if not metodo and (desviacion or campo == "programado_pct") else "sin dato"
        valor = (_pp if desviacion else _pct)(g[campo], sin)
        lectura = {
            "titulo": titulo,
            "valor": valor,
            "delta": "",
            "no_comparable": False,
            "desde": "",
        }
        if comp and comp["global"][campo] is not None:
            lectura.update(delta=_alza(comp["global"][campo]), desde=_dmy(base))
        elif comp and (not comp["global_comparable"] or g[campo] is not None):
            lectura.update(no_comparable=True, desde=_dmy(base))
        filas.append(lectura)
    return filas


def _nombres_tareas(res: dict, base: dict, ids: list[str]) -> list[str]:
    nombres = {t["id_externo"]: t["nombre"] for r in (base, res) for t in r.get("tareas", [])}
    return [nombres.get(i, i) for i in ids]


def _grupos(
    res: dict, comp: dict | None, pendientes: dict, project, p, elemento: str, base: dict | None
) -> list[dict]:
    de_la_base = {t["id_externo"]: t["elementos"] for t in (base or {}).get("tareas", [])}
    grupos = []
    for t in res["tareas"]:
        tramos = []
        sin_evaluar = t["estado"] != "EVALUADO" and not t["elementos"]
        for e in de_la_base.get(t["id_externo"], []) if sin_evaluar else t["elementos"]:
            estado = 2 if e["verificado"] else (1 if e["completado"] else 0)
            if sin_evaluar:
                estado = SIN_EVALUAR
            cambio = comp["tramos"].get(e["id"], {}).get("cambio") if comp else None
            nota = {"CAMBIO": "cambió", historia.NO_COMPARABLE: "no comparable"}.get(cambio, "")
            n = pendientes.get(e["id"], 0)
            tramos.append(
                {
                    "id": e["id"], "estado": estado,
                    "estado_texto": "sin evaluar" if sin_evaluar else ESTADOS_TRAMO[estado],
                    "nota": nota, "incidencias": n, "elegido": e["id"] == elemento,
                    "url": _url_avance(project, p, elemento=e["id"]) + "#h-historia",
                }
            )  # fmt: skip
        grupos.append({"wbs": t["wbs"], "nombre": t["nombre"], "tramos": tramos,
                       "evaluada": t["estado"] == "EVALUADO"})  # fmt: skip
    return grupos


def _tareas(res: dict, p: dict) -> list[dict]:
    if not res["tareas"]:
        return []
    desde = min(t["inicio_plan"] for t in res["tareas"])
    hasta = max(t["fin_plan"] for t in res["tareas"])
    marcas = ((p["mostrada"], "corte"),) + (((p["base"], "base"),) if p["base"] else ())
    filas = []
    for t in res["tareas"]:
        evaluada = t["estado"] == "EVALUADO"
        filas.append(
            {
                "wbs": t["wbs"], "nombre": t["nombre"], "evaluada": evaluada,
                "fechas": f"Del {_dmy(t['inicio_plan'])} al {_dmy(t['fin_plan'])}",
                "barra": mark_safe(curva.barra_svg(t["inicio_plan"], t["fin_plan"], desde, hasta, marcas)),
                "peso": formato_es_cl(t["peso_valor"], 1), "unidad": t["peso_unidad"],
                "programado": _pct(t["programado_pct"], "sin método declarado" if evaluada else "no evaluado"),
                "declarado": _pct(t["real_declarado_pct"], "no evaluado"),
                "verificado": _pct(t["real_verificado_pct"], "no evaluado"),
                "desviacion": _pp(t["desviacion_pct"], "sin método declarado" if evaluada else "no evaluado"),
                "motivos": ", ".join(t["motivos"]),
            }
        )  # fmt: skip
    return filas


def _historia(project, p: dict, elemento: str, res: dict | None) -> dict | None:
    """Estado del tramo en cada corte y todo lo ocurrido con él."""
    if not elemento or p["linea"] is None:
        return None
    lecturas = [(c.fecha_corte.strftime("%d-%m-%Y"), c.resultado, False) for c in p["cortes"]]
    if p["previa"] and res:
        lecturas.append((p["fecha"].strftime("%d-%m-%Y"), res, True))
    cortes = []
    for fecha, resultado, es_previa in lecturas:
        estado = historia.estados_de_tramos(resultado).get(elemento)
        cortes.append(
            {
                "fecha": fecha,
                "previa": es_previa,
                "estado": "sin dato" if estado is None else ESTADOS_TRAMO[estado],
            }
        )
    return {
        "elemento": elemento,
        "cortes": cortes,
        "eventos": historia.eventos(project, linea=p["linea"].codigo, elemento=elemento)["eventos"],
        "quitar": _url_avance(project, p),
    }


def _no_emitible(project, linea, fecha: dt.date) -> tuple[int, str] | None:
    """(código HTTP, motivo) si esa fecha no se puede emitir; el servicio lo vuelve a comprobar."""
    par = ProjectParameters.objects.filter(project=project, estado="VIGENTE").first()
    dia = par.datos["parametros"].get("c3_dia_corte") if par else None
    motivo = kavance.dia_corte_invalido(fecha.isoformat(), dia)
    if motivo:
        return 422, f"{motivo}."
    if fecha > servicios.hoy_santiago():
        return 422, "No se puede emitir un corte de avance con fecha futura."
    ultimo = crono.ultimo_corte(linea)
    if ultimo and ultimo.fecha_corte == fecha:
        return 409, "Ya hay un corte de avance emitido en esa fecha; no se recalcula."
    if ultimo and ultimo.fecha_corte > fecha:
        return 409, "Ya hay un corte de avance posterior: se emiten en orden de fecha."
    return None


def _emision(project, rol: str, p: dict) -> dict:
    """Estado del botón «Emitir corte de avance» sobre la fecha en vista previa."""
    if not roles.puede(rol, "seguimiento.emitir_corte"):
        return {"permitida": False, "motivo": "Solo un Coordinador o Dirección puede emitir."}
    no = _no_emitible(project, p["linea"], p["fecha"])
    return {"permitida": no is None, "motivo": no[1] if no else ""}


def _por_verificar(project, rol: str, user, linea, elemento: str) -> list[dict]:
    """Declaraciones del tramo que aún no tienen verificación ni anulación."""
    qs = AvanceElemento.objects.filter(
        line=linea, jej_id=elemento, completado=True, verificado_por__isnull=True,
        anulacion__isnull=True,
    ).select_related("declarado_por")  # fmt: skip
    salida = []
    for a in qs.order_by("fecha_declaracion", "id"):
        motivo = ""
        if not roles.puede(rol, "seguimiento.verificar_avance"):
            motivo = "Solo un Revisor puede verificar."
        elif a.declarado_por_id == user.pk:
            motivo = "No puede verificar quien declaró."
        salida.append(
            {
                "pk": a.pk,
                "fecha": a.fecha_declaracion.strftime("%d-%m-%Y"),
                "quien": nombre_persona(a.declarado_por),
                "permitida": not motivo,
                "motivo": motivo,
            }
        )
    return salida


def _verificar(request, project, rol: str) -> str:
    pk = request.POST.get("declaracion", "")
    if not (pk.isdecimal() and len(pk) < 12):
        raise Http404
    a = get_object_or_404(
        AvanceElemento.objects.select_related("line__project"), pk=int(pk), line__project=project
    )
    if not roles.puede(rol, "seguimiento.verificar_avance"):
        raise Rechazo(403, "Solo un Revisor puede verificar.")
    if a.declarado_por_id == request.user.pk:
        raise Rechazo(403, "No puede verificar quien declaró.")
    fecha = _fecha_param(request.POST.get("fecha", ""))
    _exigir(fecha, "Indique la fecha de la verificación.")
    _exigir(
        a.fecha_declaracion <= fecha <= servicios.hoy_santiago(),
        "La verificación va entre la fecha declarada y hoy.",
    )
    _sin_nulos(request.POST)
    motivo = request.POST.get("motivo", "").strip()
    ultimo = crono.ultimo_corte(a.line)
    _exigir(
        motivo or not ultimo or fecha > ultimo.fecha_corte,
        "Esa fecha es igual o anterior al último corte de avance emitido: escriba el motivo.",
    )
    try:
        crono.verificar_avance(a, request.user, fecha, motivo=motivo)
    except crono.TextoDemasiadoLargo as e:
        raise Rechazo(422, str(e)) from None
    except crono.Duplicado:
        raise Rechazo(409, "Esa declaración ya fue verificada o anulada.") from None
    except crono.DatoInvalido:
        raise Rechazo(422, "No se pudo verificar con esos datos.") from None
    return f"{a.jej_id}: avance verificado."


_SOLO_ANULAN = "Solo un Coordinador o Dirección puede anular."


def _vigentes(linea, elemento: str, enviado: dict) -> list[dict]:
    """Declaraciones no anuladas del tramo; la del formulario rechazado queda abierta con su motivo."""
    qs = AvanceElemento.objects.filter(
        line=linea, jej_id=elemento, anulacion__isnull=True
    ).select_related("declarado_por")
    salida = []
    for a in qs.order_by("fecha_declaracion", "creado_en", "id"):
        enviada = enviado.get("accion") == "ANULAR" and enviado.get("declaracion") == str(a.pk)
        salida.append(
            {
                "pk": a.pk,
                "que": "completado" if a.completado else "no completado",
                "fecha": a.fecha_declaracion.strftime("%d-%m-%Y"),
                "quien": nombre_persona(a.declarado_por),
                "abierta": enviada,
                "motivo": enviado.get("motivo", "") if enviada else "",
            }
        )
    return salida


def _anular(request, project, rol: str) -> str:
    pk = request.POST.get("declaracion", "")
    if not (pk.isdecimal() and len(pk) < 12):
        raise Http404
    a = get_object_or_404(
        AvanceElemento.objects.select_related("line__project"), pk=int(pk), line__project=project
    )
    if not roles.puede(rol, "seguimiento.anular_avance"):
        raise Rechazo(403, _SOLO_ANULAN)
    _sin_nulos(request.POST)
    motivo = request.POST.get("motivo", "").strip()
    _exigir(motivo, "Escriba el motivo.")
    try:
        crono.anular_avance(a, request.user, motivo)
    except crono.TextoDemasiadoLargo as e:
        raise Rechazo(422, str(e)) from None
    except crono.Duplicado:
        raise Rechazo(409, "Esa declaración ya fue anulada.") from None
    return f"{a.jej_id}: declaración del {a.fecha_declaracion:%d-%m-%Y} anulada."


def _emitir(request, project, rol: str) -> dt.date:
    post = request.POST
    _sin_nulos(post)
    linea = get_object_or_404(Line, project=project, codigo=post.get("linea", ""))
    version = post.get("cronograma", "")
    if not (version.isdecimal() and len(version) < 9):
        raise Http404
    cron = get_object_or_404(Cronograma, project=project, version=int(version))
    if not roles.puede(rol, "seguimiento.emitir_corte"):
        raise Rechazo(403, "Solo un Coordinador o Dirección puede emitir.")
    fecha = _fecha_param(post.get("fecha", ""))
    _exigir(fecha, "Indique la fecha del corte de avance.")
    _exigir(post.get("entiendo"), "Marque «Entiendo que el corte emitido no se recalcula».")
    no = _no_emitible(project, linea, fecha)
    if no:
        raise Rechazo(*no)
    try:
        crono.emitir_corte(project, request.user, linea, cron, fecha)
    except crono.Duplicado:
        raise Rechazo(409, "Ya hay un corte de avance emitido en esa fecha.") from None
    except (crono.DatoInvalido, crono.CorteNoEmitible, contratos.ContratoInvalido):
        raise Rechazo(422, "No se pudo emitir el corte de avance con los datos actuales.") from None
    return fecha


def _entradas_a_declarar(project, rol: str, linea, elemento: str) -> dict:
    """Enlace del encabezado y bloque «Declarar» del panel (solo si el tramo está en la versión vigente)."""
    if linea is None:
        return {}
    url = ""
    if roles.puede(rol, "seguimiento.declarar_avance"):
        base = reverse("seg:declarar", kwargs={"codigo": project.codigo})
        url = f"{base}?{urlencode({'linea': linea.codigo})}"
    salida = {"url_declarar": url}
    if elemento and elemento in _tramos_de(_vigente_de(linea)):
        con_tramo = f"{url}&{urlencode({'tramo': elemento})}" if url else ""
        salida["bloque_declarar"] = {"url": con_tramo}
    return salida


def _declaraciones_por_verificar(project, p: dict) -> list[dict]:
    """Tramos de la línea cuyo último evento está completado y sin verificar (una sola consulta)."""
    estados = crono.estados_declarados(p["linea"], servicios.hoy_santiago())
    return [
        {
            "tramo": tramo,
            "fecha": e["fecha"].strftime("%d-%m-%Y"),
            "quien": nombre_persona(e["persona"]),
            "url": _url_avance(project, p, elemento=tramo) + "#h-historia",
        }
        for tramo, e in sorted(estados.items(), key=lambda x: (x[1]["fecha"], x[0]))
        if e["estado"] == 1
    ]


def contexto_avance(request, project, rol: str) -> dict:
    p = parametros_avance(request, project)
    elemento = sin_caracteres_no_permitidos(request.GET.get("elemento", ""))[:64]
    res, motivo = _resultado(request, project, p)
    contexto = contexto_base(project, rol, "avance")
    contexto.update(p)
    contexto["linea_sel"] = contexto.pop("linea")  # `linea` es de base.html (marco de topografía)
    contexto.update(
        {
            "motivo_vacio": motivo,
            "res": res,
            "elemento": elemento,
            "puede_crear": _opera(rol),
            "historia": _historia(project, p, elemento, res),
            "hay_fixture": bool(res and res.get("es_fixture")),
        }
    )
    if p["linea"] and elemento:
        contexto["declaraciones"] = _por_verificar(project, rol, request.user, p["linea"], elemento)
    contexto.update(_entradas_a_declarar(project, rol, p["linea"], elemento))
    contexto["hoy"] = servicios.hoy_santiago().isoformat()
    if p["linea"]:
        contexto["hoy_texto"] = servicios.hoy_santiago().strftime("%d-%m-%Y")
        contexto["por_verificar"] = _declaraciones_por_verificar(project, p)
    if not res:
        return contexto
    if p["previa"]:
        contexto["emision"] = _emision(project, rol, p)
    comp, base = None, None
    if p["base"]:
        base = p["por_fecha"][p["base"]].resultado
        comp = historia.comparar_cortes(base, res)
    corte = None if p["previa"] else p["por_fecha"][p["ver"]]
    puntos = res["curva"]
    dibujadas = {x["fecha"] for x in puntos}
    pesos = [
        historia.pesos_evaluados(c.resultado)
        for c in p["cortes"]
        if c.fecha_corte.isoformat() in dibujadas and c.fecha_corte.isoformat() < p["mostrada"]
    ] + [historia.pesos_evaluados(res)]
    evaluadas = sum(t["estado"] == "EVALUADO" for t in res["tareas"])
    contexto.update(
        {
            "corte": corte,
            "comparacion": comp,
            "lecturas": _lecturas(res, comp, p["base"]),
            "no_comparables": _nombres_tareas(res, base, comp["difieren"])
            if comp and not comp["global_comparable"]
            else [],
            "evaluadas": evaluadas,
            "curva_mezcla": any(w != pesos[-1] for w in pesos),
            "grupos": (
                grupos := _grupos(
                    res,
                    comp,
                    _pendientes_por_elemento(project, p["linea"]),
                    project,
                    p,
                    elemento,
                    base,
                )
            ),
            "hay_sin_evaluar": any(t["estado"] == SIN_EVALUAR for g in grupos for t in g["tramos"]),
            "tareas": _tareas(res, p),
            "curva": mark_safe(curva.curva_svg(puntos, previa=p["previa"])),
            "curva_angosta": mark_safe(
                curva.curva_svg(puntos, previa=p["previa"], ancho=curva.ANCHO_ANGOSTO)
            ),
            "puntos": [
                {
                    "fecha": _dmy(x["fecha"]),
                    "programado": _pct(x["programado_pct"]),
                    "declarado": _pct(x["real_declarado_pct"]),
                    "verificado": _pct(x["real_verificado_pct"]),
                }
                for x in puntos
            ],
            "alertas": [
                {**a, "nivel": _SEVERIDAD.get(a["severidad"], "Información")}
                for a in res["alertas"]
            ],
        }
    )
    return contexto


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("seguimiento.ver_avance")
def avance(request, project, rol):
    error, estado, enviado = "", 200, {}
    if request.method == "POST":
        accion = request.POST.get("accion", "")
        try:
            if accion == "VERIFICAR":
                messages.success(request, _verificar(request, project, rol))
                return redirect(request.get_full_path())
            if accion == "ANULAR":
                messages.success(request, _anular(request, project, rol))
                return redirect(request.get_full_path())
            if accion == "EMITIR":
                fecha = _emitir(request, project, rol)
                messages.success(request, f"Corte de avance del {fecha:%d-%m-%Y} emitido.")
                url = reverse("seg:avance", kwargs={"codigo": project.codigo})
                consulta = urlencode({"linea": request.POST["linea"], "ver": fecha.isoformat()})
                return redirect(f"{url}?{consulta}")
            raise Rechazo(422, "Esa acción no está disponible en esta pantalla.")
        except Rechazo as r:
            error, estado, enviado = r.mensaje, r.estado, _limpio(request.POST)
    contexto = contexto_avance(request, project, rol)
    contexto.update({"error": error, "enviado": enviado})
    if contexto["linea_sel"] and contexto["elemento"]:
        contexto["vigentes"] = _vigentes(contexto["linea_sel"], contexto["elemento"], enviado)
        contexto["puede_anular"] = roles.puede(rol, "seguimiento.anular_avance")
    return render(request, "seguimiento/avance.html", contexto, status=estado)


@require_safe
@vista_proyecto("seguimiento.ver_avance")
def actividad(request, project, rol):
    q = request.GET
    lineas = list(
        Line.objects.filter(project=project).order_by("codigo").values_list("codigo", flat=True)
    )
    filtros, invalido = {}, False
    for campo, validas in (("tipo", historia.TIPOS), ("linea", lineas)):
        valor = q.get(campo, "")
        if valor and valor not in validas:
            invalido = True
        elif valor:
            filtros[campo] = valor
    elemento = sin_caracteres_no_permitidos(q.get("elemento", "")).strip()[:64]
    if elemento:
        filtros["elemento"] = elemento
    if invalido:
        filtros = {}  # un filtro inválido muestra todo (y lo dice)
    pagina = q.get("pagina", "1")
    r = historia.eventos(
        project, pagina=int(pagina) if pagina.isdecimal() and len(pagina) < 9 else 1, **filtros
    )
    for e in r["eventos"]:
        e["tipo_texto"] = historia.TIPOS[e["tipo"]]
    dias = [
        {"fecha": fecha, "eventos": list(grupo)}
        for fecha, grupo in groupby(r["eventos"], key=lambda e: e["hecho"])
    ]

    def consulta(n):
        return urlencode({**filtros, "pagina": n})

    contexto = contexto_base(project, rol, "actividad")
    contexto.update(
        {
            "dias": dias,
            "total": r["total"],
            "pagina": r["pagina"],
            "paginas": r["paginas"],
            "previa": consulta(r["pagina"] - 1) if r["pagina"] > 1 else None,
            "siguiente": consulta(r["pagina"] + 1) if r["pagina"] < r["paginas"] else None,
            "filtros": filtros,
            "filtro_invalido": invalido,
            "tipos": historia.TIPOS.items(),
            "lineas": lineas,
            "puede_crear": _opera(rol),
            "hay_fixture": Incidencia.objects.filter(project=project, es_fixture=True).exists(),
        }
    )
    return render(request, "seguimiento/actividad.html", contexto)


# --- declarar avance (encargo 32) ----------------------------------------------------------------

#: estado declarado de un tramo (0, 1, 2) en el texto visible de la página de declarar
ESTADOS_DECLARADOS = ("Pendiente", "Declarado, sin evidencia", "Declarado y verificado por revisor")


def _tramos_de(dv) -> list[str]:
    return [t["id"] for t in dv.route_model.get("tramos", [])] if dv else []


def _validar_declaracion(post, linea, dv) -> dict:
    """Primer error en el orden de la ficha E32; devuelve los datos listos para el servicio."""
    if tiene_caracter_no_permitido([valores for _, valores in post.lists()]):
        raise Rechazo(422, MSJ_NULO, "motivo")
    if dv is None:
        raise Rechazo(422, _sin_version(linea))
    tramos = list(dict.fromkeys(post.getlist("tramo")))
    if not tramos:
        raise Rechazo(422, "Elija al menos un tramo.", "tramo")
    vigentes = set(_tramos_de(dv))
    ajenos = [t for t in tramos if t not in vigentes]
    if ajenos:
        raise Rechazo(422, presentacion.tramos_inexistentes(ajenos), "tramo")
    que = post.get("que", "")
    if que not in {valor for valor, *_ in presentacion.QUE_DECLARA}:
        raise Rechazo(422, "Elija qué declara.", "que")
    fecha = _fecha_param(post.get("fecha", ""))
    if fecha is None:
        raise Rechazo(422, "Indique la fecha del hecho.", "fecha")
    if fecha > servicios.hoy_santiago():
        raise Rechazo(422, "La fecha del hecho no puede ser futura.", "fecha")
    motivo = post.get("motivo", "").strip()
    ultimo = crono.ultimo_corte(linea)
    if ultimo and fecha <= ultimo.fecha_corte and not motivo:
        raise Rechazo(
            422,
            "Esa fecha es igual o anterior al último corte de avance emitido: escriba el motivo.",
            "motivo",
        )
    return {"tramos": tramos, "completado": que == "completado", "fecha": fecha, "motivo": motivo}


def _sin_version(linea) -> str:
    return f"La línea {linea.codigo} no tiene una versión de diseño vigente: no se puede declarar."


def _vigente_de(linea):
    return DesignVersion.objects.filter(line=linea, estado="VIGENTE").first()


def _declarar(request, project, linea) -> dict:
    """Declara por el servicio (todo o nada). Devuelve los datos declarados o lanza `Rechazo`."""
    datos = _validar_declaracion(request.POST, linea, _vigente_de(linea))
    try:
        crono.declarar_tramos(
            project, request.user, linea, datos["tramos"], datos["completado"], datos["fecha"],
            motivo=datos["motivo"],
        )  # fmt: skip
    except crono.SinCambio as e:
        mensaje = presentacion.sin_cambio(
            e.tramos, datos["completado"], datos["fecha"].strftime("%d-%m-%Y")
        )
        raise Rechazo(409, mensaje, "tramo") from None
    except crono.TextoDemasiadoLargo as e:
        raise Rechazo(422, str(e), "motivo") from None
    except crono.DatoInvalido:
        # algo cambió entre la validación y el registro (corte o versión nuevos): se repite la validación
        _validar_declaracion(request.POST, linea, _vigente_de(linea))
        raise
    return datos


def _filas_de_tramos(project, linea, dv, hoy, marcados) -> list[dict]:
    """Tramos vigentes en el orden de las tareas del último cronograma y luego del trazado."""
    tramos = _tramos_de(dv)
    tarea_de: dict[str, tuple[int, str]] = {}
    cron = Cronograma.objects.filter(project=project).order_by("-version").first()
    if cron:
        vinculos = (
            VinculoTareaElemento.objects.filter(tarea__cronograma=cron)
            .select_related("tarea")
            .order_by("tarea_id")
        )
        for v in vinculos:
            tarea_de.setdefault(v.jej_id, (v.tarea_id, v.tarea.nombre))
    estados = crono.estados_declarados(linea, hoy)
    filas = []
    sin_tarea = float("inf")
    for i in sorted(tramos, key=lambda t: tarea_de.get(t, (sin_tarea, ""))[0]):
        e = estados.get(i)
        estado = e["estado"] if e else 0
        filas.append(
            {
                "id": i,
                "tarea": tarea_de[i][1] if i in tarea_de else "Sin tarea",
                "estado": estado,
                "estado_texto": ESTADOS_DECLARADOS[estado],
                "ultima": f"{e['fecha']:%d-%m-%Y} · {nombre_persona(e['persona'])}"
                if e
                else "Sin declaraciones",
                "marcado": i in marcados,
            }
        )
    return filas


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("seguimiento.declarar_avance")
def declarar(request, project, rol):
    error, estado, campo, invalido = "", 200, "", False
    lineas = list(Line.objects.filter(project=project).order_by("codigo"))
    hoy = servicios.hoy_santiago()
    if request.method == "POST":
        codigo = request.POST.get("linea", "")
        linea = next((x for x in lineas if x.codigo == codigo), None)
        if linea is None:
            raise Http404
        try:
            datos = _declarar(request, project, linea)
        except Rechazo as r:
            error, estado, campo = r.mensaje, r.estado, r.campo
        else:
            aviso = presentacion.declarado(
                linea.codigo, datos["tramos"], datos["completado"],
                datos["fecha"].strftime("%d-%m-%Y"),
            )  # fmt: skip
            messages.success(request, aviso)
            consulta = {"linea": linea.codigo, "ver": "previa", "fecha": hoy.isoformat()}
            if len(datos["tramos"]) == 1:
                consulta["elemento"] = datos["tramos"][0]
            url = reverse("seg:avance", kwargs={"codigo": project.codigo})
            return redirect(f"{url}?{urlencode(consulta)}")
        marcados = set(request.POST.getlist("tramo"))
        valores = {k: _limpio(request.POST).get(k, "") for k in ("que", "fecha", "motivo")}
    else:
        pedida = request.GET.get("linea", "")
        linea = next((x for x in lineas if x.codigo == pedida), None)
        invalido = bool(pedida) and linea is None
        linea = linea or (lineas[0] if lineas else None)
        marcados = set()
        valores = {"que": "", "fecha": hoy.isoformat(), "motivo": ""}
    dv = _vigente_de(linea) if linea else None
    if request.method != "POST":
        tramo = request.GET.get("tramo", "")
        if tramo and tramo in _tramos_de(dv):
            marcados = {tramo}
        elif tramo:
            invalido = True
    filas = _filas_de_tramos(project, linea, dv, hoy, marcados) if dv else []
    ultimo = crono.ultimo_corte(linea) if linea else None
    no_guardado = None
    if error and not filas:  # sin formulario que reenviar: lo enviado se muestra en lectura
        etiquetas = {valor: etiqueta for valor, etiqueta, _ in presentacion.QUE_DECLARA}
        fecha = _fecha_param(valores["fecha"])
        no_guardado = {
            "tramos": [sin_caracteres_no_permitidos(t)[:64] for t in request.POST.getlist("tramo")],
            "que": etiquetas.get(valores["que"], "Sin elegir"),
            "fecha": fecha.strftime("%d-%m-%Y") if fecha else "Sin indicar",
            "motivo": sin_caracteres_no_permitidos(valores["motivo"]),
        }
    cron = Cronograma.objects.filter(project=project).order_by("-version").first()
    contexto = contexto_base(project, rol, "avance")
    contexto.update(
        {
            "lineas": lineas,
            "linea_sel": linea,
            "dv": dv,
            "filas": filas,
            "ultimo": ultimo,
            "hay_cronograma": cron is not None,
            "hay_fixture": bool(cron and cron.es_fixture),
            "no_guardado": no_guardado,
            "sin_version": _sin_version(linea) if linea and not dv else "",
            "opciones": presentacion.QUE_DECLARA,
            "v": valores,
            "error": error,
            "campo": campo,
            "invalido": invalido,
        }
    )
    return render(request, "seguimiento/declarar.html", contexto, status=estado)
