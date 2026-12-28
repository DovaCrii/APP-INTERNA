"""Vista piloto: detalle del levantamiento (T6, ADR 0035). Datos FIXTURE sembrados por `sembrar_topo_fx` (solo servicios)."""

from __future__ import annotations

import re

import pytest
from accounts.models import Membership, User
from core.models import AuditEvent
from django.core.management import call_command
from projects.models import Project
from topografia import servicios as svc
from topografia.management.commands import sembrar_topo_fx as sem
from topografia.models import Levantamiento, MarcoLevantamiento

from tests.ui.test_parciales import NO_USAR, TERMINOS, _contiene_prohibido, _texto_visible

PESTANAS = ("resumen", "georreferencia", "control", "derivados")


@pytest.fixture
def sembrado(db):
    call_command("sembrar_topo_fx", verbosity=0)
    return {
        "origen": Levantamiento.objects.get(nombre="Nube FX patio norte"),
        "destino": Levantamiento.objects.get(nombre="Ortomosaico FX acceso"),
    }


def _url(lev, **q):
    base = f"/proyectos/{lev.project.codigo}/topografia/{lev.pk}/"
    return base + ("?" + "&".join(f"{k}={v}" for k, v in q.items()) if q else "")


def _como(client, nombre):
    client.force_login(User.objects.get(username=nombre))
    return client


def _foto():
    return (
        MarcoLevantamiento.objects.count(),
        list(MarcoLevantamiento.objects.order_by("pk").values_list("marco_id", "estado")),
        AuditEvent.objects.count(),
        list(Levantamiento.objects.order_by("pk").values_list("archivado", "compartido_mandante")),
    )


# --- acceso (G7) ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("usuario", ["fx-topografo", "fx-revisor", "fx-coordinador"])
def test_200_para_topografo_revisor_y_coordinacion(client, sembrado, usuario):
    r = _como(client, usuario).get(_url(sembrado["origen"]))
    assert r.status_code == 200
    assert sembrado["origen"].nombre in r.content.decode()


def test_404_para_el_mandante_hasta_t13_y_la_pagina_no_revela_nada(client, sembrado):
    r = _como(client, "fx-mandante").get(_url(sembrado["origen"]))
    assert r.status_code == 404
    html = r.content.decode()
    assert "Página no encontrada." in html
    assert sembrado["origen"].nombre not in html and sembrado["origen"].sha256 not in html


def test_302_sin_sesion_y_404_sin_membresia_o_con_ids_ajenos(client, sembrado):
    assert client.get(_url(sembrado["origen"])).status_code == 302
    User.objects.create_user("ajeno", password="x")
    assert (
        _como(client, "ajeno").get(_url(sembrado["origen"])).status_code == 404
    )  # no revela proyectos
    _como(client, "fx-topografo")
    assert client.get("/proyectos/NO-EXISTE/topografia/1/").status_code == 404
    assert (
        client.get(
            _url(sembrado["origen"]).replace(f"/{sembrado['origen'].pk}/", "/99999/")
        ).status_code
        == 404
    )
    otro = Project.objects.create(codigo="FX-OTRO", nombre="Otro")
    Membership.objects.create(
        user=User.objects.get(username="fx-topografo"), project=otro, rol="TOPOGRAFO"
    )
    cruzado = f"/proyectos/{otro.codigo}/topografia/{sembrado['origen'].pk}/"
    assert client.get(cruzado).status_code == 404  # el levantamiento es de otro proyecto


def test_solo_lectura_los_metodos_que_escriben_no_estan_permitidos(client, sembrado):
    _como(client, "fx-coordinador")
    for metodo in (client.post, client.put, client.delete, client.patch):
        assert metodo(_url(sembrado["origen"])).status_code == 405


def test_regla_5_tres_get_no_cambian_estado_ni_marcos_ni_auditoria(client, sembrado):
    _como(client, "fx-coordinador")
    antes = _foto()
    for lev in sembrado.values():
        for p in PESTANAS:
            for _ in range(3):
                assert client.get(_url(lev, pestana=p)).status_code == 200
        client.get(_url(lev, derivados="FALLIDO"))
        client.get(_url(lev, derivados="basura"))
    assert _foto() == antes
    assert all(svc.verificar_integridad(lev) for lev in sembrado.values())


