"""Servicios de seguimiento (sin HTTP): incidencias con transiciones de UPDATE condicional.

Cada servicio usa `transaction.atomic()`, deja un `AuditEvent` y una fila inmutable de historial. Las
reglas de quién puede qué viven en `jej_kernel.seguimiento` (datos); aquí solo se aplican.
Concurrencia: la transición cambia la fila con UPDATE condicional (pk + versión + estado) y exige
exactamente 1 fila; si otra persona la movió antes, se lanza `ConflictoVersion` (nunca IntegrityError).
"""

from __future__ import annotations

import math
from datetime import UTC, datetime

from accounts import roles
from accounts.acceso import SinPermiso, rol_de
from accounts.models import Membership, User
from core import audit
from design.models import DesignVersion
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone
from jej_kernel import comparar, georref_estado
from jej_kernel import seguimiento as kernel
from projects.models import ProjectParameters

from seguimiento import contrato, presentacion, referencia
from seguimiento.models import (
    ComentarioIncidencia,
    ContadorIncidencia,
    HistorialIncidencia,
    Incidencia,
    Notificacion,
    id_persona,
)

_COLECCION = {
    "nodos": "NODO",
    "tramos": "TRAMO",
    "componentes": "COMPONENTE",
    "soportes": "SOPORTE",
}
_ETIQUETA = {
    "ABIERTA": "Abierta",
    "EN_CURSO": "En curso",
    "RESUELTA": "Resuelta, por verificar",
    "CERRADA": "Cerrada (verificada)",
    "DESCARTADA": "Descartada",
}


class ErrorDeSeguimiento(Exception):
    pass


class ConflictoVersion(ErrorDeSeguimiento):
    """La incidencia cambió mientras se editaba (HTTP 409)."""


class TransicionNoPermitida(ErrorDeSeguimiento):
    """El kernel niega la acción. `causa`: PERMISO | ESTADO | TEXTO."""

    def __init__(self, motivo: str, causa: str):
        super().__init__(motivo)
        self.causa = causa


MSJ_PUNTO_NO_ABSOLUTO = (
    "Un punto proyectado (E · N · EL) exige una georreferencia absoluta: vinculada o con EPSG declarado. "
    "Use coordenadas locales (marco LOCAL_M) mientras el sistema no esté declarado."
)


class DatoInvalido(ErrorDeSeguimiento):
    pass


class TextoDemasiadoLargo(DatoInvalido):
    pass


def exigir_largo(texto: str, mensaje: str = presentacion.MSJ_TEXTO_LARGO) -> None:
    """Tope de los textos libres nuevos; nunca se trunca. `\r\n` cuenta como un carácter, como en el formulario.

    Solo mira lo que se envía ahora: un registro antiguo más largo se sigue leyendo y cambiando de estado.
    """
    if len((texto or "").replace("\r\n", "\n")) > presentacion.LARGO_COMENTARIO:
        raise TextoDemasiadoLargo(mensaje)


def _ahora_iso() -> str:
    return timezone.now().astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


MSJ_RESPONSABLE = (
    "El responsable debe ser un miembro del proyecto con un rol que opera incidencias."
)


def _finito(valor) -> bool:
    """¿No hay NaN ni infinito en ningún nivel? El esquema los admite como «number»; las bases, no."""
    if isinstance(valor, float):
        return math.isfinite(valor)
    if isinstance(valor, dict):
        return all(_finito(v) for v in valor.values())
    if isinstance(valor, list):
        return all(_finito(v) for v in valor)
    return True


def compartible(incidencia: Incidencia) -> bool:
    """¿Se puede compartir? Exige referencia utilizable y que la vista del Mandante se pueda construir.

    Sin vista previa nadie podría haber leído lo que verá el Mandante (ADR 0042).
    """
    from seguimiento import mandante  # aquí: `mandante` importa este módulo vía `consultas`

    ref = referencia.de(incidencia)
    return bool(ref and mandante.vista_previa(incidencia, ref))


def _resolver_responsable(project, valor):
    """Acepta un `User` o un id de persona `U-nnnn`. El mismo error exista o no la persona o la membresía.

    Se llama DESPUÉS de comprobar permiso y estado, para que quien no puede reasignar no pueda distinguir
    ids existentes de inexistentes.
    """
    u = valor
    if isinstance(valor, str):
        try:
            u = User.objects.filter(pk=int(valor.removeprefix("U-"))).first()
        except ValueError:
            u = None
    if u is None or perfil(u, project) not in kernel.OPERAN:
        raise DatoInvalido(MSJ_RESPONSABLE)
    return u


def _a_user_id(persona: str | None):
    return None if persona is None else int(persona.removeprefix("U-"))


