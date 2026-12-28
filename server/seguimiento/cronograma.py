"""Cronograma CSV, avance por tramo y cortes C3 (T-d9). Sin HTTP; cada servicio audita y usa atomic()."""

from __future__ import annotations

from datetime import date

from accounts import acceso, roles
from core import audit
from design.models import DesignVersion, Line
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Max
from django.utils import timezone
from jej_kernel import avance, consulta_elementos, contratos
from projects.models import Project, ProjectParameters

from seguimiento.models import (
    AnulacionAvance,
    AvanceElemento,
    CorteAvance,
    Cronograma,
    Notificacion,
    TareaCronograma,
    VinculoTareaElemento,
)
from seguimiento.servicios import (
    ErrorDeSeguimiento,
    TextoDemasiadoLargo,
    exigir_largo,
    hoy_santiago,
)


class CronogramaRechazado(ErrorDeSeguimiento):
    """El CSV no se carga (todo o nada). `errores` lista TODAS las filas con problema."""

    def __init__(self, errores: list[str]):
        super().__init__("CSV rechazado: " + "; ".join(errores[:5]))
        self.errores = errores


class Duplicado(ErrorDeSeguimiento):
    pass


class SinCambio(Duplicado):
    """Declarar no cambiaría nada: `tramos` lista los que ya dicen lo mismo (o no tienen qué revertir)."""

    def __init__(self, tramos: list[str], completado: bool, fecha: date):
        verbo = "ya figura" if completado else "no figura"
        super().__init__(f"sin cambio: {', '.join(tramos)} {verbo} completado al {_dmy(fecha)}")
        self.tramos = tramos


class CorteNoEmitible(ErrorDeSeguimiento):
    pass


class DatoInvalido(ErrorDeSeguimiento):
    pass


#: columnas de texto que el contrato `schedule-csv/1` no acota y la tabla sí (PostgreSQL daría 500)
_TEXTOS_ACOTADOS = ("wbs", "nombre", "consulta_elementos", "fuente")


def _largos_excedidos(tareas: list[dict]) -> list[str]:
    """Un error por fila y campo, con la numeración del CSV que usa `leer_cronograma_csv` (1 = encabezado)."""
    topes = {c: TareaCronograma._meta.get_field(c).max_length for c in _TEXTOS_ACOTADOS}
    return [
        f"fila {n}: {campo} supera los {tope} caracteres"
        for n, t in enumerate(tareas, start=2)
        for campo, tope in topes.items()
        if len(t[campo]) > tope
    ]


def _bloquear_proyecto(project) -> None:
    """Serializa las importaciones del proyecto: la versión es «la última + 1» (no frena a quien lo referencia)."""
    Project.objects.select_for_update(no_key=True).get(pk=project.pk)


def _siguiente_version(project) -> int:
    return (Cronograma.objects.filter(project=project).aggregate(m=Max("version"))["m"] or 0) + 1


@transaction.atomic
def importar_cronograma(
    project, usuario, texto_csv: str, nombre_original: str, es_fixture=False
) -> Cronograma:
    acceso.exigir(usuario, project, "seguimiento.importar_cronograma")
    try:
        tareas = avance.leer_cronograma_csv(texto_csv)
    except contratos.ContratoInvalido as e:
        raise CronogramaRechazado(e.errores) from None
    if errores := _largos_excedidos(tareas):
        raise CronogramaRechazado(errores)
    tope = settings.CRONOGRAMA_MAX_VINCULOS
    por_tarea: list[list[str]] = []
    total = 0
    for t in tareas:  # se corta en cuanto se supera el tope: no se materializa todo el CSV
        ids = consulta_elementos.parsear(t["consulta_elementos"])
        total += len(ids)
        if total > tope:
            raise CronogramaRechazado(
                [
                    f"el cronograma vincula más de {tope} elementos en total "
                    "(tope CRONOGRAMA_MAX_VINCULOS; decisión pendiente)"
                ]
            )
        por_tarea.append(ids)
    sha = avance.sha256_texto(texto_csv.removeprefix("﻿"))
    _bloquear_proyecto(project)
    if Cronograma.objects.filter(project=project, sha256=sha).exists():
        raise Duplicado("ese cronograma ya fue importado (mismo SHA-256)")
    cr = Cronograma.objects.create(
        project=project, version=_siguiente_version(project), sha256=sha, nombre_original=nombre_original[:255],
        importado_por=usuario, es_fixture=es_fixture,
    )  # fmt: skip
    for t, ids in zip(tareas, por_tarea, strict=True):
        tc = TareaCronograma.objects.create(
            cronograma=cr, id_externo=t["id_externo"], wbs=t["wbs"], nombre=t["nombre"],
            inicio_plan=t["inicio_plan"], fin_plan=t["fin_plan"], predecesoras=t["predecesoras"],
            peso_valor=t["peso_valor"], peso_unidad=t["peso_unidad"],
            consulta_elementos=t["consulta_elementos"], fuente=t["fuente"],
        )  # fmt: skip
        VinculoTareaElemento.objects.bulk_create(
            [VinculoTareaElemento(tarea=tc, jej_id=i) for i in ids]
        )
    audit.registrar(
        "CRONOGRAMA_IMPORTADO", "Cronograma", cr.pk, actor=usuario, proyecto=project,
        despues={"version": cr.version, "sha256": sha, "tareas": len(tareas)},
    )  # fmt: skip
    return cr


