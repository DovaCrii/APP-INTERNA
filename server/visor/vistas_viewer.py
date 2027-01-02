"""Pantallas de Archivos 3D de SOFOS Viewer (ADR 0054): lista, detalle, emitir, compartir, cerrar, reabrir,
retirar, quitar acceso y la revisión de quien responde.

Toda ruta exige membresía del proyecto (ajeno: 404) y, salvo la lista y la revisión, `visor.publicar` (403 si
falta). La revisión es solo de los destinatarios (404 a los demás). Todo
se busca dentro del proyecto pedido. Los cambios son POST con CSRF y pasan por `visor.emisiones` y
`visor.publicacion`, que vuelven a comprobar permiso y reglas.
"""

from __future__ import annotations

from accounts import invitaciones, roles
from accounts.models import Membership
from core import audit, formato
from core.entradas import tiene_caracter_no_permitido
from django.conf import settings
from django.contrib import messages
from django.db.models import Prefetch, Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_safe
from portal import cargar_vistas
from portal.acceso import pagina_403, vista_proyecto

from visor import emisiones, entrega, publicacion, servicios, sistema, visibilidad
from visor import lecturas_viewer as lecturas
from visor.models import MENSAJE_MAX, ArchivoVisor, Carga, Carpeta, PaqueteVisor, Respuesta
from visor.servicios import MSJ_CERRADO, ErrorVisor, proyecto_cerrado
from visor.vistas import (
    _arbol,
    _entero,
    _membresias,
    _recursos,
    _responder,
    _tamano,
    _vigentes,
)


def _barra(project, rol: str) -> dict:
    return {"proyecto": project, "rol": rol, "seccion": "visor"}


def _publica(rol: str) -> bool:
    return not visibilidad.restringe(rol)


#: filtros del resumen del proyecto (`?estado=`); solo quien publica
FILTROS = (
    ("emitir", "Por emitir"),
    ("revision", "En revisión"),
    ("cargando", "Cargando"),
    ("atencion", "Requiere atención"),
)
#: cargas que se muestran arriba de la lista: sin terminar, fallidas o con el original sin copiar
_EN_CURSO = (Carga.SUBIENDO, *cargar_vistas.ACTIVOS)
#: cargas que «requieren atención»: el mismo criterio en el centro del proyecto y en Inicio
_CON_PROBLEMA = Q(estado=Carga.FALLO) | Q(estado=Carga.PUBLICADA, original_estado=Carga.ATENCION)


def cargas_con_problema(project) -> int:
    if not settings.CARGA_WEB:
        return 0
    return Carga.objects.filter(_CON_PROBLEMA, project=project).count()


def _cargas_del_proyecto(request, project, rol) -> list[dict]:
    if not settings.CARGA_WEB:
        return []
    administra = roles.puede(rol, invitaciones.PERMISO)
    lista = (
        Carga.objects.filter(project=project)
        .filter(Q(estado__in=_EN_CURSO) | _CON_PROBLEMA)
        .select_related("autor", "paquete", "paquete__emision")
        .prefetch_related("archivos")
        .order_by("-creada", "-pk")
    )
    return [cargar_vistas._fila_carga(c, request.user, administra) for c in lista]


def _acciones(project, a, p, estado: str, cerrado: bool) -> tuple[dict, list[dict]]:
    """El botón principal de un archivo y lo que va en «Más», para quien publica."""
    ruta = [project.codigo, a.pk, p.version]
    detalle = {"url": lecturas.url_detalle(p), "texto": "Detalle"}
    if estado == lecturas.RETIRADA:
        return detalle, []
    abrir = None
    if estado != lecturas.NODISP:
        abrir = {"url": reverse("visor:abrir", args=[project.codigo, a.pk]), "texto": "Abrir"}
    emitir = None
    if estado == lecturas.EMITIR and not cerrado:
        emitir = {"url": reverse("visor:emitir", args=ruta), "texto": "Emitir"}
    principal = emitir or abrir or detalle
    mas = [x for x in (abrir, detalle) if x and x is not principal]
    if not cerrado:
        if estado == lecturas.REVISION:
            mas.append(
                {
                    "url": reverse("visor:compartir", args=ruta),
                    "texto": "Compartir con más personas",
                }
            )
        organizar = reverse("visor:organizar", args=[project.codigo, a.pk])
        mas.append({"url": organizar, "texto": "Mover o renombrar"})
    mas.append({"url": reverse("visor:retirar", args=ruta), "texto": "Retirar"})
    return principal, mas


