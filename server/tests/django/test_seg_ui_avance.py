"""Avance en pantalla (encargo 30, T8). Datos FIXTURE de `sembrar_seguimiento_fx`."""

from __future__ import annotations

import datetime as dt
import hashlib
from io import StringIO

import pytest
from accounts.models import Membership, User
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from projects.models import Project, ProjectParameters
from seguimiento import curva
from seguimiento.models import CorteAvance, Cronograma

pytestmark = pytest.mark.django_db


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()


def _cliente(nombre="fx-coordinador") -> Client:
    c = Client()
    c.force_login(User.objects.get(username=nombre))
    return c


def _url(codigo="FX-P1", consulta="") -> str:
    return reverse("seg:avance", kwargs={"codigo": codigo}) + consulta


@pytest.fixture
def sembrado():
    call_command("sembrar_seguimiento_fx", stdout=StringIO())
    return Project.objects.get(codigo="FX-P1")


def test_las_cifras_son_las_del_corte_guardado(sembrado):
    r = _cliente().get(_url(consulta="?ver=2026-12-18"))
    g = CorteAvance.objects.get(fecha_corte="2026-12-18").resultado["global"]
    html = r.content.decode()
    assert r.context["res"]["global"] == g
    for texto in ("36,4 %", "27,3 %", "9,1 %", "−9,1 pp"):
        assert texto in html, texto
    assert "Emitido: no se recalcula" in html and r.context["base"] == "2026-12-11"
    assert 'desde el <span class="sin-corte">11-12-2026</span>' in html


def test_la_vista_previa_dice_que_puede_cambiar_y_no_crea_filas(sembrado):
    antes = CorteAvance.objects.count()
    r = _cliente().get(_url(consulta="?ver=previa&fecha=2026-12-22&base=2026-12-18"))
    assert r.status_code == 200 and "Sin emitir: puede cambiar" in r.content.decode()
    assert CorteAvance.objects.count() == antes
    assert [t for g in r.context["grupos"] for t in g["tramos"] if t["nota"] == "cambió"]


def test_cada_tramo_es_un_enlace_a_su_historia_y_dice_su_estado(sembrado):
    r = _cliente().get(_url(consulta="?ver=2026-12-18"))
    html = r.content.decode()
    assert (
        'FX-L1-S01</span><span class="solo-lectores">: declarado y verificado por revisor' in html
    )
    assert 'FX-L1-S02</span><span class="solo-lectores">: declarado, sin evidencia' in html
    assert "linea-marco" not in html and 'href=""' not in html
    tramo = next(t for g in r.context["grupos"] for t in g["tramos"] if t["id"] == "FX-L1-S01")
    h = _cliente().get(tramo["url"])
    assert h.context["historia"]["elemento"] == "FX-L1-S01"
    assert "Avance verificado en FX-L1-S01" in h.content.decode()


def test_sin_estilos_en_linea_ni_colores_literales(sembrado):
    html = _cliente().get(_url(consulta="?ver=2026-12-18")).content.decode()
    assert 'style="' not in html and " title=" not in html and "#1" not in html.split("<main")[1]


def test_la_curva_es_determinista_y_un_punto_no_divide_por_cero():
    puntos = [
        {"fecha": "2026-12-11", "programado_pct": 10.0, "real_declarado_pct": 5.0, "real_verificado_pct": 0.0},
        {"fecha": "2026-12-18", "programado_pct": 30.0, "real_declarado_pct": 25.0, "real_verificado_pct": 10.0},
    ]  # fmt: skip
    assert _sha(curva.curva_svg(puntos)) == _sha(curva.curva_svg([dict(p) for p in puntos]))
    otro = [puntos[0], {**puntos[1], "real_declarado_pct": 26.0}]
    assert _sha(curva.curva_svg(otro)) != _sha(curva.curva_svg(puntos))
    uno = curva.curva_svg(puntos[:1], previa=True)
    assert uno.count("seg-marca--hueca") == 3 and "polyline" not in uno
    sin_programa = curva.curva_svg([{**p, "programado_pct": None} for p in puntos])
    assert "seg-serie--prog" not in sin_programa
    assert curva.curva_svg([]) == ""


