"""Registro libre de SOFOS Viewer (encargo 62). Solo datos FIXTURE."""

from __future__ import annotations

import json
import re
from datetime import timedelta

import pytest
from accounts import invitaciones, registro_libre, servicios
from accounts.acceso import SinPermiso
from accounts.models import IntentoLogin, Membership, User
from core.models import AuditEvent
from django.core.exceptions import ValidationError
from django.test import Client
from django.urls import URLResolver, get_resolver, reverse
from django.utils import timezone
from projects.models import Project

from tests.viewer.ayudas import CLAVE, TRAMO, armar_mundo, cliente, persona, urls

NUEVA = "frase FIXTURE de registro 62"  # FIXTURE
DOMINIO = "oficina.invalid"  # FIXTURE: dominio reservado
IP = "203.0.113.7"  # rango de documentación


@pytest.fixture
def mundo(db, tmp_path, settings):
    settings.REGISTRO_LIBRE = True
    settings.REGISTRO_DOMINIO = DOMINIO
    settings.REGISTRO_MAX_PENDIENTES = 20
    settings.SEGUNDO_FACTOR_OBLIGATORIO = False
    m = armar_mundo(tmp_path, settings)
    # aprueba, rechaza e invita solo el administrador general (ADR 0055): aquí lo es `fx-admin`
    User.objects.filter(pk=m["admin"].pk).update(administra_viewer=True)
    m["admin"].refresh_from_db()
    return m


def _datos(usuario="fx-nueva", clave=NUEVA, **extra) -> dict:
    return {
        "nombre": "Persona FIXTURE", "correo": f"{usuario}@{DOMINIO}", "usuario": usuario,
        "password": clave, "repetir": clave,
        **extra,
    }  # fmt: skip


def _enviar(datos=None, c=None, ip=IP, **kw):
    c = c or Client()
    return c.post(reverse("portal:crear_cuenta"), datos or _datos(), REMOTE_ADDR=ip, **kw)


def _cuenta(usuario="fx-nueva") -> User:
    return registro_libre.registrar("Persona FIXTURE", f"{usuario}@{DOMINIO}", usuario, NUEVA, IP)


def _sin_variables(html: str) -> str:
    return re.sub(r'name="csrfmiddlewaretoken" value="[^"]+"', "", html)


# --- apagado y encendido ------------------------------------------------------------------------


def test_apagado_no_hay_ruta_ni_enlace(mundo, settings):
    settings.REGISTRO_LIBRE = False
    assert Client().get(reverse("portal:crear_cuenta")).status_code == 404
    assert _enviar().status_code == 404
    assert not User.objects.filter(username="fx-nueva").exists()
    assert b"Crear cuenta" not in Client().get(reverse("portal:ingresar")).content
    with pytest.raises(registro_libre.NoDisponible):
        _cuenta()
    settings.REGISTRO_LIBRE = True  # control
    assert Client().get(reverse("portal:crear_cuenta")).status_code == 200
    assert b"Crear cuenta" in Client().get(reverse("portal:ingresar")).content


def test_crear_cuenta_ingresa_sin_tipo_ni_proyecto(mundo):
    c = Client()
    r = _enviar(c=c)
    assert r.status_code == 302 and r["Location"] == reverse("portal:inicio")
    u = User.objects.get(username="fx-nueva")
    assert u.tipo is None and u.check_password(NUEVA) and u.first_name == "Persona FIXTURE"
    assert not Membership.objects.filter(user=u).exists()
    assert c.get(reverse("portal:inicio")).status_code == 200
    r = c.get(reverse("portal:crear_cuenta"))  # con sesión → Inicio
    assert r.status_code == 302 and r["Location"] == reverse("portal:inicio")


# --- (1) una cuenta registrada no alcanza ningún proyecto ----------------------------------------