# --- D-U1 (b): la cabecera del archivo no se muestra -------------------------------------------------
def test_el_epsg_de_la_cabecera_no_aparece_en_ninguna_pestana(client, sembrado):
    _como(client, "fx-coordinador")
    destino = sembrado["destino"]
    assert destino.cabecera_archivo["crs_declarado"]["epsg"] == sem.EPSG_CABECERA_FX
    for p in PESTANAS:
        html = client.get(_url(destino, pestana=p)).content.decode()
        assert str(sem.EPSG_CABECERA_FX) not in html, p


def test_control_negativo_el_epsg_declarado_si_aparece_asi_el_detector_funciona(client, sembrado):
    html = _como(client, "fx-coordinador").get(_url(sembrado["destino"])).content.decode()
    assert str(sem.EPSG_FX) in html and str(sem.EPSG_CABECERA_FX) not in html
    assert "Cabecera registrada" in client.get(_url(sembrado["destino"])).content.decode()


# --- cajetín, SHA y estados ----------------------------------------------------------------------------
def test_sha_truncado_8_6_y_completo_en_el_dom(client, sembrado):
    sha = sembrado["origen"].sha256
    html = _como(client, "fx-topografo").get(_url(sembrado["origen"])).content.decode()
    assert f'aria-hidden="true">{sha[:8]}…{sha[-6:]}<' in html
    assert f'<span class="solo-lectores">{sha}</span>' in html
    assert f'data-copia="{sha}"' in html


def test_cajetin_franja_en_vinculado_y_fixture_y_estado_literal(client, sembrado):
    html = _como(client, "fx-topografo").get(_url(sembrado["origen"])).content.decode()
    assert html.count("no-verificado") >= 4
    for esperado in ("Georreferencia NO validada", "VINCULADO", "FIXTURE", "versión 3", "m"):
        assert esperado in html
    assert "<th" in html and 'lang="es-CL"' in html


def test_marco_del_destino_muestra_el_epsg_declarado_y_la_unidad(client, sembrado):
    texto = _texto_visible(
        _como(client, "fx-topografo").get(_url(sembrado["destino"])).content.decode()
    )
    assert f"EPSG declarado {sem.EPSG_FX}" in texto and "Unidad m" in texto
    assert "EPSG_DECLARADO" in texto


# T10-2: «Marco vigente» tras «Procedencia»; las dos celdas con estado van contiguas (a 360 px ocupan fila completa)
ETIQUETAS_CAJETIN = [
    "Tipo",
    "SHA-256",
    "Georreferencia",
    "Procedencia",
    "Marco vigente",
    "EPSG declarado",
    "Datum vertical",
    "Unidad",
    "Declaró",
    "Declarado el",
]


def test_el_cajetin_tiene_un_multiplo_de_5_celdas_para_la_rejilla_5x2(sembrado):
    from topografia import presentacion

    for lev in sembrado.values():
        celdas = presentacion.celdas_cajetin(lev, svc.vigente(lev))
        assert len(celdas) == 10 and len(celdas) % 5 == 0, len(celdas)  # rejilla 5×2
        assert [c["etiqueta"] for c in celdas] == ETIQUETAS_CAJETIN


def test_t10_2_control_negativo_el_orden_anterior_no_cumple_la_regla_de_pares(sembrado):
    """Con «Marco vigente» en 3.ª posición (orden previo) las celdas con estado quedan tras una celda suelta."""
    from topografia import presentacion

    lev = sembrado["origen"]
    celdas = presentacion.celdas_cajetin(lev, svc.vigente(lev))
    previo = [celdas[i] for i in (0, 1, 4, 2, 3, 5, 6, 7, 8, 9)]
    pos = [i for i, c in enumerate(previo) if c.get("estado")]
    assert pos[0] % 2 == 1  # la primera celda con estado cae en columna 2: deja un hueco a 360 px
    pos_nuevo = [i for i, c in enumerate(celdas) if c.get("estado")]
    assert pos_nuevo[0] % 2 == 0 and pos_nuevo[1] == pos_nuevo[0] + 1


def test_las_celdas_con_estado_llevan_la_clase_que_las_ensancha_en_pantalla_angosta(
    client, sembrado
):
    html = _como(client, "fx-topografo").get(_url(sembrado["origen"])).content.decode()
    assert html.count("celda--estado") == 2  # Georreferencia y Procedencia (FIXTURE)
    assert re.search(r'<div class="celda--estado no-verificado">\s*<dt>Georreferencia<', html)


