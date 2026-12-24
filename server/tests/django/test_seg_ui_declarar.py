"""Página «Declarar avance» (encargo 32, T2). Datos FIXTURE de `sembrar_seguimiento_fx`."""

from __future__ import annotations

import datetime as dt
import html as htmllib
import re
from io import StringIO

import pytest
from accounts.models import Membership, User
from design.models import DesignVersion, Line
from django.core.management import call_command
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from jej_kernel import contratos
from projects.models import Project
from seguimiento import cronograma as crono
from seguimiento import servicios
from seguimiento.management.commands.sembrar_seguimiento_fx import _linea, _parametros
from seguimiento.models import AvanceElemento

pytestmark = pytest.mark.django_db

HOY = dt.date(2026, 12, 31)


@pytest.fixture
def sembrado(monkeypatch):
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    monkeypatch.setattr(servicios, "hoy_santiago", lambda: HOY)
    monkeypatch.setattr(crono, "hoy_santiago", lambda: HOY)
    return Project.objects.get(codigo="FX-P1")


def _cliente(nombre="fx-especialista", **kw) -> Client:
    c = Client(**kw)
    c.force_login(User.objects.get(username=nombre))
    return c


def _url(consulta="", codigo="FX-P1") -> str:
    return reverse("seg:declarar", kwargs={"codigo": codigo}) + consulta


def _datos(*tramos, **cambios) -> dict:
    datos = {
        "linea": "FX-L1", "tramo": [f"FX-L1-{t}" for t in tramos], "que": "completado",
        "fecha": "2026-12-23", "motivo": "",
    }  # fmt: skip
    datos.update(cambios)
    return datos


def _marcados(html: str) -> list[str]:
    return re.findall(r'name="tramo" value="([^"]+)" checked', html)


def _campo_invalido(html: str) -> str | None:
    m = re.search(r'<(?:input|textarea)[^>]*name="(\w+)"[^>]*aria-invalid="true"', html)
    return m.group(1) if m else None


def _alerta(html: str) -> str:
    m = re.search(r'id="error-declarar" role="alert">.*?<span>(.*?)</span>', html, re.S)
    return htmllib.unescape(m.group(1)) if m else ""


def test_get_muestra_los_tramos_con_su_estado_y_sin_opcion_elegida(sembrado):
    r = _cliente().get(_url())
    html = r.content.decode()
    assert r.status_code == 200
    assert "<title>Declarar avance · Seguimiento FX-P1 · Levantamiento Digital</title>" in html
    assert "11 tramos · versión de diseño 2" in html
    assert 'name="fecha" value="2026-12-31"' in html
    assert not re.search(r'name="que"[^>]* checked', html)
    assert _marcados(html) == []
    filas = {f["id"]: f for f in r.context["filas"]}
    assert filas["FX-L1-S01"]["estado_texto"] == "Declarado y verificado por revisor"
    assert filas["FX-L1-S02"]["estado_texto"] == "Declarado, sin evidencia"
    assert filas["FX-L1-S07"]["estado_texto"] == "Pendiente"
    assert filas["FX-L1-S07"]["ultima"] == "Sin declaraciones"
    assert filas["FX-L1-S01"]["ultima"] == "15-12-2026 · fx-modelador"
    assert "Último corte de avance de FX-L1: 18-12-2026." in html
    assert 'style="' not in html and " title=" not in html