#: rutas sin proyecto; una ruta nueva que no esté aquí ni en `DE_PROYECTO` hace fallar la prueba
SIN_PROYECTO = {
    "health", "portal:portada", "portal:ingresar", "portal:salir", "portal:invitacion",
    "portal:crear_cuenta", "portal:codigo", "portal:contrasena", "portal:segundo_factor",
    "portal:inicio", "portal:cargar", "portal:cuenta_asignar", "portal:cuenta_rechazar",
}  # fmt: skip
DE_PROYECTO = {
    "portal:resumen", "portal:personas", "portal:personas_invitar", "portal:personas_agregar",
    "portal:personas_rol", "portal:personas_quitar", "portal:personas_otro_enlace",
    "portal:personas_anular", "portal:personas_accesos", "portal:cargar_proyecto",
    "portal:datos", "portal:unidad", "portal:sistema", "visor:juntos", "visor:sistema_version",
    "visor:visor", "visor:abrir", "visor:organizar", "visor:carpeta_nueva", "visor:carpeta_renombrar",
    "visor:detalle", "visor:revision", "visor:emitir", "visor:compartir", "visor:cerrar",
    "visor:reabrir", "visor:retirar", "visor:quitar", "visor:miniatura", "visor:datos",
    "visor:carga_crear", "visor:carga_estado", "visor:carga_parte", "visor:carga_terminar",
    "visor:carga_cancelar", "visor:carga_reintentar", "visor:notas", "visor:nota_accion",
}  # fmt: skip


def _rutas(resolver=None, ns="", prefijo=""):
    resolver = resolver or get_resolver()
    for p in resolver.url_patterns:
        patron = prefijo + str(p.pattern)
        if isinstance(p, URLResolver):
            yield from _rutas(p, ns + (f"{p.namespace}:" if p.namespace else ""), patron)
        else:
            yield ns + (p.name or patron.strip("/")), patron


def test_toda_ruta_esta_clasificada():
    halladas = dict(_rutas())
    assert set(halladas) == SIN_PROYECTO | DE_PROYECTO
    for nombre, patron in halladas.items():
        assert ("<codigo:codigo>" in patron) == (nombre in DE_PROYECTO), nombre


def test_cuenta_registrada_no_alcanza_ningun_proyecto(mundo):
    project = mundo["project"]
    valores = {
        "archivo": mundo["paquete"].archivo_id,
        "version": mundo["paquete"].version,
        "mid": Membership.objects.get(user=mundo["revisor"]).pk,
        "iid": 1,
        "uuid": mundo["paquete"].uuid,
        "ruta": "octree.bin",
        "carpeta": mundo["carpeta"].pk,
        "accion": "resolver",
    }
    patrones = dict(_rutas())
    c = cliente(_cuenta())
    for nombre in sorted(DE_PROYECTO):
        claves = [k for k in valores if re.search(rf"<(\w+:)?{k}>", patrones[nombre])]

        def ruta(codigo, nombre=nombre, claves=claves):
            return reverse(nombre, kwargs={"codigo": codigo, **{k: valores[k] for k in claves}})

        for verbo in (c.get, c.post):
            real = verbo(ruta(project.codigo), **TRAMO).status_code
            inexistente = verbo(ruta("FX-NO"), **TRAMO).status_code
            assert real == inexistente, (nombre, verbo.__name__, real, inexistente)
            # las vistas de solo lectura responden 405 a POST antes de mirar el proyecto
            assert real in ((404,) if verbo == c.get else (404, 405)), (nombre, real)
    # control: con membresía las mismas rutas sí responden
    u = urls(mundo)
    m = cliente(mundo["publicador"])
    assert m.get(u["lista"]).status_code == 200
    assert m.get(u["datos"], **TRAMO).status_code == 206


# --- (2) Inicio vacío ----------------------------------------------------------------------------


def test_inicio_sin_proyecto_no_muestra_nada_ajeno(mundo):
    html = cliente(_cuenta()).get(reverse("portal:inicio")).content.decode()
    assert "Su cuenta está creada. Falta que le asignen un proyecto." in html
    assert (
        f"Un Administrador le escribirá a fx-nueva@{DOMINIO}. Confírmele su usuario: "
        '<span class="mono">fx-nueva</span>. Si el correo está mal escrito, avísele.' in html
    )
    for ajeno in ("FX-VIS", "FX-OTRO", "Proyecto FIXTURE viewer", "Patio", "Cuentas por asignar"):
        assert ajeno not in html, ajeno