def test_sin_metodo_declarado_lo_dice_y_no_muestra_cero(sembrado):
    par = ProjectParameters.objects.get(project=sembrado, estado="VIGENTE")
    datos = par.datos
    datos["parametros"].pop("c3_distribucion_plan")
    ProjectParameters.objects.filter(pk=par.pk).update(datos=datos)
    r = _cliente().get(_url(consulta="?ver=previa&fecha=2026-12-22"))
    assert r.status_code == 200
    programado = r.context["lecturas"][0]
    assert programado["valor"] == "sin método declarado"
    assert r.context["lecturas"][3]["valor"] == "sin método declarado"


def _proyecto_vacio(codigo="FX-VACIO"):
    p = Project.objects.create(codigo=codigo, nombre="Vacío FIXTURE")
    u = User.objects.create_user(f"co-{codigo.lower()}", password=None)
    Membership.objects.create(user=u, project=p, rol="COORDINADOR")
    return p, u.username


def test_sin_linea_sin_cronograma_y_sin_version_con_texto_propio():
    from design.models import Line

    p, u = _proyecto_vacio()
    r = _cliente(u).get(_url(p.codigo))
    assert r.status_code == 200 and "aún no tiene líneas" in r.content.decode()
    Line.objects.create(project=p, codigo="FX-L9", dueno="PLATAFORMA")
    html = _cliente(u).get(_url(p.codigo)).content.decode()
    assert "Sin cronograma." in html and "0,0 %" not in html
    Cronograma.objects.create(
        project=p, version=1, sha256="b" * 64, nombre_original="fx.csv",
        importado_por=User.objects.get(username=u), es_fixture=True,
    )  # fmt: skip
    r = _cliente(u).get(_url(p.codigo))
    assert r.status_code == 200
    assert "no tiene una versión de diseño vigente" in r.content.decode()


@pytest.mark.parametrize(
    "consulta", ["?linea=NO", "?cronograma=9", "?ver=2020-01-01", "?fecha=ayer", "?base=x"]
)
def test_un_parametro_invalido_no_rompe_y_se_avisa(sembrado, consulta):
    r = _cliente().get(_url(consulta=consulta))
    assert r.status_code == 200 and "Un parámetro no es válido" in r.content.decode()


def test_vista_previa_en_fecha_anterior_a_todo(sembrado):
    fecha = dt.date(2026, 1, 2).isoformat()
    assert _cliente().get(_url(consulta=f"?ver=previa&fecha={fecha}")).status_code == 200


def _ver_con(monkeypatch, cambia_base: bool, cambiar) -> str:
    """Pantalla del corte 18-12 comparado con el 11-12, alterando en memoria una de las dos lecturas."""
    from seguimiento import vistas

    original = vistas._cortes

    def alterados(project, linea):
        cortes = original(project, linea)
        c = cortes[0 if cambia_base else 1]
        tarea, *resto = c.resultado["tareas"]
        c.resultado = {**c.resultado, "estado": "PARCIAL", "tareas": [cambiar(tarea), *resto]}
        return cortes

    monkeypatch.setattr(vistas, "_cortes", alterados)
    cliente = Client()
    cliente.force_login(User.objects.get(username="fx-coordinador"))
    url = reverse("seg:avance", kwargs={"codigo": "FX-P1"})
    return cliente.get(url + "?ver=2026-12-18&base=2026-12-11").content.decode()


@pytest.mark.parametrize("cambia_base", [True, False])
@pytest.mark.parametrize(
    "cambiar",
    [
        lambda t: {**t, "estado": "NO_EVALUADO", "elementos": [], "motivos": ["FIXTURE"]},
        lambda t: {**t, "peso_valor": t["peso_valor"] + 1},
    ],
    ids=["sin-evaluar", "otro-peso"],
)
def test_total_no_comparable_en_pantalla(sembrado, monkeypatch, cambia_base, cambiar):
    html = _ver_con(monkeypatch, cambia_base, cambiar)
    assert (
        "desde el" not in html
        and 'no comparable<br>con el <span class="sin-corte">11-12-2026</span>' in html
    )
    assert "Diferencia total no comparable" in html
    assert "pendiente entre ellos no representa solo avance" in html


def test_tarea_sin_evaluar_conserva_sus_tramos_de_la_base(sembrado, monkeypatch):
    html = _ver_con(
        monkeypatch, False,
        lambda t: {**t, "estado": "NO_EVALUADO", "elementos": [], "motivos": ["FIXTURE"]},
    )  # fmt: skip
    assert "seg-segmento--3" in html and ": sin evaluar</span>" in html and "FX-L1-S01" in html
    assert "de 2 tareas evaluadas. El total no incluye las demás." in html