def _vigente(line) -> DesignVersion:
    dv = DesignVersion.objects.filter(line=line, estado="VIGENTE").first()
    if dv is None:
        raise DatoInvalido("la línea no tiene una versión de diseño vigente")
    return dv


def _existe_tramo(dv: DesignVersion, jej_id: str) -> bool:
    return any(t["id"] == jej_id for t in dv.route_model.get("tramos", []))


def _dmy(f: date) -> str:
    return f.strftime("%d-%m-%Y")


def ultimo_corte(line) -> CorteAvance | None:
    """Corte emitido más reciente de la línea (por fecha de corte)."""
    return CorteAvance.objects.filter(line=line).order_by("-fecha_corte").first()


def _exigir_motivo_si_es_tardio(line, fecha: date, motivo: str) -> str:
    """Si la fecha del hecho es <= la del último corte emitido, el motivo es obligatorio (ADR 0031)."""
    motivo = (motivo or "").strip()
    exigir_largo(motivo)
    k = ultimo_corte(line)
    if k is not None and fecha <= k.fecha_corte and not motivo:
        raise DatoInvalido(
            f"La fecha {_dmy(fecha)} es igual o anterior al último corte emitido de {line.codigo} "
            f"({_dmy(k.fecha_corte)}). Ese corte no cambiará: el registro se informará como tardío "
            "en el próximo corte. Indica el motivo."
        )
    return motivo


@transaction.atomic
def declarar_avance(
    project, usuario, line, jej_id: str, completado: bool, fecha: date, hoy: date | None = None,
    motivo: str = "",
):  # fmt: skip
    acceso.exigir(usuario, project, "seguimiento.declarar_avance")
    if line.project_id != project.pk:
        raise DatoInvalido("la línea pertenece a otro proyecto")
    if not isinstance(completado, bool):
        raise DatoInvalido("completado debe ser verdadero o falso")
    if fecha > (hoy or hoy_santiago()):
        raise DatoInvalido("la fecha de declaración no puede ser futura")
    if not _existe_tramo(_vigente(line), jej_id):
        raise DatoInvalido(f"el tramo {jej_id} no existe en la versión vigente de {line.codigo}")
    motivo = _exigir_motivo_si_es_tardio(line, fecha, motivo)  # antes de crear nada
    av = AvanceElemento.objects.create(
        line=line, jej_id=jej_id, completado=completado, fecha_declaracion=fecha,
        declarado_por=usuario, motivo_registro=motivo,
    )  # fmt: skip
    audit.registrar(
        "AVANCE_DECLARADO", "AvanceElemento", av.pk, actor=usuario, proyecto=project,
        despues={"jej_id": jej_id, "completado": completado, "fecha": fecha.isoformat(), "motivo": motivo},
    )  # fmt: skip
    return av


def estados_declarados(line, fecha: date) -> dict[str, dict]:
    """{tramo: {estado 0/1/2, fecha, persona}} según el último evento no anulado con fecha <= `fecha`.

    Mismo orden que el kernel (fecha del hecho, registro, id). Una sola consulta. Sin eventos, sin entrada.
    """
    qs = (
        AvanceElemento.objects.filter(
            line=line, anulacion__isnull=True, fecha_declaracion__lte=fecha
        )
        .select_related("declarado_por")
        .order_by("fecha_declaracion", "creado_en", "id")
    )
    salida = {}
    for a in qs:
        verificado = (
            a.verificado_por_id is not None
            and a.verificado_por_id != a.declarado_por_id
            and a.fecha_verificacion is not None
            and a.fecha_declaracion <= a.fecha_verificacion <= fecha
        )
        salida[a.jej_id] = {
            "estado": 0 if not a.completado else (2 if verificado else 1),
            "fecha": a.fecha_declaracion,
            "persona": a.declarado_por,
        }
    return salida