@pytest.mark.parametrize(("tipo", "correo"), [(User.INTERNO, True), (None, False)])
def test_inicio_sin_proyecto_clasificada_o_sin_correo_conserva_el_texto(mundo, tipo, correo):
    u = _cuenta()
    User.objects.filter(pk=u.pk).update(tipo=tipo, email=u.email if correo else "")
    u.refresh_from_db()
    html = cliente(u).get(reverse("portal:inicio")).content.decode()
    if tipo == User.INTERNO:  # aprobada sin proyecto: puede crear el primero (ADR 0055)
        assert "Cree su primer proyecto" in html
        assert re.search(r'Su usuario es <span class="mono">fx-nueva</span>.', html)
    else:
        assert "Todavía no tiene proyectos asignados" in html
        assert re.search(r'Su usuario es <span class="mono">fx-nueva</span>. Indíqueselo', html)
    assert "Su cuenta está creada" not in html


# --- (3) y (4) formulario ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("usuario", "clave", "texto"),
    [
        ("fx-nueva", "Fx7-ok-62", "10 caracteres"),  # 9: el viewer pide 10
        ("fx-nueva", "1q2w3e4r5t6y7u8i9o0p", "común"),
        ("fx-nueva", "4815162342481516", "numérica"),
        ("maria.fixture.gonzalez", "maria.fixture.gonzalez1", "similar"),
    ],
)
def test_contrasenas_rechazadas(mundo, usuario, clave, texto):
    r = _enviar(_datos(usuario, clave))
    assert r.status_code == 422
    assert texto in " ".join(r.context["errores"]["password"])
    assert not User.objects.filter(username=usuario).exists()


def test_quince_caracteres_validos_crean_la_cuenta(mundo):
    clave = "Fx7-rumbo-62-ok"
    assert len(clave) == 15
    assert _enviar(_datos(clave=clave)).status_code == 302


def test_errores_de_campo_conservan_lo_escrito(mundo):
    correo = f"ana@{DOMINIO}"
    r = _enviar(_datos(usuario="no vale", correo=correo) | {"nombre": ""})  # primero lo que falta
    assert r.status_code == 422 and set(r.context["errores"]) == {"nombre"}
    assert r.context["foco"] == "nombre" and r.context["datos"]["usuario"] == "no vale"
    r = _enviar(_datos(usuario="no vale", clave="corta", correo=correo))
    assert set(r.context["errores"]) == {"usuario", "password"} and r.context["foco"] == "usuario"
    assert r.context["datos"] == {
        "nombre": "Persona FIXTURE", "correo": correo, "usuario": "no vale",
    }  # fmt: skip
    r = _enviar(_datos() | {"repetir": NUEVA + "x"})
    assert r.status_code == 422 and set(r.context["errores"]) == {"repetir"}
    assert NUEVA.encode() not in r.content
    r = _enviar(_datos() | {"nombre": "a\x00b"})
    assert r.status_code == 422


def test_sin_csrf_403(mundo):
    r = _enviar(c=Client(enforce_csrf_checks=True))
    assert r.status_code == 403
    assert not User.objects.filter(username="fx-nueva").exists()


# --- (5) usuario ocupado -------------------------------------------------------------------------


def test_usuario_existente_o_invitado_responde_igual(mundo):
    _, token = invitaciones.crear(
        mundo["project"], mundo["admin"], nombre="Invitada FIXTURE", usuario="fx-invitada",
        rol="REVISOR",
    )  # fmt: skip
    respuestas = []
    for i, usuario in enumerate(("fx-revisor", "FX-Revisor", "fx-invitada", "FX-INVITADA")):
        r = _enviar(_datos(usuario), ip=f"203.0.113.{20 + i}")
        assert r.status_code == 422
        assert r.context["errores"] == {"usuario": [invitaciones.MSJ_NO_DISPONIBLE]}
        html = _sin_variables(r.content.decode()).replace(f'value="{usuario}"', "")
        respuestas.append(html.replace(f'value="{usuario}@{DOMINIO}"', ""))
    assert len(set(respuestas)) == 1
    assert User.objects.filter(username__iexact="fx-revisor").count() == 1
    # la invitación sigue sirviendo
    user = invitaciones.aceptar(invitaciones.huella(token), CLAVE)
    assert Membership.objects.get(user=user).rol == "REVISOR"


# --- (6) y (7) límite por origen y tope ----------------------------------------------------------