def perfil(user, project) -> str | None:
    return roles.perfil_kernel(rol_de(user, project))


def _exigir_perfil(user, project) -> str:
    p = perfil(user, project)
    if p is None:
        raise SinPermiso("sin membresía en el proyecto")
    return p


# Hook de pruebas: permite intercalar otra transición entre la lectura y el UPDATE.
def _antes_de_actualizar(incidencia_id: int) -> None:  # pragma: no cover - sustituido en pruebas
    return None


def _notificar(proyecto, destinatarios, tipo, texto, incidencia=None, excluir=()):
    vistos = set()
    for u in destinatarios:
        if u is None or u.pk in vistos or u.pk in {e.pk for e in excluir if e}:
            continue
        vistos.add(u.pk)
        Notificacion.objects.create(
            destinatario=u, project=proyecto, tipo=tipo, incidencia=incidencia, texto=texto[:300]
        )


def _verificadores(project):
    """Miembros que pueden verificar: Revisor y Coordinador BIM."""
    ms = Membership.objects.filter(project=project).select_related("user")
    return [m.user for m in ms if roles.perfil_kernel(m.rol) in ("RV", "CO")]


def _ancla(line, jej_id: str) -> tuple[DesignVersion, str]:
    dv = DesignVersion.objects.filter(line=line, estado="VIGENTE").first()
    if dv is None:
        raise DatoInvalido("la línea no tiene una versión de diseño vigente")
    for col, clase in _COLECCION.items():
        if any(e["id"] == jej_id for e in dv.route_model.get(col, [])):
            return dv, clase
    raise DatoInvalido(f"el elemento {jej_id} no existe en la versión vigente de {line.codigo}")


def _tomar_contador(project) -> ContadorIncidencia:
    """Fila del correlativo del proyecto, bloqueada. La crea si falta; si otra transacción la creó
    a la vez (IntegrityError), reintenta leyéndola."""
    for _ in range(2):
        try:
            with (
                transaction.atomic()
            ):  # punto de guardado: un IntegrityError no rompe la transacción externa
                ContadorIncidencia.objects.get_or_create(project=project)
        except IntegrityError:
            continue
        break
    return ContadorIncidencia.objects.select_for_update().get(project=project)


@transaction.atomic
def crear_incidencia(
    project, usuario, line, jej_id, tipo, titulo, prioridad, responsable,
    descripcion="", vence=None, punto=None, camara=None, es_fixture=False,
):  # fmt: skip
    p = _exigir_perfil(usuario, project)
    if line.project_id != project.pk:
        raise DatoInvalido("la línea pertenece a otro proyecto")
    d = kernel.evaluar(None, "CREAR", p)
    if not d.permitido:
        raise TransicionNoPermitida(d.motivo, "PERMISO")
    if responsable is None:
        raise DatoInvalido("Una incidencia exige responsable")
    responsable = _resolver_responsable(
        project, responsable
    )  # tras el permiso: no filtra existencia
    if not georref_estado.punto_proyectado_permitido(punto):
        raise DatoInvalido(MSJ_PUNTO_NO_ABSOLUTO)
    if not (_finito(punto) and _finito(camara)):
        raise DatoInvalido("punto y cámara solo admiten números finitos")
    exigir_largo(descripcion)
    dv, clase = _ancla(line, jej_id)
    ct = _tomar_contador(project)
    ContadorIncidencia.objects.filter(pk=ct.pk).update(ultimo=F("ultimo") + 1)
    ct.refresh_from_db()
    inc = Incidencia(
        project=project, numero=ct.ultimo, tipo=tipo, titulo=titulo, descripcion=descripcion,
        prioridad=prioridad, line=line, design_version=dv, jej_id=jej_id, clase_elemento=clase,
        punto=punto, camara=camara, autor=usuario, responsable=responsable, vence=vence,
        es_fixture=es_fixture,
    )  # fmt: skip
    inc.full_clean(exclude=["autor", "responsable", "line", "design_version", "project", "numero"])
    inc.save()
    HistorialIncidencia.objects.create(
        incidencia=inc, ts=timezone.now(), actor=usuario, accion="CREAR",
        estado_nuevo="ABIERTA", nota="", version_resultante=1,
    )  # fmt: skip
    contrato.validar(
        inc
    )  # dentro de la transacción: si no cumple `issue/1`, no queda nada guardado
    audit.registrar(
        "INCIDENCIA_CREADA", "Incidencia", inc.codigo, actor=usuario, proyecto=project,
        despues={"tipo": tipo, "jej_id": jej_id, "responsable": id_persona(responsable.pk)},
    )  # fmt: skip
    _notificar(
        project, [responsable], "ASIGNADA", f"{inc.codigo}: te asignaron «{titulo}»", inc, [usuario]
    )
    return inc


