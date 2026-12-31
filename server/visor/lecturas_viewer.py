"""Lecturas de las pantallas de SOFOS Viewer (ADR 0054). Solo lee.

La visibilidad sale de `visor.visibilidad` (única regla). La ficha de una versión retirada es la excepción: la
ven solo quienes publican, con una consulta aparte y sin abrirla; quien llama ya comprobó `visor.publicar`.
"""

from __future__ import annotations

from accounts import roles
from accounts.models import Membership
from core import formato
from core.models import AuditEvent
from django.db.models import Prefetch
from django.urls import reverse
from projects.unidades import UNIDADES, mismo_factor

from visor import visibilidad
from visor.consultas import TIPOS
from visor.models import Destinatario, MiniaturaPaquete, PaqueteVisor, Respuesta

EMITIR, REVISION, CERRADA, RETIRADA, NODISP = "emitir", "revision", "cerrada", "retirada", "nodisp"


def fecha(valor) -> str:
    return formato.fecha_hora_cl(valor)[:10]


def nombre_de(usuario) -> str:
    return usuario.get_full_name() or usuario.username


def nombre_unidad(unidad_lineal: dict) -> str:
    """El nombre se decide por el factor; uno desconocido se muestra como lo trae el manifiesto, con su factor."""
    factor = unidad_lineal["factor_a_m"]
    for nombre, f in UNIDADES.values():
        if mismo_factor(factor, f):
            return nombre
    texto = formato.copia_tecnica(factor).replace(".", ",")
    return f"{unidad_lineal['nombre']} ({texto} m por unidad)"


def emision_de(paquete):
    return getattr(paquete, "emision", None)


def estado_de(paquete) -> str:
    if paquete.estado == PaqueteVisor.RETIRADO:
        return RETIRADA
    if paquete.estado == PaqueteVisor.DANADO:
        return NODISP
    emision = emision_de(paquete)
    if emision is None:
        return EMITIR
    return CERRADA if emision.cerrada_en else REVISION


def posterior_emitida(versiones, paquete) -> int | None:
    """La versión posterior ya emitida y no retirada más alta: la misma regla que impide emitir o reabrir."""
    posteriores = [
        v.version
        for v in versiones
        if v.version > paquete.version
        and v.estado != PaqueteVisor.RETIRADO
        and emision_de(v) is not None
    ]
    return max(posteriores, default=None)


def paquetes_de(consulta=None):
    """Con todo lo que las pantallas leen de cada versión, de la mayor a la menor."""
    consulta = PaqueteVisor.objects.all() if consulta is None else consulta
    destinatarios = Destinatario.objects.select_related("membresia__user").order_by(
        "membresia__user__username"
    )
    respuestas = Respuesta.objects.select_related("autor").order_by("pk")
    return (
        consulta.select_related("archivo__project", "autor", "emision__autor")
        .prefetch_related(
            Prefetch("emision__destinatarios", queryset=destinatarios),
            Prefetch("emision__respuestas", queryset=respuestas),
        )
        .order_by("-version")
    )


def destinatarios_de(paquete) -> list:
    emision = emision_de(paquete)
    return list(emision.destinatarios.all()) if emision else []


def respuestas_de(paquete) -> dict:
    """{autor: [sus respuestas, de la primera a la vigente]} de esta versión."""
    emision = emision_de(paquete)
    salida: dict = {}
    for r in emision.respuestas.all() if emision else []:
        salida.setdefault(r.autor_id, []).append(r)
    return salida


def respuesta_de(paquete, usuario) -> Respuesta | None:
    """La vigente de esa persona; las de las demás no salen de aquí."""
    propias = respuestas_de(paquete).get(usuario.pk)
    return propias[-1] if propias else None