def test_sexto_envio_completo_429(mundo):
    for _ in range(8):  # los errores de formato no cuentan
        assert _enviar(_datos(clave="corta")).status_code == 422
    for i in range(5):
        assert _enviar(_datos(f"fx-n{i}")).status_code == 302
    r = _enviar(_datos("fx-n5"))
    assert r.status_code == 429
    assert "Demasiados intentos. Espere 15 minutos." in r.content.decode()
    assert not User.objects.filter(username="fx-n5").exists()
    assert _enviar(_datos("fx-n5"), ip="203.0.113.99").status_code == 302  # otro origen
    assert AuditEvent.objects.filter(accion="REGISTRO_BLOQUEADO").count() == 1


def test_el_limite_vale_dentro_de_la_ventana(mundo, settings):
    for i in range(5):
        assert _enviar(_datos(f"fx-n{i}")).status_code == 302
    viejo = timezone.now() - timedelta(seconds=settings.LOGIN_BLOQUEO_SEGUNDOS + 1)
    IntentoLogin.objects.filter(clave__startswith="REGISTRO:").update(ultimo_fallo=viejo)
    assert _enviar(_datos("fx-n5")).status_code == 302


def test_tope_de_pendientes_503_y_se_reabre(mundo, settings):
    settings.REGISTRO_MAX_PENDIENTES = 1
    assert _enviar(_datos("fx-uno")).status_code == 302
    r = _enviar(_datos("fx-dos"))
    assert r.status_code == 503
    assert "El registro no está disponible por ahora." in r.content.decode()
    assert not User.objects.filter(username="fx-dos").exists()
    registro_libre.rechazar(mundo["admin"], User.objects.get(username="fx-uno").pk)
    assert _enviar(_datos("fx-dos")).status_code == 302


# --- (8) campos extra ----------------------------------------------------------------------------


def test_campos_extra_sin_efecto(mundo):
    extra = {
        "tipo": "INTERNO", "rol": "ADMIN", "is_staff": "1", "is_superuser": "1",
        "proyecto": str(mundo["project"].pk),
    }  # fmt: skip
    assert _enviar(_datos(**extra)).status_code == 302
    u = User.objects.get(username="fx-nueva")
    assert u.tipo is None and not u.is_staff and not u.is_superuser
    assert not Membership.objects.filter(user=u).exists()


# --- (9) a (11) atender --------------------------------------------------------------------------


def _rutas_cuenta(u) -> tuple[str, str]:
    return (
        reverse("portal:cuenta_asignar", args=[u.pk]),
        reverse("portal:cuenta_rechazar", args=[u.pk]),
    )


def test_solo_quien_administra_atiende(mundo):
    nueva = _cuenta()
    for quien in (mundo["revisor"], mundo["publicador"], _cuenta("fx-otra")):
        for ruta in _rutas_cuenta(nueva):
            c = cliente(quien)
            assert c.get(ruta).status_code == 404, quien.username
            assert (
                c.post(ruta, {"proyecto": mundo["project"].pk, "rol": "REVISOR"}).status_code == 404
            )
        with pytest.raises(SinPermiso):
            registro_libre.rechazar(quien, nueva.pk)
    for ruta in _rutas_cuenta(nueva):
        assert Client().get(ruta).status_code == 302
        assert cliente(mundo["admin"]).get(ruta).status_code == 200
    nueva.refresh_from_db()
    assert nueva.is_active and nueva.tipo is None


def test_no_se_asigna_proyecto_ajeno_cerrado_ni_admin(mundo):
    nueva, admin = _cuenta(), mundo["admin"]
    cerrado = Project.objects.create(codigo="FX-CERR", nombre="Cerrado FIXTURE", estado="CERRADO")
    Membership.objects.create(user=admin, project=cerrado, rol="ADMIN")
    ruta = reverse("portal:cuenta_asignar", args=[nueva.pk])
    c = cliente(admin)
    r = c.get(ruta)
    assert [p.codigo for p in r.context["proyectos"]] == ["FX-VIS"]
    for proyecto, rol in (
        (mundo["ajeno"].pk, "REVISOR"), (cerrado.pk, "REVISOR"), (mundo["project"].pk, "ADMIN"),
        (mundo["project"].pk, "TOPOGRAFO"), ("", "REVISOR"),
    ):  # fmt: skip
        assert c.post(ruta, {"proyecto": proyecto, "rol": rol}).status_code == 422, (proyecto, rol)
    with pytest.raises(SinPermiso):
        registro_libre.asignar(admin, nueva.pk, mundo["ajeno"], "REVISOR")
    for proyecto, rol in ((cerrado, "REVISOR"), (mundo["project"], "ADMIN")):
        with pytest.raises(ValidationError):
            registro_libre.asignar(admin, nueva.pk, proyecto, rol)
    nueva.refresh_from_db()
    assert nueva.tipo is None and not Membership.objects.filter(user=nueva).exists()


