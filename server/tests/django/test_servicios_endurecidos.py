"""Endurecimiento de servicios (revisión Opus del encargo 1)."""

import copy
import datetime as dt

import pytest
from accounts.models import Membership, User
from core.models import AuditEvent
from design import services as svc
from design.models import ChangeSet, ChangeSetCongelado, DesignVersion, Line, VersionInmutable
from projects.models import ProjectParameters
from seguimiento import cronograma as cr
from seguimiento import presentacion
from seguimiento import servicios as seg
from seguimiento.models import AvanceElemento, Incidencia

from tests.kernel import helpers as h

from .conftest import op_importar

pytestmark = pytest.mark.django_db


def _importado(linea, autor):
    return svc.crear_changeset(linea, autor, "IMPORTADO", op_importar())


def _en_revision(linea, autor):
    return svc.enviar_a_revision(_importado(linea, autor), 1)


# ---- UPDATE condicional (sin actualizaciones perdidas)
def test_transicion_condicional_detecta_cambio_concurrente(linea, autor):
    cs = _en_revision(linea, autor)
    version_leida = cs.version
    # Otra transacción avanza el ChangeSet entre la lectura y la escritura.
    ChangeSet.objects.filter(pk=cs.pk).update(version=version_leida + 1)
    with pytest.raises(svc.ConflictoVersion):
        svc._transicionar(cs, version_leida, "EN_REVISION", "APROBADO")
    assert ChangeSet.objects.get(pk=cs.pk).estado == "EN_REVISION"


def test_dos_aprobaciones_sobre_la_misma_version_solo_una_gana(linea, autor, revisor, coordinador):
    cs = _en_revision(linea, autor)
    v = cs.version
    a = ChangeSet.objects.get(pk=cs.pk)
    b = ChangeSet.objects.get(pk=cs.pk)
    svc.aprobar(a, revisor, v)
    with pytest.raises(svc.ConflictoVersion):
        svc.aprobar(b, coordinador, v)
    assert AuditEvent.objects.filter(accion="CHANGESET_APROBADO").count() == 1


def test_enviar_a_revision_refresca_y_no_pisa_cambios_ajenos(linea, autor):
    cs = _importado(linea, autor)
    ChangeSet.objects.filter(pk=cs.pk).update(version=5)  # copia en memoria desactualizada
    with pytest.raises(svc.ConflictoVersion):
        svc.enviar_a_revision(cs, version_esperada=1)


# ---- cid y contador
def test_cid_no_se_reutiliza_aunque_se_borre_un_changeset(linea, autor):
    a = _importado(linea, autor)
    b = _importado(linea, autor)
    b.delete()
    c = _importado(linea, autor)
    assert (a.cid, c.cid) == ("CS-FX-PROY-FX-L1-0001", "CS-FX-PROY-FX-L1-0003")
    assert len({a.cid, c.cid}) == 2


# ---- validaciones de crear_changeset
def test_crear_exige_membresia_y_rol(linea, externo, proyecto):
    with pytest.raises(svc.RolNoHabilitado):
        _importado(linea, externo)
    obs = User.objects.create_user("obs", password="x")
    Membership.objects.create(user=obs, project=proyecto, rol="CLIENTE_OBSERVADOR")
    with pytest.raises(svc.RolNoHabilitado):
        _importado(linea, obs)


def test_topografo_importa_pero_no_edita(linea, proyecto, autor):
    topo = User.objects.create_user("topo", password="x")
    Membership.objects.create(user=topo, project=proyecto, rol="TOPOGRAFO")
    cs = _importado(linea, topo)
    assert cs.tipo == "IMPORTADO"
    base = svc.aprobar(svc.enviar_a_revision(cs, 1), _revisor(proyecto), 2)
    dv = svc.publicar(base, topo, base.version)
    ops = [{"op": "FIJAR_EL_NODO", "nodo_id": "FX-L1-N05", "el_m": 99.65}]
    with pytest.raises(svc.RolNoHabilitado):
        svc.crear_changeset(linea, topo, "EDITADO", ops, base_version=dv)


def _revisor(proyecto):
    u = User.objects.create_user("rev2", password="x")
    Membership.objects.create(user=u, project=proyecto, rol="REVISOR")
    return u


