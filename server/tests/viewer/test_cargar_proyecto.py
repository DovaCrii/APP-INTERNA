"""Administrador general y crear proyecto (encargo 66, bloque A; ADR 0055). Solo datos FIXTURE."""

from __future__ import annotations

import pytest
from accounts import invitaciones, registro_libre, servicios
from accounts.acceso import SinPermiso
from accounts.management.commands import cuenta as comando_cuenta
from accounts.models import Invitacion, Membership, User
from core.models import AuditEvent
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.urls import reverse
from projects import services as proyectos
from projects.models import Project

from tests.viewer.ayudas import armar_mundo, cliente, persona

DOMINIO = "oficina.invalid"  # FIXTURE: dominio reservado


@pytest.fixture
def mundo(db, tmp_path, settings):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    m = armar_mundo(tmp_path, settings)
    m["general"] = persona("fx-general")
    servicios.nombrar_administrador(m["general"], usuario_so="fx-so")
    m["general"].refresh_from_db()
    return m


@pytest.fixture
def pendiente(db):
    return User.objects.create_user("fx-pendiente", password="x", tipo=None)


def _rol(user, project) -> str | None:
    m = Membership.objects.filter(user=user, project=project).first()
    return m.rol if m else None


#: toda alta en SOFOS Viewer declara la unidad de las nubes y de dónde sale
UNIDAD = {"unidad": "METRO", "fuente_unidad": "FIXTURE"}
CON_UNIDAD = {"unidad": "METRO", "fuente": "FIXTURE"}


def _url(nombre, *args):
    return reverse(nombre, args=args)


# --- administrador general -----------------------------------------------------------------------


def test_nombrar_da_admin_en_todos_y_es_idempotente(mundo):
    for p in Project.objects.all():
        assert _rol(mundo["general"], p) == "ADMIN"
    antes = AuditEvent.objects.count()
    assert servicios.nombrar_administrador(mundo["general"], usuario_so="fx-so") is False
    assert AuditEvent.objects.count() == antes


def test_nombrar_sube_a_admin_a_quien_tenia_otro_rol(mundo):
    servicios.nombrar_administrador(mundo["revisor"], usuario_so="fx-so")
    assert _rol(mundo["revisor"], mundo["project"]) == "ADMIN"
    assert _rol(mundo["revisor"], mundo["ajeno"]) == "ADMIN"


@pytest.mark.parametrize(
    ("tipo", "activa"), [(None, True), (User.EXTERNO, True), (User.INTERNO, False)]
)
def test_nombrar_exige_cuenta_interna_y_activa(mundo, tipo, activa):
    u = User.objects.create_user("fx-x", password="x", tipo=tipo, is_active=activa)
    with pytest.raises(ValidationError):
        servicios.nombrar_administrador(u, usuario_so="fx-so")
    u.refresh_from_db()
    assert not u.administra_viewer and not Membership.objects.filter(user=u).exists()


def test_no_se_puede_quedar_sin_administrador_general(mundo):
    with pytest.raises(servicios.UltimoAdmin):
        servicios.quitar_administrador(mundo["general"], usuario_so="fx-so")
    mundo["general"].refresh_from_db()
    assert mundo["general"].administra_viewer
    # control: con un segundo sí, y se revocan sus membresías ADMIN
    otro = persona("fx-general-2")
    servicios.nombrar_administrador(otro, usuario_so="fx-so")
    hecho = servicios.quitar_administrador(mundo["general"], usuario_so="fx-so")
    assert hecho == (["FX-OTRO", "FX-VIS"], [])
    mundo["general"].refresh_from_db()
    assert not mundo["general"].administra_viewer
    assert _rol(mundo["general"], mundo["project"]) is None
    assert cliente(mundo["general"]).get(_url("portal:personas", "FX-VIS")).status_code == 404
    assert servicios.quitar_administrador(mundo["general"], usuario_so="fx-so") is None


