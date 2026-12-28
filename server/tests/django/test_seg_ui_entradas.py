"""Entradas inválidas y casos de la revisión de las pantallas de Seguimiento (encargo 30). Datos FIXTURE."""

from __future__ import annotations

from io import StringIO

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from projects.models import Project, ProjectParameters
from seguimiento import presentacion, servicios
from seguimiento.models import Incidencia

pytestmark = pytest.mark.django_db

KW = {"codigo": "FX-P1"}


@pytest.fixture
def sembrado():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())


def _cliente(usuario="fx-coordinador"):
    c = Client()
    c.force_login(User.objects.get(username=usuario))
    return c


def _detalle(inc):
    return reverse("seg:incidencia", kwargs={**KW, "numero": inc.numero})


@pytest.mark.parametrize("consulta", ["?pagina=%C2%B2", "?q=%00", "?elemento=%00"])
def test_filtros_con_caracteres_raros_no_dan_500(sembrado, consulta):
    for nombre in ("seg:incidencias", "seg:actividad", "seg:avance"):
        assert _cliente().get(reverse(nombre, kwargs=KW) + consulta).status_code == 200


def test_post_con_nul_o_superindice_no_da_500(sembrado):
    inc = Incidencia.objects.get(numero=2)
    c = _cliente()
    r = c.post(_detalle(inc), {"accion": "COMENTAR", "texto": "a\x00b"})
    assert r.status_code == 422 and inc.comentarios.count() == 0
    assert c.post(_detalle(inc), {"accion": "INICIAR", "version": "²"}).status_code == 422
    avance = reverse("seg:avance", kwargs=KW)
    assert c.post(avance, {"accion": "VERIFICAR", "declaracion": "²"}).status_code == 404
    antes = Incidencia.objects.count()
    r = c.post(reverse("seg:crear", kwargs=KW), {"linea": "FX-L1", "titulo": "a\x00"})
    assert r.status_code == 422 and Incidencia.objects.count() == antes


def _multipart(c, url, campos):
    """Cuerpo `multipart` con un charset que sí decodifica un sustituto suelto (E41 T4)."""
    cuerpo = "".join(
        f'--BB\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
        for k, v in campos.items()
    )
    return c.generic(
        "POST",
        url,
        f"{cuerpo}--BB--\r\n".encode("ascii"),
        content_type="multipart/form-data; boundary=BB; charset=raw_unicode_escape",
    )


def test_post_con_un_sustituto_suelto_no_da_500(sembrado):
    inc = Incidencia.objects.get(numero=2)
    c, sus = _cliente(), "a\\ud800"
    antes = (Incidencia.objects.count(), inc.comentarios.count())
    casos = [
        (_detalle(inc), {"accion": "COMENTAR", "texto": sus}),
        (reverse("seg:crear", kwargs=KW), {"linea": "FX-L1", "titulo": sus}),
        (reverse("seg:avance", kwargs=KW), {"accion": "EMITIR", "linea": sus}),
        (reverse("seg:declarar", kwargs=KW) + "?linea=FX-L1", {"linea": "FX-L1", "motivo": sus}),
    ]
    for url, campos in casos:
        r = _multipart(c, url, campos)
        assert r.status_code == 422, (url, r.status_code)
    assert antes == (Incidencia.objects.count(), inc.comentarios.count())


def test_cambiar_solo_el_vencimiento_no_reasigna_si_el_responsable_ya_no_opera(sembrado):
    inc = Incidencia.objects.get(numero=2)
    actual = inc.responsable_id
    Membership.objects.filter(project__codigo="FX-P1", user_id=actual).delete()
    html = _cliente().get(_detalle(inc)).content.decode()
    assert f'value="U-{actual:04d}" selected' in html and "(ya no opera incidencias)" in html
    r = _cliente().post(
        _detalle(inc),
        {"accion": "REASIGNAR", "version": inc.version, "responsable": f"U-{actual:04d}",
         "vence": "2026-12-30"},
    )  # fmt: skip
    assert r.status_code == 302
    inc.refresh_from_db()
    assert inc.responsable_id == actual and inc.vence.isoformat() == "2026-12-30"
    html = _cliente().get(_detalle(inc)).content.decode()
    assert "Vencimiento: antes " in html and "-> " not in html and "-&gt;" not in html


def test_nota_de_reasignacion_en_texto():
    nota = "responsable U-0002 -> U-0003; vence None -> 2026-12-30"
    assert presentacion.nota_reasignacion(nota, {"U-0002": "a", "U-0003": "b"}) == (
        "Responsable: antes a, ahora b. Vencimiento: antes sin fecha, ahora 30-12-2026."
    )


def test_sin_tolerancia_la_lista_no_afirma_un_cambio(sembrado):
    par = ProjectParameters.objects.get(
        project=Project.objects.get(codigo="FX-P1"), estado="VIGENTE"
    )
    datos = par.datos
    datos["parametros"].pop("c1_tol_pos_mm")
    ProjectParameters.objects.filter(pk=par.pk).update(datos=datos)
    html = _cliente().get(reverse("seg:incidencias", kwargs=KW)).content.decode()
    assert "Cambio no evaluado" in html and "El elemento cambió" not in html


def test_en_un_conflicto_no_se_pierde_lo_escrito(sembrado):
    inc = Incidencia.objects.get(numero=3)  # en curso
    u = User.objects.get(username="fx-coordinador")
    version = inc.version
    servicios.transicionar(
        inc, u, "RESOLVER", version, {"resolucion": "Resuelta por otra persona."}
    )
    r = _cliente().post(
        _detalle(inc), {"accion": "RESOLVER", "version": version, "texto": "Mi texto FIXTURE"}
    )
    html = r.content.decode()
    assert r.status_code == 409 and "Texto que no se guardó" in html and "Mi texto FIXTURE" in html
    assert "No quedó registrado. Cópielo si lo necesita." in html


# --- declarar avance (encargo 32) ---
_AVANCE = "seg:avance"
_BOTON = ">Declarar avance</a>"


def _avance(usuario, consulta=""):
    return _cliente(usuario).get(reverse(_AVANCE, kwargs=KW) + consulta).content.decode()


def test_quien_declara_ve_los_enlaces_con_la_linea_y_el_tramo(sembrado):
    declarar = reverse("seg:declarar", kwargs=KW)
    for usuario in ("fx-coordinador", "fx-modelador", "fx-especialista"):
        html = _avance(usuario, "?elemento=FX-L1-S07")
        assert f'href="{declarar}?linea=FX-L1">Declarar avance</a>' in html
        assert (
            f'href="{declarar}?linea=FX-L1&amp;tramo=FX-L1-S07">Declarar avance de este tramo</a>'
            in html
        )
        assert "disabled>Declarar avance" not in html


def test_el_revisor_ve_el_motivo_y_ningun_enlace(sembrado):
    html = _avance("fx-revisor", "?elemento=FX-L1-S07")
    assert "disabled>Declarar avance de este tramo</button>" in html
    assert "Solo un Coordinador, Dirección o Proyectista puede declarar." in html
    assert reverse("seg:declarar", kwargs=KW) not in html and _BOTON not in html


def test_un_tramo_inexistente_no_ofrece_declarar_y_otras_vistas_no_lo_enlazan(sembrado):
    html = _avance("fx-coordinador", "?elemento=FX-L1-S99")
    assert "Declarar avance de este tramo" not in html and _BOTON in html
    for nombre in ("seg:incidencias", "seg:bandeja", "seg:actividad"):
        r = _cliente().get(reverse(nombre, kwargs=KW))
        assert reverse("seg:declarar", kwargs=KW) not in r.content.decode(), nombre