@require_safe
@vista_proyecto("visor.ver")
def lista(request, project, rol):
    """El centro del proyecto: estado, carpetas, cargas y archivos. Quien solo mira ve solo lo emitido a él."""
    publica = _publica(rol)
    carpetas = _arbol(list(Carpeta.objects.filter(project=project)))
    archivos = _vigentes(project, _membresias(request, project))
    if not publica:  # sus carpetas y las superiores; las demás no se nombran
        utiles: set[int] = set()
        for c in carpetas:
            if c.pk in {a.carpeta_id for a in archivos}:
                utiles.update(s.pk for s in c.camino)
        carpetas = [c for c in carpetas if c.pk in utiles]
    retirados = _retirados(project) if publica else []
    archivos = [*archivos, *retirados]  # los retirados, al final de su carpeta
    rutas = {c.pk: "/".join(s.nombre for s in c.camino) for c in carpetas}
    for c in carpetas:
        c.ruta = rutas[c.pk]
        c.cuantos = sum(1 for a in archivos if a.carpeta_id == c.pk)

    filtro = request.GET.get("estado") if publica else None
    if filtro is not None and filtro not in dict(FILTROS):
        raise Http404
    pedida = request.GET.get("carpeta")
    actual = None
    if filtro is None and pedida not in (None, "todas"):  # sin parámetros: «Todas»
        pk = _entero(pedida)
        actual = next((c for c in carpetas if c.pk == pk), None)
        if actual is None:
            raise Http404
    vigentes = {
        p.pk: p
        for p in lecturas.paquetes_de(
            PaqueteVisor.objects.filter(pk__in=[a.vigente.pk for a in archivos])
        )
    }
    estados = {a.pk: lecturas.estado_de(vigentes[a.vigente.pk]) for a in archivos}
    cargas = _cargas_del_proyecto(request, project, rol) if publica else []
    activo = not proyecto_cerrado(project)

    if filtro:
        orden = {c.pk: i for i, c in enumerate(carpetas)}
        clave = {"emitir": lecturas.EMITIR, "revision": lecturas.REVISION}.get(filtro)
        clave = lecturas.NODISP if filtro == "atencion" else clave
        mostrados = sorted(
            (a for a in archivos if estados[a.pk] == clave), key=lambda a: orden[a.carpeta_id]
        )
    elif actual is None:
        orden = {c.pk: i for i, c in enumerate(carpetas)}
        mostrados = sorted(archivos, key=lambda a: orden[a.carpeta_id])
    else:
        mostrados = [a for a in archivos if a.carpeta_id == actual.pk]

    en_curso = [c for c in cargas if c["estado"] in _EN_CURSO]
    con_problema = [c for c in cargas if c["estado"] not in _EN_CURSO]
    visibles = {"cargando": en_curso, "atencion": con_problema, None: cargas}.get(filtro, [])
    resumen = []
    if publica:
        cuenta = {
            "emitir": sum(1 for e in estados.values() if e == lecturas.EMITIR),
            "revision": sum(1 for e in estados.values() if e == lecturas.REVISION),
            "cargando": len(en_curso),
            "atencion": len(con_problema)
            + sum(1 for e in estados.values() if e == lecturas.NODISP),
        }
        resumen = [
            {"clave": k, "texto": t, "cuantos": cuenta[k], "activo": k == filtro}
            for k, t in FILTROS
        ]

    con = lecturas.con_miniatura([vigentes[a.vigente.pk] for a in mostrados])
    # «Ver juntos» aparece cuando hay al menos dos archivos sin retirar que la persona ve
    hay_dos = sum(1 for e in estados.values() if e != lecturas.RETIRADA) >= 2
    filas = []
    for a in mostrados:
        p = vigentes[a.vigente.pk]
        estado = estados[a.pk]
        principal, mas, revision, respondida, mia = None, [], None, False, None
        if publica:
            principal, mas = _acciones(project, a, p, estado, not activo)
        else:
            mia = lecturas.respuesta_de(p, request.user)
            falta = not mia and estado == lecturas.REVISION and activo
            if estado != lecturas.NODISP:
                principal = {
                    "url": reverse("visor:abrir", args=[project.codigo, a.pk]),
                    "texto": "Abrir",
                }
            revision = lecturas.url_revision(p) if mia or falta else None
            respondida = bool(mia)
        falta_respuesta = not publica and not mia and estado == lecturas.REVISION and activo
        sistema_texto = lecturas.texto_sistema(project, p)
        declarar = (
            reverse("visor:sistema_version", args=[project.codigo, a.pk, p.version])
            if publica
            and activo
            and sistema_texto == "Sin declarar"
            and estado != lecturas.RETIRADA
            else ""
        )
        junto, motivo_junto = "", ""
        if hay_dos and project.sistema_nombre and estado != lecturas.RETIRADA:
            motivo_junto = lecturas.motivo_no_combinable(project, p) or ""
            junto = "" if motivo_junto else f"{a.pk}:{p.version}"
        filas.append(
            {
                "sistema": sistema_texto,
                "declarar": declarar,
                "junto": junto,
                "motivo_junto": motivo_junto,
                "es_modelo": a.tipo == "IFC",
                "id": a.pk,
                "nombre": a.nombre,
                "carpeta": rutas.get(a.carpeta_id, "") if actual is None else "",
                "version": p.version,
                "tipo": lecturas.tipo_de(p),
                "icono": lecturas.icono_de(a.tipo),
                "estado": estado,
                "publicado": lecturas.fecha(p.fecha),
                "autor": lecturas.nombre_de(p.autor),
                "tamano": _tamano(p.manifiesto["origen"]["tamano_bytes"]),
                "medidas": f"Extensión: {cargar_vistas._extension(p.manifiesto)} m · Unidad: "
                f"{lecturas.nombre_unidad(p.manifiesto['origen']['unidad_lineal'])}"
                if publica and estado == lecturas.EMITIR
                else "",
                "miniatura": lecturas.url_miniatura(p, con),
                "principal": principal,
                "mas": mas,
                "respuestas": lecturas.conteo_respuestas(p)
                if publica and estado in (lecturas.REVISION, lecturas.CERRADA)
                else "",
                "mia": mia.get_resultado_display()
                if mia
                else ("Falta su respuesta" if falta_respuesta else ""),
                "con_observaciones": bool(mia) and mia.resultado == Respuesta.OBSERVACIONES,
                "respondida": respondida,
                "revision": revision,
            }
        )
    contexto = {
        "barra": _barra(project, rol),
        "project": project,
        "publica": publica,
        "administra": roles.puede(rol, invitaciones.PERMISO),
        "cerrado": "" if activo else MSJ_CERRADO,
        "unidad": project.unidad[0] if project.unidad else "",
        "carpetas": carpetas,
        "actual": actual,
        "todas": actual is None and filtro is None,
        "filtro": filtro,
        "filtro_texto": dict(FILTROS).get(filtro, ""),
        "resumen": resumen,
        "cargas": visibles,
        "carga_web": publica and settings.CARGA_WEB,
        "filas": filas,
        "vacio": not archivos,
        "juntos": any(f["junto"] for f in filas),
        "sin_sistema": hay_dos and not project.sistema_nombre,
        "maximo_juntos": lecturas.MAXIMO_ARCHIVOS,
        "maximo_modelos": lecturas.MAXIMO_IFC,
        "maximo_telefono": lecturas.MAXIMO_ARCHIVOS_TELEFONO,
    }
    return render(request, "viewer/archivos.html", contexto)