def _dt_y_th_fila(html: str) -> list[str]:
    return [_texto_visible(m) for m in re.findall(r"<dt\b[^>]*>(.*?)</dt>", html, re.S)]


@pytest.mark.parametrize("pestana", PESTANAS)
def test_t9_4_sin_ficha_tecnica_y_sin_etiquetas_duplicadas_con_el_cajetin(
    client, sembrado, pestana
):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], pestana=pestana))
        .content.decode()
    )
    assert "<aside" not in html and "Ficha técnica" not in html
    dts = _dt_y_th_fila(html)
    for etiqueta in ("Tipo", "Marco vigente", "Declarado el", "Registrado", "Subido por"):
        assert dts.count(etiqueta) <= 1, (pestana, etiqueta)
    # línea .meta bajo el título (el seed registra el levantamiento con el usuario: `creado_por` = fx-coordinador)
    assert re.search(r'<p class="meta">Subido por fx-coordinador · \d\d-\d\d-\d{4}', html)
    assert dts.count("Declarado el") == 1 and "Registrado" not in dts


def test_t10_3_sin_usuario_creador_la_linea_meta_dice_sin_dato(client, sembrado):
    lev = sembrado["origen"]
    Levantamiento.objects.filter(pk=lev.pk).update(creado_por=None)
    html = _como(client, "fx-topografo").get(_url(lev)).content.decode()
    assert re.search(r'<p class="meta">Subido por sin dato · \d\d-\d\d-\d{4}', html)
    # control negativo: con usuario creador no aparece «sin dato» en esa línea (y la regex anterior no lo acepta)
    otro = sembrado["destino"]
    html_otro = _como(client, "fx-topografo").get(_url(otro)).content.decode()
    assert "Subido por sin dato" not in html_otro
    assert re.search(r'<p class="meta">Subido por fx-coordinador · ', html_otro)


def test_t9_4_control_negativo_el_detector_de_duplicados_funciona():
    assert (
        _dt_y_th_fila("<dl><dt>Tipo</dt><dd>a</dd><dt>Tipo</dt><dd>b</dd></dl>").count("Tipo") == 2
    )


@pytest.mark.parametrize("pestana", PESTANAS)
def test_t9_5_que_no_demuestra_es_un_rotulo_visible(client, sembrado, pestana):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], pestana=pestana))
        .content.decode()
    )
    assert re.search(r'<h2 id="h-qnd" class="rotulo">Qué no demuestra</h2>', html)
    assert not re.search(r'class="solo-lectores">Qué no demuestra<', html)


# --- derivados y filtro --------------------------------------------------------------------------------
def test_filtro_por_estado_anuncia_1_de_4(client, sembrado):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], derivados="FALLIDO"))
        .content.decode()
    )
    assert re.search(r'role="status">1 de 4<', html)
    assert "FIXTURE: falla sintética del job" in html and "Falló" in html
    assert html.count("<tbody>") == 1 and len(re.findall(r"<tr>", html.split("<tbody>")[1])) == 1


def test_valor_invalido_muestra_todo_y_un_aviso(client, sembrado):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], derivados="BASURA"))
        .content.decode()
    )
    assert re.search(r'role="status">4 de 4<', html)
    assert "Filtro no reconocido: se muestran todos los derivados." in html
    sin = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], pestana="derivados"))
        .content.decode()
    )
    assert "Filtro no reconocido" not in sin and re.search(r'role="status">4 de 4<', sin)


def test_derivados_en_los_cuatro_estados_con_palabra(client, sembrado):
    texto = _texto_visible(
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], pestana="derivados"))
        .content.decode()
    )
    for palabra in ("Pendiente", "En curso", "Terminado", "Falló"):
        assert palabra in texto


# --- control -------------------------------------------------------------------------------------------
def test_control_muestra_cuatro_puntos_en_es_cl_y_copia_tecnica_exacta(client, sembrado):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], pestana="control"))
        .content.decode()
    )
    assert re.search(r'class="conteo">4 de 4<', html)
    v = svc.vigente(sembrado["origen"]).vinculo.datos
    e = next(p["destino_m"][0] for p in v["puntos"] if p["id"] == "FX-P1")
    assert (
        "1099,128" in html and "1.099,128" not in html
    )  # D-NUM: E/N/EL sin miles, coma y 3 decimales
    assert (
        "1099.128494934" in html and e == 1099.128494934
    )  # copia técnica: punto, sin miles, exacta
    assert "Este control no afirma cumplimiento de ninguna norma." in html
    assert "RMS de ajuste" in html and "Comprobación independiente" in html


