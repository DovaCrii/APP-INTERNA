"""Cronograma CSV, avance por tramo y cortes C3 (T-d9). Sin HTTP; cada servicio audita y usa atomic()."""

from __future__ import annotations

from datetime import date

from accounts import acceso
from core import audit
from design.models import DesignVersion
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Max
from jej_kernel import avance, consulta_elementos, contratos
from projects.models import ProjectParameters

from seguimiento.models import (
    AvanceElemento,
    CorteAvance,
    Cronograma,
    Notificacion,
    TareaCronograma,
    VinculoTareaElemento,
)
from seguimiento.servicios import ErrorDeSeguimiento, hoy_santiago, perfil


class CronogramaRechazado(ErrorDeSeguimiento):
    """El CSV no se carga (todo o nada). `errores` lista TODAS las filas con problema."""

    def __init__(self, errores: list[str]):
        super().__init__("CSV rechazado: " + "; ".join(errores[:5]))
        self.errores = errores


class Duplicado(ErrorDeSeguimiento):
    pass


class CorteNoEmitible(ErrorDeSeguimiento):
    pass


class DatoInvalido(ErrorDeSeguimiento):
    pass


@transaction.atomic
def importar_cronograma(
    project, usuario, texto_csv: str, nombre_original: str, es_fixture=False
) -> Cronograma:
    acceso.exigir(usuario, project, "seguimiento.importar_cronograma")
    try:
        tareas = avance.leer_cronograma_csv(texto_csv)
    except contratos.ContratoInvalido as e:
        raise CronogramaRechazado(e.errores) from None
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
    if Cronograma.objects.filter(project=project, sha256=sha).exists():
        raise Duplicado("ese cronograma ya fue importado (mismo SHA-256)")
    ult = Cronograma.objects.filter(project=project).aggregate(m=Max("version"))["m"] or 0
    cr = Cronograma.objects.create(
        project=project, version=ult + 1, sha256=sha, nombre_original=nombre_original[:255],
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


@transaction.atomic
def declarar_avance(
    project, usuario, line, jej_id: str, completado: bool, fecha: date, hoy: date | None = None
):
    acceso.exigir(usuario, project, "seguimiento.declarar_avance")
    if line.project_id != project.pk:
        raise DatoInvalido("la línea pertenece a otro proyecto")
    if not isinstance(completado, bool):
        raise DatoInvalido("completado debe ser verdadero o falso")
    if fecha > (hoy or hoy_santiago()):
        raise DatoInvalido("la fecha de declaración no puede ser futura")
    if not _existe_tramo(_vigente(line), jej_id):
        raise DatoInvalido(f"el tramo {jej_id} no existe en la versión vigente de {line.codigo}")
    av = AvanceElemento.objects.create(
        line=line,
        jej_id=jej_id,
        completado=completado,
        fecha_declaracion=fecha,
        declarado_por=usuario,
    )
    audit.registrar(
        "AVANCE_DECLARADO", "AvanceElemento", av.pk, actor=usuario, proyecto=project,
        despues={"jej_id": jej_id, "completado": completado, "fecha": fecha.isoformat()},
    )  # fmt: skip
    return av


@transaction.atomic
def verificar_avance(avance_el: AvanceElemento, usuario, fecha: date, hoy: date | None = None):
    project = avance_el.line.project
    acceso.exigir(usuario, project, "seguimiento.verificar_avance")
    if usuario.pk == avance_el.declarado_por_id:
        raise DatoInvalido("quien verifica no puede ser quien declaró")
    if fecha < avance_el.fecha_declaracion or fecha > (hoy or hoy_santiago()):
        raise DatoInvalido("fecha de verificación fuera de rango")
    filas = AvanceElemento.objects.filter(pk=avance_el.pk, verificado_por__isnull=True).update(
        verificado_por=usuario, fecha_verificacion=fecha
    )
    if filas != 1:
        raise Duplicado("ese avance ya fue verificado")
    audit.registrar(
        "AVANCE_VERIFICADO", "AvanceElemento", avance_el.pk, actor=usuario, proyecto=project,
        despues={"fecha": fecha.isoformat()},
    )  # fmt: skip
    avance_el.refresh_from_db()
    return avance_el


def _parametros_c3(project) -> dict:
    par = ProjectParameters.objects.filter(project=project, estado="VIGENTE").first()
    p = par.datos["parametros"] if par else {}
    return {
        "c3_dia_corte": p.get("c3_dia_corte"),
        "c3_distribucion_plan": p.get("c3_distribucion_plan"),
    }


def _calcular(project, line, cronograma: Cronograma, fecha_corte: date, fechas_curva: list[str]):
    dv = _vigente(line)
    tareas = [
        {
            "id_externo": t.id_externo, "wbs": t.wbs, "nombre": t.nombre,
            "inicio_plan": t.inicio_plan.isoformat(), "fin_plan": t.fin_plan.isoformat(),
            "predecesoras": t.predecesoras, "peso_valor": t.peso_valor, "peso_unidad": t.peso_unidad,
            "consulta_elementos": t.consulta_elementos, "fuente": t.fuente,
        }
        for t in cronograma.tareas.all()
    ]  # fmt: skip
    decls = [
        {
            "tramo_id": a.jej_id, "completado": a.completado,
            "fecha_declaracion": a.fecha_declaracion.isoformat(), "declarado_por": f"U-{a.declarado_por_id:04d}",
            "verificado_por": f"U-{a.verificado_por_id:04d}" if a.verificado_por_id else None,
            "fecha_verificacion": a.fecha_verificacion.isoformat() if a.fecha_verificacion else None,
        }
        for a in AvanceElemento.objects.filter(line=line)
    ]  # fmt: skip
    params = _parametros_c3(project)
    res = avance.calcular_avance(
        proyecto=project.codigo, linea=line.codigo, design_version_numero=dv.numero, route=dv.route_model,
        cronograma_sha256=cronograma.sha256, tareas=tareas, parametros=params,
        declaraciones=decls, fecha_corte=fecha_corte.isoformat(), fechas_curva=fechas_curva,
        es_fixture=cronograma.es_fixture,
    )  # fmt: skip
    errs = contratos.errores("progress-cut-1", res)
    if errs:
        raise contratos.ContratoInvalido("progress-cut-1", errs)
    return dv, res, params


def _fechas_cortes(project, line, extra: date) -> list[str]:
    previas = CorteAvance.objects.filter(project=project, line=line).values_list(
        "fecha_corte", flat=True
    )
    return sorted({f.isoformat() for f in previas} | {extra.isoformat()})


def vista_previa(project, usuario, line, cronograma: Cronograma, fecha_corte: date):
    """Corte «en preparación»: se calcula, NO se guarda ni se congela."""
    acceso.exigir(usuario, project, "seguimiento.ver_avance")
    _, res, _ = _calcular(
        project, line, cronograma, fecha_corte, _fechas_cortes(project, line, fecha_corte)
    )
    return res


@transaction.atomic
def emitir_corte(
    project, usuario, line, cronograma: Cronograma, fecha_corte: date, hoy: date | None = None
) -> CorteAvance:
    acceso.exigir(usuario, project, "seguimiento.emitir_corte")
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
    dv, res, _ = _calcular(
        project, line, cronograma, fecha_corte, _fechas_cortes(project, line, fecha_corte)
    )
    try:
        corte = CorteAvance.objects.create(
            project=project, line=line, cronograma=cronograma, design_version=dv, fecha_corte=fecha_corte,
            resultado=res, resultado_sha256=avance.hash_resultado(res), emitido_por=usuario,
        )  # fmt: skip
    except IntegrityError:
        raise Duplicado("el corte ya existe") from None
    audit.registrar(
        "CORTE_EMITIDO", "CorteAvance", corte.pk, actor=usuario, proyecto=project,
        despues={"fecha_corte": fecha_corte.isoformat(), "sha256": corte.resultado_sha256, "estado": res["estado"]},
    )  # fmt: skip
    from accounts.models import Membership

    for m in Membership.objects.filter(project=project).select_related("user"):
        if m.user_id != usuario.pk and perfil(m.user, project) in ("CO", "PR", "RV"):
            Notificacion.objects.create(
                destinatario=m.user, project=project, tipo="CORTE_EMITIDO", corte=corte,
                texto=f"Corte de avance emitido: {fecha_corte.isoformat()}",
            )  # fmt: skip
    return corte


__all__ = [
    "CorteNoEmitible", "CronogramaRechazado", "DatoInvalido", "Duplicado", "declarar_avance",
    "emitir_corte", "importar_cronograma", "verificar_avance", "vista_previa",
]  # fmt: skip