def test_control_con_los_cortes_sembrados_sigue_la_diferencia(sembrado):
    cliente = Client()
    cliente.force_login(User.objects.get(username="fx-coordinador"))
    url = reverse("seg:avance", kwargs={"codigo": "FX-P1"})
    html = cliente.get(url + "?ver=2026-12-18&base=2026-12-11").content.decode()
    assert (
        "+36,4 pp<br>desde el" in html
        and "no comparable" not in html
        and "seg-segmento--3" not in html
    )


def test_curva_angosta_cabe_y_conserva_el_ultimo_corte():
    puntos = [
        {"fecha": f, "programado_pct": 10.0, "real_declarado_pct": 5.0, "real_verificado_pct": 1.0}
        for f in ("2026-12-04", "2026-12-18", "2026-12-25")
    ]
    ancha = curva.curva_svg(puntos)
    angosta = curva.curva_svg(puntos, ancho=curva.ANCHO_ANGOSTO)
    assert 'viewBox="0 0 560 206"' in ancha and "seg-curva--angosta" not in ancha
    assert 'viewBox="0 0 320 206"' in angosta and "H300" in angosta
    assert ">25-12</text>" in angosta
    # la intermedia queda a 83 unidades del último y se rotula; más cerca se omite
    assert ">18-12</text>" in angosta
    cerca = [dict(puntos[0]), {**puntos[1], "fecha": "2026-12-24"}, puntos[2]]
    assert ">24-12</text>" not in curva.curva_svg(cerca, ancho=curva.ANCHO_ANGOSTO)


def test_el_signo_mas_solo_en_diferencias_positivas():
    from seguimiento.vistas import _alza

    assert _alza(36.3636) == "+36,4 pp"
    assert not _alza(0.0).startswith("+") and not _alza(-2.0).startswith("+")
    assert not _alza(0.04).startswith("+")


def test_aviso_de_versiones_distintas_dice_lecturas_y_cuales(sembrado, monkeypatch):
    from seguimiento import vistas

    original = vistas._cortes

    def alterados(project, linea):
        cortes = original(project, linea)
        r = cortes[0].resultado
        cortes[0].resultado = {
            **r,
            "entradas": {**r["entradas"], "design_version_numero": 7, "cronograma_sha256": "x"},
        }
        return cortes

    monkeypatch.setattr(vistas, "_cortes", alterados)
    html = _cliente().get(_url(consulta="?ver=2026-12-18&base=2026-12-11")).content.decode()
    assert "Las dos lecturas usan distinta versión de diseño (v7 y v1)." in html
    assert "Las dos lecturas usan distinto cronograma." in html
    assert "estado--correcto" in html and "Los dos cortes" not in html


def test_lo_que_falta_en_una_sola_lectura_se_dice_no_comparable():
    from seguimiento.vistas import _lecturas

    g = {"programado_pct": 10.0, "real_declarado_pct": 5.0, "real_verificado_pct": 1.0}
    res = {"global": {**g, "desviacion_pct": -5.0}}
    comp = {
        "global": {"programado_pct": None, "real_declarado_pct": 1.0,
                   "real_verificado_pct": 0.0, "desviacion_pct": None},
        "global_comparable": True,
    }  # fmt: skip
    filas = _lecturas(res, comp, "2026-12-11")
    assert [f["no_comparable"] for f in filas] == [True, False, False, True]


def test_desviacion_vacia_dice_por_que():
    from seguimiento.vistas import _tareas

    tarea = {
        "wbs": "1", "nombre": "FIXTURE", "inicio_plan": "2026-12-14", "fin_plan": "2026-12-18",
        "peso_valor": 1.0, "peso_unidad": "m", "programado_pct": None, "real_declarado_pct": None,
        "real_verificado_pct": None, "desviacion_pct": None, "motivos": [],
    }  # fmt: skip
    res = {"tareas": [{**tarea, "estado": "NO_EVALUADO"}, {**tarea, "estado": "EVALUADO"}]}
    filas = _tareas(res, {"mostrada": "2026-12-18", "base": ""})
    assert [f["desviacion"] for f in filas] == ["no evaluado", "sin método declarado"]


def test_el_error_de_avance_lleva_la_clase_de_error(sembrado):
    html = _cliente().get(_url(consulta="?ver=no-es")).content.decode()
    assert 'seg-aviso--error" role="alert"' in html


# --- declaraciones por verificar (encargo 32) ---
def _pendientes(html: str) -> str:
    return html.split('id="h-verificar">')[1].split("</section>")[0]