def _causa(estado: str, accion: str, motivo: str) -> str:
    return "ESTADO" if estado not in kernel.TRANSICIONES[accion].origenes else "PERMISO"


@transaction.atomic
def transicionar(
    incidencia: Incidencia, usuario, accion: str, version_esperada: int, datos: dict | None = None
):
    """Aplica una acción del kernel con UPDATE condicional. Devuelve la incidencia refrescada."""
    datos = dict(datos or {})
    inc = Incidencia.objects.select_related("project", "line", "design_version").get(
        pk=incidencia.pk
    )
    p = _exigir_perfil(usuario, inc.project)
    if inc.version != version_esperada:
        raise ConflictoVersion(
            f"La incidencia cambió mientras la editabas: ahora está {_ETIQUETA[inc.estado]}. "
            "Recarga para ver el cambio."
        )
    actual = contrato.a_contrato(inc)
    yo = id_persona(usuario.pk)
    dec = kernel.evaluar(inc.estado, accion, p, kernel.relaciones_de(actual, yo), inc.visibilidad)
    if not dec.permitido:
        raise TransicionNoPermitida(dec.motivo, _causa(inc.estado, accion, dec.motivo))
    if accion == "COMPARTIR" and datos.get("confirmar") is not True:
        raise DatoInvalido("Confirma que leíste qué verá el mandante antes de compartir.")
    if accion == "DEJAR_DE_COMPARTIR" and not str(datos.get("motivo", "")).strip():
        raise TransicionNoPermitida("Indica por qué dejas de compartir.", "TEXTO")
    for campo in ("resolucion", "motivo"):
        exigir_largo(str(datos.get(campo) or "").strip())
    if accion == "REASIGNAR" and datos.get("responsable") is not None:
        # Recién ahora (permiso y estado ya aprobados) se resuelve a la persona.
        datos["responsable"] = id_persona(
            _resolver_responsable(inc.project, datos["responsable"]).pk
        )
    try:
        nueva = kernel.aplicar(actual, accion, yo, p, _ahora_iso(), datos)
    except kernel.TransicionInvalida as e:
        raise TransicionNoPermitida(str(e), "TEXTO") from None
    _antes_de_actualizar(inc.pk)
    pn = nueva["personas"]
    filas = Incidencia.objects.filter(pk=inc.pk, version=version_esperada, estado=inc.estado).update(
        estado=nueva["estado"], version=F("version") + 1, resolucion=nueva["resolucion"],
        motivo=nueva["motivo"], visibilidad=nueva["visibilidad"], vence=nueva["vence"],
        responsable_id=_a_user_id(pn["responsable"]), resuelta_por_id=_a_user_id(pn["resuelta_por"]),
        cerrada_por_id=_a_user_id(pn["cerrada_por"]), actualizada_en=timezone.now(),
    )  # fmt: skip
    if filas != 1:
        actual_bd = Incidencia.objects.get(pk=inc.pk)
        raise ConflictoVersion(
            f"La incidencia cambió mientras la editabas: ahora está {_ETIQUETA[actual_bd.estado]}. "
            "Recarga para ver el cambio."
        )
    ev = nueva["historial"][-1]
    HistorialIncidencia.objects.create(
        incidencia=inc, ts=timezone.now(), actor=usuario, accion=accion,
        estado_nuevo=ev["estado_nuevo"], nota=ev["nota"], version_resultante=version_esperada + 1,
    )  # fmt: skip
    audit.registrar(
        f"INCIDENCIA_{accion}", "Incidencia", inc.codigo, actor=usuario, proyecto=inc.project,
        antes={"estado": inc.estado, "version": version_esperada},
        despues={"estado": nueva["estado"], "nota": ev["nota"]},
    )  # fmt: skip
    inc.refresh_from_db()
    _avisar(inc, accion, usuario, resolvio_antes=inc_resuelta_antes(actual))
    return inc


def compartir(incidencia: Incidencia, usuario, version_esperada: int, datos: dict):
    """COMPARTIR pedido por una persona (API o pantalla): además exige que el Mandante pueda verla.

    El permiso y la confirmación los sigue resolviendo `transicionar`, que responde primero por ellos.
    """
    puede = perfil(usuario, incidencia.project) == "CO" and datos.get("confirmar") is True
    if puede and not compartible(incidencia):
        raise DatoInvalido(presentacion.MSJ_NO_DISPONIBLE)
    return transicionar(incidencia, usuario, "COMPARTIR", version_esperada, datos)


def inc_resuelta_antes(actual: dict):
    return _a_user_id(actual["personas"]["resuelta_por"])