def conteo_respuestas(paquete) -> str:
    """«Respondieron n de m · k con observaciones», de las personas con acceso actual; "" sin ellas."""
    quienes = [d.membresia.user_id for d in destinatarios_de(paquete)]
    if not quienes:
        return ""
    todas = respuestas_de(paquete)
    vigentes = [todas[u][-1] for u in quienes if u in todas]
    texto = f"Respondieron {len(vigentes)} de {len(quienes)}"
    k = sum(1 for r in vigentes if r.resultado == Respuesta.OBSERVACIONES)
    return f"{texto} · {k} con observaciones" if k else texto


def aperturas(ids_archivo) -> dict:
    """{(archivo, versión): {usuario: (primera, última)}} según la auditoría de aperturas."""
    salida: dict = {}
    filas = (
        AuditEvent.objects.filter(
            accion="ARCHIVO_3D_ABIERTO",
            objeto_tipo="ArchivoVisor",
            objeto_id__in=[str(i) for i in ids_archivo],
        )
        .order_by("pk")
        .values_list("objeto_id", "actor_id", "despues", "ts")
    )
    for objeto, actor, despues, ts in filas:
        por_persona = salida.setdefault((int(objeto), despues["version"]), {})
        primera = por_persona.get(actor, (ts, ts))[0]
        por_persona[actor] = (primera, ts)
    return salida


def abiertas(paquete, abiertos: dict) -> tuple[int, int]:
    """(cuántas personas con acceso la abrieron, cuántas tienen acceso)."""
    quienes = [d.membresia.user_id for d in destinatarios_de(paquete)]
    vistos = abiertos.get((paquete.archivo_id, paquete.version), {})
    return sum(1 for u in quienes if u in vistos), len(quienes)


def retiro(paquete) -> dict:
    """Motivo, fecha y autor del retiro, según la auditoría."""
    evento = (
        AuditEvent.objects.filter(
            accion="PAQUETE_RETIRADO", objeto_tipo="PaqueteVisor", objeto_id=str(paquete.pk)
        )
        .select_related("actor")
        .order_by("-pk")
        .first()
    )
    if evento is None:
        return {"motivo": "", "fecha": "", "autor": ""}
    return {
        "motivo": evento.despues.get("motivo", ""),
        "fecha": fecha(evento.ts),
        "autor": nombre_de(evento.actor) if evento.actor else "",
    }


def con_miniatura(paquetes) -> set[int]:
    """De esas versiones, las que muestran miniatura: ni dañadas ni retiradas."""
    ids = [p.pk for p in paquetes if p.estado == PaqueteVisor.PUBLICADO]
    return set(
        MiniaturaPaquete.objects.filter(paquete__in=ids).values_list("paquete_id", flat=True)
    )


def url_miniatura(paquete, con: set[int]) -> str | None:
    if paquete.pk not in con:
        return None
    return reverse("visor:miniatura", args=[paquete.archivo.project.codigo, paquete.uuid])


def url_abrir(paquete) -> str:
    codigo = paquete.archivo.project.codigo
    return f"{reverse('visor:abrir', args=[codigo, paquete.archivo_id])}?version={paquete.version}"


def url_detalle(paquete) -> str:
    codigo = paquete.archivo.project.codigo
    return (
        f"{reverse('visor:detalle', args=[codigo, paquete.archivo_id])}?version={paquete.version}"
    )


def url_revision(paquete) -> str:
    codigo = paquete.archivo.project.codigo
    return reverse("visor:revision", args=[codigo, paquete.archivo_id, paquete.version])


def icono_de(tipo: str) -> str:
    return "nube" if tipo == "NUBE" else "elementos"


def tipo_de(paquete) -> str:
    return f"{TIPOS[paquete.archivo.tipo]} {paquete.manifiesto['origen']['formato']}"