def test_con_varios_proyectos_no_hay_preseleccion_y_revisor_va_primero(mundo):
    nueva, admin = _cuenta(), mundo["admin"]
    ruta = reverse("portal:cuenta_asignar", args=[nueva.pk])
    r = cliente(admin).get(ruta)
    assert b"Elija un proyecto" not in r.content
    assert [v for v, _ in r.context["roles"]] == ["REVISOR", "COORDINADOR"]
    assert "Confirme quién es antes de asignar." in r.content.decode()
    Membership.objects.create(user=admin, project=mundo["ajeno"], rol="ADMIN")
    assert b'<option value="">Elija un proyecto</option>' in cliente(admin).get(ruta).content


def test_asignar_una_sola_vez(mundo, settings):
    nueva = _cuenta()
    settings.REGISTRO_LIBRE = False  # atender no depende del ajuste
    admin = cliente(mundo["admin"])
    ruta = reverse("portal:cuenta_asignar", args=[nueva.pk])
    datos = {"proyecto": mundo["project"].pk, "rol": "REVISOR"}
    r = admin.post(ruta, datos)
    assert r.status_code == 302 and r["Location"] == reverse("portal:inicio")
    html = admin.get(r["Location"]).content.decode()
    aviso = "Persona FIXTURE quedó en FX-VIS como Revisor. Avísele por correo."
    assert html.count(aviso) == 1 and f'<p class="aviso-ok" role="status">{aviso}</p>' in html
    nueva.refresh_from_db()
    assert nueva.tipo == User.INTERNO
    assert Membership.objects.get(user=nueva).rol == "REVISOR"
    r = admin.post(ruta, datos | {"rol": "COORDINADOR"}, follow=True)
    assert "Esa cuenta ya fue atendida" in r.content.decode()
    assert Membership.objects.get(user=nueva).rol == "REVISOR"
    with pytest.raises(registro_libre.YaAtendida):
        registro_libre.asignar(mundo["admin"], nueva.pk, mundo["project"], "COORDINADOR")
    assert cliente(nueva).get(urls(mundo)["lista"]).status_code == 200


def test_asignar_una_cuenta_sin_correo_no_promete_correo(mundo):
    nueva = _cuenta()
    User.objects.filter(pk=nueva.pk).update(email="")
    datos = {"proyecto": mundo["project"].pk, "rol": "REVISOR"}
    ruta = reverse("portal:cuenta_asignar", args=[nueva.pk])
    r = cliente(mundo["admin"]).post(ruta, datos, follow=True)
    html = r.content.decode()
    assert "como Revisor. Avísele.</p>" in html and "Avísele por correo" not in html


def test_superusuario_sin_tipo_no_se_lista_ni_se_rechaza(mundo):
    jefe = User.objects.create_superuser("fx-jefe", password=CLAVE)
    assert jefe not in registro_libre.pendientes()
    r = cliente(mundo["admin"]).post(reverse("portal:cuenta_rechazar", args=[jefe.pk]))
    assert r.status_code == 302
    jefe.refresh_from_db()
    assert jefe.is_active


def test_rechazar_cierra_la_sesion_y_no_vuelve_a_ingresar(mundo):
    propia = Client()
    assert _enviar(c=propia).status_code == 302
    nueva = User.objects.get(username="fx-nueva")
    ruta = reverse("portal:cuenta_rechazar", args=[nueva.pk])
    admin = cliente(mundo["admin"])
    assert "Solo se reactiva por comando." in admin.get(ruta).content.decode()
    nueva.refresh_from_db()
    assert nueva.is_active  # ver la confirmación no rechaza
    r = admin.post(ruta, follow=True)
    assert r.redirect_chain == [(reverse("portal:inicio"), 302)]
    assert r.content.decode().count("Se rechazó la cuenta fx-nueva.") == 1
    nueva.refresh_from_db()
    assert not nueva.is_active
    assert propia.get(reverse("portal:inicio")).status_code == 302
    r = Client().post(reverse("portal:ingresar"), {"username": "fx-nueva", "password": NUEVA})
    assert r.status_code == 200 and "Usuario o contraseña incorrectos." in r.content.decode()
    assert _enviar(ip="203.0.113.50").status_code == 422  # el usuario no se vuelve a registrar


