"""T-d9: importar cronograma (todo o nada), declarar/verificar avance y emitir cortes C3 (oráculo del kernel)."""

from __future__ import annotations

import datetime as dt

import pytest
from accounts.acceso import SinPermiso
from accounts.models import Membership, User
from core.models import AuditEvent
from django.db import connection
from django.test.utils import CaptureQueriesContext
from jej_kernel import avance, contratos
from projects.models import ProjectParameters
from seguimiento import cronograma as cr
from seguimiento.models import (
    AvanceElemento,
    CorteAvance,
    Cronograma,
    Notificacion,
    TareaCronograma,
    VinculoTareaElemento,
)

pytestmark = pytest.mark.django_db
CRON = contratos.DIR_FIXTURES / "cronograma"
CSV = (CRON / "fx_cronograma.csv").read_text(encoding="utf-8")
ORACULO = contratos.cargar_json(CRON / "avance_esperado_fx.json")
HOY = dt.date(2026, 12, 31)


def D(s):
    return dt.date.fromisoformat(s)


def _u(nombre, proyecto, rol):
    u = User.objects.create_user(nombre, password="x")
    Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


@pytest.fixture
def gente(proyecto, autor, revisor, coordinador):
    return {
        "co": coordinador,
        "pr": autor,
        "pr_b": _u("pr_b", proyecto, "ESPECIALISTA"),
        "rv": revisor,
        "ma": _u("mand", proyecto, "CLIENTE_OBSERVADOR"),
    }


@pytest.fixture
def con_c3(proyecto):
    par = ProjectParameters.objects.get(project=proyecto, estado="VIGENTE")
    par.datos["parametros"].update(ORACULO["entradas"]["parametros"])
    par.save()
    return par


@pytest.fixture
def cron(proyecto, gente):
    return cr.importar_cronograma(proyecto, gente["co"], CSV, "fx_cronograma.csv", es_fixture=True)


# --- importar
def test_importar_guarda_tareas_y_vinculos_y_audita(cron, proyecto):
    assert cron.version == 1 and cron.sha256 == avance.sha256_texto(CSV)
    assert TareaCronograma.objects.count() == 2 and VinculoTareaElemento.objects.count() == 4 + 7
    assert AuditEvent.objects.filter(accion="CRONOGRAMA_IMPORTADO").count() == 1
    assert (
        sorted(
            VinculoTareaElemento.objects.filter(tarea__id_externo="FX-T1").values_list(
                "jej_id", flat=True
            )
        )[-1]
        == "FX-L1-S04"
    )


def test_csv_con_filas_malas_no_carga_nada_e_informa_todas(proyecto, gente):
    neg = (CRON / "fx_cronograma_neg.csv").read_text(encoding="utf-8")
    with pytest.raises(cr.CronogramaRechazado) as e:
        cr.importar_cronograma(proyecto, gente["co"], neg, "neg.csv")
    assert len({x.split(":")[0] for x in e.value.errores}) == 5
    assert not Cronograma.objects.exists() and not TareaCronograma.objects.exists()
    assert not AuditEvent.objects.filter(accion="CRONOGRAMA_IMPORTADO").exists()


def test_importar_exige_rol_y_rechaza_duplicado_y_acepta_version_nueva(proyecto, gente, cron):
    for q in ("pr", "rv", "ma"):
        with pytest.raises(SinPermiso):
            cr.importar_cronograma(
                proyecto, gente[q], CSV.replace("Montaje tramo A", "Otro"), "x.csv"
            )
    with pytest.raises(cr.Duplicado):
        cr.importar_cronograma(proyecto, gente["co"], CSV, "otra.csv")
    v2 = cr.importar_cronograma(
        proyecto, gente["co"], CSV.replace("Montaje tramo A", "Montaje A bis"), "v2.csv"
    )
    assert v2.version == 2 and Cronograma.objects.count() == 2


