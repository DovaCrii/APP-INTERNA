"""T-d8: servicios de incidencias (transiciones condicionales, auditoría, notificaciones, concurrencia)."""

from __future__ import annotations

import pytest
from accounts.acceso import SinPermiso
from accounts.models import Membership, User
from core.models import AuditEvent
from design import services as dsvc
from jej_kernel import contratos
from seguimiento import contrato, servicios
from seguimiento.models import ComentarioIncidencia, HistorialIncidencia, Incidencia, Notificacion

from tests.kernel.test_changeset_canonico import OPS_V2

pytestmark = pytest.mark.django_db


def _u(nombre, proyecto, rol):
    u = User.objects.create_user(nombre, password="x")
    if rol:
        Membership.objects.create(user=u, project=proyecto, rol=rol)
    return u


@pytest.fixture
def gente(proyecto, autor, revisor, coordinador):
    return {
        "pr": autor,  # MODELADOR -> PR
        "rv": revisor,
        "co": coordinador,
        "pr2": _u("pr2", proyecto, "ESPECIALISTA"),
        "ad": _u("adm", proyecto, "ADMIN"),
        "ma": _u("mand", proyecto, "CLIENTE_OBSERVADOR"),
        "ext": _u("ext", proyecto, None),
    }


@pytest.fixture
def inc(proyecto, linea, dv1, gente):
    return servicios.crear_incidencia(
        proyecto, gente["pr"], linea, "FX-L1-S04", "DEFECTO", "Tramo con ovalización (FIXTURE)",
        "ALTA", gente["pr2"], es_fixture=True,
    )  # fmt: skip


def _hist(inc):
    return list(
        HistorialIncidencia.objects.filter(incidencia=inc).values_list("accion", "estado_nuevo")
    )


# --- crear
def test_crear_valida_audita_notifica_y_numera(proyecto, linea, dv1, gente, inc):
    assert inc.codigo == "INC-000001" and inc.estado == "ABIERTA" and inc.version == 1
    assert inc.clase_elemento == "TRAMO" and inc.design_version_id == dv1.pk
    assert contrato.validar(inc)["historial"][0]["accion"] == "CREAR"
    assert (
        AuditEvent.objects.filter(accion="INCIDENCIA_CREADA", objeto_id="INC-000001").count() == 1
    )
    n = Notificacion.objects.get(destinatario=gente["pr2"])
    assert n.tipo == "ASIGNADA" and n.leida_en is None
    otra = servicios.crear_incidencia(
        proyecto, gente["co"], linea, "FX-L1-V1", "CONSULTA", "t", "BAJA", gente["pr"]
    )
    assert otra.codigo == "INC-000002" and otra.clase_elemento == "COMPONENTE"


@pytest.mark.parametrize("quien", ["ad", "ma", "ext"])
def test_crear_por_roles_que_no_operan(proyecto, linea, dv1, gente, quien):
    with pytest.raises((SinPermiso, servicios.TransicionNoPermitida)):
        servicios.crear_incidencia(
            proyecto, gente[quien], linea, "FX-L1-S04", "DEFECTO", "t", "ALTA", gente["pr2"]
        )
    assert not Incidencia.objects.exists()


def test_crear_rechaza_datos_invalidos(proyecto, linea, dv1, gente):
    base = (proyecto, gente["pr"], linea)
    with pytest.raises(servicios.DatoInvalido):
        servicios.crear_incidencia(*base, "FX-NO-EXISTE", "DEFECTO", "t", "ALTA", gente["pr2"])
    with pytest.raises(servicios.DatoInvalido):
        servicios.crear_incidencia(*base, "FX-L1-S04", "DEFECTO", "t", "ALTA", None)
    with pytest.raises(servicios.DatoInvalido):  # responsable sin rol operativo
        servicios.crear_incidencia(*base, "FX-L1-S04", "DEFECTO", "t", "ALTA", gente["ma"])
    with pytest.raises(servicios.DatoInvalido):
        servicios.crear_incidencia(*base, "FX-L1-S04", "DEFECTO", "t", "ALTA", gente["ext"])
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        servicios.crear_incidencia(*base, "FX-L1-S04", "OTRO", "t", "ALTA", gente["pr2"])
    assert not Incidencia.objects.exists()


def test_crear_sin_version_vigente(proyecto, linea, gente):
    with pytest.raises(servicios.DatoInvalido):
        servicios.crear_incidencia(
            proyecto, gente["pr"], linea, "FX-L1-S04", "DEFECTO", "t", "ALTA", gente["pr2"]
        )


