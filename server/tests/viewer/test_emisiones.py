"""Emisiones y la regla única de visibilidad (ADR 0054, tanda S3). Solo datos FIXTURE."""

from __future__ import annotations

import pytest
from accounts import servicios as cuentas
from accounts.models import Membership, User
from core.models import AuditEvent
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from visor import emisiones, miniaturas, publicacion, servicios
from visor.models import Destinatario, Emision, PaqueteVisor

from tests.django.test_visor_miniaturas import _png
from tests.viewer.ayudas import TRAMO, armar_mundo, cliente, persona, urls

VISTAS = ("lista", "pagina", "datos", "miniatura", "inicio")


@pytest.fixture
def mundo(db, tmp_path, settings):
    m = armar_mundo(tmp_path, settings)
    m["membresia"] = Membership.objects.get(user=m["revisor"])
    m["otro"] = persona("fx-revisor-2", m["project"], "REVISOR")
    miniaturas.fijar(m["paquete"], m["publicador"], _png())
    return m


def _emitir(mundo, paquete=None, **k):
    return emisiones.emitir(
        paquete or mundo["paquete"], mundo["publicador"], [mundo["membresia"]], **k
    )


def _ven(mundo, usuario, paquete=None) -> dict[str, bool]:
    """Qué muestra cada una de las cinco vistas a `usuario` para esa versión."""
    p = paquete or mundo["paquete"]
    u, c = urls(mundo, p), cliente(usuario)
    lista = c.get(u["lista"])
    assert lista.status_code == 200
    inicio = c.get(reverse("portal:inicio")).content.decode()
    pagina = c.get(u["pagina"], {"version": p.version}).status_code
    estados = {
        "datos": c.get(u["datos"], **TRAMO).status_code,
        "miniatura": c.get(u["miniatura"]).status_code,
    }
    assert pagina in (200, 503, 404) and set(estados.values()) <= {200, 206, 404}
    return {
        "lista": "Patio norte" in lista.content.decode(),
        "pagina": pagina != 404,
        "datos": estados["datos"] == 206,
        "miniatura": estados["miniatura"] == 200,
        "inicio": "Patio norte" in inicio,
    }


def _todas(valor: bool) -> dict[str, bool]:
    return dict.fromkeys(VISTAS, valor)


def test_por_emitir_no_la_ve_el_revisor_en_ninguna_vista(mundo):
    assert _ven(mundo, mundo["revisor"]) == _todas(False)
    assert _ven(mundo, mundo["publicador"]) == _todas(True)
    assert _ven(mundo, mundo["admin"]) == _todas(True)


def test_en_revision_la_ve_solo_el_elegido(mundo):
    _emitir(mundo, mensaje="Revisar el patio")
    assert _ven(mundo, mundo["revisor"]) == _todas(True)
    assert _ven(mundo, mundo["otro"]) == _todas(False)


def test_cerrada_deja_de_verse_y_reabrir_la_devuelve(mundo):
    e = _emitir(mundo)
    emisiones.cerrar(e, mundo["publicador"])
    assert _ven(mundo, mundo["revisor"]) == _todas(False)
    assert _ven(mundo, mundo["publicador"]) == _todas(True) | {"inicio": False}
    emisiones.reabrir(Emision.objects.get(pk=e.pk), mundo["publicador"])
    assert _ven(mundo, mundo["revisor"]) == _todas(True)


def test_retirada_no_la_ve_nadie(mundo):
    _emitir(mundo)
    publicacion.retirar(mundo["archivo"], 1, mundo["publicador"], "FIXTURE retiro")
    assert _ven(mundo, mundo["revisor"]) == _todas(False)
    assert _ven(mundo, mundo["publicador"]) == _todas(False) | {"lista": True}


def test_quitar_el_acceso_o_la_membresia_lo_corta(mundo):
    e = _emitir(mundo)
    emisiones.quitar_acceso(e, mundo["publicador"], mundo["membresia"])
    assert _ven(mundo, mundo["revisor"]) == _todas(False)
    emisiones.compartir(e, mundo["publicador"], [mundo["membresia"]])
    assert _ven(mundo, mundo["revisor"]) == _todas(True)

    cuentas.revocar(mundo["revisor"], mundo["project"], actor=mundo["admin"])
    assert not Destinatario.objects.filter(emision=e).exists()
    assert cliente(mundo["revisor"]).get(urls(mundo)["datos"]).status_code == 404
    cuentas.asignar(mundo["revisor"], mundo["project"], "REVISOR", actor=mundo["admin"])
    assert _ven(mundo, mundo["revisor"]) == _todas(False)  # volver a agregar no devuelve nada


def _version_2(mundo) -> PaqueteVisor:
    return publicacion.publicar(
        mundo["project"], mundo["publicador"], mundo["origen"], mundo["carpeta"], "Patio norte",
        nueva_version=True,
    )  # fmt: skip


def test_version_nueva_por_emitir_no_tapa_la_anterior_y_al_emitir_la_reemplaza(mundo):
    primera = _emitir(mundo)
    v2 = _version_2(mundo)
    miniaturas.fijar(v2, mundo["publicador"], _png(tono=0x20))  # no hereda la anterior
    assert _ven(mundo, mundo["revisor"]) == _todas(True)
    assert _ven(mundo, mundo["revisor"], v2) | {"lista": False, "inicio": False} == _todas(False)
    html = cliente(mundo["revisor"]).get(urls(mundo)["pagina"]).content.decode()
    assert f"/datos/{v2.uuid}/" not in html

    _emitir(mundo, v2)
    primera.refresh_from_db()
    assert primera.motivo_cierre == "Reemplazada por la versión 2"
    assert cliente(mundo["revisor"]).get(urls(mundo)["datos"]).status_code == 404
    assert _ven(mundo, mundo["revisor"], v2) == _todas(True)