def test_orden_por_tarea_y_sin_tarea_al_final(sembrado):
    """Cronograma más nuevo que cruza el orden del trazado y deja S01, S04 y S09 a S11 sin tarea."""
    csv = (
        "id_externo;wbs;nombre;inicio_plan;fin_plan;predecesoras;peso_valor;peso_unidad;"
        "consulta_elementos;fuente\n"
        "FX-T1;1;Tarea FIXTURE primera;2026-12-14;2026-12-18;;1.0;m;tramo:FX-L1-S05..S08;FIXTURE\n"
        "FX-T2;2;Tarea FIXTURE segunda;2026-12-21;2026-12-24;;1.0;m;tramo:FX-L1-S02..S03;FIXTURE\n"
    )
    u = User.objects.get(username="fx-coordinador")
    crono.importar_cronograma(sembrado, u, csv, "fx_cruzado.csv", es_fixture=True)
    filas = _cliente().get(_url()).context["filas"]
    assert [f["id"][-3:] for f in filas] == [
        "S05", "S06", "S07", "S08", "S02", "S03", "S01", "S04", "S09", "S10", "S11",
    ]  # fmt: skip
    assert [f["tarea"] for f in filas] == (
        ["Tarea FIXTURE primera"] * 4 + ["Tarea FIXTURE segunda"] * 2 + ["Sin tarea"] * 5
    )


def test_preseleccion_y_parametro_invalido(sembrado):
    html = _cliente().get(_url("?linea=FX-L1&tramo=FX-L1-S07")).content.decode()
    assert _marcados(html) == ["FX-L1-S07"] and "Un parámetro no es válido" not in html
    for consulta in ("?linea=NO", "?tramo=FX-L1-S99", "?tramo=%00"):
        r = _cliente().get(_url(consulta))
        assert r.status_code == 200
        assert (
            "Un parámetro no es válido: se muestra la selección por defecto." in r.content.decode()
        )


def test_un_tramo_redirige_a_su_historia_con_el_aviso(sembrado):
    r = _cliente().post(_url(), _datos("S07"), follow=True)
    destino, codigo = r.redirect_chain[0]
    assert codigo == 302 and "ver=previa" in destino and "fecha=2026-12-31" in destino
    assert "elemento=FX-L1-S07" in destino and "linea=FX-L1" in destino
    html = r.content.decode()
    assert (
        "FX-L1-S07: declarado completado al 23-12-2026. Falta la verificación de un Revisor."
        in html
    )
    assert (
        AvanceElemento.objects.get(jej_id="FX-L1-S07").declarado_por.username == "fx-especialista"
    )


def test_varios_tramos_y_no_completado(sembrado):
    r = _cliente("fx-coordinador").post(_url(), _datos("S07", "S08"), follow=True)
    assert "elemento=" not in r.redirect_chain[0][0]
    assert (
        "FX-L1: 2 tramos declarados completados al 23-12-2026. Falta la verificación"
        in r.content.decode()
    )
    r = _cliente().post(_url(), _datos("S07", "S08", que="no_completado"), follow=True)
    assert "FX-L1: 2 tramos declarados no completados al 23-12-2026." in r.content.decode()
    r = _cliente().post(_url(), _datos("S02", que="no_completado"), follow=True)
    html = r.content.decode()
    assert "FX-L1-S02: declarado no completado al 23-12-2026." in html
    assert "Falta la verificación" not in html


