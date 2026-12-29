"""Hallazgos de la revisión de seguridad del E35. Cada grupo: el caso que fallaba y su control negativo."""

from __future__ import annotations

import pytest
from accounts import bloqueo, invitaciones, servicios, totp
from accounts.models import IntentoLogin, Invitacion, Membership, SegundoFactor, User
from core.estados import contexto_estado
from core.models import AuditEvent
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import reverse
from projects.models import Project

from tests.django.cuentas_ayudas import CLAVE, codigo_vigente, con_factor, cuenta

pytestmark = pytest.mark.django_db

SO = {"usuario_so": "fx-so"}
NUEVA = "otra frase de prueba bien larga 93"  # FIXTURE


def _cliente(user) -> Client:
    c = Client()
    c.force_login(user)
    return c


@pytest.fixture
def jefe(proyecto):
    return cuenta("fx-jefe", proyecto=proyecto, rol="ADMIN")


def _invitar(proyecto, actor, usuario="fx-nueva"):
    return invitaciones.crear(proyecto, actor, nombre="F", usuario=usuario, rol="REVISOR")


# --- el código de la invitación no pasa a `next` ----------------------------------------------------
@pytest.mark.parametrize("caso", ["clave_temporal", "sin_segundo_factor"])
def test_sesion_limitada_no_copia_el_codigo_a_next(settings, caso):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = True
    u = cuenta("fx-lim", debe_cambiar_clave=caso == "clave_temporal")
    r = _cliente(u).get(reverse("portal:invitacion"), {"t": "secreto-FIXTURE"})
    assert r.status_code == 302 and r["Location"] == reverse("portal:invitacion")


def test_control_la_restriccion_sigue_en_las_demas_pantallas():
    u = cuenta("fx-lim", debe_cambiar_clave=True)
    r = _cliente(u).get(reverse("portal:inicio"))
    assert r["Location"].startswith(reverse("portal:contrasena"))


# --- secreto TOTP pendiente -------------------------------------------------------------------------
def test_restablecer_borra_el_secreto_pendiente():
    u = cuenta("fx-vic")
    visto = totp.preparar(u).secreto
    servicios.restablecer(u, **SO)
    assert totp.preparar(u).secreto != visto


def test_cambiar_la_clave_borra_el_secreto_pendiente():
    u = cuenta("fx-vic")
    totp.preparar(u)
    _cliente(u).post(
        reverse("portal:contrasena"), {"actual": CLAVE, "nueva": NUEVA, "repetir": NUEVA}
    )
    assert not SegundoFactor.objects.filter(user=u).exists()


def test_control_restablecer_conserva_el_factor_activado():
    u = cuenta("fx-vic")
    factor = con_factor(u)
    servicios.restablecer(u, **SO)
    assert SegundoFactor.objects.get(user=u).secreto == factor.secreto


# --- límite de intentos sobre la contraseña actual --------------------------------------------------
def _cambiar(c, actual):
    return c.post(
        reverse("portal:contrasena"), {"actual": actual, "nueva": NUEVA, "repetir": NUEVA}
    )


def test_la_contrasena_actual_se_bloquea_tras_varios_fallos(settings):
    u = cuenta("fx-rob")
    c = _cliente(u)
    for _ in range(settings.LOGIN_MAX_FALLOS):
        _cambiar(c, "mala")
    r = _cambiar(c, CLAVE)  # la correcta ya no sirve
    assert r.status_code == 429 and "Demasiados intentos" in r.content.decode()
    u.refresh_from_db()
    assert u.check_password(CLAVE)
    assert AuditEvent.objects.filter(accion="CLAVE_ACTUAL_BLOQUEADA").count() == 1
    assert not AuditEvent.objects.filter(accion="LOGIN_BLOQUEADO").exists()