def test_linea_de_opm_solo_se_importa(proyecto, autor):
    opm = Line.objects.create(project=proyecto, codigo="FX-OPM", dueno="OPM")
    cs = _importado(opm, autor)  # importar sí
    assert cs.tipo == "IMPORTADO"
    ops = [{"op": "FIJAR_EL_NODO", "nodo_id": "FX-L1-N05", "el_m": 99.65}]
    with pytest.raises(svc.LineaNoEditable):
        svc.crear_changeset(opm, autor, "EDITADO", ops, base_version=None)


def test_base_de_otra_linea_se_rechaza(linea, proyecto, autor, revisor):
    cs = svc.aprobar(_en_revision(linea, autor), revisor, 2)
    dv = svc.publicar(cs, revisor, cs.version)
    otra = Line.objects.create(project=proyecto, codigo="FX-L2", dueno="PLATAFORMA")
    ops = [{"op": "FIJAR_EL_NODO", "nodo_id": "FX-L1-N05", "el_m": 99.65}]
    with pytest.raises(svc.BaseInvalida):
        svc.crear_changeset(otra, autor, "EDITADO", ops, base_version=dv)


def test_autor_sin_membresia_no_puede_publicar_lo_propio(linea, autor, revisor):
    cs = svc.aprobar(_en_revision(linea, autor), revisor, 2)
    Membership.objects.filter(user=autor).delete()
    with pytest.raises(svc.RolNoHabilitado):
        svc.publicar(cs, autor, cs.version)


# ---- QA atada al modelo y a los parámetros
def test_qa_obsoleta_si_cambian_los_parametros_vigentes(linea, autor, revisor, proyecto):
    cs = _en_revision(linea, autor)
    ProjectParameters.objects.filter(project=proyecto, version=1).update(estado="BORRADOR")
    p2 = copy.deepcopy(h.cargar("parametros_fx.json"))
    p2["version"] = 2
    ProjectParameters.objects.create(project=proyecto, version=2, estado="VIGENTE", datos=p2)
    with pytest.raises(svc.QaObsoleta):
        svc.aprobar(cs, revisor, cs.version)


def test_qa_con_parametros_v2_vigentes_registra_la_version(linea, autor, proyecto):
    ProjectParameters.objects.filter(project=proyecto, version=1).update(estado="BORRADOR")
    p2 = copy.deepcopy(h.cargar("parametros_fx.json"))
    p2["version"] = 2
    ProjectParameters.objects.create(project=proyecto, version=2, estado="VIGENTE", datos=p2)
    cs = _en_revision(linea, autor)
    assert cs.qa_informe["parametros_ref"]["version"] == 2


def test_qa_obsoleta_si_el_modelo_cambia_despues_de_la_qa(linea, autor, revisor):
    cs = _en_revision(linea, autor)
    ChangeSet.objects.filter(pk=cs.pk).update(route_sha256="0" * 64)  # alteración fuera del ORM
    with pytest.raises(svc.QaObsoleta):
        svc.aprobar(cs, revisor, cs.version)


def test_qa_se_revalida_al_publicar(linea, autor, revisor, proyecto):
    cs = svc.aprobar(_en_revision(linea, autor), revisor, 2)
    ProjectParameters.objects.filter(project=proyecto, version=1).update(estado="BORRADOR")
    p2 = copy.deepcopy(h.cargar("parametros_fx.json"))
    p2["version"] = 2
    ProjectParameters.objects.create(project=proyecto, version=2, estado="VIGENTE", datos=p2)
    with pytest.raises(svc.QaObsoleta):
        svc.publicar(cs, revisor, cs.version)


def test_informe_de_qa_lleva_el_sha_del_changeset(linea, autor):
    cs = _en_revision(linea, autor)
    assert cs.qa_informe["route_sha256"] == cs.route_sha256


# ---- congelamiento
def test_changeset_fuera_de_borrador_no_cambia_su_contenido(linea, autor):
    cs = _en_revision(linea, autor)
    cs.operaciones = op_importar(h.aplicar_mods(h.route_v1(), []))  # mismo contenido: permitido
    cs.save()
    cs.route_sha256 = "f" * 64
    with pytest.raises(ChangeSetCongelado):
        cs.save()
    cs.refresh_from_db()
    cs.route_model_resultante = {**cs.route_model_resultante, "es_fixture": False}
    with pytest.raises(ChangeSetCongelado):
        cs.save(update_fields=["route_model_resultante"])


def test_borrador_si_se_puede_editar(linea, autor):
    cs = _importado(linea, autor)
    cs.route_sha256 = "a" * 64
    cs.save()  # BORRADOR: permitido