@pytest.mark.parametrize(
    ("tramos", "cambios", "codigo", "texto", "campo"),
    [
        (("S07",), {"motivo": "a\x00"}, 422, "El texto tiene un carácter no permitido.", "motivo"),
        ((), {}, 422, "Elija al menos un tramo.", "tramo"),
        (("S07", "S99"), {}, 422,
         "FX-L1-S99: no existe en la versión de diseño vigente. Revise la selección.", "tramo"),
        (("S07", "S98", "S99"), {}, 422,
         "FX-L1-S98, FX-L1-S99: no existen en la versión de diseño vigente. Revise la selección.",
         "tramo"),
        (("S07",), {"que": ""}, 422, "Elija qué declara.", "que"),
        (("S07",), {"que": "otro"}, 422, "Elija qué declara.", "que"),
        (("S07",), {"fecha": ""}, 422, "Indique la fecha del hecho.", "fecha"),
        (("S07",), {"fecha": "ayer"}, 422, "Indique la fecha del hecho.", "fecha"),
        (("S07",), {"fecha": "2027-01-01"}, 422, "La fecha del hecho no puede ser futura.", "fecha"),
        (("S07",), {"fecha": "2026-12-18"}, 422,
         "Esa fecha es igual o anterior al último corte de avance emitido: escriba el motivo.",
         "motivo"),
        (("S07", "S01"), {}, 409,
         "Sin cambio: FX-L1-S01 ya figura completado al 23-12-2026. Quítelo de la selección.",
         "tramo"),
        (("S01", "S02"), {}, 409,
         "Sin cambio: FX-L1-S01, FX-L1-S02 ya figuran completado al 23-12-2026. "
         "Quítelos de la selección.", "tramo"),
        (("S07",), {"que": "no_completado"}, 409,
         "Sin cambio: FX-L1-S07 no figura completado al 23-12-2026. Quítelo de la selección.",
         "tramo"),
    ],
)  # fmt: skip
def test_cada_rechazo_con_su_codigo_texto_campo_y_sin_filas(
    sembrado, tramos, cambios, codigo, texto, campo
):
    antes = AvanceElemento.objects.count()
    r = _cliente().post(_url(), _datos(*tramos, **cambios))
    html = r.content.decode()
    assert r.status_code == codigo
    assert _alerta(html) == texto
    assert _campo_invalido(html) == campo
    assert re.search(r'aria-invalid="true"[^>]*autofocus|autofocus[^>]*aria-invalid="true"', html)
    assert AvanceElemento.objects.count() == antes


@pytest.mark.parametrize(
    ("tramos", "cambios", "manda"),
    [
        ((), {"motivo": "\x00"}, "El texto tiene un carácter no permitido."),
        ((), {"que": "", "fecha": ""}, "Elija al menos un tramo."),
        (("S99",), {"que": ""}, "FX-L1-S99: no existe en la versión de diseño vigente."),
        (("S07",), {"que": "", "fecha": ""}, "Elija qué declara."),
        (("S01",), {"fecha": ""}, "Indique la fecha del hecho."),
        (("S01",), {"fecha": "2027-01-01"}, "La fecha del hecho no puede ser futura."),
        (("S01",), {"fecha": "2026-12-18"}, "Esa fecha es igual o anterior al último corte"),
    ],
)
def test_el_primer_error_manda(sembrado, tramos, cambios, manda):
    """Cada caso trae el error esperado y al menos otro posterior en el orden de la ficha."""
    r = _cliente().post(_url(), _datos(*tramos, **cambios))
    assert _alerta(r.content.decode()).startswith(manda)


def test_lista_larga_y_texto_enviado_cortado_y_escapado(sembrado):
    r = _cliente().post(_url(), _datos(*[f"S9{n}" for n in range(7)]))
    assert "FX-L1-S94 y 2 más: no existen" in _alerta(r.content.decode())
    r = _cliente().post(_url(), _datos(tramo=["<b>" + "x" * 100]))
    html = r.content.decode()
    assert "<b>x" not in html and "&lt;b&gt;" + "x" * 61 + ": no existe" in html


def test_un_422_conserva_lo_enviado_y_escapa_el_motivo(sembrado):
    r = _cliente().post(
        _url(), _datos("S07", "S08", "S09", fecha="", motivo="<script>alert(1)</script>")
    )
    html = r.content.decode()
    assert r.status_code == 422
    assert _marcados(html) == ["FX-L1-S07", "FX-L1-S08", "FX-L1-S09"]
    assert re.search(r'value="completado" checked', html)
    assert "<script>alert(1)" not in html and "&lt;script&gt;alert(1)" in html


def test_sin_version_vigente(sembrado):
    Line.objects.create(project=sembrado, codigo="FX-L2", dueno="PLATAFORMA")
    texto = "La línea FX-L2 no tiene una versión de diseño vigente: no se puede declarar."
    r = _cliente().get(_url("?linea=FX-L2"))
    assert r.status_code == 200 and texto in r.content.decode()
    assert "data-una-vez" not in r.content.decode()
    r = _cliente().post(_url(), _datos("S07", linea="FX-L2"))
    assert r.status_code == 422 and r.content.decode().count(texto) == 1