def _retirados(project) -> list[ArchivoVisor]:
    """Archivos con todas sus versiones retiradas, con `vigente`: la mayor. Solo para quien publica."""
    versiones = PaqueteVisor.objects.order_by("-version")
    archivos = (
        ArchivoVisor.objects.filter(project=project, paquetes__isnull=False)
        .exclude(
            pk__in=PaqueteVisor.objects.exclude(estado=PaqueteVisor.RETIRADO).values("archivo_id")
        )
        .distinct()
        .prefetch_related(Prefetch("paquetes", queryset=versiones, to_attr="todas"))
        .order_by("clave")
    )
    salida = list(archivos)
    for a in salida:
        a.vigente = a.todas[0]
    return salida


def _enumerar(nombres: list[str]) -> str:
    """«A», «A y B», «A, B y C»."""
    if len(nombres) < 2:
        return "".join(nombres)
    return f"{', '.join(nombres[:-1])} y {nombres[-1]}"


def _archivo(project, pk: int) -> ArchivoVisor:
    a = ArchivoVisor.objects.filter(pk=pk, project=project).select_related("project").first()
    if a is None:
        raise Http404
    return a


def _versiones(archivo: ArchivoVisor) -> list[PaqueteVisor]:
    return list(lecturas.paquetes_de(archivo.paquetes.all()))


def _version(project, archivo: int, version: int):
    """(archivo, versiones, la pedida) de este proyecto y sin retirar; 404 en otro caso."""
    a = _archivo(project, archivo)
    versiones = _versiones(a)
    paquete = next((p for p in versiones if p.version == version), None)
    if paquete is None or paquete.estado == PaqueteVisor.RETIRADO:
        raise Http404
    return a, versiones, paquete


def _volver(project, paquete, **extra):
    url = lecturas.url_detalle(paquete)
    return redirect(url + "".join(f"&{k}={v}" for k, v in extra.items()))


def _historia(versiones, actual) -> list[dict]:
    salida = []
    for p in versiones:
        estado = lecturas.estado_de(p)
        emision = lecturas.emision_de(p)
        if estado == lecturas.RETIRADA:
            texto = lecturas.retiro(p)["motivo"]
        elif estado == lecturas.CERRADA:
            texto = emision.motivo_cierre or f"Cerrada el {lecturas.fecha(emision.cerrada_en)}"
        elif estado == lecturas.REVISION and p.version < versiones[0].version:
            texto = "La ven sus revisores"
        else:
            autor = emision.autor if emision else p.autor
            texto = f"{lecturas.fecha(emision.fecha if emision else p.fecha)} · {lecturas.nombre_de(autor)}"
        enlaza = p.pk != actual.pk and estado != lecturas.RETIRADA
        salida.append(
            {
                "version": p.version,
                "estado": estado,
                "texto": texto,
                "url": lecturas.url_detalle(p) if enlaza else None,
                "actual": p.pk == actual.pk,
            }
        )
    return salida