def _abiertas() -> list[int]:
    """Versiones en revisión: emisión abierta de un paquete no retirado."""
    return list(
        Emision.objects.filter(cerrada_en__isnull=True)
        .exclude(paquete__estado=PaqueteVisor.RETIRADO)
        .values_list("paquete__version", flat=True)
    )


POSTERIOR = "La versión 2 es posterior y ya fue emitida"


@pytest.mark.parametrize("como", ["en revisión", "cerrada", "dañada"])
def test_con_una_posterior_emitida_la_anterior_no_se_reabre(mundo, como):
    primera = _emitir(mundo)
    v2 = _version_2(mundo)
    segunda = _emitir(mundo, v2)
    if como == "cerrada":
        emisiones.cerrar(segunda, mundo["publicador"])
    elif como == "dañada":
        v2.estado = PaqueteVisor.DANADO
        v2.save()
    antes = _abiertas()
    with pytest.raises(servicios.ErrorVisor, match=POSTERIOR):
        emisiones.reabrir(primera, mundo["publicador"])
    assert _abiertas() == antes and antes in ([], [2])


def test_la_anterior_no_se_emite_despues_de_la_posterior(mundo):
    v2 = _version_2(mundo)
    _emitir(mundo, v2)
    with pytest.raises(servicios.ErrorVisor, match=POSTERIOR):
        _emitir(mundo)
    assert _abiertas() == [2]


@pytest.mark.parametrize("emitida_antes", [True, False])
def test_retirada_la_posterior_vuelve_la_anterior(mundo, emitida_antes):
    primera = _emitir(mundo) if emitida_antes else None
    _emitir(mundo, _version_2(mundo))
    publicacion.retirar(mundo["archivo"], 2, mundo["publicador"], "FIXTURE retiro")
    if emitida_antes:
        emisiones.reabrir(primera, mundo["publicador"])
    else:
        _emitir(mundo)
    assert _abiertas() == [1]
    assert _ven(mundo, mundo["revisor"]) == _todas(True)


def test_control_una_posterior_sin_emitir_no_impide_reabrir(mundo):
    primera = _emitir(mundo)
    _version_2(mundo)
    emisiones.cerrar(primera, mundo["publicador"])
    emisiones.reabrir(Emision.objects.get(pk=primera.pk), mundo["publicador"])
    assert _abiertas() == [1]


def test_carpeta_sin_archivos_visibles_no_se_nombra_al_revisor(mundo):
    servicios.crear_ruta(mundo["project"], mundo["publicador"], "09 Reservada")
    _emitir(mundo)
    lista = urls(mundo)["lista"]
    html = cliente(mundo["revisor"]).get(lista).content.decode()
    assert "02 Nubes" in html and "Patio" in html and "09 Reservada" not in html
    assert "09 Reservada" in cliente(mundo["publicador"]).get(lista).content.decode()
    reservada = mundo["carpeta"].__class__.objects.get(nombre="09 Reservada")
    assert cliente(mundo["revisor"]).get(lista, {"carpeta": reservada.pk}).status_code == 404


def test_emitir_exige_revisores_del_proyecto(mundo):
    p, quien = mundo["paquete"], mundo["publicador"]
    with pytest.raises(servicios.ErrorVisor, match="Elija al menos un revisor."):
        emisiones.emitir(p, quien, [])
    ajena = Membership.objects.get(user=mundo["vecino"])
    admin = Membership.objects.get(user=mundo["admin"])
    externo = persona("fx-externo", mundo["project"], "CLIENTE_OBSERVADOR", tipo=User.EXTERNO)
    for m in (ajena, admin, Membership.objects.get(user=externo)):
        with pytest.raises(servicios.ErrorVisor, match="revisores de este proyecto"):
            emisiones.emitir(p, quien, [mundo["membresia"], m])
    assert not Emision.objects.exists()
    with pytest.raises(servicios.ErrorVisor, match="500"):
        _emitir(mundo, mensaje="x" * 501)


def test_solo_quien_publica_emite_y_no_dos_veces(mundo):
    with pytest.raises(PermissionDenied):
        emisiones.emitir(mundo["paquete"], mundo["revisor"], [mundo["membresia"]])
    e = emisiones.emitir(mundo["paquete"], mundo["admin"], [mundo["membresia"]])
    with pytest.raises(servicios.ErrorVisor, match="ya fue emitida"):
        _emitir(mundo)
    for accion in (emisiones.cerrar, emisiones.reabrir):
        with pytest.raises(PermissionDenied):
            accion(e, mundo["revisor"])
    with pytest.raises(PermissionDenied):
        emisiones.quitar_acceso(e, mundo["revisor"], mundo["membresia"])


def test_todo_cambio_queda_en_auditoria(mundo):
    e = _emitir(mundo)
    otra = Membership.objects.get(user=mundo["otro"])
    emisiones.compartir(e, mundo["publicador"], [otra])
    emisiones.quitar_acceso(e, mundo["publicador"], otra)
    emisiones.cerrar(e, mundo["publicador"])
    emisiones.reabrir(Emision.objects.get(pk=e.pk), mundo["publicador"])
    acciones = list(
        AuditEvent.objects.filter(objeto_tipo="Emision")
        .order_by("pk")
        .values_list("accion", flat=True)
    )
    assert acciones == [
        "EMISION_CREADA", "DESTINATARIOS_AGREGADOS", "DESTINATARIO_QUITADO",
        "EMISION_CERRADA", "EMISION_REABIERTA",
    ]  # fmt: skip


def test_control_sin_emisiones_se_ve_como_en_la_plataforma(mundo, settings):
    settings.VISOR_EMISIONES = False
    assert _ven(mundo, mundo["revisor"]) == _todas(True)