def test_cuentas_por_asignar_en_inicio_y_personas(mundo):
    nueva = _cuenta()
    inicio, personas = reverse("portal:inicio"), reverse("portal:personas", args=["FX-VIS"])
    admin = cliente(mundo["admin"])
    html = admin.get(inicio).content.decode()
    assert "Cuentas por asignar (1)" in html and "fx-nueva" in html
    assert reverse("portal:cuenta_asignar", args=[nueva.pk]) in html
    assert "Cuentas por asignar (1)" in admin.get(personas).content.decode()
    for quien in (mundo["revisor"], mundo["publicador"]):
        assert "Cuentas por asignar" not in cliente(quien).get(inicio).content.decode()


# --- (12) y (13) ---------------------------------------------------------------------------------


def test_auditoria_sin_clave_ni_ip(mundo):
    for i in range(6):
        _enviar(_datos(f"fx-n{i}"))
    nueva = User.objects.get(username="fx-n0")
    registro_libre.asignar(mundo["admin"], nueva.pk, mundo["project"], "REVISOR")
    registro_libre.rechazar(mundo["admin"], User.objects.get(username="fx-n1").pk)
    acciones = set(AuditEvent.objects.values_list("accion", flat=True))
    assert {
        "CUENTA_REGISTRADA", "REGISTRO_BLOQUEADO", "CUENTA_CLASIFICADA", "CUENTA_DESACTIVADA",
    } <= acciones  # fmt: skip
    assert (
        AuditEvent.objects.get(accion="CUENTA_REGISTRADA", objeto_id=str(nueva.pk)).actor == nueva
    )
    todo = json.dumps(
        list(AuditEvent.objects.values("objeto_id", "antes", "despues")), default=str
    ) + json.dumps(list(IntentoLogin.objects.values_list("clave", flat=True)))
    assert NUEVA not in todo and IP not in todo


def test_con_segundo_factor_obligatorio_va_a_activarlo(mundo, settings):
    settings.SEGUNDO_FACTOR_OBLIGATORIO = True
    c = Client()
    assert _enviar(c=c).status_code == 302
    r = c.get(reverse("portal:inicio"))
    assert r.status_code == 302 and r["Location"].startswith(reverse("portal:segundo_factor"))


def test_desactivar_sigue_protegiendo_al_unico_admin(mundo):
    """El rechazo usa `servicios.desactivar`: una cuenta con membresía no está por asignar."""
    with pytest.raises(registro_libre.YaAtendida):
        registro_libre.rechazar(mundo["admin"], mundo["admin"].pk)
    with pytest.raises(servicios.UltimoAdmin):
        servicios.desactivar(mundo["admin"], usuario_so="fx")
    assert persona("fx-suelta", tipo=None) in registro_libre.pendientes()


# --- (14) correo de la oficina (encargo 65) ------------------------------------------------------


@pytest.mark.parametrize(
    "correo", [f"ana.perez_2-x@{DOMINIO}", f" Ana@{DOMINIO.replace('oficina', 'OFICINA')} "]
)
def test_correo_valido_queda_en_minusculas(mundo, correo):
    assert _enviar(_datos(correo=correo)).status_code == 302
    assert User.objects.get(username="fx-nueva").email == correo.strip().lower()


@pytest.mark.parametrize(
    "correo",
    [
        "ana@otro.invalid", f"ana@sub.{DOMINIO}", f"ana@{DOMINIO}.otro.invalid", f"ana@x{DOMINIO}",
        f"ana@otro.invalid@{DOMINIO}", f'"a@b"@{DOMINIO}', f"ana+1@{DOMINIO}", f"@{DOMINIO}",
        f"an\na@{DOMINIO}", f"añá@{DOMINIO}", f"\u212a@{DOMINIO}", "ana", "a" * 250 + f"@{DOMINIO}",
    ],
)  # fmt: skip
def test_correo_de_fuera_422_sin_cuenta_ni_intento(mundo, correo):
    r = _enviar(_datos(correo=correo))
    assert r.status_code == 422
    assert r.context["errores"] == {"correo": [f"Use su correo @{DOMINIO}."]}
    assert r.context["foco"] == "correo"
    assert not User.objects.filter(username="fx-nueva").exists()
    assert not IntentoLogin.objects.filter(clave__startswith="REGISTRO:").exists()