def _revision_cerrada(request, project, rol, texto: str):
    """La versión dejó de verse mientras se escribía: solo se devuelve lo escrito, sin datos del archivo."""
    contexto = {
        "barra": _barra(project, rol),
        "perdida": True,
        "texto": texto,
        "lista": reverse("visor:visor", args=[project.codigo]),
    }
    return render(request, "viewer/revision.html", contexto, status=422)


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.ver")
def revision(request, project, rol, archivo: int, version: int):
    """La versión y el formulario de respuesta de un destinatario. Quien publica responde en Detalle: no aquí."""
    if _publica(rol):
        if request.method == "POST":
            return pagina_403(request)
        return redirect(lecturas.url_detalle(_version(project, archivo, version)[2]))
    a, _, paquete = _version(project, archivo, version)
    if not any(d.membresia.user_id == request.user.pk for d in lecturas.destinatarios_de(paquete)):
        raise Http404
    emision = lecturas.emision_de(paquete)
    enviado = request.method == "POST"
    texto = emisiones.normalizar_texto(request.POST.get("texto", ""))
    elegido = request.POST.get("resultado", "")
    estado = lecturas.estado_de(paquete)
    if emision.cerrada_en is not None:  # también si además está dañada
        if not enviado:
            raise Http404
        return _revision_cerrada(request, project, rol, texto)
    mia = lecturas.respuesta_de(paquete, request.user)
    errores: dict = {}
    codigo = 200
    if enviado:
        try:
            emisiones.responder(paquete, request.user, elegido, texto)
        except ErrorVisor as e:
            emision.refresh_from_db(fields=["cerrada_en"])
            if emision.cerrada_en is not None:
                return _revision_cerrada(request, project, rol, texto)
            campo = "resultado" if str(e) == emisiones.MSJ_ELEGIR_RESPUESTA else "texto"
            errores, codigo = {f"error_{campo}": str(e)}, 422
        else:
            ok = "corregida" if mia else "enviada"
            return redirect(f"{lecturas.url_revision(paquete)}?ok={ok}")
    elif mia:
        texto, elegido = mia.texto, mia.resultado
    solo_lectura = ""
    if proyecto_cerrado(project):
        solo_lectura = MSJ_CERRADO
    elif estado == lecturas.NODISP:
        solo_lectura = "No disponible: falló la verificación."
    contexto = {
        "barra": _barra(project, rol),
        "archivo": a,
        "p": paquete,
        "estado": estado,
        "mensaje": emision.mensaje,
        "autor": lecturas.nombre_de(emision.autor),
        "fecha": lecturas.fecha(emision.fecha),
        "tipo": lecturas.tipo_de(paquete),
        "miniatura": lecturas.url_miniatura(paquete, lecturas.con_miniatura([paquete])),
        "icono": lecturas.icono_de(a.tipo),
        "abrir": None if estado == lecturas.NODISP else lecturas.url_abrir(paquete),
        "lista": reverse("visor:visor", args=[project.codigo]),
        "solo_lectura": solo_lectura,
        "mia": mia,
        "enviada": formato.fecha_hora_cl(mia.fecha) if mia else "",
        "con_observaciones": bool(mia) and mia.resultado == Respuesta.OBSERVACIONES,
        "confirmacion": {"enviada": "Respuesta enviada.", "corregida": "Corrección guardada."}.get(
            request.GET.get("ok") if mia else None, ""
        ),
        "resultados": Respuesta.RESULTADOS,
        "notas": lecturas.mis_notas(
            paquete, Membership.objects.get(user=request.user, project=project)
        ),
        "elegido": elegido,
        "texto": texto,
        "mensaje_max": MENSAJE_MAX,
        **errores,
    }
    return render(request, "viewer/revision.html", contexto, status=codigo)