def _bloquear_linea(line) -> None:
    """Serializa las declaraciones, verificaciones, anulaciones y emisiones de corte de la misma línea.

    La hora de registro se toma después: así queda posterior a la de un corte que no la vio.
    """
    Line.objects.select_for_update().get(pk=line.pk)


@transaction.atomic
def declarar_tramos(
    project, usuario, line, jej_ids, completado: bool, fecha: date, hoy: date | None = None,
    motivo: str = "",
) -> list[AvanceElemento]:  # fmt: skip
    """Declara varios tramos con una fecha común, todo o nada; rechaza las declaraciones sin cambio.

    Bloquea la línea (como `emitir_corte`): un corte no puede emitirse entre la comprobación y el registro.
    """
    acceso.exigir(usuario, project, "seguimiento.declarar_avance")
    if line.project_id != project.pk:
        raise DatoInvalido("la línea pertenece a otro proyecto")
    _bloquear_linea(line)
    ids = list(dict.fromkeys(jej_ids))
    if not ids:
        raise DatoInvalido("elige al menos un tramo")
    # las mismas reglas de `declarar_avance`, antes de «sin cambio»: un dato inválido no es una repetición
    if not isinstance(completado, bool):
        raise DatoInvalido("completado debe ser verdadero o falso")
    if fecha > (hoy or hoy_santiago()):
        raise DatoInvalido("la fecha de declaración no puede ser futura")
    dv = _vigente(line)
    for i in ids:
        if not _existe_tramo(dv, i):
            raise DatoInvalido(f"el tramo {i} no existe en la versión vigente de {line.codigo}")
    _exigir_motivo_si_es_tardio(line, fecha, motivo)
    estados = estados_declarados(line, fecha)
    sin = [
        i
        for i in ids
        if (i not in estados and not completado)
        or (i in estados and (estados[i]["estado"] > 0) == completado)
    ]
    if sin:
        raise SinCambio(sin, completado, fecha)
    return [
        declarar_avance(project, usuario, line, i, completado, fecha, hoy=hoy, motivo=motivo)
        for i in ids
    ]


@transaction.atomic
def verificar_avance(
    avance_el: AvanceElemento, usuario, fecha: date, hoy: date | None = None, motivo: str = ""
):
    project = avance_el.line.project
    acceso.exigir(usuario, project, "seguimiento.verificar_avance")
    _bloquear_linea(avance_el.line)
    if usuario.pk == avance_el.declarado_por_id:
        raise DatoInvalido("quien verifica no puede ser quien declaró")
    if fecha < avance_el.fecha_declaracion or fecha > (hoy or hoy_santiago()):
        raise DatoInvalido("fecha de verificación fuera de rango")
    if AnulacionAvance.objects.filter(avance=avance_el).exists():
        raise Duplicado("Esa declaración ya fue anulada.")
    motivo = _exigir_motivo_si_es_tardio(avance_el.line, fecha, motivo)
    filas = AvanceElemento.objects.filter(pk=avance_el.pk, verificado_por__isnull=True).update(
        verificado_por=usuario, fecha_verificacion=fecha, verificado_en=timezone.now(),
        motivo_verificacion=motivo,
    )  # fmt: skip
    if filas != 1:
        raise Duplicado("ese avance ya fue verificado")
    audit.registrar(
        "AVANCE_VERIFICADO", "AvanceElemento", avance_el.pk, actor=usuario, proyecto=project,
        despues={"fecha": fecha.isoformat(), "motivo": motivo},
    )  # fmt: skip
    avance_el.refresh_from_db()
    return avance_el


@transaction.atomic
def anular_avance(avance_el: AvanceElemento, usuario, motivo: str) -> AnulacionAvance:
    """Corrección: la declaración deja de contarse desde ahora; el dato correcto se declara aparte."""
    project = avance_el.line.project
    acceso.exigir(usuario, project, "seguimiento.anular_avance")
    _bloquear_linea(avance_el.line)
    if not (motivo or "").strip():
        raise DatoInvalido("Para anular una declaración indica el motivo.")
    exigir_largo(motivo.strip())
    try:
        with transaction.atomic():
            an = AnulacionAvance.objects.create(
                avance=avance_el, anulada_por=usuario, motivo=motivo.strip()
            )
    except IntegrityError:
        raise Duplicado("Esa declaración ya fue anulada.") from None
    audit.registrar(
        "AVANCE_ANULADO", "AvanceElemento", avance_el.pk, actor=usuario, proyecto=project,
        despues={"motivo": an.motivo},
    )  # fmt: skip
    return an


