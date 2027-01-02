"""Notas ancladas: modelo, visibilidad y permisos (ADR 0057). Solo datos FIXTURE."""

from __future__ import annotations

import pytest
from core.models import AuditEvent
from django.db import IntegrityError, transaction
from django.utils import timezone
from projects.models import Project
from visor import emisiones, notas, publicacion
from visor.models import ErrorInmutable, EventoNota, Nota, PaqueteVisor
from visor.servicios import ErrorVisor

from tests.viewer.ayudas_notas import (
    GID,
    GID_REPETIDO,
    actuar,
    armar_notas,
    crear,
    emitir,
    membresia,
    modelo,
    nueva_version,
    pedido,
    textos,
)


@pytest.fixture
def mundo(db, tmp_path, settings):
    return armar_notas(tmp_path, settings)


def _sin_rastro(filas=0, eventos=0):
    assert Nota.objects.count() == filas
    assert AuditEvent.objects.filter(accion__startswith="NOTA_").count() == eventos


def test_enviada_no_cambia_ni_se_borra_y_el_borrador_si(mundo):
    emitir(mundo)
    enviada = crear(mundo, mundo["revisor"])
    enviada.documento = {**enviada.documento, "texto": "FIXTURE otro"}
    for hacer in (enviada.save, enviada.delete, Nota.objects.all().delete):
        with pytest.raises(ErrorInmutable):
            hacer()
    with pytest.raises(ErrorInmutable):
        Nota.objects.update(compartida=True)
    evento = EventoNota.objects.get()
    with pytest.raises(ErrorInmutable):
        evento.delete()
    with pytest.raises(ErrorInmutable):
        evento.save()
    borrador = crear(mundo, mundo["revisor"], enviar=False)
    assert not borrador.eventos.exists() and borrador.enviada_en is None
    borrador.delete()
    assert Nota.objects.count() == 1


@pytest.mark.parametrize(
    "campos",
    [
        {"estado": "OTRO", "enviada_en": timezone.now()},
        {"estado": "ABIERTA"},
        {"estado": "BORRADOR", "enviada_en": timezone.now()},
        {"estado": "BORRADOR", "compartida": True},
    ],
)
def test_la_base_rechaza_estados_incoherentes(mundo, campos):
    emitir(mundo)
    doc = crear(mundo, mundo["revisor"]).documento
    with pytest.raises(IntegrityError), transaction.atomic():
        Nota.objects.create(
            uuid="00000000-0000-4000-8000-000000000009",
            paquete=mundo["paquete"], autor=mundo["revisor"], documento=doc, **campos,
        )  # fmt: skip


def test_el_documento_lo_completa_el_servidor(mundo):
    emitir(mundo)
    nota = crear(mundo, mundo["revisor"], texto=" FIXTURE uno\r\ndos ")
    d = nota.documento
    assert d["texto"] == "FIXTURE uno\ndos" and d["id"] == str(nota.uuid)
    p = mundo["paquete"]
    assert d["paquete"]["manifiesto_sha256"] == p.manifiesto_sha256
    assert d["paquete"]["origen_local_m"] == p.manifiesto["origen_local_m"]
    assert notas.codigo_de(nota) == f"N-{nota.uuid.hex[:6].upper()}"


def test_la_auditoria_no_guarda_el_texto_ni_los_borradores(mundo):
    emitir(mundo)
    crear(mundo, mundo["revisor"], texto="FIXTURE secreto", enviar=False)
    _sin_rastro(filas=1)
    nota = crear(mundo, mundo["revisor"], texto="FIXTURE secreto")
    actuar(mundo, mundo["publicador"], nota, "resolver", texto="FIXTURE cierre")
    eventos = AuditEvent.objects.filter(accion__startswith="NOTA_").order_by("pk")
    assert [e.accion for e in eventos] == ["NOTA_ENVIADA", "NOTA_RESUELTA"]
    assert all("FIXTURE" not in str(e.despues) for e in eventos)
    assert eventos[0].despues["nota"] == str(nota.uuid)