@require_safe
@vista_proyecto("visor.publicar")
def detalle(request, project, rol, archivo: int):
    a = _archivo(project, archivo)
    versiones = _versiones(a)
    pedida = request.GET.get("version")
    if pedida is not None:
        numero = _entero(pedida)
        paquete = next((p for p in versiones if p.version == numero), None)
    else:
        paquete = next(
            (p for p in versiones if p.estado != PaqueteVisor.RETIRADO),
            versiones[0] if versiones else None,
        )
    if paquete is None:
        raise Http404
    estado = lecturas.estado_de(paquete)
    contexto = {
        "barra": _barra(project, rol),
        "project": project,
        "archivo": a,
        "p": paquete,
        "estado": estado,
        "lista": reverse("visor:visor", args=[project.codigo]),
    }
    if estado == lecturas.RETIRADA:  # solo la ficha: motivo, fecha y autor; sin abrir ni vista
        contexto["retiro"] = lecturas.retiro(paquete)
        return render(request, "viewer/detalle_retirada.html", contexto)

    emision = lecturas.emision_de(paquete)
    posterior = lecturas.posterior_emitida(versiones, paquete)
    abiertos = lecturas.aperturas([a.pk])
    vistos = abiertos.get((a.pk, paquete.version), {})
    reemplazada = posterior is not None and estado == lecturas.CERRADA
    personas = _personas(paquete, vistos)
    if reemplazada:  # solo quienes respondieron
        personas = [q for q in personas if q["respuesta"]]
    n, m = lecturas.abiertas(paquete, abiertos)
    autor = emision.autor if emision else paquete.autor
    ruta = [project.codigo, a.pk, paquete.version]
    contexto.update(
        {
            "emitida": emision is not None,
            "sistema": lecturas.texto_declaracion(project, paquete),
            "declarar": reverse("visor:sistema_version", args=ruta)
            if project.sistema_nombre and not proyecto_cerrado(project)
            else None,
            "mensaje": emision.mensaje if emision else "",
            "autor": lecturas.nombre_de(autor),
            "fecha": lecturas.fecha(emision.fecha if emision else paquete.fecha),
            "tipo": lecturas.tipo_de(paquete),
            "tamano": _tamano(paquete.manifiesto["origen"]["tamano_bytes"]),
            "miniatura": lecturas.url_miniatura(paquete, lecturas.con_miniatura([paquete])),
            "icono": lecturas.icono_de(a.tipo),
            "aperturas": "Sin emitir"
            if emision is None
            else (f"{n} de {m} la abrieron" if m else "Sin personas"),
            "respuestas": "Sin emitir"
            if emision is None
            else (lecturas.conteo_respuestas(paquete) or "Sin personas"),
            "notas": lecturas.conteo_notas(paquete),
            "personas": personas,
            "con_acceso": m > 0,
            "reemplazada": reemplazada,
            "posterior": posterior,
            "ver_posterior": next(
                (lecturas.url_detalle(p) for p in versiones if p.version == posterior), None
            ),
            "cerrado": proyecto_cerrado(project),
            "puede_quitar": estado in (lecturas.REVISION, lecturas.NODISP),
            "abrir": lecturas.url_abrir(paquete),
            "emitir": reverse("visor:emitir", args=ruta),
            "compartir": reverse("visor:compartir", args=ruta),
            "cerrar": reverse("visor:cerrar", args=ruta),
            "reabrir": reverse("visor:reabrir", args=ruta),
            "retirar": reverse("visor:retirar", args=ruta),
            "ruta": ruta,
            "historia": _historia(versiones, paquete),
            "emitido": request.GET.get("emitido") == "1" and estado == lecturas.REVISION,
        }
    )
    return render(request, "viewer/detalle.html", contexto)


def _vista_respuesta(r: Respuesta) -> dict:
    return {
        "resultado": r.get_resultado_display(),
        "con_observaciones": r.resultado == Respuesta.OBSERVACIONES,
        "fecha": formato.fecha_hora_cl(r.fecha),
        "texto": r.texto,
    }


def _personas(paquete, vistos: dict) -> list[dict]:
    """Quienes tienen acceso y, después, quienes respondieron y ya no lo tienen."""
    respuestas = lecturas.respuestas_de(paquete)
    con_acceso = {d.membresia.user_id: d for d in lecturas.destinatarios_de(paquete)}
    quienes = [(d.membresia_id, d.membresia.user) for d in con_acceso.values()]
    quienes += [(None, rs[-1].autor) for u, rs in respuestas.items() if u not in con_acceso]
    salida = []
    for mid, u in quienes:
        primera, ultima = vistos.get(u.pk, (None, None))
        propias = [_vista_respuesta(r) for r in respuestas.get(u.pk, [])]
        salida.append(
            {
                "mid": mid,
                "sin_acceso": mid is None,
                "nombre": lecturas.nombre_de(u),
                "usuario": u.username,
                "primera": formato.fecha_hora_cl(primera) if primera else "",
                "ultima": formato.fecha_hora_cl(ultima) if ultima else "",
                "respuesta": propias[-1] if propias else None,
                "anteriores": propias[:-1][::-1],
            }
        )
    return salida


def _resumen(nombres: list[str]) -> str:
    if not nombres:
        return "nadie"
    if len(nombres) > 2:
        return f"{nombres[0]}, {nombres[1]} y {len(nombres) - 2} más"
    return " y ".join(nombres)


def _nombres_con_acceso(paquete) -> list[str]:
    return [lecturas.nombre_de(d.membresia.user) for d in lecturas.destinatarios_de(paquete)]


def _elegidos(request, project) -> list[Membership]:
    """Las membresías marcadas; una que no es de este proyecto rechaza todo el envío."""
    ids = {_entero(x) for x in request.POST.getlist("revisor")}
    membresias = list(Membership.objects.filter(pk__in=ids, project=project))
    if len(membresias) != len(ids):
        raise ErrorVisor(emisiones.MSJ_NO_REVISOR)
    return membresias