@pytest.fixture
def otro_general(mundo):
    otro = persona("fx-general-2")
    servicios.nombrar_administrador(otro, usuario_so="fx-so")
    return otro


def _admin_en(user) -> list[str]:
    return sorted(
        Membership.objects.filter(user=user, rol="ADMIN").values_list("project__codigo", flat=True)
    )


def test_conservar_deja_intacto_ese_proyecto_y_los_otros_roles(mundo, otro_general):
    tercero = Project.objects.create(codigo="FX-TRES", nombre="Tercero FIXTURE")
    Membership.objects.create(user=mundo["general"], project=tercero, rol="REVISOR")
    antes = Membership.objects.get(user=mundo["general"], project=mundo["project"]).pk
    hecho = servicios.quitar_administrador(
        mundo["general"], conservar=["FX-VIS"], usuario_so="fx-so"
    )
    assert hecho == (["FX-OTRO"], ["FX-VIS"])
    assert Membership.objects.get(user=mundo["general"], project=mundo["project"]).pk == antes
    assert _rol(mundo["general"], tercero) == "REVISOR"
    c = cliente(mundo["general"])
    assert c.get(_url("portal:personas", "FX-VIS")).status_code == 200
    assert c.get(_url("portal:personas", "FX-OTRO")).status_code == 404


@pytest.mark.parametrize("codigo", ["FX-NO-EXISTE", "FX-TRES"])
def test_conservar_un_codigo_que_no_sirve_no_cambia_nada(mundo, otro_general, codigo):
    Project.objects.create(codigo="FX-TRES", nombre="Tercero FIXTURE")  # sin ser ADMIN ahí
    antes = _admin_en(mundo["general"])
    with pytest.raises(ValidationError):
        servicios.quitar_administrador(
            mundo["general"], conservar=["FX-VIS", codigo], usuario_so="fx-so"
        )
    mundo["general"].refresh_from_db()
    assert mundo["general"].administra_viewer and _admin_en(mundo["general"]) == antes


def test_falla_a_mitad_de_la_revocacion_no_cambia_nada(mundo, otro_general):
    # en FX-VIS queda como único ADMIN activo: FX-OTRO (antes en el orden) ya se habría revocado
    Membership.objects.filter(project=mundo["project"], rol="ADMIN").exclude(
        user=mundo["general"]
    ).delete()
    antes = _admin_en(mundo["general"])
    eventos = AuditEvent.objects.count()
    with pytest.raises(servicios.UltimoAdmin):
        servicios.quitar_administrador(mundo["general"], usuario_so="fx-so")
    mundo["general"].refresh_from_db()
    assert mundo["general"].administra_viewer and _admin_en(mundo["general"]) == antes
    assert AuditEvent.objects.count() == eventos


def test_un_segundo_desactivado_no_cuenta(mundo):
    otro = persona("fx-otro-general")
    servicios.nombrar_administrador(otro, usuario_so="fx-so")
    servicios.desactivar(otro, usuario_so="fx-so")
    with pytest.raises(servicios.UltimoAdmin):
        servicios.quitar_administrador(mundo["general"], usuario_so="fx-so")


def test_comando(mundo, capsys, monkeypatch):
    monkeypatch.setattr(comando_cuenta, "usuario_so", lambda: "fx-so")
    call_command("cuenta", "administrador", "fx-admin")
    assert "quedó como" in capsys.readouterr().out
    call_command("cuenta", "administrador", "fx-admin")
    assert "ya era" in capsys.readouterr().out
    call_command("cuenta", "quitar-administrador", "fx-admin", "--conservar", "FX-VIS")
    salida = capsys.readouterr().out
    assert "Se revocó ADMIN en: FX-OTRO." in salida and "Conserva ADMIN en: FX-VIS." in salida
    with pytest.raises(CommandError, match="único administrador general"):
        call_command("cuenta", "quitar-administrador", "fx-general")