def test_control_sin_puntos_muestra_el_estado_vacio(client, sembrado):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["destino"], pestana="control"))
        .content.decode()
    )
    assert "Sin puntos de control" in html and 'data-copia-nombre="puntos de control"' not in html


def _resultados_por_uso(html: str) -> dict[str, list[str]]:
    """Celda «Resultado» (última) de cada fila de la tabla del vínculo, por la columna «Uso» (segunda)."""
    salida: dict[str, list[str]] = {}
    for fila in re.findall(r"<tr>(.*?)</tr>", html.split("<tbody>")[1], re.S):
        celdas = re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", fila, re.S)
        salida.setdefault(_texto_visible(celdas[1]), []).append(_texto_visible(celdas[-1]))
    return salida


def test_t9_7_ajuste_dice_no_aplica_y_comprobacion_lleva_ficha_de_estado(client, sembrado):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], pestana="control"))
        .content.decode()
    )
    por_uso = _resultados_por_uso(html)
    assert set(por_uso) == {"Ajuste", "Comprobación"}
    assert por_uso["Ajuste"] and all(r == "No aplica" for r in por_uso["Ajuste"])
    assert all("sin dato" not in r for rs in por_uso.values() for r in rs)
    assert all("Dentro de la tolerancia" in r and "Correcto" in r for r in por_uso["Comprobación"])
    # la ficha lleva ícono (aria-hidden) y palabra, no solo color
    assert 'data-nivel="correcto"' in html


def test_t9_7_con_la_tolerancia_superada_aparece_la_ficha_error(sembrado):
    from django.template.loader import render_to_string
    from topografia import presentacion

    marco = svc.vigente(sembrado["origen"])
    datos = marco.vinculo.datos
    res = {r["id"]: r for r in datos["residuos"]}
    estrecha = {  # FIXTURE de prueba: tolerancia 0 para forzar «fuera»
        "residuo_2d_mm": {"valor": 0.0, "fuente": "FIXTURE: prueba"},
        "residuo_h_mm": {"valor": 0.0, "fuente": "FIXTURE: prueba"},
    }
    puntos = presentacion.puntos_control(marco)
    puntos["filas"] = [
        presentacion._fila_punto(p, res.get(p["id"]), estrecha) for p in datos["puntos"]
    ]
    html = render_to_string("topografia/_control.html", {"puntos": puntos, "sin_norma": ""})
    comp = _resultados_por_uso(html)["Comprobación"]
    assert comp and all("Fuera de la tolerancia" in r and "Error" in r for r in comp)
    assert 'data-nivel="error"' in html and "Dentro de la tolerancia" not in html


def test_t9_10_magnitudes_de_control_en_lista_de_datos_sin_textos_mal_formados(client, sembrado):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], pestana="control"))
        .content.decode()
    )
    assert re.search(r"\(\d+ puntos?\b", html) is None  # sin paréntesis de conteo pegados al texto
    assert not re.search(r"\(1 puntos\)", html)
    assert not re.search(r"fuente: [^)]*: ", html)
    assert "fuente:" not in html
    assert html.count('class="lista-datos lista-datos--fuente"') == 1
    texto = _texto_visible(html)
    for dt in ("RMS de ajuste 2D", "RMS de ajuste H", "Tolerancia 2D", "Tolerancia vertical"):
        assert re.search(
            rf"<dt>{dt}</dt><dd class=\"num\">[\d.,]+ mm</dd><dd class=\"muted\">\S", html
        ), dt
    assert re.search(r"\d+ puntos? de ajuste", texto) and re.search(
        r"\d+ puntos? de comprobación", texto
    )


def test_t9_10_plural_correcto_con_un_solo_punto():
    from django.template import Context, Template

    plantilla = Template("{% load gestion %}{{ n }} punto{{ n|pluralize }} de ajuste")
    assert plantilla.render(Context({"n": 1})) == "1 punto de ajuste"
    assert plantilla.render(Context({"n": 4})) == "4 puntos de ajuste"
    assert plantilla.render(Context({"n": 1})) != "1 puntos de ajuste"  # control negativo