# --- declarar y verificar
def test_declarar_avance_reglas(proyecto, linea, dv1, gente):
    av = cr.declarar_avance(proyecto, gente["pr"], linea, "FX-L1-S01", True, D("2026-12-15"), HOY)
    assert (
        av.declarado_por == gente["pr"]
        and AuditEvent.objects.filter(accion="AVANCE_DECLARADO").count() == 1
    )
    for q in ("rv", "ma"):
        with pytest.raises(SinPermiso):
            cr.declarar_avance(proyecto, gente[q], linea, "FX-L1-S01", True, D("2026-12-15"), HOY)
    with pytest.raises(cr.DatoInvalido):
        cr.declarar_avance(
            proyecto, gente["pr"], linea, "FX-L1-S01", True, D("2027-01-01"), HOY
        )  # futura
    with pytest.raises(cr.DatoInvalido):
        cr.declarar_avance(
            proyecto, gente["pr"], linea, "FX-L1-SP1", True, D("2026-12-15"), HOY
        )  # no es tramo
    with pytest.raises(cr.DatoInvalido):
        cr.declarar_avance(proyecto, gente["pr"], linea, "FX-L1-S01", "si", D("2026-12-15"), HOY)
    assert AvanceElemento.objects.count() == 1


def test_verificar_avance_reglas(proyecto, linea, dv1, gente):
    av = cr.declarar_avance(proyecto, gente["pr"], linea, "FX-L1-S01", True, D("2026-12-15"), HOY)
    for q in ("pr", "pr_b", "ma"):
        with pytest.raises(SinPermiso):
            cr.verificar_avance(av, gente[q], D("2026-12-16"), HOY)
    with pytest.raises(cr.DatoInvalido):
        cr.verificar_avance(av, gente["rv"], D("2026-12-14"), HOY)  # antes de declarar
    av = cr.verificar_avance(av, gente["rv"], D("2026-12-16"), HOY)
    assert av.verificado_por == gente["rv"]
    with pytest.raises(cr.Duplicado):
        cr.verificar_avance(av, gente["rv"], D("2026-12-17"), HOY)


def test_el_declarante_no_verifica_su_propio_avance(proyecto, linea, dv1, gente):
    av = AvanceElemento.objects.create(
        line=linea,
        jej_id="FX-L1-S01",
        completado=True,
        fecha_declaracion=D("2026-12-15"),
        declarado_por=gente["rv"],
    )
    with pytest.raises(cr.DatoInvalido, match="no puede ser quien declaró"):
        cr.verificar_avance(av, gente["rv"], D("2026-12-16"), HOY)


# --- cortes
def _cargar_avance_del_oraculo(proyecto, linea, gente):
    mapa = {"U-0002": gente["pr"], "U-0004": gente["pr_b"]}
    for d in ORACULO["entradas"]["declaraciones"]:
        av = cr.declarar_avance(
            proyecto,
            mapa[d["declarado_por"]],
            linea,
            d["tramo_id"],
            d["completado"],
            D(d["fecha_declaracion"]),
            HOY,
        )
        if d["verificado_por"] == "U-0003":
            cr.verificar_avance(av, gente["rv"], D(d["fecha_verificacion"]), HOY)
        # la verificación de S02 por el propio declarante del oráculo no es almacenable: sin efecto en el cálculo


def test_emitir_sin_dia_de_corte_declarado_falla(proyecto, linea, dv1, gente, cron):
    with pytest.raises(cr.CorteNoEmitible, match="Sin día de corte declarado"):
        cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-18"), HOY)
    assert not CorteAvance.objects.exists()


def test_emitir_valida_dia_rol_y_futuro(proyecto, linea, dv1, gente, cron, con_c3):
    with pytest.raises(cr.CorteNoEmitible, match="no cae"):
        cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-17"), HOY)
    with pytest.raises(cr.CorteNoEmitible, match="futura"):
        cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2027-01-08"), HOY)
    for q in ("pr", "rv", "ma"):
        with pytest.raises(SinPermiso):
            cr.emitir_corte(proyecto, gente[q], linea, cron, D("2026-12-18"), HOY)