def test_comando_no_existe_fuera_del_viewer(mundo, settings):
    settings.SOFOS_VIEWER = False
    with pytest.raises(CommandError, match="solo en SOFOS Viewer"):
        call_command("cuenta", "administrador", "fx-admin")
    mundo["admin"].refresh_from_db()
    assert not mundo["admin"].administra_viewer


# --- aprobar, rechazar e invitar -----------------------------------------------------------------


def test_admin_comun_recibe_404_en_cuentas_y_403_al_invitar(mundo, pendiente):
    c = cliente(mundo["admin"])
    codigo = mundo["project"].codigo
    for nombre in ("portal:cuenta_asignar", "portal:cuenta_rechazar"):
        assert c.get(_url(nombre, pendiente.pk)).status_code == 404
        datos = {"proyecto": mundo["project"].pk, "rol": "REVISOR"}
        assert c.post(_url(nombre, pendiente.pk), datos).status_code == 404
    assert c.get(_url("portal:personas_invitar", codigo)).status_code == 403
    datos = {"nombre": "Persona FIXTURE", "usuario": "fx-inv", "rol": "REVISOR"}
    assert c.post(_url("portal:personas_invitar", codigo), datos).status_code == 403
    pendiente.refresh_from_db()
    assert pendiente.is_active and pendiente.tipo is None
    assert not Invitacion.objects.exists()
    pagina = c.get(_url("portal:personas", codigo)).content.decode()
    assert "Invitar persona" not in pagina and "Agregar con cuenta" in pagina
    inicio = c.get(_url("portal:inicio")).content.decode()
    assert "Cuentas por asignar" not in inicio and "fx-pendiente" not in inicio


def test_el_servicio_tambien_rechaza_al_admin_comun(mundo, pendiente):
    admin, project = mundo["admin"], mundo["project"]
    for accion in (
        lambda: registro_libre.asignar(admin, pendiente.pk, project, "REVISOR"),
        lambda: registro_libre.aprobar(admin, pendiente.pk),
        lambda: registro_libre.rechazar(admin, pendiente.pk),
        lambda: invitaciones.crear(
            project, admin, nombre="Persona FIXTURE", usuario="fx-inv", rol="REVISOR"
        ),
    ):
        with pytest.raises(SinPermiso):
            accion()
    pendiente.refresh_from_db()
    assert pendiente.is_active and pendiente.tipo is None
    assert not Membership.objects.filter(user=pendiente).exists()
    assert not Invitacion.objects.exists()


def test_el_admin_comun_sigue_agregando_personas_aprobadas(mundo):
    invitaciones.agregar_existente(
        mundo["project"], mundo["admin"], usuario="fx-vecino", rol="REVISOR"
    )
    assert _rol(mundo["vecino"], mundo["project"]) == "REVISOR"


def test_solo_aprobar_sin_proyecto(mundo, pendiente):
    c = cliente(mundo["general"])
    url = _url("portal:cuenta_asignar", pendiente.pk)
    assert "Solo aprobar, sin proyecto" in c.get(url).content.decode()
    r = c.post(url, {"proyecto": "sin", "rol": "REVISOR"}, follow=True)
    assert "quedó aprobada, sin proyecto" in r.content.decode()
    pendiente.refresh_from_db()
    assert pendiente.tipo == User.INTERNO
    assert not Membership.objects.filter(user=pendiente).exists()


def test_el_general_aprueba_aunque_no_haya_proyectos(db, settings):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    general = persona("fx-general")
    servicios.nombrar_administrador(general, usuario_so="fx-so")
    u = User.objects.create_user("fx-pendiente", password="x", tipo=None)
    c = cliente(general)
    html = c.get(_url("portal:cuenta_asignar", u.pk)).content.decode()
    assert 'value="sin" selected' in html
    r = c.post(_url("portal:cuenta_asignar", u.pk), {"proyecto": "sin"})
    assert r.status_code == 302
    u.refresh_from_db()
    assert u.tipo == User.INTERNO