def _formulario_emision(request, project, rol, a, versiones, paquete, compartir: bool):
    revisores = list(emisiones.revisores(project))
    con_acceso = (
        {d.membresia_id for d in lecturas.destinatarios_de(paquete)} if compartir else set()
    )
    candidatos = [m for m in revisores if m.pk not in con_acceso]
    error, estado = "", 200
    mensaje = request.POST.get("mensaje", "")
    if request.method == "POST":
        marcados = {int(x) for x in request.POST.getlist("revisor") if x.isascii() and x.isdigit()}
        try:
            elegidos = _elegidos(request, project)
            if compartir:
                emisiones.compartir(lecturas.emision_de(paquete), request.user, elegidos)
                return _volver(project, paquete)
            emisiones.emitir(paquete, request.user, elegidos, mensaje)
            return _volver(project, paquete, emitido=1)
        except ErrorVisor as e:
            error, estado = str(e), 422
    elif compartir:
        marcados = set()
    else:  # una versión nueva trae marcados los revisores de la anterior emitida
        anterior = next(
            (
                p
                for p in versiones
                if p.version < paquete.version and lecturas.emision_de(p) is not None
            ),
            None,
        )
        marcados = (
            {d.membresia_id for d in lecturas.destinatarios_de(anterior)} if anterior else set()
        )
    cierra = [
        p.version
        for p in versiones
        if p.version < paquete.version
        and lecturas.emision_de(p) is not None
        and lecturas.emision_de(p).cerrada_en is None
    ]
    filas = [
        {
            "id": m.pk,
            "nombre": lecturas.nombre_de(m.user),
            "usuario": m.user.username,
            "marcado": m.pk in marcados,
        }
        for m in candidatos
    ]
    contexto = {
        "barra": _barra(project, rol),
        "project": project,
        "archivo": a,
        "p": paquete,
        "compartir": compartir,
        "revisores": filas,
        "hay_revisores": bool(revisores),
        "ya": _enumerar(_nombres_con_acceso(paquete)) if compartir else "",
        "n": sum(1 for f in filas if f["marcado"]),
        "mensaje": mensaje,
        "mensaje_max": MENSAJE_MAX,
        "error": error,
        "cierra": sorted(cierra),
        "notas_anteriores": lecturas.abiertas_anteriores(paquete),
        "es_admin": rol == "ADMIN",
        "miniatura": lecturas.url_miniatura(paquete, lecturas.con_miniatura([paquete])),
        "icono": lecturas.icono_de(a.tipo),
        "detalle": lecturas.url_detalle(paquete),
    }
    return render(request, "viewer/emitir.html", contexto, status=estado)


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.publicar")
def emitir(request, project, rol, archivo: int, version: int):
    a, versiones, paquete = _version(project, archivo, version)
    if request.method != "POST" and (
        proyecto_cerrado(project)
        or lecturas.estado_de(paquete) != lecturas.EMITIR
        or lecturas.posterior_emitida(versiones, paquete) is not None
    ):
        return redirect(lecturas.url_detalle(paquete))
    return _formulario_emision(request, project, rol, a, versiones, paquete, False)


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.publicar")
def compartir(request, project, rol, archivo: int, version: int):
    a, versiones, paquete = _version(project, archivo, version)
    if lecturas.emision_de(paquete) is None:
        raise Http404
    if lecturas.estado_de(paquete) != lecturas.REVISION or proyecto_cerrado(project):
        return redirect(lecturas.url_detalle(paquete))  # nada que compartir
    return _formulario_emision(request, project, rol, a, versiones, paquete, True)


def _confirmacion(request, project, rol, paquete, datos: dict, estado: int = 200):
    contexto = {
        "barra": _barra(project, rol),
        "p": paquete,
        "archivo": paquete.archivo,
        "miniatura": lecturas.url_miniatura(paquete, lecturas.con_miniatura([paquete])),
        "icono": lecturas.icono_de(paquete.archivo.tipo),
        "detalle": lecturas.url_detalle(paquete),
        **datos,
    }
    return render(request, "viewer/confirmar.html", contexto, status=estado)