def _tramos_de_texto(html: str) -> list[tuple[str, bool]]:
    """(texto, dentro_de_mono) de cada nodo de texto del cuerpo, según la pila de clases de los ancestros."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        VACIAS = {"br", "img", "meta", "link", "input", "hr", "use", "path"}

        def __init__(self):
            super().__init__()
            self.pila: list[bool] = []
            self.salida: list[tuple[str, bool]] = []
            self.omitir = 0

        def handle_starttag(self, tag, attrs):
            if tag in self.VACIAS:
                return
            clases = (dict(attrs).get("class") or "").split()
            self.pila.append("mono" in clases)
            if tag in ("script", "style"):
                self.omitir += 1

        def handle_endtag(self, tag):
            if tag in self.VACIAS or not self.pila:
                return
            self.pila.pop()
            if tag in ("script", "style"):
                self.omitir -= 1

        def handle_data(self, data):
            if data.strip() and not self.omitir:
                self.salida.append((data, any(self.pila)))

    p = P()
    p.feed(html)
    return p.salida


def _enums_fuera_de_mono(html: str) -> list[str]:
    from jej_kernel import georref_estado
    from topografia.models import DerivadoTopo

    enums = set(georref_estado.ESTADOS) | {"ASISTENTE_WEB", "API", "IMPORTACION"}
    enums |= {e for e, _ in DerivadoTopo.ESTADOS}
    ids = re.compile(r"\b(?:VINC|MARCO)-[\w-]+|\bU-\d+")
    malos = []
    for texto, mono in _tramos_de_texto(html):
        if mono:
            continue
        malos += [t for t in re.findall(r"\b[A-Z][A-Z0-9_]{2,}\b", texto) if t in enums]
        malos += ids.findall(texto)
    return malos


@pytest.mark.parametrize("pestana", PESTANAS)
def test_t9_13_ningun_enum_ni_identificador_tecnico_fuera_de_monoespaciada(
    client, sembrado, pestana
):
    for lev in sembrado.values():
        html = _como(client, "fx-topografo").get(_url(lev, pestana=pestana)).content.decode()
        assert _enums_fuera_de_mono(html) == [], (pestana, lev.nombre)


def test_t9_13_canal_legible_con_el_enum_en_mono_y_ids_en_mono_sin_corte(client, sembrado):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], pestana="georreferencia"))
        .content.decode()
    )
    assert "asistente web " in html
    assert '<span class="mono muted sin-corte">ASISTENTE_WEB</span>' in html
    assert re.search(r'<span class="mono sin-corte">VINC-[^<]+</span>', html)
    assert re.search(r'<span class="mono sin-corte">U-\d+</span>', html)
    assert 'class="detalle mono"' in html  # el enum del estado de georreferencia en el cajetín


def test_t9_13_control_negativo_el_detector_ve_un_enum_o_un_id_sueltos():
    assert _enums_fuera_de_mono("<dd>ASISTENTE_WEB</dd>") == ["ASISTENTE_WEB"]
    assert _enums_fuera_de_mono("<dd>Vínculo VINC-2-V3 por U-0003</dd>") == ["VINC-2-V3", "U-0003"]
    assert _enums_fuera_de_mono('<dd><span class="mono">ASISTENTE_WEB VINC-2-V3</span></dd>') == []


def test_t9_13_plurales_de_conteos_sin_un_puntos_ni_un_derivados():
    from topografia.vistas import _cuenta

    assert (
        _cuenta(1, "punto", "puntos") == "1 punto" and _cuenta(4, "punto", "puntos") == "4 puntos"
    )


# --- encargo 27: cifras del control ---------------------------------------------------------------------
TARJETAS = [
    "Resultado",
    "Comprobación independiente, máx. 2D",
    "Comprobación independiente, máx. vertical",
    "RMS de ajuste 2D",
    "RMS de ajuste H",
    "Tolerancia 2D",
    "Tolerancia vertical",
]


def _cifras(html: str) -> str:
    return re.search(r'<div class="cifras">(.*?)</dl>\s*</div>', html, re.S).group(1)


def _control_con(sembrado, *, tolerancia=None, filas_solo_ajuste=False, maximos=None) -> str:
    """Renderiza `_control.html` sobre el marco sembrado alterando solo lo que la prueba necesita (FIXTURE)."""
    from django.template.loader import render_to_string
    from topografia import presentacion

    marco = svc.vigente(sembrado["origen"])
    datos = marco.vinculo.datos
    res = {r["id"]: r for r in datos["residuos"]}
    tol = datos["tolerancias"]
    if tolerancia is not None:
        tol = {
            k: {"valor": tolerancia, "fuente": "FIXTURE: prueba"}
            for k in ("residuo_2d_mm", "residuo_h_mm")
        }
    puntos = presentacion.puntos_control(marco)
    puntos["filas"] = [presentacion._fila_punto(p, res.get(p["id"]), tol) for p in datos["puntos"]]
    puntos["tolerancias"] = tol
    if filas_solo_ajuste:
        puntos["filas"] = [f for f in puntos["filas"] if f["uso"] == "Ajuste"]
    if maximos is not None:
        puntos["maximos"] = maximos
    return render_to_string("topografia/_control.html", {"puntos": puntos, "sin_norma": ""})


def test_e27_siete_tarjetas_antes_de_la_tabla_en_orden(client, sembrado):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["origen"], pestana="control"))
        .content.decode()
    )
    assert _dt_y_th_fila(_cifras(html)) == TARJETAS
    assert html.index('class="cifras"') < html.index("<table")
    assert "2D y vertical, según la tolerancia declarada" in html
    resultado = _cifras(html).split("</div>")[0]
    assert 'data-nivel="correcto"' in resultado and "Dentro de la tolerancia" in resultado
    assert re.search(r'<span class="detalle">(\d+) de \1</span>', resultado)


def test_e27_control_negativo_tolerancia_cero_da_fuera(sembrado):
    resultado = _cifras(_control_con(sembrado, tolerancia=0.0)).split("</div>")[0]
    assert 'data-nivel="error"' in resultado and "Fuera de la tolerancia" in resultado
    assert re.search(r'<span class="detalle">1 de 1</span>', resultado)


def test_e27_control_negativo_solo_puntos_de_ajuste_da_sin_dato(sembrado):
    resultado = _cifras(_control_con(sembrado, filas_solo_ajuste=True)).split("</div>")[0]
    assert 'data-nivel="sin-dato"' in resultado
    assert "tolerancia</span>" not in resultado


def test_e27_control_negativo_un_maximo_nulo_no_lleva_unidad(sembrado):
    cifras = _cifras(
        _control_con(sembrado, maximos={"comprobacion_2d_mm": None, "comprobacion_h_mm": None})
    )
    assert cifras.count('<dd class="num"><span class="sin-dato">sin dato</span></dd>') == 2
    assert "sin dato mm" not in _texto_visible(cifras)


def test_e27_resumen_comprobacion_solo_usa_los_niveles_calculados():
    from topografia.presentacion import resumen_comprobacion

    def filas(*niveles):
        return [{"resultado": {"nivel": n, "texto": "x"}} for n in niveles]

    assert resumen_comprobacion(filas("", ""))["nivel"] == "sin-dato"
    assert resumen_comprobacion([])["nivel"] == "sin-dato"
    mixto = resumen_comprobacion(filas("", "correcto", "error", "error"))
    assert (mixto["nivel"], mixto["detalle"]) == ("error", "2 de 3")
    ok = resumen_comprobacion(filas("", "correcto", "correcto"))
    assert (ok["nivel"], ok["detalle"]) == ("correcto", "2 de 2")


# --- encargo 27: «sin dato» neutro ----------------------------------------------------------------------
def test_e27_las_etapas_sin_dato_usan_el_nivel_neutro_y_no_informacion(client, sembrado):
    html = _como(client, "fx-topografo").get(_url(sembrado["destino"])).content.decode()
    tabla = html.split("<tbody>")[1].split("</tbody>")[0]
    filas = {
        _texto_visible(re.search(r"<th[^>]*>(.*?)</th>", f, re.S).group(1)): f
        for f in re.findall(r"<tr>(.*?)</tr>", tabla, re.S)
    }
    for etapa in ("Control", "Derivados"):  # el destino no tiene puntos ni derivados
        assert 'data-nivel="sin-dato"' in filas[etapa], etapa
        assert _texto_visible(filas[etapa]).count("sin dato") == 1
        assert "Información" not in _texto_visible(filas[etapa])
    assert (
        'data-nivel="correcto"' in filas["Cabecera leída"]
    )  # control negativo: con dato no es neutro


def test_e27_georreferencia_marca_los_sin_dato_con_su_clase(client, sembrado):
    html = (
        _como(client, "fx-topografo")
        .get(_url(sembrado["destino"], pestana="georreferencia"))
        .content.decode()
    )
    assert '<span class="sin-dato">sin dato</span>' in html
    assert not re.search(r"<dd>sin dato</dd>", html)


# --- estructura, glosario y reglas de estilo -----------------------------------------------------------
def test_pestanas_implementadas_solo_y_una_activa(client, sembrado):
    for p in PESTANAS:
        html = (
            _como(client, "fx-topografo").get(_url(sembrado["origen"], pestana=p)).content.decode()
        )
        assert html.count('aria-current="page"') == 3  # miga, pestaña y barra lateral
        assert re.search(rf'href="[^"]*pestana={p}" aria-current="page"', html)
    assert "Procesamiento" not in html and "Publicar" not in html


def test_abrir_en_el_visor_deshabilitado_con_el_motivo_visible(client, sembrado):
    html = _como(client, "fx-topografo").get(_url(sembrado["origen"])).content.decode()
    assert re.search(
        r'aria-disabled="true" aria-describedby="motivo-visor">Abrir en el visor<', html
    )
    assert 'id="motivo-visor"' in html and "Sin derivados para el visor: procese el MDT." in html


# filas de la barra lateral: su texto son datos (nombre, código y tipo), no etiquetas (corrección S2-a)
_FILAS_BARRA = re.compile(r'<ul class="barra-lateral__filas"[^>]*>.*?</ul>', re.S)
_ROTULOS_BARRA = (
    "Navegación",
    "Proyecto",
    "Su rol",
    "Modo lectura",
    "Levantamientos",
    "Archivado",
    "Secciones del proyecto",
    "Ver todos",
)


def _filas_esperadas(sembrado) -> list[str]:
    return sorted(
        [
            f"Nube FX patio norte LEV-{sembrado['origen'].pk} COPC",
            f"Ortomosaico FX acceso LEV-{sembrado['destino'].pk} GeoTIFF",
        ]
    )


def _revisar_glosario(html: str, sembrado) -> list[str]:
    """Lista de problemas de la página frente al glosario; vacía si cumple."""
    problemas = []
    listas = _FILAS_BARRA.findall(html)
    filas = sorted(
        _texto_visible(m)
        for lista in listas
        for m in re.findall(r"<a\b[^>]*>(.*?)</a>", lista, re.S)
    )
    if not listas or filas != _filas_esperadas(sembrado):
        problemas.append(f"filas de la barra: {filas}")
    sin_filas = _FILAS_BARRA.sub("", html)
    # el código del proyecto enlazado solo se acepta dentro de las migas y solo si es el exacto
    codigo = re.escape(sembrado["origen"].project.codigo)
    sin_filas = re.sub(
        r'<nav class="migas".*?</nav>',
        lambda m: re.sub(rf"<a\b[^>]*>{codigo}</a>", "", m[0]),
        sin_filas,
        flags=re.S,
    )
    etiquetas = set()
    for tag in (
        "h1",
        "h2",
        "th",
        "dt",
        "button",
        "a",
    ):  # filas de datos (th scope=row) quedan fuera
        for m in re.finditer(rf"<{tag}\b[^>]*>(.*?)</{tag}>", sin_filas, re.S):
            texto = _texto_visible(m.group(1))
            if tag == "h1" or not texto or (tag == "th" and 'scope="row"' in m.group(0)):
                continue
            etiquetas.add(texto)
    dinamicas = re.compile(
        r"^(Ir a (Resumen|Georreferencia|Control|Derivados)|(Tema|Densidad): .+|Copiar .+)$"
    )
    fuera = sorted(e for e in etiquetas if e not in TERMINOS and not dinamicas.match(e))
    if fuera:
        problemas.append(f"fuera del glosario: {fuera}")
    prohibidos = _contiene_prohibido(_texto_visible(html))  # sobre la página completa
    if prohibidos:
        problemas.append(f"no usar: {prohibidos}")
    return problemas


def _pagina_glosario(client, sembrado, pestana="resumen") -> str:
    r = _como(client, "fx-topografo").get(_url(sembrado["origen"], pestana=pestana))
    return r.content.decode()


@pytest.mark.parametrize("pestana", PESTANAS)
def test_etiquetas_en_el_glosario_y_sin_terminos_no_usar(client, sembrado, pestana):
    assert _revisar_glosario(_pagina_glosario(client, sembrado, pestana), sembrado) == []
    assert [r for r in _ROTULOS_BARRA if r not in TERMINOS] == []


@pytest.mark.parametrize(
    ("marca", "inyeccion", "problema"),
    [
        (
            '<div class="barra-lateral__lista">',
            '<ul class="barra-lateral__enlaces"><li><a href="#">Estado secreto</a></li></ul>',
            "fuera del glosario",
        ),
        (
            '<ul class="barra-lateral__filas" aria-labelledby="menu-grupo-no-validada">',
            '<li><a href="#">Estado secreto</a></li>',
            "filas de la barra",
        ),
        (
            '<ul class="barra-lateral__filas" aria-labelledby="menu-grupo-no-validada">',
            "<li>Warning</li>",
            "no usar",
        ),
    ],
)
def test_control_negativo_el_glosario_de_la_barra(client, sembrado, marca, inyeccion, problema):
    html = _pagina_glosario(client, sembrado)
    assert html.count(marca) == 1
    salida = _revisar_glosario(html.replace(marca, marca + inyeccion), sembrado)
    assert any(p.startswith(problema) for p in salida), salida


@pytest.mark.parametrize(
    ("marca", "inyeccion"),
    [
        ('<nav class="migas" aria-label="Migas de pan">', '<a href="#">FX-OTRO</a>'),
        ('<main id="contenido"', None),  # el mismo código fuera de las migas también se detecta
    ],
)
def test_control_negativo_el_codigo_solo_se_acepta_en_las_migas(client, sembrado, marca, inyeccion):
    html = _pagina_glosario(client, sembrado)
    assert html.count(marca) == 1
    if inyeccion:
        html = html.replace(marca, marca + inyeccion)
    else:
        codigo = sembrado["origen"].project.codigo
        html = html.replace(marca, f'<a href="#">{codigo}</a>{marca}')
    salida = _revisar_glosario(html, sembrado)
    assert any(p.startswith("fuera del glosario") for p in salida), salida


def test_sin_title_ni_urls_remotas_ni_cdn(client, sembrado):
    for p in PESTANAS:
        html = (
            _como(client, "fx-topografo").get(_url(sembrado["origen"], pestana=p)).content.decode()
        )
        assert not re.search(r"<[^>]*\stitle\s*=", html)
        assert "http://" not in html and "https://" not in html
        assert "/static/ui/tokens.css" in html and "/static/ui/gestion.css" in html
        assert "style=" not in html  # sin estilos en línea: todo sale de gestion.css


def test_la_lista_no_usar_se_cargo():
    assert {"Info", "Warning", "Demo"} <= set(NO_USAR)


# --- encargo 28 (C4): una fecha ausente lleva el tono neutro, igual que los demás «sin dato» ------------
def _partes_de_quien(datos: dict) -> dict:
    from types import SimpleNamespace

    from topografia import vistas

    return dict(vistas._datos_georref(SimpleNamespace(datos=datos, vinculo=None)))


@pytest.mark.django_db
@pytest.mark.parametrize("fecha", [None, "2026-01-02T03:04:00Z"])
def test_fecha_de_declaracion_y_validacion_ausente_se_marca_sin_dato(fecha):
    partes = _partes_de_quien(
        {
            "declaracion": {"persona": "U-999999", "fecha": fecha},
            "validacion": {"validador": "U-999999", "fecha": fecha},
        }
    )
    for etiqueta in ("Declaró", "Validó"):
        clases = [c for _, c in partes[etiqueta]]
        texto = "".join(t for t, _ in partes[etiqueta])
        if fecha is None:
            assert texto == "U-999999 · sin dato" and partes[etiqueta][-1] == (
                "sin dato",
                "sin-dato",
            )
        else:  # control negativo: con fecha no aparece la clase
            assert "sin-dato" not in clases and texto.startswith("U-999999 · 0")


# --- encargo 28 (P1): plural del historial del marco -----------------------------------------------------
@pytest.mark.parametrize(("total", "texto"), [(1, "1 versión"), (3, "3 versiones")])
def test_el_conteo_del_historial_concuerda(total, texto):
    from django.template.loader import render_to_string

    historial = [{"version": n} for n in range(1, total + 1)]
    html = render_to_string("topografia/_georreferencia.html", {"historial": historial})
    assert f'<span class="conteo">{texto}</span>' in html
    assert "versiónes" not in html