def test_repetir_el_mismo_pedido_no_duplica(mundo):
    emitir(mundo)
    m, usuario = membresia(mundo, mundo["revisor"]), mundo["revisor"]
    uno = pedido()
    nota, creada = notas.crear(mundo["paquete"], m, usuario, uno)
    otra, repetida = notas.crear(mundo["paquete"], m, usuario, dict(uno))
    assert creada and not repetida and otra.pk == nota.pk
    _sin_rastro(filas=1, eventos=1)
    with pytest.raises(notas.NotaCambiada):
        notas.crear(mundo["paquete"], m, usuario, {**uno, "texto": "FIXTURE cambiado"})
    otro = mundo["publicador"]
    with pytest.raises(notas.NotaCambiada):
        notas.crear(mundo["paquete"], membresia(mundo, otro), otro, uno)


@pytest.mark.parametrize("extra", ["paquete", "origen_local_m", "manifiesto_sha256", "estado"])
def test_lo_que_pone_el_servidor_no_se_acepta_del_cliente(mundo, extra):
    emitir(mundo)
    with pytest.raises(ErrorVisor, match="formato"):
        notas.crear(
            mundo["paquete"], membresia(mundo, mundo["revisor"]), mundo["revisor"],
            pedido(**{extra: "FIXTURE"}),
        )  # fmt: skip
    _sin_rastro()


@pytest.mark.parametrize(
    ("texto", "mensaje"), [("  ", "Escriba"), ("x" * 501, "hasta 500"), ("a\x00b", "hasta 500")]
)
def test_texto_invalido(mundo, texto, mensaje):
    emitir(mundo)
    with pytest.raises(ErrorVisor, match=mensaje):
        crear(mundo, mundo["revisor"], texto=texto)
    _sin_rastro()


def test_elemento_por_global_id_unico(mundo):
    p = modelo(mundo)
    emitir(mundo, p)

    def ancla(gid):
        return {"tipo": "ELEMENTO", "elementos": [{"global_id": gid}]}

    nota = crear(mundo, mundo["revisor"], p, ancla=ancla(GID))
    assert nota.documento["ancla"]["elementos"] == [
        {"global_id": GID, "clase_ifc": "IfcWall", "nombre": "Muro FIXTURE 0"}
    ]
    for gid in (GID_REPETIDO, "FIXTURE0000000000000Z9"):
        with pytest.raises(ErrorVisor, match="identificador único"):
            crear(mundo, mundo["revisor"], p, ancla=ancla(gid))
    completo = {"tipo": "ELEMENTO", "elementos": [{"global_id": GID, "clase_ifc": "IfcX"}]}
    with pytest.raises(ErrorVisor, match="formato"):
        crear(mundo, mundo["revisor"], p, ancla=completo)
    _sin_rastro(filas=1, eventos=1)


def test_un_elemento_no_se_ancla_en_una_nube(mundo):
    emitir(mundo)
    with pytest.raises(ErrorVisor):
        crear(
            mundo, mundo["revisor"],
            ancla={"tipo": "ELEMENTO", "elementos": [{"global_id": GID}]},
        )  # fmt: skip
    _sin_rastro()


# --- visibilidad ------------------------------------------------------------------------------------------


def test_cada_revisor_ve_lo_suyo_y_lo_compartido(mundo):
    emitir(mundo, None, mundo["revisor"], mundo["revisor_b"])
    de_a = crear(mundo, mundo["revisor"], texto="FIXTURE de A")
    crear(mundo, mundo["revisor_b"], texto="FIXTURE de B")
    crear(mundo, mundo["revisor_b"], texto="FIXTURE borrador de B", enviar=False)
    assert textos(mundo, mundo["revisor"]) == ["FIXTURE de A"]
    assert textos(mundo, mundo["publicador"]) == ["FIXTURE de A", "FIXTURE de B"]
    assert textos(mundo, mundo["admin"]) == ["FIXTURE de A", "FIXTURE de B"]
    actuar(mundo, mundo["publicador"], de_a, "compartir")
    assert "FIXTURE de A" in textos(mundo, mundo["revisor_b"])