def test_version_sin_tramos_y_proyecto_sin_lineas(sembrado):
    dv = DesignVersion.objects.get(line__project=sembrado, estado="VIGENTE")
    DesignVersion.objects.filter(pk=dv.pk).update(route_model={**dv.route_model, "tramos": []})
    html = _cliente().get(_url()).content.decode()
    assert "La versión de diseño vigente no tiene tramos." in html and "data-una-vez" not in html
    p = Project.objects.create(codigo="FX-VACIO", nombre="Vacío FIXTURE")
    u = User.objects.create_user("fx-co-vacio", password=None)
    Membership.objects.create(user=u, project=p, rol="COORDINADOR")
    html = _cliente("fx-co-vacio").get(_url(codigo="FX-VACIO")).content.decode()
    assert "Este proyecto aún no tiene líneas." in html


def test_sin_cronograma_permite_declarar(sembrado):
    p = Project.objects.create(codigo="FX-SC", nombre="Sin cronograma FIXTURE")
    gente = {}
    for clave, rol in (("modelador", "MODELADOR"), ("revisor", "REVISOR")):
        u = User.objects.create_user(f"fx-sc-{clave}", password=None)
        Membership.objects.create(user=u, project=p, rol=rol)
        gente[clave] = u
    _parametros(p)
    _linea(p, gente)
    c = _cliente("fx-sc-modelador")
    html = c.get(_url(codigo="FX-SC")).content.decode()
    assert "Sin cronograma: puede declarar, pero el avance no se calcula" in html
    assert "estado--fixture" not in html
    assert c.post(_url(codigo="FX-SC"), _datos("S07")).status_code == 302
    assert "Sin cronograma:" not in _cliente().get(_url()).content.decode()


def test_sin_cortes(sembrado, monkeypatch):
    monkeypatch.setattr(crono, "ultimo_corte", lambda line: None)
    html = _cliente().get(_url()).content.decode()
    assert "La línea FX-L1 no tiene cortes de avance emitidos." in html


def test_revisor_mandante_csrf_y_linea_ajena(sembrado):
    antes = AvanceElemento.objects.count()
    assert _cliente("fx-revisor").post(_url(), _datos("S07")).status_code == 403
    assert _cliente("fx-mandante").post(_url(), _datos("S07")).status_code == 404
    assert _cliente(enforce_csrf_checks=True).post(_url(), _datos("S07")).status_code == 403
    otro = Project.objects.create(codigo="FX-OTRO", nombre="Otro FIXTURE")
    Line.objects.create(project=otro, codigo="FX-L7", dueno="PLATAFORMA")
    for linea in ("FX-L7", "NO", "a\x00", ""):
        assert _cliente().post(_url(), _datos("S07", linea=linea)).status_code == 404
    assert AvanceElemento.objects.count() == antes


def test_ningun_texto_tutea(sembrado):
    paginas = [
        _cliente().get(_url()),
        _cliente().post(_url(), _datos("S07", fecha="2026-12-18")),
        _cliente().post(_url(), _datos("S01")),
        _cliente().post(_url(), _datos("S07", que="")),
    ]
    for r in paginas:
        texto = r.content.decode()
        assert not re.search(r"\b(Indica|Elige|Escribe|Revisa|Quita|tu|tienes|puedes)\b", texto)