def _avisar(inc: Incidencia, accion: str, usuario, resolvio_antes) -> None:
    txt = f"{inc.codigo}: {inc.titulo}"
    pr = inc.project
    if accion == "RESOLVER":
        _notificar(
            pr,
            [inc.autor, *_verificadores(pr)],
            "POR_VERIFICAR",
            f"{txt} · resuelta, por verificar",
            inc,
            [usuario],
        )
    elif accion == "RECHAZAR_RESOLUCION":
        from accounts.models import User

        quien = User.objects.filter(pk=resolvio_antes).first()
        _notificar(
            pr,
            [quien, inc.responsable],
            "RESOLUCION_RECHAZADA",
            f"{txt} · resolución rechazada",
            inc,
            [usuario],
        )
    elif accion == "REASIGNAR":
        _notificar(pr, [inc.responsable], "ASIGNADA", f"{txt} · te la asignaron", inc, [usuario])
    elif accion not in ("COMPARTIR", "DEJAR_DE_COMPARTIR"):  # nunca se avisa al Mandante
        _notificar(
            pr,
            [inc.autor, inc.responsable],
            "CAMBIO_ESTADO",
            f"{txt} · {_ETIQUETA[inc.estado]}",
            inc,
            [usuario],
        )


@transaction.atomic
def comentar(
    incidencia: Incidencia, usuario, texto: str, visible_mandante: bool = False
) -> ComentarioIncidencia:
    """Comenta. La visibilidad nace INTERNO (falla cerrado); el Mandante siempre escribe COMPARTIDO
    (ignora `visible_mandante`); en una incidencia interna no se acepta COMPARTIDO (ADR 0030).

    La visibilidad se decide sobre la fila releída con bloqueo: el objeto recibido puede estar desactualizado."""
    incidencia = Incidencia.objects.select_for_update().get(pk=incidencia.pk)
    p = _exigir_perfil(usuario, incidencia.project)
    compartida = incidencia.visibilidad == "COMPARTIDA_MANDANTE"
    if p == "AD" or (p == "MA" and not compartida):
        raise SinPermiso("no puedes comentar esta incidencia")
    if not texto.strip():
        raise DatoInvalido("el comentario no puede estar vacío")
    exigir_largo(texto.strip(), presentacion.MSJ_COMENTARIO_LARGO)
    if p == "MA":
        visibilidad = "COMPARTIDO"
    elif visible_mandante and not compartida:
        raise DatoInvalido(
            "La incidencia no está compartida con el mandante: el comentario solo puede ser interno."
        )
    else:
        visibilidad = "COMPARTIDO" if visible_mandante else "INTERNO"
    c = ComentarioIncidencia.objects.create(
        incidencia=incidencia, autor=usuario, texto=texto.strip(), visibilidad=visibilidad
    )
    audit.registrar(
        "INCIDENCIA_COMENTADA",
        "Incidencia",
        incidencia.codigo,
        actor=usuario,
        proyecto=incidencia.project,
        despues={"visibilidad": visibilidad},
    )
    _notificar(incidencia.project, [incidencia.autor, incidencia.responsable], "COMENTARIO",
               f"{incidencia.codigo}: comentario nuevo", incidencia, [usuario])  # fmt: skip
    return c


def ancla_obsoleta(incidencia: Incidencia) -> dict | None:
    """Advertencia (nunca cambia el estado): C1 entre la versión del ancla y la vigente de la línea.

    None si el elemento sigue igual; {'categoria': QUITADO|MODIFICADO|DESPLAZADO|NO_EVALUADO, ...} si no.
    """
    vigente = DesignVersion.objects.filter(line=incidencia.line, estado="VIGENTE").first()
    if vigente is None or vigente.pk == incidencia.design_version_id:
        return None
    par = ProjectParameters.objects.filter(project=incidencia.project, estado="VIGENTE").first()
    tol = par.datos["parametros"].get("c1_tol_pos_mm") if par else None
    if not tol:
        return {"categoria": "NO_EVALUADO", "motivo": "sin tolerancia c1_tol_pos_mm vigente"}
    c1 = comparar.comparar_c1(
        incidencia.design_version.route_model, vigente.route_model, tol["valor"], tol["fuente"],
        f"v{incidencia.design_version.numero}", f"v{vigente.numero}",
    )  # fmt: skip
    fila = next((r for r in c1["resultados"] if r["elemento_id"] == incidencia.jej_id), None)
    if fila is None or fila["categoria"] == "SIN_CAMBIO":
        return None
    return {
        "categoria": fila["categoria"],
        "version_ancla": incidencia.design_version.numero,
        "version_vigente": vigente.numero,
    }


def hoy_santiago():
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("America/Santiago")).date()