def _accion(request, project, rol, paquete, datos: dict, hacer):
    """GET pide confirmación; POST ejecuta `hacer()`. Un rechazo vuelve con el motivo y 422."""
    if request.method == "POST":
        try:
            hacer()
        except ErrorVisor as e:
            return _confirmacion(request, project, rol, paquete, {**datos, "error": str(e)}, 422)
        return _volver(project, paquete)
    return _confirmacion(request, project, rol, paquete, datos)


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.publicar")
def cerrar(request, project, rol, archivo: int, version: int):
    _, _, paquete = _version(project, archivo, version)
    emision = lecturas.emision_de(paquete)
    if emision is None:
        raise Http404
    datos = {
        "que": "cerrar",
        "titulo": "Cerrar revisión",
        "verbo": "Cerrar revisión",
        "nombres": _resumen(_nombres_con_acceso(paquete)),
    }
    return _accion(
        request, project, rol, paquete, datos, lambda: emisiones.cerrar(emision, request.user)
    )


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.publicar")
def reabrir(request, project, rol, archivo: int, version: int):
    _, _, paquete = _version(project, archivo, version)
    emision = lecturas.emision_de(paquete)
    if emision is None:
        raise Http404
    if request.method != "POST" and proyecto_cerrado(project):
        return redirect(lecturas.url_detalle(paquete))
    datos = {
        "que": "reabrir",
        "titulo": "Reabrir revisión",
        "verbo": "Reabrir",
        "nombres": _resumen(_nombres_con_acceso(paquete)),
    }
    return _accion(
        request, project, rol, paquete, datos, lambda: emisiones.reabrir(emision, request.user)
    )


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.publicar")
def retirar(request, project, rol, archivo: int, version: int):
    a, _, paquete = _version(project, archivo, version)
    datos = {"que": "retirar", "titulo": "Retirar versión", "verbo": "Retirar versión"}
    if request.method != "POST":
        return _confirmacion(request, project, rol, paquete, datos)
    motivo = request.POST.get("motivo", "").strip()
    datos["motivo"] = motivo
    if not motivo or tiene_caracter_no_permitido(motivo):
        datos["error_motivo"] = "Escriba el motivo."
        return _confirmacion(request, project, rol, paquete, datos, 422)
    return _accion(
        request,
        project,
        rol,
        paquete,
        datos,
        lambda: publicacion.retirar(a, paquete.version, request.user, motivo),
    )


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.publicar")
def quitar(request, project, rol, archivo: int, version: int, mid: int):
    _, _, paquete = _version(project, archivo, version)
    emision = lecturas.emision_de(paquete)
    membresia = next(
        (d.membresia for d in lecturas.destinatarios_de(paquete) if d.membresia_id == mid), None
    )
    if membresia is None or membresia.project_id != project.pk:
        raise Http404
    datos = {
        "que": "quitar",
        "titulo": "Quitar acceso",
        "verbo": "Quitar acceso",
        "persona": lecturas.nombre_de(membresia.user),
    }
    return _accion(
        request,
        project,
        rol,
        paquete,
        datos,
        lambda: emisiones.quitar_acceso(emision, request.user, membresia),
    )


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.publicar")
def sistema_version(request, project, rol, archivo: int, version: int):
    """Declarar o corregir si esta versión está en el sistema del proyecto (ADR 0056)."""
    a, _, paquete = _version(project, archivo, version)
    if request.method != "POST" and (proyecto_cerrado(project) or not project.sistema_nombre):
        return redirect(lecturas.url_detalle(paquete))
    anterior = lecturas.declaracion_de(paquete)
    elegido = request.POST.get("en_sistema", "")
    if request.method != "POST" and anterior is not None:
        elegido = "si" if anterior else "no"
    motivo = request.POST.get("motivo", "").strip()
    error, estado = "", 200
    if request.method == "POST":
        try:
            sistema.corregir(paquete, request.user, {"si": True, "no": False}.get(elegido), motivo)
        except ErrorVisor as e:
            error, estado = str(e), 422
        else:
            return redirect(lecturas.url_detalle(paquete))
    contexto = {
        "barra": _barra(project, rol),
        "project": project,
        "archivo": a,
        "p": paquete,
        "elegido": elegido,
        "motivo": motivo,
        "motivo_max": MENSAJE_MAX,
        "error": error,
        "detalle": lecturas.url_detalle(paquete),
    }
    return render(request, "viewer/sistema_version.html", contexto, status=estado)


# --- ver juntos (ADR 0056) ------------------------------------------------------------------------

#: más direcciones que esto ni se miran (política de interfaz; el máximo real es `MAXIMO_ARCHIVOS`)
_PEDIDOS_MAX = 16


def _pedidos(request) -> list[tuple[int, int]]:
    """Los `v=<archivo>:<versión>` de la dirección; 404 si alguno no tiene esa forma."""
    pedidos = request.GET.getlist("v")
    if len(pedidos) > _PEDIDOS_MAX:
        raise Http404
    salida = []
    for texto in pedidos:
        archivo, _, version = texto.partition(":")
        salida.append((_entero(archivo), _entero(version)))
    return salida


def _impedimentos(project, elegidos) -> list[dict]:
    """Por qué esas versiones (ya visibles para la persona) no se pueden ver juntas; vacío si se puede."""
    salida = []
    if len({p.archivo_id for p in elegidos}) < len(elegidos):
        salida.append({"texto": "Un archivo solo puede estar una vez."})
    if len(elegidos) > lecturas.MAXIMO_ARCHIVOS:
        salida.append({"texto": f"Se pueden ver hasta {lecturas.MAXIMO_ARCHIVOS} archivos juntos."})
    if sum(1 for p in elegidos if p.archivo.tipo == "IFC") > lecturas.MAXIMO_IFC:
        salida.append({"texto": f"Se pueden ver hasta {lecturas.MAXIMO_IFC} modelos juntos."})
    for p in elegidos:
        if motivo := lecturas.motivo_no_combinable(project, p):
            salida.append(
                {
                    "nombre": p.archivo.nombre,
                    "version": p.version,
                    "texto": motivo,
                    "abrir": lecturas.url_abrir(p) if p.estado == PaqueteVisor.PUBLICADO else None,
                }
            )
    if not salida and lecturas.caja_excesiva(elegidos):
        salida.append(
            {"texto": "Los archivos quedan demasiado lejos entre sí. Revise el sistema declarado."}
        )
    return salida