def test_control_bajo_el_limite_se_cambia_y_reinicia_el_contador(settings):
    u = cuenta("fx-rob")
    c = _cliente(u)
    for _ in range(settings.LOGIN_MAX_FALLOS - 1):
        _cambiar(c, "mala")
    assert _cambiar(c, CLAVE).status_code == 302
    assert not IntentoLogin.objects.filter(clave=bloqueo.clave_de_cambio(u.pk)).exists()


def _fallar_ingreso(nombre, veces):
    for _ in range(veces):
        Client().post(reverse("portal:ingresar"), {"username": nombre, "password": "mala"})


def test_agotar_el_cambio_no_bloquea_el_ingreso_ni_al_reves(settings):
    u = cuenta("fx-sep")
    c = _cliente(u)
    for _ in range(settings.LOGIN_MAX_FALLOS):
        _cambiar(c, "mala")
    assert not bloqueo.esta_bloqueado("fx-sep")
    bloqueo.borrar_cambio(u.pk)
    _fallar_ingreso("fx-sep", settings.LOGIN_MAX_FALLOS)
    assert bloqueo.esta_bloqueado("fx-sep")
    assert _cambiar(c, CLAVE).status_code == 302


def test_teclear_la_clave_del_contador_no_lo_toca(settings):
    u = cuenta("fx-sep")
    _fallar_ingreso(bloqueo.clave_de_cambio(u.pk), settings.LOGIN_MAX_FALLOS + 1)
    assert not IntentoLogin.objects.filter(clave=bloqueo.clave_de_cambio(u.pk)).exists()
    assert _cambiar(_cliente(u), CLAVE).status_code == 302


def test_cambiar_no_borra_los_fallos_de_ingreso():
    u = cuenta("fx-sep")
    _fallar_ingreso("fx-sep", 2)
    _cambiar(_cliente(u), CLAVE)
    assert IntentoLogin.objects.get(clave="fx-sep").fallos == 2


@pytest.mark.parametrize("como", ["desbloquear", "restablecer"])
def test_desbloquear_y_restablecer_borran_el_contador_de_cambio(como):
    u = cuenta("fx-sep")
    _cambiar(_cliente(u), "mala")
    if como == "desbloquear":
        servicios.desbloquear("fx-sep", **SO)
    else:
        servicios.restablecer(u, **SO)
    assert not IntentoLogin.objects.filter(clave=bloqueo.clave_de_cambio(u.pk)).exists()


# --- invitaciones de quien pierde la confianza ------------------------------------------------------
def _perder(como, proyecto, jefe):
    cuenta("fx-jefe2", proyecto=proyecto, rol="ADMIN")
    if como == "restablecer":
        servicios.restablecer(jefe, quitar_segundo_factor=True, **SO)
    elif como == "desactivar":
        servicios.desactivar(jefe, **SO)
        servicios.reactivar(jefe, **SO)
    elif como == "revocar":
        servicios.revocar(jefe, proyecto, **SO)
        servicios.asignar(jefe, proyecto, "ADMIN", **SO)
    elif como == "degradar":
        servicios.asignar(jefe, proyecto, "REVISOR", **SO)
        servicios.asignar(jefe, proyecto, "ADMIN", **SO)
    else:
        from projects import services as proyectos

        proyectos.cerrar(proyecto, **SO)
        Project.objects.filter(pk=proyecto.pk).update(estado="ACTIVO")


@pytest.mark.parametrize("como", ["restablecer", "desactivar", "revocar", "degradar", "cerrar"])
def test_las_invitaciones_se_anulan_y_no_reviven(proyecto, jefe, como):
    inv, token = _invitar(proyecto, jefe)
    _perder(como, proyecto, jefe)
    inv.refresh_from_db()
    assert inv.anulada_en is not None
    assert invitaciones.vigente(invitaciones.huella(token)) is None
    assert AuditEvent.objects.filter(accion="INVITACION_ANULADA").count() == 1