def test_quien_publica_no_ve_borradores_ajenos(mundo):
    emitir(mundo)
    crear(mundo, mundo["revisor"], enviar=False)
    assert textos(mundo, mundo["publicador"]) == []


def test_sumado_en_la_v2_no_recibe_la_v1_y_abrir_v1_no_trae_la_v2(mundo):
    emitir(mundo)
    de_v1 = crear(mundo, mundo["revisor"], texto="FIXTURE v1")
    actuar(mundo, mundo["publicador"], de_v1, "compartir")
    v2 = nueva_version(mundo)
    emitir(mundo, v2, mundo["revisor"], mundo["revisor_b"])
    crear(mundo, mundo["revisor"], v2, texto="FIXTURE v2")
    assert textos(mundo, mundo["revisor"], v2) == ["FIXTURE v1", "FIXTURE v2"]
    assert textos(mundo, mundo["revisor_b"], v2) == []
    assert textos(mundo, mundo["publicador"]) == ["FIXTURE v1"]
    assert textos(mundo, mundo["publicador"], v2) == ["FIXTURE v1", "FIXTURE v2"]


def test_quitado_el_acceso_en_v1_no_ve_ni_la_propia(mundo):
    emision = emitir(mundo)
    crear(mundo, mundo["revisor"], texto="FIXTURE v1")
    v2 = nueva_version(mundo)
    emitir(mundo, v2)
    emisiones.quitar_acceso(emision, mundo["publicador"], membresia(mundo, mundo["revisor"]))
    assert textos(mundo, mundo["revisor"], v2) == []


def test_una_version_retirada_deja_de_mostrar_sus_notas(mundo):
    emitir(mundo)
    crear(mundo, mundo["revisor"], texto="FIXTURE v1")
    v2 = nueva_version(mundo)
    publicacion.retirar(mundo["archivo"], 1, mundo["publicador"], "FIXTURE")
    assert textos(mundo, mundo["publicador"], v2) == []
    assert Nota.objects.count() == 1


# --- permisos ---------------------------------------------------------------------------------------------


def test_publicar_crea_aunque_este_por_emitir_y_revisar_no(mundo):
    crear(mundo, mundo["publicador"])
    with pytest.raises(ErrorVisor):
        crear(mundo, mundo["revisor"])
    _sin_rastro(filas=1, eventos=1)


def _cerrar(mundo, emision):
    emisiones.cerrar(emision, mundo["publicador"])


def _danar(mundo, emision):
    p = PaqueteVisor.objects.get(pk=mundo["paquete"].pk)
    p.estado = PaqueteVisor.DANADO
    p.save()


def _retirar(mundo, emision):
    publicacion.retirar(mundo["archivo"], 1, mundo["publicador"], "FIXTURE")


def _cerrar_proyecto(mundo, emision):
    Project.objects.filter(pk=mundo["project"].pk).update(estado="CERRADO")


@pytest.mark.parametrize("hacer", [_cerrar, _danar, _retirar, _cerrar_proyecto])
def test_no_se_crea_donde_ya_no_se_puede(mundo, hacer):
    emision = emitir(mundo)
    hacer(mundo, emision)
    with pytest.raises((ErrorVisor, notas.NotaNoVisible)):
        crear(mundo, mundo["revisor"])
    _sin_rastro()