def _fila_inicio(paquete, abiertos, con, clave, usuario) -> dict:
    """Una fila o el destacado de Inicio. `clave`: fecha por la que se ordena."""
    emision = emision_de(paquete)
    autor = emision.autor if emision else paquete.autor
    n, m = abiertas(paquete, abiertos)
    mia = respuesta_de(paquete, usuario)
    return {
        "nombre": paquete.archivo.nombre,
        "proyecto": paquete.archivo.project.nombre,
        "version": paquete.version,
        "autor": nombre_de(autor),
        "fecha": fecha(clave),
        "orden": clave,
        "mensaje": emision.mensaje if emision else "",
        "estado": estado_de(paquete),
        "abiertas": f"{n} de {m} la abrieron",
        "respuestas": conteo_respuestas(paquete),
        "resultado": mia.get_resultado_display() if mia else "",
        "con_observaciones": bool(mia) and mia.resultado == Respuesta.OBSERVACIONES,
        "abierta": usuario.pk in abiertos.get((paquete.archivo_id, paquete.version), {}),
        "revision": url_revision(paquete),
        "miniatura": url_miniatura(paquete, con),
        "icono": icono_de(paquete.archivo.tipo),
        "abrir": url_abrir(paquete),
        "detalle": url_detalle(paquete),
        "emitir": reverse(
            "visor:emitir",
            args=[paquete.archivo.project.codigo, paquete.archivo_id, paquete.version],
        ),
    }


def inicio(usuario) -> dict:
    """Las listas de Inicio. Quien revisa no ve lo suyo por emitir; lo dañado nunca es «Por revisar».

    «Por revisar» dura hasta responder y solo cuenta proyectos activos; lo respondido va a «Respondidas».
    """
    membresias = list(Membership.objects.filter(user=usuario))
    membresias = [m for m in membresias if roles.puede(m.rol, "visor.ver")]
    revisa = [m for m in membresias if visibilidad.restringe(m.rol)]
    publica = [m.project_id for m in membresias if not visibilidad.restringe(m.rol)]

    emitidas = list(
        paquetes_de(
            visibilidad.visibles(
                PaqueteVisor.objects.filter(archivo__project_id__in=[m.project_id for m in revisa]),
                revisa,
            )
        )
    )
    propias = list(
        paquetes_de(
            PaqueteVisor.objects.filter(archivo__project_id__in=publica).exclude(
                estado=PaqueteVisor.RETIRADO
            )
        )
    )
    abiertos = aperturas({p.archivo_id for p in [*emitidas, *propias]})
    con = con_miniatura([*emitidas, *propias])

    def fila(p, clave):
        return _fila_inicio(p, abiertos, con, clave, usuario)

    revisar, no_disponibles, emitir, revision, atencion = [], [], [], [], []
    respondidas = []
    vistos: set[int] = set()
    for p in emitidas:  # la mayor versión visible de cada archivo
        if p.archivo_id in vistos:
            continue
        vistos.add(p.archivo_id)
        if p.estado == PaqueteVisor.DANADO:
            no_disponibles.append(fila(p, p.emision.fecha))
        elif respuesta_de(p, usuario) is not None:
            respondidas.append(fila(p, p.emision.fecha))
        elif p.archivo.project.estado == "ACTIVO":
            revisar.append(fila(p, p.emision.fecha))
    ultimos: set[int] = set()
    for p in propias:
        ultima = p.archivo_id not in ultimos
        ultimos.add(p.archivo_id)
        estado = estado_de(p)
        if ultima and estado == NODISP:
            atencion.append(fila(p, p.fecha))
        elif ultima and estado == EMITIR and p.archivo.project.estado == "ACTIVO":
            emitir.append(fila(p, p.fecha))
        elif estado == REVISION:
            revision.append(fila(p, p.emision.fecha))
    listas = {
        "revisar": revisar,
        "emitir": emitir,
        "revision": revision,
        "no_disponibles": no_disponibles,
        "atencion": atencion,
        "respondidas": respondidas,
    }
    for lista in listas.values():
        lista.sort(key=lambda f: f["orden"], reverse=True)
    return listas