def test_designversion_publicada_es_inmutable_salvo_estado(linea, autor, revisor):
    cs = svc.aprobar(_en_revision(linea, autor), revisor, 2)
    dv = svc.publicar(cs, revisor, cs.version)
    dv.route_model = {"x": 1}
    with pytest.raises(VersionInmutable):
        dv.save()
    with pytest.raises(VersionInmutable):
        dv.save(update_fields=["route_model"])
    dv.refresh_from_db()
    dv.estado = "CONGELADA"
    dv.save(update_fields=["estado"])
    assert DesignVersion.objects.get(pk=dv.pk).estado == "CONGELADA"
    assert dv.canonico_version == "jej.canonico/2"


# ---- on_commit real
@pytest.mark.on_commit_real
def test_el_job_de_qa_se_encola_solo_al_confirmar(linea, autor, django_capture_on_commit_callbacks):
    cs = _importado(linea, autor)
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        svc.enviar_a_revision(cs, 1)
    assert len(callbacks) == 1
    assert ChangeSet.objects.get(pk=cs.pk).qa_informe is None  # aún no corrió
    callbacks[0]()
    assert ChangeSet.objects.get(pk=cs.pk).qa_informe is not None


# ---- topes de texto internos (E41 T5, hallazgo A-06; D2: se reutiliza LARGO_COMENTARIO) -----------------

MAXIMO = presentacion.LARGO_COMENTARIO
JUSTO = "x" * MAXIMO
PASADO = "x" * (MAXIMO + 1)
_EN_FECHA = dt.date(2026, 12, 1)  # FIXTURE


def _incidencia(proyecto, coordinador, linea, autor, **kw):
    return seg.crear_incidencia(
        proyecto, coordinador, linea, "FX-L1-S01", "DEFECTO", "t (FIXTURE)", "ALTA", autor, **kw
    )


def test_la_descripcion_tiene_tope(proyecto, linea, dv1, coordinador, autor):
    with pytest.raises(seg.TextoDemasiadoLargo, match="4.000 caracteres"):
        _incidencia(proyecto, coordinador, linea, autor, descripcion=PASADO)
    assert not Incidencia.objects.exists()  # sin correlativo consumido ni texto truncado
    assert _incidencia(proyecto, coordinador, linea, autor, descripcion=JUSTO).descripcion == JUSTO