def test_corte_igual_al_oraculo_curva_y_congelado(proyecto, linea, dv1, gente, cron, con_c3):
    _cargar_avance_del_oraculo(proyecto, linea, gente)
    c1 = cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-18"), HOY)
    esperado = ORACULO["casos"][0]
    for k in (
        "peso_total_m",
        "programado_pct",
        "real_declarado_pct",
        "real_verificado_pct",
        "desviacion_pct",
    ):
        assert c1.resultado["global"][k] == esperado["global"][k]
    assert contratos.errores("progress-cut-1", c1.resultado) == []
    sha1 = c1.resultado_sha256
    # un avance posterior NO recalcula el corte emitido, y repetir la emisión falla
    with pytest.raises(
        cr.DatoInvalido, match="Indica el motivo"
    ):  # fecha <= último corte: exige motivo
        cr.declarar_avance(proyecto, gente["pr"], linea, "FX-L1-S09", True, D("2026-12-17"), HOY)
    assert not AvanceElemento.objects.filter(jej_id="FX-L1-S09").exists()  # sin fila creada
    tardia = cr.declarar_avance(
        proyecto,
        gente["pr"],
        linea,
        "FX-L1-S09",
        True,
        D("2026-12-17"),
        HOY,
        motivo="faltó cargarla (FIXTURE)",
    )
    assert tardia.motivo_registro == "faltó cargarla (FIXTURE)"
    with pytest.raises(cr.Duplicado, match="no se recalculan"):
        cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-18"), HOY)
    assert CorteAvance.objects.get(pk=c1.pk).resultado_sha256 == sha1
    # segundo corte: la curva reúne los cortes emitidos y coincide con el oráculo (S09 declarada el 17 dic
    # entra a partir de aquí y desplaza el real de T2, por eso solo se compara el programado y el corte 1)
    c2 = cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-25"), HOY)
    assert [p["fecha"] for p in c2.resultado["curva"]] == ["2026-12-18", "2026-12-25"]
    assert (
        c2.resultado["curva"][1]["programado_pct"]
        == ORACULO["casos"][1]["global"]["programado_pct"]
    )
    assert c2.resultado["curva"][0]["programado_pct"] == esperado["global"]["programado_pct"]
    # El punto de K1 dentro de K2 es EXACTAMENTE K1.resultado.global (congelado, no recalculado)
    for k in ("programado_pct", "real_declarado_pct", "real_verificado_pct"):
        assert c2.resultado["curva"][0][k] == c1.resultado["global"][k]
    # el registro tardío se informa como AVISO en K2, y K1 no cambió
    avisos = [a for a in c2.resultado["alertas"] if a["codigo"] == "AVANCE_REGISTRADO_TRAS_CORTE"]
    assert len(avisos) == 1 and "faltó cargarla (FIXTURE)" in avisos[0]["detalle"]
    assert not [a for a in c1.resultado["alertas"] if a["codigo"].endswith("TRAS_CORTE")]
    assert cr.auditar_corte(CorteAvance.objects.get(pk=c1.pk)) is True
    assert cr.auditar_corte(c2) is True
    assert CorteAvance.objects.get(pk=c1.pk).resultado_sha256 == sha1
    assert Notificacion.objects.filter(tipo="CORTE_EMITIDO", destinatario=gente["rv"]).count() == 2
    assert AuditEvent.objects.filter(accion="CORTE_EMITIDO").count() == 2


def test_vista_previa_no_persiste(proyecto, linea, dv1, gente, cron, con_c3):
    r = cr.vista_previa(proyecto, gente["co"], linea, cron, D("2026-12-18"))
    assert r["estado"] == "COMPLETO" and not CorteAvance.objects.exists()
    with pytest.raises(SinPermiso):
        cr.vista_previa(proyecto, gente["ma"], linea, cron, D("2026-12-18"))