# --- flujo y permisos
def test_flujo_completo_con_historial_versiones_y_contrato(inc, gente):
    pr2, rv, co = gente["pr2"], gente["rv"], gente["co"]
    inc = servicios.transicionar(inc, pr2, "INICIAR", 1)
    inc = servicios.transicionar(
        inc, pr2, "RESOLVER", 2, {"resolucion": "Tramo reemplazado (FIXTURE)."}
    )
    assert (inc.estado, inc.resuelta_por_id, inc.version) == ("RESUELTA", pr2.pk, 3)
    inc = servicios.transicionar(inc, rv, "VERIFICAR_CERRAR", 3)
    assert (inc.estado, inc.cerrada_por_id, inc.version) == ("CERRADA", rv.pk, 4)
    inc = servicios.transicionar(inc, co, "REABRIR", 4, {"motivo": "Reapareció (FIXTURE)."})
    assert (inc.estado, inc.resuelta_por_id, inc.cerrada_por_id) == ("ABIERTA", None, None)
    assert [a for a, _ in _hist(inc)] == [
        "CREAR",
        "INICIAR",
        "RESOLVER",
        "VERIFICAR_CERRAR",
        "REABRIR",
    ]
    contrato.validar(inc)
    for a in ("INICIAR", "RESOLVER", "VERIFICAR_CERRAR", "REABRIR"):
        assert AuditEvent.objects.filter(accion=f"INCIDENCIA_{a}").count() == 1


def test_quien_resolvio_no_verifica_pero_el_autor_si(inc, gente):
    pr, pr2 = gente["pr"], gente["pr2"]
    inc = servicios.transicionar(inc, pr2, "INICIAR", 1)
    inc = servicios.transicionar(inc, pr2, "RESOLVER", 2, {"resolucion": "ok"})
    with pytest.raises(
        servicios.TransicionNoPermitida
    ) as e:  # pr2 resolvió: ni siendo "responsable"
        servicios.transicionar(inc, pr2, "VERIFICAR_CERRAR", 3)
    assert e.value.causa == "PERMISO"
    inc.refresh_from_db()
    assert inc.estado == "RESUELTA" and inc.version == 3
    inc = servicios.transicionar(inc, pr, "VERIFICAR_CERRAR", 3)  # el autor (PR) sí puede
    assert inc.estado == "CERRADA"


@pytest.mark.parametrize("quien", ["ad", "ma", "ext"])
def test_roles_sin_operacion_no_transicionan(inc, gente, quien):
    with pytest.raises((SinPermiso, servicios.TransicionNoPermitida)):
        servicios.transicionar(inc, gente[quien], "DESCARTAR", 1, {"motivo": "x"})
    inc.refresh_from_db()
    assert inc.estado == "ABIERTA" and inc.version == 1


def test_causas_estado_permiso_y_texto(inc, gente):
    with pytest.raises(servicios.TransicionNoPermitida) as e:
        servicios.transicionar(inc, gente["co"], "VERIFICAR_CERRAR", 1)
    assert e.value.causa == "ESTADO"
    with pytest.raises(servicios.TransicionNoPermitida) as e:
        servicios.transicionar(inc, gente["pr"], "INICIAR", 1)  # el autor no es el responsable
    assert e.value.causa == "PERMISO"
    inc = servicios.transicionar(inc, gente["pr2"], "INICIAR", 1)
    with pytest.raises(servicios.TransicionNoPermitida) as e:
        servicios.transicionar(inc, gente["pr2"], "RESOLVER", 2, {"resolucion": " "})
    assert e.value.causa == "TEXTO"


def test_rechazar_resolucion_notifica_a_quien_resolvio(inc, gente):
    inc = servicios.transicionar(inc, gente["pr2"], "INICIAR", 1)
    inc = servicios.transicionar(inc, gente["pr2"], "RESOLVER", 2, {"resolucion": "ok"})
    assert Notificacion.objects.filter(tipo="POR_VERIFICAR", destinatario=gente["rv"]).exists()
    assert not Notificacion.objects.filter(tipo="POR_VERIFICAR", destinatario=gente["pr2"]).exists()
    inc = servicios.transicionar(
        inc, gente["rv"], "RECHAZAR_RESOLUCION", 3, {"motivo": "Falta foto."}
    )
    assert inc.estado == "EN_CURSO"
    assert Notificacion.objects.filter(
        tipo="RESOLUCION_RECHAZADA", destinatario=gente["pr2"]
    ).exists()