def _parametros_c3(project) -> dict:
    par = ProjectParameters.objects.filter(project=project, estado="VIGENTE").first()
    p = par.datos["parametros"] if par else {}
    return {
        "c3_dia_corte": p.get("c3_dia_corte"),
        "c3_distribucion_plan": p.get("c3_distribucion_plan"),
    }


def _iso(dt) -> str | None:
    """Instante con zona local (Santiago): el kernel formatea la fecha de los avisos tal como viene escrita."""
    return timezone.localtime(dt).isoformat() if dt else None


def _declaraciones(line) -> list[dict]:
    out = []
    for a in AvanceElemento.objects.filter(line=line).select_related("anulacion").order_by("id"):
        an = getattr(a, "anulacion", None)
        out.append(
            {
                "tramo_id": a.jej_id, "completado": a.completado,
                "fecha_declaracion": a.fecha_declaracion.isoformat(),
                "declarado_por": f"U-{a.declarado_por_id:04d}",
                "verificado_por": f"U-{a.verificado_por_id:04d}" if a.verificado_por_id else None,
                "fecha_verificacion": a.fecha_verificacion.isoformat() if a.fecha_verificacion else None,
                "registrado_en": _iso(a.creado_en), "verificado_en": _iso(a.verificado_en),
                "anulada_en": _iso(an.anulada_en) if an else None,
                "motivo_registro": a.motivo_registro, "motivo_verificacion": a.motivo_verificacion,
                "motivo_anulacion": an.motivo if an else "",
            }
        )  # fmt: skip
    return out


def _cortes_previos(line, antes_de: date, hasta_emision=None) -> list[dict]:
    qs = CorteAvance.objects.filter(line=line, fecha_corte__lt=antes_de)
    if hasta_emision is not None:
        qs = qs.filter(emitido_en__lte=hasta_emision)
    return [
        {"fecha_corte": k.fecha_corte.isoformat(), "emitido_en": _iso(k.emitido_en),
         "global": k.resultado.get("global")}
        for k in qs.order_by("fecha_corte")
    ]  # fmt: skip


def _calcular(
    project, line, cronograma: Cronograma, fecha_corte: date, conocido_a, dv=None, params=None
):
    """Calcula con lo que se sabe hasta `conocido_a`. Los puntos de la curva de cortes ya emitidos se toman congelados."""
    dv = dv or _vigente(line)
    tareas = [
        {
            "id_externo": t.id_externo, "wbs": t.wbs, "nombre": t.nombre,
            "inicio_plan": t.inicio_plan.isoformat(), "fin_plan": t.fin_plan.isoformat(),
            "predecesoras": t.predecesoras, "peso_valor": t.peso_valor, "peso_unidad": t.peso_unidad,
            "consulta_elementos": t.consulta_elementos, "fuente": t.fuente,
        }
        for t in cronograma.tareas.all()
    ]  # fmt: skip
    params = params if params is not None else _parametros_c3(project)
    previos = _cortes_previos(line, fecha_corte, conocido_a)
    fechas_curva = sorted({k["fecha_corte"] for k in previos} | {fecha_corte.isoformat()})
    res = avance.calcular_avance(
        proyecto=project.codigo, linea=line.codigo, design_version_numero=dv.numero, route=dv.route_model,
        cronograma_sha256=cronograma.sha256, tareas=tareas, parametros=params,
        declaraciones=_declaraciones(line), fecha_corte=fecha_corte.isoformat(),
        fechas_curva=fechas_curva, es_fixture=cronograma.es_fixture,
        conocido_a=_iso(conocido_a), cortes_emitidos=previos,
    )  # fmt: skip
    errs = contratos.errores("progress-cut-1", res)
    if errs:
        raise contratos.ContratoInvalido("progress-cut-1", errs)
    return dv, res, params


def vista_previa(project, usuario, line, cronograma: Cronograma, fecha_corte: date):
    """Corte «en preparación»: se calcula con lo que se sabe ahora; NO se guarda ni se congela."""
    acceso.exigir(usuario, project, "seguimiento.ver_avance")
    _, res, _ = _calcular(project, line, cronograma, fecha_corte, timezone.now())
    return res


