"""E2E en proceso (T13): importar DXF -> QA -> aprobar -> publicar v1 -> editar -> v2 -> C1 -> plano.

Hallazgo para Opus (ficha §4.5/§8 T13): las operaciones de v2 quitan SP1 y dejan el vano N01->SP2 en
70,003 m > vano_max_m 45 (FIXTURE), por lo que R-VANO da FALLA y v2 no es publicable con los
parámetros de v1. El E2E lo verifica como control y publica v2 con parámetros FIXTURE v2
(vano_max_m = 75), sin inventar valores de ingeniería.
"""

import copy

import pytest
from accounts.models import Membership
from core.models import AuditEvent
from design import services as svc
from design.models import DesignVersion, ToolElementRef
from jej_kernel import canonico, comparar, contratos, dxf_e2, intercambio
from jej_kernel import plano_rapido as pr
from projects.models import ProjectParameters

from tests.kernel import helpers as h
from tests.kernel.dxf_fixture import generar_dxf
from tests.kernel.test_changeset_canonico import OPS_V2

pytestmark = [pytest.mark.e2e, pytest.mark.django_db]


def test_flujo_completo(tmp_path, proyecto, linea, autor, revisor):
    ex = h.cargar("linea_fx_v1.exchange.json")
    lm = h.cargar("layer_map_fx.json")
    params = h.parametros_fx()

    # --- 1) Importar el DXF (E2) como ChangeSet IMPORTADO
    dxf = tmp_path / "v1.dxf"
    generar_dxf(ex, "BASE", dxf)
    exchange, _ = dxf_e2.importar_dxf(
        dxf,
        lm,
        "FX-GEO-1",
        params["imp_tol_extremo_mm"]["valor"],
        params["imp_tol_insercion_mm"]["valor"],
        ex["relojes"],
        es_fixture=True,
    )
    route, refs = intercambio.a_route_model(
        exchange, "FX-L1", "PLATAFORMA", h.cargar("anclas_fx.json"), h.route_v1()["relojes"]
    )
    ops = [
        {
            "op": "REEMPLAZAR_MODELO",
            "route_model": route,
            "import_ref": f"dxf:{exchange['origen_herramienta']['archivo_sha256']}",
        }
    ]
    cs1 = svc.crear_changeset(linea, autor, "IMPORTADO", ops, refs=refs)
    assert ToolElementRef.objects.filter(import_changeset=cs1).count() == len(refs) > 0

    # --- 2) QA -> aprobar (otro usuario) -> publicar v1
    cs1 = svc.enviar_a_revision(cs1, 1)
    assert cs1.qa_informe["publicable"] and cs1.qa_informe["resumen"]["ok"] == 44
    cs1 = svc.aprobar(cs1, revisor, cs1.version)
    dv1 = svc.publicar(cs1, revisor, cs1.version)
    assert dv1.numero == 1 and dv1.estado == "VIGENTE"
    assert dv1.route_sha256 == canonico.sha256_route(h.route_v1())

    # --- 3) ChangeSet EDITADO (ops de v2). Con los parámetros de v1 R-VANO falla: control negativo.
    cs2 = svc.crear_changeset(linea, autor, "EDITADO", OPS_V2, base_version=dv1)
    cs2 = svc.enviar_a_revision(cs2, 1)
    assert cs2.qa_informe["publicable"] is False
    fallas = [r for r in cs2.qa_informe["resultados"] if r["veredicto"] == "FALLA"]
    assert [(r["regla"], r["elemento_id"]) for r in fallas] == [
        ("R-VANO", "VANO:FX-L1-N01->FX-L1-SP2")
    ]
    assert fallas[0]["valor"] == pytest.approx(70.0027, abs=1e-3)
    with pytest.raises(svc.QaNoPublicable):
        svc.aprobar(cs2, revisor, cs2.version)

    # --- 4) Parámetros FIXTURE v2 (vano_max_m = 75) y reenvío con un ChangeSet nuevo
    ProjectParameters.objects.filter(project=proyecto, version=1).update(estado="BORRADOR")
    p2 = copy.deepcopy(h.cargar("parametros_fx.json"))
    p2["version"] = 2
    p2["parametros"]["vano_max_m"]["valor"] = 75.0
    ProjectParameters.objects.create(project=proyecto, version=2, estado="VIGENTE", datos=p2)
    cs3 = svc.crear_changeset(linea, autor, "EDITADO", OPS_V2, base_version=dv1)
    cs3 = svc.enviar_a_revision(cs3, 1)
    assert cs3.qa_informe["publicable"] is True
    assert cs3.qa_informe["parametros_ref"]["version"] == 2
    cs3 = svc.aprobar(cs3, revisor, cs3.version)
    dv2 = svc.publicar(cs3, revisor, cs3.version)

    # --- 5) Estados de versión
    dv1.refresh_from_db()
    assert (dv1.estado, dv2.numero, dv2.estado) == ("OBSOLETA", 2, "VIGENTE")
    assert DesignVersion.objects.filter(line=linea, estado="VIGENTE").count() == 1

    # --- 6) C1 entre v1 y v2 = esperado de la ficha
    esp = h.cargar("c1_esperado_v1_v2.json")
    c1 = comparar.comparar_c1(
        dv1.route_model,
        dv2.route_model,
        params["c1_tol_pos_mm"]["valor"],
        "FIXTURE",
        "v1",
        "v2",
    )
    contratos.validar("comparison-1", c1)
    assert c1["resumen"] == esp["resumen"]

    # --- 7) Plano rápido de v2: rótulo con la versión de diseño 2
    vista = contratos.cargar_json(h.DFX / "vista_planta_fx.json")
    vista.update({"id": "FX-QP-PLANTA-2", "design_version_numero": dv2.numero})
    salida = tmp_path / "planta_v2.dxf"
    pr.generar(dv2.route_model, vista, salida)
    rotulo = [t["texto"] for t in pr.leer_textos(salida) if t["campo"] == "ROTULO"]
    assert "VERSION DISEÑO 2" in rotulo
    assert "BORRADOR – NO OFICIAL" in rotulo

    # --- 8) Auditoría
    assert AuditEvent.objects.count() >= 8
    assert AuditEvent.objects.filter(accion="DESIGNVERSION_PUBLICADA").count() == 2


def test_membership_define_quien_revisa(proyecto, linea, autor, externo):
    cs = svc.crear_changeset(
        linea,
        autor,
        "IMPORTADO",
        [{"op": "REEMPLAZAR_MODELO", "route_model": h.route_v1(), "import_ref": "x"}],
    )
    cs = svc.enviar_a_revision(cs, 1)
    Membership.objects.filter(user=autor).update(rol="REVISOR")
    with pytest.raises(svc.RolNoHabilitado):
        svc.aprobar(cs, externo, cs.version)