def test_correo_vacio(mundo):
    r = _enviar(_datos(correo="  "))
    assert r.status_code == 422
    assert r.context["errores"] == {"correo": ["Ingrese su correo de la oficina."]}
    with pytest.raises(ValidationError):
        registro_libre.registrar("Persona FIXTURE", "", "fx-nueva", NUEVA, IP)
    assert not IntentoLogin.objects.filter(clave__startswith="REGISTRO:").exists()


def test_correo_de_otra_cuenta_activa_gasta_intento_y_se_libera_al_rechazar(mundo):
    primera = _cuenta("fx-uno")
    antes = IntentoLogin.objects.get(clave__startswith="REGISTRO:").fallos
    repetido = _datos(correo=f"FX-Uno@{DOMINIO}")
    r = _enviar(repetido)
    assert r.status_code == 422
    assert r.context["errores"] == {
        "correo": ["Ese correo no está disponible. Avise al administrador."]
    }
    assert IntentoLogin.objects.get(clave__startswith="REGISTRO:").fallos == antes + 1
    registro_libre.rechazar(mundo["admin"], primera.pk)
    assert _enviar(repetido).status_code == 302


def test_la_cabecera_de_tailscale_no_cambia_nada(mundo):
    r = _enviar(_datos(correo="ana@otro.invalid"), HTTP_TAILSCALE_USER_LOGIN=f"ana@{DOMINIO}")
    assert r.status_code == 422
    assert _enviar(HTTP_TAILSCALE_USER_LOGIN="otra@otro.invalid").status_code == 302
    assert User.objects.get(username="fx-nueva").email == f"fx-nueva@{DOMINIO}"


def test_solo_quien_administra_ve_el_correo(mundo):
    nueva, correo = _cuenta(), f"fx-nueva@{DOMINIO}"
    admin = cliente(mundo["admin"])
    asignar, rechazar = _rutas_cuenta(nueva)
    assert correo in admin.get(reverse("portal:inicio")).content.decode()
    html = admin.get(asignar).content.decode()
    assert f"Correo declarado, sin verificar: <b>{correo}</b>" in html
    assert "Si no responde o no lo reconoce, no asigne." in html
    html = admin.get(rechazar).content.decode()
    assert correo in html and "El correo se podrá volver a registrar" in html
    for quien in (mundo["revisor"], mundo["publicador"]):
        c = cliente(quien)
        for ruta in (reverse("portal:inicio"), reverse("portal:personas", args=["FX-VIS"])):
            assert correo not in c.get(ruta).content.decode()
    # una cuenta anterior sin correo se atiende igual
    User.objects.filter(pk=nueva.pk).update(email="")
    for ruta in (reverse("portal:inicio"), asignar, rechazar):
        assert "Sin correo declarado" in admin.get(ruta).content.decode()


@pytest.mark.parametrize("libre", [True, False])
def test_la_invitacion_no_pide_correo(mundo, settings, libre):
    settings.REGISTRO_LIBRE = libre
    _, token = invitaciones.crear(
        mundo["project"], mundo["admin"], nombre="Invitada FIXTURE", usuario="fx-invitada",
        rol="REVISOR",
    )  # fmt: skip
    assert invitaciones.aceptar(invitaciones.huella(token), CLAVE).email == ""


def test_sin_dominio_en_ejecucion_503(mundo, settings):
    settings.REGISTRO_DOMINIO = ""
    r = _enviar()
    assert r.status_code == 503
    assert "El registro no está disponible por ahora." in r.content.decode()
    with pytest.raises(registro_libre.NoDisponible):
        _cuenta()
    assert not User.objects.filter(username="fx-nueva").exists()


def test_la_auditoria_no_guarda_el_correo(mundo):
    nueva = _cuenta()
    registro_libre.asignar(mundo["admin"], nueva.pk, mundo["project"], "REVISOR")
    registro_libre.rechazar(mundo["admin"], _cuenta("fx-otra").pk)
    todo = json.dumps(list(AuditEvent.objects.values("objeto_id", "antes", "despues")), default=str)
    assert DOMINIO not in todo