@transaction.atomic
def emitir_corte(
    project, usuario, line, cronograma: Cronograma, fecha_corte: date, hoy: date | None = None
) -> CorteAvance:
    acceso.exigir(usuario, project, "seguimiento.emitir_corte")
    Line.objects.select_for_update().get(
        pk=line.pk
    )  # serializa emisiones de la misma línea (orden y auditoría)
    if cronograma.project_id != project.pk or line.project_id != project.pk:
        raise DatoInvalido("cronograma o línea de otro proyecto")
    motivo = avance.dia_corte_invalido(
        fecha_corte.isoformat(), _parametros_c3(project)["c3_dia_corte"]
    )
    if motivo:
        raise CorteNoEmitible(motivo)
    if fecha_corte > (hoy or hoy_santiago()):
        raise CorteNoEmitible("No se puede emitir un corte con fecha futura")
    if CorteAvance.objects.filter(project=project, line=line, fecha_corte=fecha_corte).exists():
        raise Duplicado(
            f"ya existe un corte emitido para {fecha_corte.isoformat()}; los cortes emitidos no se recalculan"
        )
    k = ultimo_corte(line)
    if k is not None and k.fecha_corte > fecha_corte:
        raise CorteNoEmitible(
            f"Ya existe un corte emitido posterior ({_dmy(k.fecha_corte)}) para {line.codigo}; "
            "los cortes se emiten en orden de fecha."
        )
    ahora = timezone.now()  # = conocido_a del cálculo = emitido_en del corte (auditable)
    dv, res, _ = _calcular(project, line, cronograma, fecha_corte, ahora)
    try:
        corte = CorteAvance.objects.create(
            project=project, line=line, cronograma=cronograma, design_version=dv, fecha_corte=fecha_corte,
            resultado=res, resultado_sha256=avance.hash_resultado(res), emitido_por=usuario,
            emitido_en=ahora,
        )  # fmt: skip
    except IntegrityError:
        raise Duplicado("el corte ya existe") from None
    audit.registrar(
        "CORTE_EMITIDO", "CorteAvance", corte.pk, actor=usuario, proyecto=project,
        despues={"fecha_corte": fecha_corte.isoformat(), "sha256": corte.resultado_sha256, "estado": res["estado"]},
    )  # fmt: skip
    from accounts.models import Membership

    for m in Membership.objects.filter(project=project).select_related("user"):
        if m.user_id != usuario.pk and roles.perfil_kernel(m.rol) in ("CO", "PR", "RV"):
            Notificacion.objects.create(
                destinatario=m.user, project=project, tipo="CORTE_EMITIDO", corte=corte,
                texto=f"Corte de avance emitido: {fecha_corte.isoformat()}",
            )  # fmt: skip
    return corte


def auditar_corte(corte: CorteAvance) -> bool:
    """¿El corte guardado sigue siendo el que se habría calculado con lo que se sabía al emitirlo?

    Recalcula con `conocido_a = emitido_en` (misma versión de diseño, cronograma y parámetros guardados en el
    corte) y compara el SHA-256. False si el resultado o su SHA fueron alterados. Límite: las verificaciones
    anteriores a ADR 0031 no tienen `verificado_en`, así que para cortes anteriores a esa migración el
    resultado no es confiable.
    """
    if avance.hash_resultado(corte.resultado) != corte.resultado_sha256:
        return False
    if not isinstance(corte.resultado.get("parametros"), dict):
        return False  # corte sin los parámetros guardados: no auditable
    params = {
        k: corte.resultado["parametros"].get(k) for k in ("c3_dia_corte", "c3_distribucion_plan")
    }
    _, res, _ = _calcular(
        corte.project, corte.line, corte.cronograma, corte.fecha_corte, corte.emitido_en,
        dv=corte.design_version, params=params,
    )  # fmt: skip
    return avance.hash_resultado(res) == corte.resultado_sha256


__all__ = [
    "CorteNoEmitible", "CronogramaRechazado", "DatoInvalido", "Duplicado", "SinCambio",
    "TextoDemasiadoLargo", "declarar_avance",
    "declarar_tramos", "estados_declarados",
    "emitir_corte", "importar_cronograma", "verificar_avance", "vista_previa", "anular_avance",
    "auditar_corte", "ultimo_corte",
]  # fmt: skip