def test_quitar_al_general_anula_sus_invitaciones(mundo):
    otro = persona("fx-general-2")
    servicios.nombrar_administrador(otro, usuario_so="fx-so")
    _, token = invitaciones.crear(
        mundo["project"], mundo["general"], nombre="Persona", usuario="fx-inv", rol="REVISOR"
    )
    assert invitaciones.vigente(invitaciones.huella(token)) is not None
    servicios.quitar_administrador(mundo["general"], usuario_so="fx-so")
    assert invitaciones.vigente(invitaciones.huella(token)) is None


# --- botón en Inicio -----------------------------------------------------------------------------


def test_inicio_ofrece_cargar_solo_a_cuentas_aprobadas(mundo):
    boton = f'class="boton borde" href="{_url("portal:cargar")}">Cargar proyecto</a>'
    assert boton in cliente(mundo["revisor"]).get(_url("portal:inicio")).content.decode()
    sin_proyecto = cliente(persona("fx-sin")).get(_url("portal:inicio")).content.decode()
    assert boton not in sin_proyecto and "Cree su primer proyecto" in sin_proyecto
    sin_aprobar = User.objects.create_user("fx-nueva", password="x", tipo=None)
    Membership.objects.create(user=sin_aprobar, project=mundo["project"], rol="REVISOR")
    assert boton not in cliente(sin_aprobar).get(_url("portal:inicio")).content.decode()


# --- crear proyecto ------------------------------------------------------------------------------


def test_crear_deja_admin_al_creador_y_al_general(mundo):
    c = cliente(mundo["revisor"])
    r = c.post(_url("portal:cargar"), {"codigo": "FX-NUEVO", "nombre": "Nuevo FIXTURE", **UNIDAD})
    assert r.status_code == 302 and r["Location"] == _url("portal:cargar_proyecto", "FX-NUEVO")
    assert "Proyecto FX-NUEVO creado." in c.get(r["Location"]).content.decode()
    p = Project.objects.get(codigo="FX-NUEVO")
    assert _rol(mundo["revisor"], p) == "ADMIN" and _rol(mundo["general"], p) == "ADMIN"
    assert Membership.objects.filter(project=p).count() == 2
    acciones = set(AuditEvent.objects.filter(proyecto=p).values_list("accion", flat=True))
    assert acciones == {"PROYECTO_CREADO", "MEMBRESIA_ASIGNADA"}
    assert "FX-NUEVO" in c.get(_url("portal:cargar")).content.decode()
    # administra solo el suyo
    assert c.get(_url("portal:personas", "FX-NUEVO")).status_code == 200
    assert c.get(_url("portal:personas", "FX-VIS")).status_code == 403


def test_crear_por_comando_incluye_a_los_generales(mundo):
    p = proyectos.crear("FX-CMD", "Por comando", usuario_so="fx-so", **CON_UNIDAD)
    assert _rol(mundo["general"], p) == "ADMIN"
    assert Membership.objects.filter(project=p).count() == 1


@pytest.mark.parametrize(
    ("codigo", "nombre", "campo", "texto"),
    [
        ("FX-VIS", "Repetido", "codigo", "Ya existe un proyecto con ese código."),
        ("fx-min", "Minúsculas", "codigo", "Use mayúsculas"),
        ("../X", "Ruta", "codigo", "Use mayúsculas"),
        ("", "Vacío", "codigo", "Use mayúsculas"),
        ("FX-OK", "", "nombre", ""),
        ("FX-OK", "n" * 201, "nombre", ""),
        ("FX-OK", "con\x00nulo", "nombre", "no válidos"),
    ],
)
def test_codigo_o_nombre_invalido_da_422_sin_filas(mundo, codigo, nombre, campo, texto):
    antes = (Project.objects.count(), Membership.objects.count(), AuditEvent.objects.count())
    r = cliente(mundo["revisor"]).post(
        _url("portal:cargar"), {"codigo": codigo, "nombre": nombre, **UNIDAD}
    )
    assert r.status_code == 422
    assert texto in r.context["errores"][campo]
    assert (
        Project.objects.count(),
        Membership.objects.count(),
        AuditEvent.objects.count(),
    ) == antes