def test_control_las_de_otra_persona_u_otro_proyecto_siguen(proyecto, jefe):
    otro = Project.objects.create(codigo="FX-OTRO", nombre="FIXTURE")
    servicios.asignar(jefe, otro, "ADMIN", **SO)
    jefe2 = cuenta("fx-jefe2", proyecto=proyecto, rol="ADMIN")
    _, de_otra = _invitar(proyecto, jefe2, "fx-a")
    _, en_otro = _invitar(otro, jefe, "fx-b")
    servicios.revocar(jefe, proyecto, **SO)
    for token in (de_otra, en_otro):
        assert invitaciones.vigente(invitaciones.huella(token)) is not None


# --- sesiones tras desactivar -----------------------------------------------------------------------
def test_reactivar_no_revive_las_sesiones_anteriores():
    u = cuenta("fx-ses")
    vieja, ajena = _cliente(u), _cliente(cuenta("fx-otra"))
    servicios.desactivar(u, **SO)
    servicios.reactivar(u, **SO)
    assert vieja.get(reverse("portal:inicio")).status_code == 302
    assert ajena.get(reverse("portal:inicio")).status_code == 200  # control
    assert _cliente(User.objects.get(pk=u.pk)).get(reverse("portal:inicio")).status_code == 200


# --- la sesión rota al activar el segundo factor ----------------------------------------------------
def test_activar_el_segundo_factor_rota_la_sesion():
    u = cuenta("fx-rot")
    c = _cliente(u)
    url = reverse("portal:segundo_factor")
    c.get(url)
    antes = c.session.session_key
    factor = SegundoFactor.objects.get(user=u)
    c.post(url, {"codigo": "000000x"})
    assert c.session.session_key == antes  # control: un código malo no rota
    c.post(url, {"codigo": codigo_vigente(factor)})
    assert c.session.session_key != antes
    assert c.get(reverse("portal:inicio")).status_code == 200


# --- mensajes que no permiten enumerar --------------------------------------------------------------
def _mensaje(f, *args, **kwargs) -> str:
    with pytest.raises(ValidationError) as e:
        f(*args, **kwargs)
    return " ".join(e.value.messages)


def test_invitar_no_distingue_cuenta_de_invitacion_ajena(proyecto, jefe):
    otro = Project.objects.create(codigo="FX-OTRO", nombre="FIXTURE")
    jefe2 = cuenta("fx-jefe2", proyecto=otro, rol="ADMIN")
    _invitar(otro, jefe2, "fx-pendiente")
    cuenta("fx-existe", tipo="EXTERNO")
    a = _mensaje(_invitar, proyecto, jefe, "fx-existe")
    b = _mensaje(_invitar, proyecto, jefe, "fx-pendiente")
    assert a == b
    assert _invitar(proyecto, jefe, "fx-libre")  # control


def test_agregar_no_distingue_inexistente_externa_ni_sin_clasificar(proyecto, jefe):
    cuenta("fx-ext", tipo="EXTERNO")
    cuenta("fx-nulo", tipo=None)
    textos = {
        _mensaje(invitaciones.agregar_existente, proyecto, jefe, usuario=u, rol="REVISOR")
        for u in ("nadie", "fx-ext", "fx-nulo")
    }
    assert len(textos) == 1
    cuenta("fx-int")
    assert invitaciones.agregar_existente(proyecto, jefe, usuario="fx-int", rol="REVISOR")
    assert not Invitacion.objects.exists()


# --- CSRF -------------------------------------------------------------------------------------------
RUTAS_CSRF = [
    ("portal:codigo", ()),
    ("portal:contrasena", ()),
    ("portal:segundo_factor", ()),
    ("portal:invitacion", ()),
    ("portal:personas_invitar", ("FX-PROY",)),
    ("portal:personas_agregar", ("FX-PROY",)),
    ("portal:personas_rol", ("FX-PROY", 1)),
    ("portal:personas_quitar", ("FX-PROY", 1)),
    ("portal:personas_otro_enlace", ("FX-PROY", 1)),
    ("portal:personas_anular", ("FX-PROY", 1)),
]