def test_por_verificar_lista_solo_lo_completado_sin_verificar(sembrado):
    from design.models import Line
    from seguimiento import cronograma as crono
    from seguimiento.models import AvanceElemento

    html = _cliente("fx-revisor").get(_url()).content.decode()
    bloque = _pendientes(html)
    for tramo in ("S02", "S03", "S05", "S06"):
        assert f">FX-L1-{tramo}</a>" in bloque, tramo
    assert "FX-L1-S01" not in bloque and "FX-L1-S04" not in bloque  # verificados
    assert "elemento=FX-L1-S02" in bloque and "#h-historia" in bloque
    assert "16-12-2026</span> · fx-modelador" in bloque
    a = AvanceElemento.objects.get(jej_id="FX-L1-S02")
    crono.anular_avance(a, User.objects.get(username="fx-coordinador"), "FIXTURE")
    assert "FX-L1-S02" not in _pendientes(_cliente("fx-revisor").get(_url()).content.decode())
    # un último evento «no completado» sale de la lista
    u = User.objects.get(username="fx-especialista")
    crono.declarar_avance(
        sembrado, u, Line.objects.get(project=sembrado, codigo="FX-L1"), "FX-L1-S03", False,
        dt.date(2026, 12, 20), hoy=dt.date(2026, 12, 31),
    )  # fmt: skip
    assert "FX-L1-S03" not in _pendientes(_cliente("fx-revisor").get(_url()).content.decode())
    otra = Line.objects.create(project=sembrado, codigo="FX-L2", dueno="PLATAFORMA")
    AvanceElemento.objects.create(
        line=otra, jej_id="FX-L2-AJENO", completado=True,
        fecha_declaracion=dt.date(2026, 12, 20), declarado_por=u,
    )  # fmt: skip
    assert "FX-L2-AJENO" not in _pendientes(_cliente("fx-revisor").get(_url()).content.decode())
    assert "FX-L2-AJENO" in _pendientes(
        _cliente("fx-revisor").get(_url(consulta="?linea=FX-L2")).content.decode()
    )
    Line.objects.create(project=sembrado, codigo="FX-L3", dueno="PLATAFORMA")
    html = _cliente("fx-revisor").get(_url(consulta="?linea=FX-L3")).content.decode()
    # sin lectura (línea sin versión) el panel también aparece
    assert "No hay declaraciones por verificar en FX-L3." in _pendientes(html)


def test_por_verificar_no_multiplica_las_consultas(sembrado):
    from design.models import Line
    from django.db import connection
    from django.test.utils import CaptureQueriesContext
    from seguimiento.models import AvanceElemento

    linea = Line.objects.get(project=sembrado, codigo="FX-L1")
    u = User.objects.get(username="fx-especialista")

    def consultas():
        cliente = _cliente("fx-revisor")
        with CaptureQueriesContext(connection) as q:
            assert cliente.get(_url()).status_code == 200
        return len(q.captured_queries)

    def declarar(tramos):
        AvanceElemento.objects.bulk_create(
            AvanceElemento(
                line=linea, jej_id=t, completado=True,
                fecha_declaracion=dt.date(2026, 12, 20), declarado_por=u,
            )
            for t in tramos
        )  # fmt: skip

    declarar(["FX-L1-S07"])
    uno = consultas()
    declarar([f"FX-L1-S{7 + n % 5:02d}" for n in range(50)])
    assert consultas() == uno


def test_por_verificar_dice_hasta_que_fecha(sembrado, monkeypatch):
    from seguimiento import servicios

    monkeypatch.setattr(servicios, "hoy_santiago", lambda: dt.date(2026, 12, 31))
    html = _cliente("fx-revisor").get(_url(consulta="?ver=2026-12-18")).content.decode()
    assert "Declarado hasta hoy, 31-12-2026" in _pendientes(html)


# --- E41b T6 (V-18): sin líneas no se pide elegir un tramo --------------------------------------------------


def test_sin_lineas_no_se_muestra_la_historia_del_elemento(sembrado):
    p, u = _proyecto_vacio()
    html = _cliente(u).get(_url(p.codigo)).content.decode()
    assert "Historia del elemento" not in html
    # control negativo: con línea y sin tramo elegido se mantiene la ayuda lateral
    html = _cliente().get(_url()).content.decode()
    assert "Historia del elemento" in html and "Elija un tramo" in html
