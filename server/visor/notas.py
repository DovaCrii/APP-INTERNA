"""Notas ancladas a una versión (ADR 0057): visibilidad, permisos y cambios.

La nota no modifica el modelo y pertenece a la versión donde se creó. `visibles` es la única regla de
quién ve qué; `acciones_de`, la única de qué puede hacer. Todo cambio toma el bloqueo del archivo.
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid as uuidlib
from dataclasses import dataclass

from accounts.models import Membership
from core import audit
from django.db import IntegrityError, transaction
from django.db.models import Prefetch, Q
from django.utils import timezone
from jej_kernel import contratos

from visor import publicacion, visibilidad
from visor.emisiones import _texto_admitido, normalizar_texto
from visor.models import (
    MENSAJE_MAX,
    ArchivoVisor,
    Destinatario,
    EventoNota,
    Nota,
    PaqueteVisor,
)
from visor.servicios import MSJ_CERRADO, ErrorVisor, proyecto_cerrado

MSJ_CAMBIO = "La nota cambió. Revise la versión actual."
MSJ_NO_PUEDE = "No puede hacer eso con esta nota."
MSJ_NO_CREA = "No puede crear notas en esta versión."
MSJ_SIN_TEXTO = "Escriba la nota."
MSJ_LARGO = f"La nota admite hasta {MENSAJE_MAX} caracteres de texto."
MSJ_MOTIVO = "Escriba el motivo."
MSJ_ELEMENTO = "Este elemento no tiene un identificador único. Use un punto."
MSJ_FORMATO = "La nota no cumple el formato."
QUE_NO_DEMUESTRA = [
    "Las posiciones son locales del paquete, en metros: no son E/N/EL validados.",
    "La nota no modifica el modelo ni comprueba que algo se haya corregido.",
]
_ARCHIVO_ELEMENTOS = "elementos.json"


class NotaNoVisible(Exception):
    """Se responde el mismo 404 que si no existiera."""


class NotaCambiada(ErrorVisor):
    """Otra pestaña o persona la cambió (409)."""


def codigo_de(nota: Nota) -> str:
    """Código visible; no es correlativo, que revelaría cuántas notas hay."""
    return f"N-{nota.uuid.hex[:6].upper()}"


def visibles(paquete: PaqueteVisor, membresia: Membership):
    """Las notas que esa persona ve al abrir `paquete` (regla única, ficha §4.2)."""
    if paquete.estado != PaqueteVisor.PUBLICADO or not visibilidad.ve(membresia, paquete):
        return Nota.objects.none()
    notas = Nota.objects.filter(
        paquete__archivo_id=paquete.archivo_id, paquete__version__lte=paquete.version
    ).exclude(paquete__estado=PaqueteVisor.RETIRADO)
    propia = Q(autor_id=membresia.user_id)
    if not visibilidad.restringe(membresia.rol):
        return notas.filter(~Q(estado=Nota.BORRADOR) | propia)
    # destinatario vigente en la versión de origen, aunque esté cerrada
    emitidos = Destinatario.objects.filter(membresia_id=membresia.pk).values("emision__paquete_id")
    return notas.filter(propia | Q(compartida=True)).filter(paquete_id__in=emitidos)


@dataclass(frozen=True)
class Contexto:
    """Lo que decide los permisos, leído una vez para cualquier número de notas."""

    membresia: Membership
    publica: bool
    cerrado: bool
    #: emisiones abiertas donde la persona es destinataria: ids de paquete
    abiertas: frozenset

    def puede_editar(self, paquete: PaqueteVisor) -> bool:
        """Crear, editar o enviar en esa versión."""
        if self.cerrado or paquete.estado != PaqueteVisor.PUBLICADO:
            return False
        return self.publica or paquete.pk in self.abiertas


def contexto(membresia: Membership, project) -> Contexto:
    abiertas = Destinatario.objects.filter(
        membresia_id=membresia.pk, emision__cerrada_en__isnull=True
    ).values_list("emision__paquete_id", flat=True)
    return Contexto(
        membresia=membresia,
        publica=not visibilidad.restringe(membresia.rol),
        cerrado=proyecto_cerrado(project),
        abiertas=frozenset(abiertas),
    )


def acciones_de(nota: Nota, ctx: Contexto) -> list[str]:
    """`nota` con su `paquete` cargado. D3: publicar resuelve, descarta y reabre; el autor descarta la suya."""
    if ctx.cerrado:
        return []
    propia = nota.autor_id == ctx.membresia.user_id
    if nota.estado == Nota.BORRADOR:
        if not propia:
            return []
        return (["editar", "enviar"] if ctx.puede_editar(nota.paquete) else []) + ["borrar"]
    salida = []
    if ctx.publica:
        if nota.estado == Nota.ABIERTA:
            salida += ["resolver", "descartar"]
        else:
            salida.append("reabrir")
        salida.append("dejar" if nota.compartida else "compartir")
    elif propia and nota.estado == Nota.ABIERTA and nota.paquete_id in ctx.abiertas:
        salida.append("descartar")
    return salida


def listar(paquete: PaqueteVisor, membresia: Membership):
    """Con todo lo que se muestra: el número de consultas no crece con las notas."""
    eventos = EventoNota.objects.order_by("pk")
    return (
        visibles(paquete, membresia)
        .select_related("paquete", "autor")
        .prefetch_related(Prefetch("eventos", queryset=eventos))
        .order_by("creada", "pk")
    )


# --- contenido -------------------------------------------------------------------------------------------


def leer_json(cuerpo: bytes) -> dict:
    """El pedido; `NaN`, `Infinity` y números que desbordan se rechazan (Python los acepta)."""

    def rechazar(_):
        raise ErrorVisor(MSJ_FORMATO)

    def finito(texto: str) -> float:
        valor = float(texto)
        if not math.isfinite(valor):
            raise ErrorVisor(MSJ_FORMATO)
        return valor

    def entero(texto: str) -> int:
        finito(texto)  # un entero que no cabe en float64 sería Infinity en el navegador
        return int(texto)

    try:
        datos = json.loads(
            cuerpo.decode("utf-8"),
            parse_constant=rechazar,
            parse_float=finito,
            parse_int=entero,
        )
    except (UnicodeDecodeError, ValueError, RecursionError) as e:
        raise ErrorVisor(MSJ_FORMATO) from e
    if not isinstance(datos, dict):
        raise ErrorVisor(MSJ_FORMATO)
    return datos


def _claves(datos: dict, admitidas: set[str]) -> None:
    if set(datos) - admitidas:
        raise ErrorVisor(MSJ_FORMATO)


def _texto(valor, falta: str = MSJ_SIN_TEXTO) -> str:
    if not isinstance(valor, str):
        raise ErrorVisor(falta)
    texto = normalizar_texto(valor)
    if not texto:
        raise ErrorVisor(falta)
    if not _texto_admitido(texto):
        raise ErrorVisor(MSJ_LARGO)
    return texto


def _elementos(paquete: PaqueteVisor) -> list:
    """`elementos.json` del paquete, comprobado contra el manifiesto."""
    declarado = next(
        (a for a in paquete.manifiesto["archivos"] if a["ruta"] == _ARCHIVO_ELEMENTOS), None
    )
    if declarado is None:
        return []
    try:
        datos = (publicacion.carpeta_de(paquete) / _ARCHIVO_ELEMENTOS).read_bytes()
        if hashlib.sha256(datos).hexdigest() != declarado["sha256"]:
            raise ErrorVisor("El archivo no pasó la verificación.")
        return json.loads(datos)["elementos"]
    except (OSError, ValueError, KeyError) as e:
        raise ErrorVisor("El archivo no pasó la verificación.") from e


def _completar_ancla(paquete: PaqueteVisor, ancla) -> dict:
    """Del elemento, el cliente envía solo `global_id`: clase y nombre salen del paquete."""
    if not isinstance(ancla, dict):
        raise ErrorVisor(MSJ_FORMATO)
    if ancla.get("tipo") != "ELEMENTO":
        return ancla
    pedidos = ancla.get("elementos")
    if not (
        isinstance(pedidos, list)
        and len(pedidos) == 1
        and isinstance(pedidos[0], dict)
        and set(pedidos[0]) == {"global_id"}
        and isinstance(pedidos[0]["global_id"], str)
    ):
        raise ErrorVisor(MSJ_FORMATO)
    gid = pedidos[0]["global_id"]
    iguales = [e for e in _elementos(paquete) if e.get("global_id") == gid]
    if len(iguales) != 1:
        raise ErrorVisor(MSJ_ELEMENTO)
    e = iguales[0]
    completo = {"global_id": gid, "clase_ifc": e["clase_ifc"], "nombre": e["nombre"]}
    return {**ancla, "elementos": [completo]}


def _documento(paquete: PaqueteVisor, identificador: str, pedido: dict) -> dict:
    documento = {
        "schema": "jej.viewer-note/1",
        "id": identificador,
        "es_fixture": paquete.manifiesto["es_fixture"],
        "paquete": {
            "uuid": str(paquete.uuid),
            "version": paquete.version,
            "manifiesto_sha256": paquete.manifiesto_sha256,
            "tipo": paquete.archivo.tipo,
            "unidad": "m",
            "origen_local_m": paquete.manifiesto["origen_local_m"],
        },
        "texto": _texto(pedido.get("texto")),
        "ancla": _completar_ancla(paquete, pedido.get("ancla")),
        "vista": pedido.get("vista"),
        "que_no_demuestra": QUE_NO_DEMUESTRA,
    }
    if contratos.errores("viewer-note-1", documento):
        raise ErrorVisor(MSJ_FORMATO)
    return documento


# --- cambios ---------------------------------------------------------------------------------------------


def _bloquear(archivo_id: int) -> None:
    ArchivoVisor.objects.select_for_update().get(pk=archivo_id)


def _releer(paquete: PaqueteVisor) -> PaqueteVisor:
    """Con el archivo bloqueado; retirar y verificar bloquean el paquete."""
    return (
        PaqueteVisor.objects.select_for_update(of=("self",))
        .select_related("archivo__project")
        .get(pk=paquete.pk)
    )


def _evento(nota: Nota, usuario, accion: str, auditoria: str, texto: str = "") -> None:
    EventoNota.objects.create(nota=nota, autor=usuario, accion=accion, texto=texto)
    # sin el texto: la auditoría no lo guarda
    audit.registrar(
        auditoria, "Nota", nota.uuid, actor=usuario, proyecto=nota.paquete.archivo.project,
        despues={"nota": str(nota.uuid), "archivo": nota.paquete.archivo_id,
                 "version": nota.paquete.version},
    )  # fmt: skip


def _enviar(nota: Nota, usuario) -> None:
    nota.estado, nota.enviada_en = Nota.ABIERTA, timezone.now()
    nota.save()
    _evento(nota, usuario, EventoNota.ENVIADA, "NOTA_ENVIADA")


@transaction.atomic
def crear(paquete: PaqueteVisor, membresia: Membership, usuario, pedido: dict) -> tuple[Nota, bool]:
    """(nota, creada). Repetir el mismo pedido del mismo autor devuelve la misma nota sin duplicarla."""
    _claves(pedido, {"id", "texto", "ancla", "vista", "enviar"})
    _bloquear(paquete.archivo_id)
    paquete = _releer(paquete)
    identificador = pedido.get("id")
    try:
        clave = uuidlib.UUID(identificador) if isinstance(identificador, str) else None
    except ValueError:
        clave = None
    if clave is None or str(clave) != identificador:
        raise ErrorVisor(MSJ_FORMATO)
    enviar = pedido.get("enviar")
    if not isinstance(enviar, bool):
        raise ErrorVisor(MSJ_FORMATO)

    previa = Nota.objects.filter(uuid=clave).select_related("paquete").first()
    if previa is not None:
        if previa.autor_id != usuario.pk or previa.paquete_id != paquete.pk:
            raise NotaCambiada(MSJ_CAMBIO)
        repetida = _documento(paquete, identificador, pedido)
        if repetida != previa.documento:
            raise NotaCambiada(MSJ_CAMBIO)
        # se guardó como borrador y la respuesta se perdió: el «Enviar» siguiente sí envía
        if enviar and previa.estado == Nota.BORRADOR:
            ctx = contexto(membresia, paquete.archivo.project)
            if "enviar" not in acciones_de(previa, ctx):
                raise ErrorVisor(MSJ_NO_PUEDE)
            previa.rev += 1
            _enviar(previa, usuario)
        return previa, False

    ctx = contexto(membresia, paquete.archivo.project)
    if ctx.cerrado:
        raise ErrorVisor(MSJ_CERRADO)
    if not ctx.puede_editar(paquete):
        raise ErrorVisor(MSJ_NO_CREA)
    documento = _documento(paquete, identificador, pedido)
    try:
        with transaction.atomic():
            nota = Nota.objects.create(
                uuid=clave, paquete=paquete, autor=usuario, documento=documento
            )
    except IntegrityError as e:
        raise NotaCambiada(MSJ_CAMBIO) from e
    if enviar:
        _enviar(nota, usuario)
    return nota, True


#: acción → lo que su pedido admite además de `rev`
_PEDIDOS = {
    "editar": {"texto"},
    "enviar": {"texto"},
    "borrar": set(),
    "resolver": {"texto"},
    "descartar": {"texto"},
    "reabrir": set(),
    "compartir": set(),
    "dejar": set(),
}


@transaction.atomic
def actuar(
    paquete: PaqueteVisor,
    membresia: Membership,
    usuario,
    identificador,
    accion: str,
    pedido: dict,
) -> Nota | None:
    """Aplica `accion` sobre una nota visible desde `paquete`; None si la borró."""
    if accion not in _PEDIDOS:
        raise NotaNoVisible
    _claves(pedido, {"rev", *_PEDIDOS[accion]})
    _bloquear(paquete.archivo_id)
    paquete = _releer(paquete)
    nota = visibles(paquete, membresia).filter(uuid=identificador).first()
    if nota is None:
        raise NotaNoVisible
    nota.paquete = _releer(nota.paquete)
    rev = pedido.get("rev")
    if type(rev) is not int or rev != nota.rev:
        raise NotaCambiada(MSJ_CAMBIO)
    ctx = contexto(membresia, paquete.archivo.project)
    if ctx.cerrado:
        raise ErrorVisor(MSJ_CERRADO)
    if accion not in acciones_de(nota, ctx):
        raise ErrorVisor(MSJ_NO_PUEDE)

    if accion == "borrar":
        nota.delete()
        return None
    nota.rev += 1
    if accion in ("editar", "enviar"):
        if "texto" in pedido or accion == "editar":
            documento = {**nota.documento, "texto": _texto(pedido.get("texto"))}
            if contratos.errores("viewer-note-1", documento):
                raise ErrorVisor(MSJ_FORMATO)
            nota.documento = documento
        if accion == "enviar":
            _enviar(nota, usuario)
        else:
            nota.save()
        return nota

    texto = ""
    if accion == "descartar":
        texto = _texto(pedido.get("texto"), MSJ_MOTIVO)
    elif accion == "resolver" and pedido.get("texto"):
        texto = _texto(pedido["texto"])
    if accion in ("compartir", "dejar"):
        nota.compartida = accion == "compartir"
    else:
        nota.estado = {"resolver": Nota.RESUELTA, "descartar": Nota.DESCARTADA}.get(
            accion, Nota.ABIERTA
        )
    nota.save()
    evento, auditoria = {
        "resolver": (EventoNota.RESUELTA, "NOTA_RESUELTA"),
        "descartar": (EventoNota.DESCARTADA, "NOTA_DESCARTADA"),
        "reabrir": (EventoNota.REABIERTA, "NOTA_REABIERTA"),
        "compartir": (EventoNota.COMPARTIDA, "NOTA_COMPARTIDA"),
        "dejar": (EventoNota.NO_COMPARTIDA, "NOTA_DEJO_DE_COMPARTIRSE"),
    }[accion]
    _evento(nota, usuario, evento, auditoria, texto)
    return nota