@pytest.mark.parametrize(
    "codigo", ["CON", "PRN", "AUX", "NUL", "COM1", "LPT9", "NUL.A", "FX.", "FX..", "A."]
)
def test_codigo_que_windows_no_admite_da_422_sin_filas(mundo, codigo):
    antes = (Project.objects.count(), Membership.objects.count(), AuditEvent.objects.count())
    datos = {"codigo": codigo, "nombre": "Nombre FIXTURE", **UNIDAD}
    r = cliente(mundo["revisor"]).post(_url("portal:cargar"), datos)
    assert r.status_code == 422
    assert "Windows" in r.context["errores"]["codigo"]
    with pytest.raises(ValidationError):
        proyectos.crear(codigo, "Por comando", usuario_so="fx-so", **CON_UNIDAD)
    assert (
        Project.objects.count(),
        Membership.objects.count(),
        AuditEvent.objects.count(),
    ) == antes


@pytest.mark.parametrize("codigo", ["CONO", "COM10", "NULO-1", "FX.CON", "A.B"])
def test_codigos_parecidos_si_sirven(mundo, codigo):
    assert (
        proyectos.crear(codigo, "Nombre FIXTURE", usuario_so="fx-so", **CON_UNIDAD).codigo == codigo
    )


def test_el_nombre_se_muestra_escapado(mundo):
    c = cliente(mundo["revisor"])
    c.post(_url("portal:cargar"), {"codigo": "FX-HTML", "nombre": "<script>fx</script>", **UNIDAD})
    html = c.get(_url("portal:cargar")).content.decode()
    assert "<script>fx</script>" not in html and "&lt;script&gt;fx" in html


def test_cuenta_sin_aprobar_403_y_ninguna_fila(mundo, pendiente):
    antes = (Project.objects.count(), Membership.objects.count())
    c = cliente(pendiente)
    datos = {"codigo": "FX-NUEVO", "nombre": "Nuevo", **UNIDAD}
    assert c.get(_url("portal:cargar")).status_code == 403
    assert c.post(_url("portal:cargar"), datos).status_code == 403
    with pytest.raises(SinPermiso):
        proyectos.crear("FX-NUEVO", "Nuevo", actor=pendiente, **CON_UNIDAD)
    assert (Project.objects.count(), Membership.objects.count()) == antes
    assert "Cargar proyecto" not in c.get(_url("portal:inicio")).content.decode()


def test_sin_sesion_va_a_ingresar_y_exige_csrf(mundo):
    r = cliente().get(_url("portal:cargar"))
    assert r.status_code == 302 and _url("portal:ingresar") in r["Location"]
    from django.test import Client

    c = Client(enforce_csrf_checks=True)
    c.force_login(mundo["admin"])
    assert c.post(_url("portal:cargar"), {"codigo": "FX-N", "nombre": "N"}).status_code == 403
    assert not Project.objects.filter(codigo="FX-N").exists()


def test_inicio_sin_proyectos_ofrece_crear_el_primero(mundo):
    u = persona("fx-sin-nada")
    html = cliente(u).get(_url("portal:inicio")).content.decode()
    assert "Cree su primer proyecto" in html and _url("portal:cargar") in html


def test_el_admin_ya_no_crea_admins_por_la_via_de_proyecto_existente(mundo):
    """La vía sin autoridad solo sirve en un proyecto sin personas."""
    with pytest.raises(ValidationError):
        servicios.asignar_admins_de_proyecto_nuevo(
            mundo["project"], creador=mundo["revisor"], actor=mundo["revisor"]
        )
    assert _rol(mundo["revisor"], mundo["project"]) == "REVISOR"