def test_reasignar_notifica_y_exige_nuevo_responsable_operativo(inc, gente, proyecto):
    nuevo = _u("pr3", proyecto, "TOPOGRAFO")
    inc = servicios.transicionar(inc, gente["co"], "REASIGNAR", 1, {"responsable": nuevo})
    assert inc.responsable_id == nuevo.pk and inc.estado == "ABIERTA" and inc.version == 2
    assert Notificacion.objects.filter(tipo="ASIGNADA", destinatario=nuevo).exists()
    with pytest.raises(servicios.DatoInvalido):
        servicios.transicionar(inc, gente["co"], "REASIGNAR", 2, {"responsable": gente["ma"]})


def test_compartir_cambia_visibilidad(inc, gente):
    inc = servicios.transicionar(inc, gente["co"], "COMPARTIR", 1, {"confirmar": True})
    assert inc.visibilidad == "COMPARTIDA_MANDANTE" and inc.estado == "ABIERTA"
    with pytest.raises(servicios.TransicionNoPermitida):
        servicios.transicionar(inc, gente["pr"], "COMPARTIR", 2)


# --- concurrencia
def test_version_vieja_da_conflicto_con_mensaje_claro(inc, gente):
    servicios.transicionar(inc, gente["pr2"], "INICIAR", 1)
    with pytest.raises(servicios.ConflictoVersion, match="ahora está En curso"):
        servicios.transicionar(inc, gente["co"], "DESCARTAR", 1, {"motivo": "dup"})
    assert Incidencia.objects.get(pk=inc.pk).estado == "EN_CURSO"


def test_dos_transiciones_concurrentes_la_perdedora_recibe_conflicto_y_no_integrity_error(
    inc, gente, monkeypatch
):
    """Intercala otra transición entre la lectura y el UPDATE de la primera."""
    disparado = []

    def intercalar(pk):
        if not disparado:
            disparado.append(1)
            monkeypatch.setattr(servicios, "_antes_de_actualizar", lambda _pk: None)
            servicios.transicionar(
                Incidencia.objects.get(pk=pk), gente["co"], "DESCARTAR", 1, {"motivo": "dup"}
            )

    monkeypatch.setattr(servicios, "_antes_de_actualizar", intercalar)
    with pytest.raises(servicios.ConflictoVersion, match="ahora está Descartada"):
        servicios.transicionar(inc, gente["pr2"], "INICIAR", 1)  # ambas leyeron la versión 1
    # Nota: la transición intercalada corre dentro de la transacción envolvente de la prueba y se
    # revierte junto con la perdedora; lo que se verifica es el contrato del conflicto (tipo y mensaje
    # leídos del estado que dejó la ganadora), no la persistencia entre transacciones reales.
    assert AuditEvent.objects.filter(accion="INCIDENCIA_INICIAR").count() == 0


# --- comentarios y ancla
def test_comentar_reglas_por_rol(inc, gente):
    c = servicios.comentar(inc, gente["rv"], " Revisado. ")
    assert c.texto == "Revisado." and ComentarioIncidencia.objects.count() == 1
    with pytest.raises(SinPermiso):
        servicios.comentar(inc, gente["ad"], "x")
    with pytest.raises(SinPermiso):  # Mandante: solo lo compartido
        servicios.comentar(inc, gente["ma"], "x")
    with pytest.raises(servicios.DatoInvalido):
        servicios.comentar(inc, gente["rv"], "   ")
    inc = servicios.transicionar(inc, gente["co"], "COMPARTIR", 1, {"confirmar": True})
    assert servicios.comentar(inc, gente["ma"], "Gracias").autor == gente["ma"]
    assert Notificacion.objects.filter(tipo="COMENTARIO").exists()


def test_ancla_obsoleta_es_advertencia_y_no_cambia_el_estado(proyecto, linea, dv1, gente, inc):
    assert servicios.ancla_obsoleta(inc) is None  # misma versión
    sp1 = servicios.crear_incidencia(
        proyecto, gente["pr"], linea, "FX-L1-SP1", "DEFECTO", "t", "BAJA", gente["pr2"]
    )
    s01 = servicios.crear_incidencia(
        proyecto, gente["pr"], linea, "FX-L1-S01", "DEFECTO", "t", "BAJA", gente["pr2"]
    )
    cs = dsvc.crear_changeset(linea, gente["pr"], "EDITADO", OPS_V2, base_version=dv1)
    cs = dsvc.enviar_a_revision(cs, 1)
    cs = dsvc.aprobar(cs, gente["rv"], cs.version)
    dsvc.publicar(cs, gente["rv"], cs.version)
    aviso = servicios.ancla_obsoleta(inc)  # S04 depende del nodo N05, que se movió
    assert aviso and aviso["categoria"] == "DESPLAZADO" and aviso["version_vigente"] == 2
    assert servicios.ancla_obsoleta(sp1)["categoria"] == "QUITADO"
    assert servicios.ancla_obsoleta(s01) is None  # S01 no cambió
    inc.refresh_from_db()
    assert inc.estado == "ABIERTA" and inc.version == 1  # solo advertencia