def test_corte_sin_metodo_declarado_deja_programado_no_evaluado(
    proyecto, linea, dv1, gente, cron, con_c3
):
    par = ProjectParameters.objects.get(project=proyecto, estado="VIGENTE")
    del par.datos["parametros"]["c3_distribucion_plan"]
    par.save()
    c = cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-18"), HOY)
    assert (
        c.resultado["global"]["programado_pct"] is None
        and c.resultado["global"]["desviacion_pct"] is None
    )


# --- ADR 0031: anulación, orden de cortes, motivo en verificación y auditoría
def test_auditar_corte_detecta_resultado_alterado(proyecto, linea, dv1, gente, cron, con_c3):
    _cargar_avance_del_oraculo(proyecto, linea, gente)
    c1 = cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-18"), HOY)
    assert cr.auditar_corte(c1) is True
    c1.resultado["global"]["real_declarado_pct"] = 99.0  # alteración en memoria del JSON guardado
    assert cr.auditar_corte(c1) is False
    c1.resultado_sha256 = avance.hash_resultado(c1.resultado)  # alteración «con SHA recalculado»
    assert cr.auditar_corte(c1) is False  # el recálculo con lo que se sabía no coincide


def test_anular_avance_reglas_y_efecto_en_el_corte_siguiente(
    proyecto, linea, dv1, gente, cron, con_c3
):
    _cargar_avance_del_oraculo(proyecto, linea, gente)
    c1 = cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-18"), HOY)
    av = AvanceElemento.objects.get(jej_id="FX-L1-S01")
    for q in ("pr", "rv", "ma"):
        with pytest.raises(SinPermiso):
            cr.anular_avance(av, gente[q], "error")
    with pytest.raises(cr.DatoInvalido, match="indica el motivo"):
        cr.anular_avance(av, gente["co"], "  ")
    an = cr.anular_avance(av, gente["co"], "capturada en el tramo equivocado")
    assert an.anulada_en is not None
    with pytest.raises(cr.Duplicado, match="ya fue anulada"):
        cr.anular_avance(av, gente["co"], "otra vez")
    with pytest.raises(cr.Duplicado, match="ya fue anulada"):  # tampoco se verifica lo anulado
        cr.verificar_avance(av, gente["rv"], D("2026-12-20"), HOY, motivo="m")
    c2 = cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-25"), HOY)
    codigos = {a["codigo"] for a in c2.resultado["alertas"]}
    assert "AVANCE_ANULADO_TRAS_CORTE" in codigos
    assert CorteAvance.objects.get(pk=c1.pk).resultado_sha256 == c1.resultado_sha256
    assert cr.auditar_corte(c1) is True and cr.auditar_corte(c2) is True
    # el dato correcto se declara aparte
    nueva = cr.declarar_avance(
        proyecto, gente["pr"], linea, "FX-L1-S01", True, D("2026-12-26"), HOY
    )
    assert nueva.pk != av.pk


def test_corte_con_fecha_anterior_al_ultimo_emitido_da_conflicto(
    proyecto, linea, dv1, gente, cron, con_c3
):
    cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-25"), HOY)
    with pytest.raises(cr.CorteNoEmitible, match="en orden de fecha"):
        cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-18"), HOY)
    assert CorteAvance.objects.count() == 1


def test_verificacion_tardia_exige_motivo_y_guarda_fecha_de_registro(
    proyecto, linea, dv1, gente, cron, con_c3
):
    av = cr.declarar_avance(proyecto, gente["pr"], linea, "FX-L1-S01", True, D("2026-12-15"), HOY)
    cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-18"), HOY)
    with pytest.raises(cr.DatoInvalido, match="Indica el motivo"):
        cr.verificar_avance(av, gente["rv"], D("2026-12-16"), HOY)
    assert AvanceElemento.objects.get(pk=av.pk).verificado_por is None
    v = cr.verificar_avance(
        av, gente["rv"], D("2026-12-16"), HOY, motivo="se revisó tarde (FIXTURE)"
    )
    assert v.verificado_en is not None and v.motivo_verificacion == "se revisó tarde (FIXTURE)"