def test_quien_cierra_que(mundo):
    emitir(mundo, None, mundo["revisor"], mundo["revisor_b"])
    nota = crear(mundo, mundo["revisor"])
    for accion, quien in (
        ("resolver", "revisor"),
        ("compartir", "revisor"),
        ("reabrir", "revisor"),
    ):
        with pytest.raises(ErrorVisor):
            actuar(mundo, mundo[quien], nota, accion)
    nota = actuar(mundo, mundo["revisor"], nota, "descartar", texto="FIXTURE motivo")
    assert nota.estado == Nota.DESCARTADA
    nota = actuar(mundo, mundo["publicador"], nota, "reabrir")
    nota = actuar(mundo, mundo["publicador"], nota, "resolver")
    assert nota.estado == Nota.RESUELTA
    with pytest.raises(ErrorVisor):
        actuar(mundo, mundo["revisor"], nota, "descartar", texto="FIXTURE")
    assert [e.accion for e in nota.eventos.order_by("pk")] == [
        "ENVIADA", "DESCARTADA", "REABIERTA", "RESUELTA",
    ]  # fmt: skip


def test_descartar_exige_motivo_y_la_ajena_no_se_toca(mundo):
    emitir(mundo, None, mundo["revisor"], mundo["revisor_b"])
    nota = crear(mundo, mundo["revisor"])
    with pytest.raises(ErrorVisor, match="motivo"):
        actuar(mundo, mundo["publicador"], nota, "descartar", texto=" ")
    with pytest.raises(notas.NotaNoVisible):
        actuar(mundo, mundo["revisor_b"], nota, "descartar", texto="FIXTURE")


def test_enviada_no_se_edita_y_dos_pestanas_no_se_pisan(mundo):
    emitir(mundo)
    borrador = crear(mundo, mundo["revisor"], enviar=False)
    rev = borrador.rev
    actuar(mundo, mundo["revisor"], borrador, "editar", texto="FIXTURE pestaña 1")
    with pytest.raises(notas.NotaCambiada):
        actuar(mundo, mundo["revisor"], borrador, "editar", rev=rev, texto="FIXTURE pestaña 2")
    borrador.refresh_from_db()
    assert borrador.documento["texto"] == "FIXTURE pestaña 1"
    enviada = actuar(mundo, mundo["revisor"], borrador, "enviar", texto="FIXTURE final")
    assert (enviada.estado, enviada.documento["texto"]) == ("ABIERTA", "FIXTURE final")
    with pytest.raises(ErrorVisor):
        actuar(mundo, mundo["revisor"], enviada, "editar", texto="FIXTURE no")
    _sin_rastro(filas=1, eventos=1)


def test_borrador_con_revision_cerrada_solo_se_lee_o_borra(mundo):
    emision = emitir(mundo)
    crear(mundo, mundo["revisor"], enviar=False)
    v2 = nueva_version(mundo)
    emitir(mundo, v2)  # cierra la v1
    m = membresia(mundo, mundo["revisor"])
    ctx = notas.contexto(m, mundo["project"])
    visto = notas.visibles(v2, m).get()
    assert notas.acciones_de(visto, ctx) == ["borrar"]
    assert emision.pk
    actuar(mundo, mundo["revisor"], visto, "borrar", paquete=v2)
    assert not Nota.objects.exists()


def test_proyecto_cerrado_es_solo_lectura(mundo):
    emitir(mundo)
    nota = crear(mundo, mundo["revisor"])
    _cerrar_proyecto(mundo, None)
    with pytest.raises(ErrorVisor, match="cerrado"):
        actuar(mundo, mundo["publicador"], nota, "resolver")
    assert textos(mundo, mundo["publicador"]) == ["Nota FIXTURE"]


def test_reenviar_un_borrador_ya_guardado_lo_envia(mundo):
    emitir(mundo)
    usuario = mundo["revisor"]
    m = membresia(mundo, usuario)
    uno = pedido(enviar=False)
    nota, _ = notas.crear(mundo["paquete"], m, usuario, dict(uno))
    assert nota.estado == Nota.BORRADOR
    for _ in range(2):  # repetirlo no duplica el envío
        otra, creada = notas.crear(mundo["paquete"], m, usuario, {**uno, "enviar": True})
        assert not creada and otra.pk == nota.pk and otra.estado == Nota.ABIERTA
    assert otra.rev == 2 and list(otra.eventos.values_list("accion", flat=True)) == ["ENVIADA"]