def test_las_consultas_no_dependen_de_las_declaraciones(sembrado):
    def consultas():
        with CaptureQueriesContext(connection) as q:
            assert _cliente().get(_url()).status_code == 200
        return len(q.captured_queries)

    linea = Line.objects.get(project=sembrado, codigo="FX-L1")
    u = User.objects.get(username="fx-especialista")
    base = consultas()
    AvanceElemento.objects.bulk_create(
        AvanceElemento(
            line=linea, jej_id=f"FX-L1-S0{n % 9 + 1}", completado=True,
            fecha_declaracion=dt.date(2026, 12, 20), declarado_por=u,
        )
        for n in range(50)
    )  # fmt: skip
    assert consultas() == base


# --- correcciones de diseño (C1, C2, C3, M1) ---
def _sin_version_ni_tramos(sembrado, caso) -> str:
    """Devuelve el código de una línea que no permite declarar."""
    if caso == "sin_version":
        Line.objects.create(project=sembrado, codigo="FX-L2", dueno="PLATAFORMA")
        return "FX-L2"
    dv = DesignVersion.objects.get(line__project=sembrado, estado="VIGENTE")
    DesignVersion.objects.filter(pk=dv.pk).update(route_model={**dv.route_model, "tramos": []})
    return "FX-L1"


@pytest.mark.parametrize("caso", ["sin_version", "sin_tramos"])
def test_sin_formulario_se_muestra_lo_enviado(sembrado, caso):
    linea = _sin_version_ni_tramos(sembrado, caso)
    antes = AvanceElemento.objects.count()
    html = _cliente().get(_url(f"?linea={linea}")).content.decode()
    assert "Declaración que no se guardó" not in html
    r = _cliente().post(_url(), _datos("S07", "S08", linea=linea, motivo="<script>x</script>"))
    html = r.content.decode()
    assert r.status_code == 422 and html.count('id="error-declarar"') == 1
    bloque = html.split('id="h-no-guardado"')[1].split("</section>")[0]
    for texto in ("FX-L1-S07, FX-L1-S08", "Completado", "23-12-2026", "&lt;script&gt;x"):
        assert texto in bloque, texto
    assert "<script>x" not in html
    assert AvanceElemento.objects.count() == antes


def test_marca_fixture_segun_el_cronograma(sembrado):
    marca = "estado--fixture"
    r = _cliente().get(_url())
    assert r.context["hay_fixture"] and marca in r.content.decode()
    csv = (contratos.DIR_FIXTURES / "cronograma" / "fx_cronograma.csv").read_text(encoding="utf-8")
    u = User.objects.get(username="fx-coordinador")
    crono.importar_cronograma(sembrado, u, csv + "\n", "real.csv", es_fixture=False)
    r = _cliente().get(_url())
    assert not r.context["hay_fixture"] and marca not in r.content.decode()


@pytest.mark.parametrize(
    ("cambios", "antes_de"),
    [
        ({"que": ""}, "<fieldset"),
        ({"fecha": ""}, ">Fecha del hecho"),
        ({"motivo": "", "fecha": "2026-12-18"}, ">Motivo ("),
    ],
)
def test_el_error_queda_junto_al_campo(sembrado, cambios, antes_de):
    html = _cliente().post(_url(), _datos("S07", **cambios)).content.decode()
    assert html.count('id="error-declarar"') == 1
    aviso = html.index('id="error-declarar"')
    assert html.index('id="h-declaracion"') < aviso < html.index(antes_de, aviso) < aviso + 700


def test_el_error_de_tramos_queda_arriba(sembrado):
    html = _cliente().post(_url(), _datos("S01")).content.decode()
    assert html.count('id="error-declarar"') == 1
    assert html.index('id="error-declarar"') < html.index('id="h-tramos"')


def test_las_migas_dicen_declarar_avance(sembrado):
    migas = _cliente().get(_url()).content.decode().split('aria-label="Migas de pan"')[1]
    migas = migas.split("</nav>")[0]
    assert '<li aria-current="page">Declarar avance</li>' in migas
    avance = reverse("seg:avance", kwargs={"codigo": "FX-P1"})
    assert f'href="{avance}?linea=FX-L1">Avance</a>' in migas