def test_el_salto_de_linea_de_un_formulario_cuenta_como_uno(
    proyecto, linea, dv1, coordinador, autor
):
    texto = "a\r\n" * (MAXIMO // 2)
    assert _incidencia(proyecto, coordinador, linea, autor, descripcion=texto).descripcion == texto


def test_el_comentario_tiene_tope(proyecto, linea, dv1, coordinador, autor):
    inc = _incidencia(proyecto, coordinador, linea, autor)
    with pytest.raises(seg.TextoDemasiadoLargo):
        seg.comentar(inc, coordinador, PASADO)
    assert not inc.comentarios.exists()
    assert seg.comentar(inc, coordinador, JUSTO).texto == JUSTO


@pytest.mark.parametrize(("accion", "campo"), [("RESOLVER", "resolucion"), ("DESCARTAR", "motivo")])
def test_la_resolucion_y_el_motivo_tienen_tope(
    proyecto, linea, dv1, coordinador, autor, accion, campo
):
    inc = _incidencia(proyecto, coordinador, linea, autor)
    quien = autor if accion == "RESOLVER" else coordinador
    if accion == "RESOLVER":
        inc = seg.transicionar(inc, autor, "INICIAR", inc.version)
    with pytest.raises(seg.TextoDemasiadoLargo):
        seg.transicionar(inc, quien, accion, inc.version, {campo: PASADO})
    inc.refresh_from_db()
    assert getattr(inc, campo) != PASADO
    assert (
        getattr(seg.transicionar(inc, quien, accion, inc.version, {campo: JUSTO}), campo) == JUSTO
    )


def test_los_motivos_del_avance_tienen_tope(proyecto, linea, dv1, coordinador, autor, revisor):
    with pytest.raises(cr.TextoDemasiadoLargo):
        cr.declarar_tramos(proyecto, autor, linea, ["FX-L1-S01"], True, _EN_FECHA, motivo=PASADO)
    assert not AvanceElemento.objects.exists()
    (a,) = cr.declarar_tramos(proyecto, autor, linea, ["FX-L1-S01"], True, _EN_FECHA, motivo=JUSTO)
    with pytest.raises(cr.TextoDemasiadoLargo):
        cr.verificar_avance(a, revisor, _EN_FECHA, motivo=PASADO)
    cr.verificar_avance(a, revisor, _EN_FECHA, motivo=JUSTO)
    with pytest.raises(cr.TextoDemasiadoLargo):
        cr.anular_avance(a, coordinador, PASADO)
    assert cr.anular_avance(a, coordinador, JUSTO).motivo == JUSTO


def test_un_registro_antiguo_mas_largo_se_lee_y_cambia_de_estado(
    proyecto, linea, dv1, coordinador, autor, client
):
    inc = _incidencia(proyecto, coordinador, linea, autor)
    viejo = "v" * (MAXIMO * 2)
    Incidencia.objects.filter(pk=inc.pk).update(descripcion=viejo)
    inc = seg.transicionar(inc, autor, "INICIAR", inc.version)
    assert inc.descripcion == viejo and inc.estado == "EN_CURSO"
    client.force_login(coordinador)
    r = client.get(f"/api/v1/proyectos/{proyecto.codigo}/incidencias/{inc.codigo}")
    assert r.status_code == 200 and r.json()["incidencia"]["descripcion"] == viejo


def test_la_api_responde_422_sobre_el_tope(proyecto, linea, dv1, coordinador, autor, client):
    inc = _incidencia(proyecto, coordinador, linea, autor)
    client.force_login(coordinador)
    url = f"/api/v1/proyectos/{proyecto.codigo}/incidencias/{inc.codigo}/comentarios"
    r = client.post(url, {"texto": PASADO}, content_type="application/json")
    assert r.status_code == 422 and "4.000" in r.json()["detalle"]
    r = client.post(url, {"texto": JUSTO}, content_type="application/json")
    assert r.status_code == 201


def test_las_pantallas_rechazan_con_el_maximo_y_conservan_el_texto(
    proyecto, linea, dv1, coordinador, autor, client
):
    inc = _incidencia(proyecto, coordinador, linea, autor)
    client.force_login(coordinador)
    base = f"/proyectos/{proyecto.codigo}/seguimiento"
    r = client.post(f"{base}/incidencias/{inc.numero}/", {"accion": "COMENTAR", "texto": PASADO})
    assert r.status_code == 422
    assert "El comentario admite hasta 4.000 caracteres." in r.content.decode()
    assert PASADO in r.content.decode() and not inc.comentarios.exists()

    r = client.post(
        f"{base}/incidencias/{inc.numero}/",
        {"accion": "DESCARTAR", "version": inc.version, "texto": PASADO},
    )
    assert r.status_code == 422 and "El texto admite hasta 4.000 caracteres." in r.content.decode()
    assert PASADO in r.content.decode()

    r = client.post(
        f"{base}/incidencias/nueva/",
        {
            "linea": "FX-L1",
            "jej_id": "FX-L1-S01",
            "tipo": "DEFECTO",
            "titulo": "t",
            "prioridad": "ALTA",
            "responsable": f"U-{autor.pk:04d}",
            "descripcion": PASADO,
        },  # fmt: skip
    )
    assert r.status_code == 422 and "El texto admite hasta 4.000 caracteres." in r.content.decode()
    assert PASADO in r.content.decode()

    r = client.post(
        f"{base}/avance/declarar/",
        {
            "linea": "FX-L1",
            "tramo": "FX-L1-S01",
            "que": "completado",
            "fecha": "2026-12-01",
            "motivo": PASADO,
        },  # fmt: skip
    )
    assert r.status_code == 422 and "El texto admite hasta 4.000 caracteres." in r.content.decode()
    assert PASADO in r.content.decode() and not AvanceElemento.objects.exists()


def test_dejar_de_compartir_con_motivo_demasiado_largo_no_cambia_nada(
    proyecto, linea, dv1, coordinador, autor, client
):
    inc = _incidencia(proyecto, coordinador, linea, autor)
    client.force_login(coordinador)
    url = f"/proyectos/{proyecto.codigo}/seguimiento/incidencias/{inc.numero}/"
    r = client.post(url, {"accion": "COMPARTIR", "version": inc.version, "leido": "1"})
    assert r.status_code == 302
    inc.refresh_from_db()
    version = inc.version

    r = client.post(url, {"accion": "DEJAR_DE_COMPARTIR", "version": version, "texto": PASADO})
    html = r.content.decode()
    assert r.status_code == 422 and "El texto admite hasta 4.000 caracteres." in html
    assert PASADO in html
    inc.refresh_from_db()
    assert inc.visibilidad == "COMPARTIDA_MANDANTE" and inc.version == version