# --- encargo 34 (hallazgo 10): largos que la columna admite ------------------------------------
def _ids(n: int) -> str:
    """`ids:` de exactamente `n` caracteres (identificadores sintéticos de hasta 64)."""
    texto = "ids:" + "|".join(f"FX{i:07d}" for i in range(n // 10 + 1))
    return texto[:n]


def _csv_con(campo: str, largo: int) -> str:
    encabezado, fila1, fila2 = CSV.strip().splitlines()
    valores = dict(zip(encabezado.split(";"), fila2.split(";"), strict=True))
    valores[campo] = {
        "nombre": "n" * largo,
        "wbs": "1" * largo,
        "fuente": "f" * largo,
        "consulta_elementos": _ids(largo),
    }[campo]
    return "\n".join([encabezado, fila1, ";".join(valores.values())]) + "\n"


@pytest.mark.parametrize(
    "campo,tope", [("nombre", 300), ("wbs", 64), ("fuente", 200), ("consulta_elementos", 2000)]
)
def test_texto_mas_largo_que_la_columna_rechaza_con_la_fila(proyecto, gente, campo, tope):
    with pytest.raises(cr.CronogramaRechazado) as e:
        cr.importar_cronograma(proyecto, gente["co"], _csv_con(campo, tope + 1), "x.csv")
    assert e.value.errores == [f"fila 3: {campo} supera los {tope} caracteres"]
    assert not Cronograma.objects.exists() and not TareaCronograma.objects.exists()
    assert not VinculoTareaElemento.objects.exists()
    assert not AuditEvent.objects.filter(accion="CRONOGRAMA_IMPORTADO").exists()


@pytest.mark.parametrize(
    "campo,tope", [("nombre", 300), ("wbs", 64), ("fuente", 200), ("consulta_elementos", 2000)]
)
def test_texto_del_largo_de_la_columna_se_importa(proyecto, gente, campo, tope):
    cr.importar_cronograma(proyecto, gente["co"], _csv_con(campo, tope), "x.csv")
    assert len(getattr(TareaCronograma.objects.get(id_externo="FX-T2"), campo)) == tope


def test_largo_excedido_da_422_por_la_api(proyecto, gente, client):
    client.force_login(gente["co"])
    r = client.post(
        f"/api/v1/proyectos/{proyecto.codigo}/cronogramas",
        data={"nombre_original": "x.csv", "contenido": _csv_con("nombre", 301)},
        content_type="application/json",
    )
    assert r.status_code == 422 and r.json()["errores"][0].startswith("fila 3:")
    assert not Cronograma.objects.exists()


# --- destinatarios del corte sin una consulta por miembro (E41 T6, hallazgos A-08 y A-10) --------


def test_emitir_no_consulta_por_miembro(proyecto, linea, dv1, gente, cron, con_c3):
    def consultas_de_perfil(ctx):
        return sum("accounts_membership" in q["sql"] for q in ctx.captured_queries)

    with CaptureQueriesContext(connection) as pocos:
        cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-18"), HOY)
    for i in range(10):
        _u(f"fx-extra{i}", proyecto, "REVISOR" if i % 2 else "ADMIN")
    with CaptureQueriesContext(connection) as muchos:
        cr.emitir_corte(proyecto, gente["co"], linea, cron, D("2026-12-25"), HOY)
    assert consultas_de_perfil(muchos) == consultas_de_perfil(pocos)
    # mismos destinatarios: CO, PR y RV; nunca quien emite, el Mandante ni el administrador
    corte = CorteAvance.objects.get(fecha_corte=D("2026-12-25"))
    avisados = set(
        Notificacion.objects.filter(corte=corte).values_list("destinatario__username", flat=True)
    )
    assert avisados == {
        gente["rv"].username, gente["pr"].username, gente["pr_b"].username,
        *(f"fx-extra{i}" for i in range(10) if i % 2),
    }  # fmt: skip