@require_safe
@vista_proyecto("visor.ver")
def juntos(request, project, rol):
    """La página del visor con varios archivos. Todo lo que no se ve responde el mismo 404, sin decir cuál."""
    pedidos = _pedidos(request)
    if not pedidos:
        return _ir_al_proyecto(project)
    membresias = _membresias(request, project)
    visibles = lecturas.paquetes_de(
        visibilidad.visibles(PaqueteVisor.objects.filter(archivo__project=project), membresias)
    )
    elegidos = []
    for archivo, version in pedidos:
        paquete = visibles.filter(archivo_id=archivo, version=version).first()
        if paquete is None:
            raise Http404
        elegidos.append(paquete)
    if len(elegidos) == 1:  # uno solo se abre como siempre, con su registro
        return redirect(lecturas.url_abrir(elegidos[0]))
    lista_url = reverse("visor:visor", args=[project.codigo])
    if impedimentos := _impedimentos(project, elegidos):
        contexto = {
            "barra": _barra(project, rol),
            "project": project,
            "impedimentos": impedimentos,
            "lista": lista_url,
        }
        return render(request, "viewer/juntos_no.html", contexto, status=422)

    recursos = _recursos()
    if recursos and request.method == "GET":  # la apertura de CADA archivo
        for p in elegidos:
            audit.registrar(
                "ARCHIVO_3D_ABIERTO",
                "ArchivoVisor",
                p.archivo_id,
                actor=request.user,
                proyecto=project,
                despues={"version": p.version},
            )
            entrega.marcar_abierto(request, p)
    vigentes = [a.vigente for a in _vigentes(project, membresias)]
    contexto = {
        "nombre": f"{len(elegidos)} archivos",
        "carpeta": "el proyecto",
        "ruta": project.codigo,
        "raiz": "Proyecto",
        "fixture": "true" if any(p.manifiesto["es_fixture"] for p in elegidos) else "false",
        "ultima": "true",
        "usuario": request.user.get_username(),
        "marca_agua": f"{request.user.get_username()} · {formato.fecha_hora_cl(timezone.now())[:10]}"
        if visibilidad.restringe(rol)
        else "",
        "volver": lista_url,
        "ingreso": reverse("portal:ingresar"),
        "recursos": recursos,
        "conjunto": lecturas.datos_conjunto(
            project, vigentes, elegidos, lambda p: _responder(request, project, rol, p)
        ),
    }
    return render(request, "visor/pagina.html", contexto, status=200 if recursos else 503)


# --- organizar (adenda 2, B): formularios sin JavaScript ------------------------------------------


def _rutas(project) -> list[tuple[int, str]]:
    arbol = _arbol(list(Carpeta.objects.filter(project=project)))
    return [(c.pk, "/".join(s.nombre for s in c.camino)) for c in arbol]


def _carpeta(project, pk) -> Carpeta:
    c = Carpeta.objects.filter(project=project, pk=pk).first()
    if c is None:
        raise Http404
    return c


def _ir_al_proyecto(project, carpeta_id=None):
    url = reverse("visor:visor", args=[project.codigo])
    return redirect(f"{url}?carpeta={carpeta_id}" if carpeta_id else url)


def _organizar_form(request, project, rol, datos: dict, hacer, estado=200):
    """GET muestra; POST ejecuta `hacer()` (que responde con una redirección). Un rechazo vuelve con 422."""
    if proyecto_cerrado(project):
        if request.method != "POST":
            return _ir_al_proyecto(project)
    error = ""
    if request.method == "POST":
        try:
            return hacer()
        except ErrorVisor as e:
            error, estado = str(e), 422
    contexto = {"barra": _barra(project, rol), "project": project, "error": error, **datos}
    return render(request, "viewer/organizar.html", contexto, status=estado)


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.publicar")
def organizar(request, project, rol, archivo: int):
    a = _archivo(project, archivo)
    nombre = request.POST.get("nombre", a.nombre).strip()
    elegida = _entero(request.POST["carpeta"]) if "carpeta" in request.POST else a.carpeta_id

    def hacer():
        destino = _carpeta(project, elegida)
        servicios.organizar_archivo(a, request.user, nombre, destino)
        messages.success(request, "Cambios guardados.")
        return _ir_al_proyecto(project, destino.pk)

    datos = {
        "que": "archivo",
        "titulo": "Mover o renombrar",
        "archivo": a,
        "nombre": nombre,
        "carpetas": _rutas(project),
        "elegida": elegida,
    }
    return _organizar_form(request, project, rol, datos, hacer)


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.publicar")
def carpeta_nueva(request, project, rol):
    nombre = request.POST.get("nombre", "").strip()
    superior = _entero(request.POST.get("superior", "")) if request.POST.get("superior") else None

    def hacer():
        padre = _carpeta(project, superior) if superior else None
        c = servicios.crear_carpeta(project, request.user, nombre, padre)
        messages.success(request, f"Carpeta «{c.nombre}» creada.")
        return _ir_al_proyecto(project, c.pk)

    datos = {
        "que": "nueva",
        "titulo": "Nueva carpeta",
        "nombre": nombre,
        "carpetas": _rutas(project),
        "elegida": superior,
    }
    return _organizar_form(request, project, rol, datos, hacer)


@require_http_methods(["GET", "HEAD", "POST"])
@vista_proyecto("visor.publicar")
def carpeta_renombrar(request, project, rol, carpeta: int):
    c = _carpeta(project, carpeta)
    nombre = request.POST.get("nombre", c.nombre).strip()

    def hacer():
        servicios.renombrar_carpeta(c, request.user, nombre)
        messages.success(request, "Carpeta renombrada.")
        return _ir_al_proyecto(project, c.pk)

    datos = {"que": "carpeta", "titulo": "Renombrar carpeta", "carpeta": c, "nombre": nombre}
    return _organizar_form(request, project, rol, datos, hacer)