@pytest.mark.parametrize(("nombre", "args"), RUTAS_CSRF)
def test_sin_token_csrf_se_rechaza(jefe, nombre, args):
    url = reverse(nombre, args=args)
    c = Client(enforce_csrf_checks=True)
    c.force_login(jefe)
    assert c.post(url, {}).status_code == 403
    c.cookies["csrftoken"] = "a" * 32  # control: con el token, ya no es 403
    assert c.post(url, {"csrfmiddlewaretoken": "a" * 32}).status_code != 403


# --- revisión de diseño -----------------------------------------------------------------------------
def test_el_menu_no_ofrece_lo_que_la_sesion_limitada_no_puede_abrir(settings):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = True
    html = _cliente(cuenta("fx-lim")).get(reverse("portal:segundo_factor")).content.decode()
    assert ">Segundo factor</a>" not in html and ">Cambiar contraseña</a>" not in html
    assert "Cancelar" not in html
    assert 'class="cuenta__salir"' in html  # obligado: la salida va en la propia pantalla
    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    html = _cliente(cuenta("fx-libre")).get(reverse("portal:segundo_factor")).content.decode()
    assert ">Segundo factor</a>" in html and ">Cambiar contraseña</a>" in html  # control
    assert "Cancelar" in html and 'class="cuenta__salir"' not in html


def test_activar_voluntario_vuelve_a_la_pantalla_y_bloqueado_da_429(settings):
    u = cuenta("fx-vol", tipo="EXTERNO")
    c = _cliente(u)
    url = reverse("portal:segundo_factor")
    c.get(url)
    factor = SegundoFactor.objects.get(user=u)
    r = c.post(url, {"codigo": codigo_vigente(factor)}, follow=True)
    html = r.content.decode()
    assert r.redirect_chain == [(url, 302)]
    assert html.count("Segundo factor activo") == 1
    assert '<p role="status">Segundo factor activo. La clave no se vuelve a mostrar.</p>' in html
    otro = _cliente(cuenta("fx-blo"))
    otro.get(url)
    for _ in range(settings.LOGIN_MAX_FALLOS - 1):
        assert otro.post(url, {"codigo": "x"}).status_code == 200
    assert otro.post(url, {"codigo": "x"}).status_code == 429


def test_cambio_voluntario_confirma_en_la_misma_pantalla():
    r = _cliente(cuenta("fx-vol")).post(
        reverse("portal:contrasena"),
        {"actual": CLAVE, "nueva": NUEVA, "repetir": NUEVA},
        follow=True,
    )
    assert r.redirect_chain == [(reverse("portal:contrasena"), 302)]
    assert "Se cerraron sus otras sesiones." in r.content.decode()


def test_guardar_el_mismo_rol_no_escribe_ni_audita(proyecto, jefe):
    u = cuenta("fx-uno", proyecto=proyecto, rol="REVISOR")
    m = Membership.objects.get(user=u)
    url = reverse("portal:personas_rol", args=[proyecto.codigo, m.pk])
    r = _cliente(jefe).post(url, {"rol": "REVISOR"}, follow=True)
    assert "El rol no cambió." in r.content.decode()
    assert not AuditEvent.objects.filter(accion="MEMBRESIA_ASIGNADA").exists()
    _cliente(jefe).post(url, {"rol": "MODELADOR"})  # control
    assert AuditEvent.objects.filter(accion="MEMBRESIA_ASIGNADA").count() == 1


def test_solo_texto_reemplaza_la_palabra_y_conserva_el_icono():
    con = contexto_estado("correcto", "Activa", solo_texto=True)
    sin = contexto_estado("correcto", "Activa")
    assert (con["palabra"], con["texto"], con["icono"]) == ("Activa", "", sin["icono"])
    assert (sin["palabra"], sin["texto"]) == ("Correcto", "Activa")  # control