def test_todo_el_ciclo_valida_issue_1_en_cada_paso(inc, gente):
    pasos = [
        ("INICIAR", "pr2", {}),
        ("RESOLVER", "pr2", {"resolucion": "ok"}),
        ("RECHAZAR_RESOLUCION", "rv", {"motivo": "no"}),
        ("DESCARTAR", "co", {"motivo": "dup"}),
    ]
    for accion, quien, datos in pasos:
        inc = servicios.transicionar(inc, gente[quien], accion, inc.version, datos)
        assert contratos.errores("issue-1", contrato.a_contrato(inc)) == []
    assert inc.estado == "DESCARTADA"


# --- ADR 0030: visibilidad del mandante
def test_compartir_exige_confirmar_y_repetir_se_deniega(inc, gente):
    with pytest.raises(servicios.DatoInvalido, match="Confirma que leíste"):
        servicios.transicionar(inc, gente["co"], "COMPARTIR", 1)
    with pytest.raises(servicios.DatoInvalido):
        servicios.transicionar(inc, gente["co"], "COMPARTIR", 1, {"confirmar": "si"})
    inc.refresh_from_db()
    assert inc.visibilidad == "INTERNA" and inc.version == 1
    inc = servicios.transicionar(inc, gente["co"], "COMPARTIR", 1, {"confirmar": True})
    with pytest.raises(servicios.TransicionNoPermitida, match="Ya está compartida"):
        servicios.transicionar(inc, gente["co"], "COMPARTIR", 2, {"confirmar": True})


def test_dejar_de_compartir_reglas_y_no_notifica_al_mandante(inc, gente):
    inc = servicios.transicionar(inc, gente["co"], "COMPARTIR", 1, {"confirmar": True})
    for quien in ("pr", "rv", "pr2", "ma", "ad"):  # solo el Coordinador
        with pytest.raises((servicios.TransicionNoPermitida, SinPermiso)):
            servicios.transicionar(inc, gente[quien], "DEJAR_DE_COMPARTIR", 2, {"motivo": "x"})
    with pytest.raises(servicios.TransicionNoPermitida, match="Indica por qué dejas de compartir"):
        servicios.transicionar(inc, gente["co"], "DEJAR_DE_COMPARTIR", 2, {})
    inc.refresh_from_db()
    assert inc.visibilidad == "COMPARTIDA_MANDANTE" and inc.version == 2
    antes = Notificacion.objects.count()
    inc = servicios.transicionar(inc, gente["co"], "DEJAR_DE_COMPARTIR", 2, {"motivo": "error"})
    assert inc.visibilidad == "INTERNA" and inc.version == 3
    assert not Notificacion.objects.filter(destinatario=gente["ma"]).exists()
    assert Notificacion.objects.count() == antes  # ni al equipo: es una decisión del Coordinador
    assert AuditEvent.objects.filter(accion="INCIDENCIA_DEJAR_DE_COMPARTIR").count() == 1
    assert [a for a, _ in _hist(inc)][-2:] == ["COMPARTIR", "DEJAR_DE_COMPARTIR"]
    contrato.validar(inc)
    with pytest.raises(servicios.TransicionNoPermitida, match="No está compartida"):
        servicios.transicionar(inc, gente["co"], "DEJAR_DE_COMPARTIR", 3, {"motivo": "x"})


def test_comentarios_nacen_internos_y_el_mandante_siempre_comparte(inc, gente):
    assert servicios.comentar(inc, gente["rv"], "a").visibilidad == "INTERNO"
    with pytest.raises(servicios.DatoInvalido, match="solo puede ser interno"):
        servicios.comentar(inc, gente["rv"], "b", visible_mandante=True)
    inc = servicios.transicionar(inc, gente["co"], "COMPARTIR", 1, {"confirmar": True})
    assert (
        servicios.comentar(inc, gente["rv"], "c", visible_mandante=True).visibilidad == "COMPARTIDO"
    )
    assert servicios.comentar(inc, gente["rv"], "d").visibilidad == "INTERNO"
    assert (
        servicios.comentar(inc, gente["ma"], "e", visible_mandante=False).visibilidad
        == "COMPARTIDO"
    )
    inc = servicios.transicionar(inc, gente["co"], "DEJAR_DE_COMPARTIR", 2, {"motivo": "x"})
    with pytest.raises(SinPermiso):  # tras dejar de compartir el Mandante ya no comenta
        servicios.comentar(inc, gente["ma"], "f")
