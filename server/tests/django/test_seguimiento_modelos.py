"""T-d7: modelos de seguimiento (restricciones, inmutabilidad y puente al contrato issue/1)."""

from __future__ import annotations

import datetime as dt

import pytest
from accounts.models import Membership, User
from core.models import AuditoriaInmutable
from design.models import Line
from django.db import IntegrityError, transaction
from seguimiento import contrato
from seguimiento.models import (
    AvanceElemento,
    ComentarioIncidencia,
    CorteAvance,
    Cronograma,
    HistorialIncidencia,
    Incidencia,
    TareaCronograma,
    VinculoTareaElemento,
    id_persona,
)

pytestmark = pytest.mark.django_db
TS = dt.datetime(2026, 12, 10, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def inc(proyecto, linea, dv1, autor, revisor):
    i = Incidencia.objects.create(
        project=proyecto, numero=1, tipo="DEFECTO", titulo="Soporte desplazado (FIXTURE)",
        prioridad="MEDIA", line=linea, design_version=dv1, jej_id="FX-L1-SP1",
        clase_elemento="SOPORTE", autor=autor, responsable=autor, es_fixture=True,
        punto={"e_m": 300010.0, "n_m": 6000002.0, "el_m": 100.0, "georeference_id": "FX-GEO-1", "georef_validada": False},
    )  # fmt: skip
    HistorialIncidencia.objects.create(
        incidencia=i,
        ts=TS,
        actor=autor,
        accion="CREAR",
        estado_nuevo="ABIERTA",
        version_resultante=1,
    )
    return i


def test_incidencia_se_proyecta_a_issue_1_valido(inc):
    datos = contrato.validar(inc)
    assert datos["id"] == "INC-000001" and datos["personas"]["autor"] == id_persona(inc.autor_id)
    assert datos["relojes"]["diseno"]["procedencia"] == "EXTRAIDA_DE_METADATOS"
    assert datos["relojes"]["ejecucion"]["procedencia"] == "NO_APLICA"
    assert datos["ancla"]["route_sha256"] == inc.design_version.route_sha256


def test_resuelta_proyecta_reloj_de_ejecucion(inc, autor):
    Incidencia.objects.filter(pk=inc.pk).update(
        estado="RESUELTA", resolucion="Reubicado (FIXTURE).", resuelta_por=autor
    )
    HistorialIncidencia.objects.create(
        incidencia=inc,
        ts=TS,
        actor=autor,
        accion="RESOLVER",
        estado_nuevo="RESUELTA",
        version_resultante=2,
    )
    inc.refresh_from_db()
    d = contrato.validar(inc)
    assert d["relojes"]["ejecucion"]["procedencia"] == "FIXTURE" and d["relojes"]["ejecucion"][
        "valor"
    ].endswith("Z")


@pytest.mark.parametrize(
    "cambios",
    [
        {"estado": "RESUELTA", "resolucion": ""},
        {"estado": "CERRADA", "resolucion": ""},
        {"estado": "DESCARTADA", "motivo": ""},
    ],
)
def test_check_constraints_de_estado(inc, cambios):
    with pytest.raises(IntegrityError), transaction.atomic():
        Incidencia.objects.filter(pk=inc.pk).update(**cambios)


def test_cerrada_por_no_puede_ser_resuelta_por(inc, revisor):
    with pytest.raises(IntegrityError), transaction.atomic():
        Incidencia.objects.filter(pk=inc.pk).update(
            estado="CERRADA", resolucion="x", resuelta_por=revisor, cerrada_por=revisor
        )


def test_numero_unico_por_proyecto(inc, proyecto, linea, dv1, autor):
    with pytest.raises(IntegrityError), transaction.atomic():
        Incidencia.objects.create(
            project=proyecto, numero=1, tipo="TAREA", titulo="x", prioridad="BAJA", line=linea,
            design_version=dv1, jej_id="FX-L1-S01", clase_elemento="TRAMO", autor=autor, responsable=autor,
        )  # fmt: skip


def test_historial_y_comentarios_son_inmutables(inc, autor):
    h = inc.historial.get()
    h.nota = "otra"
    with pytest.raises(AuditoriaInmutable):
        h.save()
    with pytest.raises(AuditoriaInmutable):
        h.delete()
    with pytest.raises(AuditoriaInmutable):
        HistorialIncidencia.objects.all().update(nota="x")
    c = ComentarioIncidencia.objects.create(incidencia=inc, autor=autor, texto="hola")
    c.texto = "editado"
    with pytest.raises(AuditoriaInmutable):
        c.save()


def _cronograma(proyecto, autor, sha="a" * 64):
    return Cronograma.objects.create(
        project=proyecto,
        version=1,
        sha256=sha,
        nombre_original="fx.csv",
        importado_por=autor,
        es_fixture=True,
    )


def test_cronograma_inmutable_y_unico(proyecto, autor):
    c = _cronograma(proyecto, autor)
    t = TareaCronograma.objects.create(
        cronograma=c, id_externo="FX-T1", wbs="1", nombre="Montaje A", inicio_plan=dt.date(2026, 12, 14),
        fin_plan=dt.date(2026, 12, 18), peso_valor=40.0, peso_unidad="m", fuente="FIXTURE",
    )  # fmt: skip
    VinculoTareaElemento.objects.create(tarea=t, jej_id="FX-L1-S01")
    with pytest.raises(IntegrityError), transaction.atomic():
        VinculoTareaElemento.objects.create(tarea=t, jej_id="FX-L1-S01")
    with pytest.raises(IntegrityError), transaction.atomic():
        Cronograma.objects.create(
            project=proyecto, version=2, sha256="a" * 64, nombre_original="x", importado_por=autor
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        TareaCronograma.objects.create(
            cronograma=c, id_externo="FX-T9", wbs="9", nombre="n", inicio_plan=dt.date(2026, 12, 20),
            fin_plan=dt.date(2026, 12, 19), peso_valor=1.0, peso_unidad="m", fuente="FIXTURE",
        )  # fmt: skip
    t.peso_valor = 1.0
    with pytest.raises(AuditoriaInmutable):
        t.save()
    with pytest.raises(AuditoriaInmutable):
        c.delete()


def test_avance_verificador_distinto_y_verificacion_completa(linea, autor, revisor):
    base = dict(
        line=linea,
        jej_id="FX-L1-S01",
        completado=True,
        fecha_declaracion=dt.date(2026, 12, 15),
        declarado_por=autor,
    )
    AvanceElemento.objects.create(
        **base, verificado_por=revisor, fecha_verificacion=dt.date(2026, 12, 16)
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        AvanceElemento.objects.create(
            **base, verificado_por=autor, fecha_verificacion=dt.date(2026, 12, 16)
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        AvanceElemento.objects.create(**base, verificado_por=revisor)  # sin fecha


def test_corte_inmutable_y_unico_por_fecha(proyecto, linea, dv1, autor):
    c = _cronograma(proyecto, autor)
    kw = dict(
        project=proyecto,
        line=linea,
        cronograma=c,
        design_version=dv1,
        fecha_corte=dt.date(2026, 12, 18),
        resultado={"k": 1},
        resultado_sha256="b" * 64,
        emitido_por=autor,
    )
    corte = CorteAvance.objects.create(**kw)
    with pytest.raises(IntegrityError), transaction.atomic():
        CorteAvance.objects.create(**kw)
    corte.resultado = {"k": 2}
    with pytest.raises(AuditoriaInmutable):
        corte.save()
    with pytest.raises(AuditoriaInmutable):
        CorteAvance.objects.all().delete()


def test_las_pruebas_no_dejan_usuarios_reales(inc):
    assert not User.objects.filter(email__contains="@").exists() and Membership.objects.count() >= 0
    assert Line.objects.count() == 1


def test_comentario_nace_interno_y_sigue_inmutable(inc, autor):
    from seguimiento.models import ComentarioIncidencia

    c = ComentarioIncidencia.objects.create(incidencia=inc, autor=autor, texto="x")
    assert c.visibilidad == "INTERNO"  # falla cerrado
    c.visibilidad = "COMPARTIDO"
    with pytest.raises(AuditoriaInmutable):
        c.save()
    with pytest.raises(AuditoriaInmutable):
        ComentarioIncidencia.objects.filter(pk=c.pk).update(visibilidad="COMPARTIDO")


def test_migracion_comentarios_de_mandante_pasan_a_compartido(inc, autor, proyecto):
    import importlib

    from accounts.models import Membership, User
    from django.apps import apps
    from seguimiento.models import ComentarioIncidencia

    mig = importlib.import_module("seguimiento.migrations.0003_comentario_visibilidad")
    ma = User.objects.create_user("mand-mig", password="x")
    Membership.objects.create(user=ma, project=proyecto, rol="CLIENTE_OBSERVADOR")
    interno = ComentarioIncidencia.objects.create(incidencia=inc, autor=autor, texto="interno")
    de_mandante = ComentarioIncidencia.objects.create(
        incidencia=inc, autor=ma, texto="del mandante"
    )
    mig.comentarios_de_mandante_son_compartidos(apps, None)
    assert ComentarioIncidencia.objects.get(pk=interno.pk).visibilidad == "INTERNO"
    assert ComentarioIncidencia.objects.get(pk=de_mandante.pk).visibilidad == "COMPARTIDO"


# --- ADR 0031: fechas de registro y anulación
def _avance(linea, autor, **kw):
    import datetime as dt

    from seguimiento.models import AvanceElemento

    return AvanceElemento.objects.create(
        line=linea, jej_id="FX-L1-S01", completado=True, fecha_declaracion=dt.date(2026, 12, 1),
        declarado_por=autor, **kw,
    )  # fmt: skip


def test_avance_guarda_fecha_de_registro_del_servidor_y_motivos(linea, dv1, autor):
    a = _avance(linea, autor)
    assert a.creado_en is not None and a.verificado_en is None
    assert a.motivo_registro == "" and a.motivo_verificacion == ""


def test_verificado_en_sin_verificador_se_rechaza(linea, dv1, autor):
    from django.db import IntegrityError, transaction
    from django.utils import timezone

    with pytest.raises(IntegrityError), transaction.atomic():
        _avance(linea, autor, verificado_en=timezone.now())


def test_el_update_de_verificacion_admite_verificado_en_y_motivo(linea, dv1, autor, revisor):
    import datetime as dt

    from django.utils import timezone
    from seguimiento.models import AvanceElemento

    a = _avance(linea, autor)
    n = AvanceElemento.objects.filter(pk=a.pk, verificado_por__isnull=True).update(
        verificado_por=revisor, fecha_verificacion=dt.date(2026, 12, 2),
        verificado_en=timezone.now(), motivo_verificacion="m",
    )  # fmt: skip
    assert n == 1
    with pytest.raises(AuditoriaInmutable):
        AvanceElemento.objects.filter(pk=a.pk).update(motivo_registro="otro")


def test_anulacion_es_inmutable_unica_y_exige_motivo(linea, dv1, autor, coordinador):
    from django.db import IntegrityError, transaction
    from seguimiento.models import AnulacionAvance

    a = _avance(linea, autor)
    an = AnulacionAvance.objects.create(
        avance=a, anulada_por=coordinador, motivo="error de captura"
    )
    assert an.anulada_en is not None
    an.motivo = "otro"
    with pytest.raises(AuditoriaInmutable):
        an.save()
    with pytest.raises(AuditoriaInmutable):
        an.delete()
    with pytest.raises(IntegrityError), transaction.atomic():
        AnulacionAvance.objects.create(avance=a, anulada_por=coordinador, motivo="otra vez")
    b = _avance(linea, autor)
    with pytest.raises(IntegrityError), transaction.atomic():
        AnulacionAvance.objects.create(avance=b, anulada_por=coordinador, motivo="")
