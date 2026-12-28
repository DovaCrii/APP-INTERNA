"""Parciales de estado y cajetín, glosario y textos compartidos (T4, ADR 0035). Valores sintéticos (FIXTURE)."""

from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from core import estados
from core.formato import fecha_hora_cl, truncar_medio
from django.template import Context, Template
from django.template.loader import render_to_string
from jej_kernel import georref_estado
from topografia import presentacion, textos

RAIZ = Path(__file__).resolve().parents[3]
GLOSARIO = (RAIZ / "docs" / "ux" / "GLOSARIO_UI.md").read_text(encoding="utf-8")


def _filas_glosario() -> list[list[str]]:
    filas = []
    for linea in GLOSARIO.splitlines():
        if linea.startswith("|") and not re.match(r"^\|[-\s|]+\|?$", linea):
            filas.append([c.strip() for c in linea.strip().strip("|").split("|")])
    return filas


TERMINOS = {f[0] for f in _filas_glosario() if f[0] != "Término"}
NO_USAR = sorted(
    {
        p.strip()
        for f in _filas_glosario()
        if len(f) == 3 and f[0] != "Término" and f[1] != "Qué hace"
        for p in re.sub(r"\([^)]*\)", "", f[2]).split(",")
        if p.strip()
    }
)
SHA_FX = "3f9a1c0e" + "0" * 50 + "e02b11"  # FIXTURE: 64 hex sintéticos


def _estado(**kw) -> str:
    plantilla = Template(
        "{% load gestion %}{% estado nivel texto=texto detalle=detalle no_verificado=nv %}"
    )
    ctx = {"texto": "", "detalle": "", "nv": None, **kw}
    return plantilla.render(Context(ctx))


def _texto_visible(html: str) -> str:
    sin_comentarios = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", sin_comentarios)).strip()


def _contiene_prohibido(texto: str) -> list[str]:
    """Términos «No usar» como palabra completa (sin distinguir mayúsculas); el guion largo, literal."""
    malos = []
    for t in NO_USAR:
        if t == "—":
            if "—" in texto:
                malos.append(t)
        elif re.search(rf"(?<![\wÁÉÍÓÚáéíóúñÑ]){re.escape(t)}(?![\wÁÉÍÓÚáéíóúñÑ])", texto, re.I):
            malos.append(t)
    return malos


# --- estados: ícono + palabra del glosario -----------------------------------------------------------
@pytest.mark.parametrize("nivel", estados.NIVELES)
def test_cada_estado_tiene_icono_aria_hidden_y_palabra_del_glosario(nivel):
    html = _estado(nivel=nivel)
    assert estados.PALABRAS[nivel] in TERMINOS
    assert re.search(r'<svg class="ico" aria-hidden="true" focusable="false">', html)
    assert f"#{estados.ICONOS[nivel]}" in html
    assert re.search(rf'<span class="palabra">{estados.PALABRAS[nivel]}</span>', html)


def test_nivel_desconocido_es_error():
    with pytest.raises(ValueError):
        estados.contexto_estado("exito")


def test_fixture_siempre_lleva_franja_aunque_se_diga_lo_contrario():
    assert "no-verificado" in _estado(nivel="fixture", nv=False)
    assert "no-verificado" in _estado(nivel="fixture")


def test_estados_no_verificados_dependen_del_flag_y_control_negativo():
    assert "no-verificado" in _estado(nivel="advertencia", nv=True)
    assert "no-verificado" not in _estado(nivel="advertencia")
    assert "no-verificado" not in _estado(nivel="correcto", nv=False)


# --- mapeo de la georreferencia ---------------------------------------------------------------------
@pytest.mark.parametrize("estado", [e for e in georref_estado.ESTADOS if e != "EPSG_VALIDADO"])
def test_los_cinco_estados_no_validados_llevan_franja_advertencia_y_la_frase_del_kernel(estado):
    a = presentacion.estado_georref(estado)
    assert (a["nivel"], a["no_verificado"], a["texto"]) == (
        "advertencia",
        True,
        georref_estado.FRASE_NO_VALIDADA,
    )
    html = _estado(
        **{
            "nivel": a["nivel"],
            "texto": a["texto"],
            "detalle": a["detalle"],
            "nv": a["no_verificado"],
        }
    )
    assert "no-verificado" in html and estado in html and "Advertencia" in html


def test_epsg_validado_es_correcto_y_no_lleva_franja():
    a = presentacion.estado_georref("EPSG_VALIDADO")
    assert (a["nivel"], a["no_verificado"]) == ("correcto", False)
    html = _estado(
        **{
            "nivel": a["nivel"],
            "texto": a["texto"],
            "detalle": a["detalle"],
            "nv": a["no_verificado"],
        }
    )
    assert "no-verificado" not in html and "Correcto" in html and "NO validada" not in html


def test_sin_marco_es_sin_dato_sin_franja():
    a = presentacion.estado_georref(None)
    assert a["texto"] == "sin dato" and a["no_verificado"] is False
    assert a["nivel"] == "sin-dato"


def test_el_estado_sin_dato_dice_sin_dato_una_sola_vez_y_no_dice_informacion():
    html = _estado(nivel="sin-dato", texto="sin dato", nv=True)
    assert _texto_visible(html) == "sin dato"
    assert "Información" not in html and "no-verificado" not in html
    # control negativo: un texto distinto de la palabra sí se muestra
    assert _texto_visible(_estado(nivel="sin-dato", texto="otra cosa")) == "sin dato otra cosa"


def test_control_negativo_vinculado_conserva_advertencia_y_franja():
    a = presentacion.estado_georref("VINCULADO")
    assert (a["nivel"], a["no_verificado"]) == ("advertencia", True)
    html = _estado(nivel=a["nivel"], texto=a["texto"], nv=a["no_verificado"])
    assert "no-verificado" in html and "Advertencia" in html


def test_estado_del_derivado_fallido_muestra_el_detalle():
    d = SimpleNamespace(estado="FALLIDO", detalle="Sin memoria FIXTURE")
    a = presentacion.estado_derivado(d)
    html = _estado(
        **{
            "nivel": a["nivel"],
            "texto": a["texto"],
            "detalle": a["detalle"],
            "nv": a["no_verificado"],
        }
    )
    assert (a["nivel"], "Sin memoria FIXTURE" in html) == ("error", True)
    ok = presentacion.estado_derivado(SimpleNamespace(estado="TERMINADO", detalle="no se muestra"))
    assert (ok["nivel"], ok["detalle"]) == ("correcto", "")
    assert [presentacion.ESTADO_DERIVADO[e][0] for e in ("PENDIENTE", "EN_CURSO")] == [
        "informacion"
    ] * 2


# --- glosario y textos -------------------------------------------------------------------------------
def test_las_etiquetas_de_gestion_figuran_en_el_glosario():
    etiquetas = {
        *presentacion.ETIQUETA_GEORREF.values(),
        *(p for _, p in presentacion.ESTADO_DERIVADO.values()),
        georref_estado.FRASE_NO_VALIDADA,
        *estados.PALABRAS.values(),
        *(c["etiqueta"] for c in presentacion.celdas_cajetin(_lev(), _marco())),
        "Resumen", "Control", "Derivados", "Ficha técnica", "Puntos de control",
        "Historial del marco", "Qué no demuestra", "Abrir en el visor", "Copiar",
    }  # fmt: skip
    faltan = sorted(e for e in etiquetas if e not in TERMINOS)
    assert faltan == []


def test_t9_9_cada_etiqueta_de_georreferencia_es_el_termino_del_glosario_de_su_estado():
    por_estado = {
        f[1].split("`")[1]: f[0]
        for f in _filas_glosario()
        if len(f) == 3
        and f[1].startswith("`")
        and f[1].split("`")[1] in presentacion.ETIQUETA_GEORREF
    }
    assert set(por_estado) == set(presentacion.ETIQUETA_GEORREF)
    assert presentacion.ETIQUETA_GEORREF["EPSG_VALIDADO"] == "Georreferencia validada"
    for estado, termino in por_estado.items():
        assert presentacion.ETIQUETA_GEORREF[estado] == termino, estado


def test_t9_9_control_negativo_epsg_validado_no_es_el_termino():
    assert "EPSG validado" not in TERMINOS


def test_control_negativo_una_etiqueta_inventada_no_figura():
    assert "Estado secreto" not in TERMINOS


def test_ninguna_etiqueta_ni_parcial_usa_terminos_no_usar():
    etiquetas = [
        *presentacion.ETIQUETA_GEORREF.values(),
        *presentacion.ETIQUETA_TIPO.values(),
        *presentacion.ETIQUETA_DERIVADO.values(),
        *(p for _, p in presentacion.ESTADO_DERIVADO.values()),
        *presentacion.ETIQUETA_USO.values(),
        presentacion.MOTIVO_SIN_VISOR,
        presentacion.AVISO_FILTRO_INVALIDO,
        presentacion.TODOS,
        *estados.PALABRAS.values(),
        *(c["etiqueta"] for c in presentacion.celdas_cajetin(_lev(), _marco())),
    ]
    assert [e for e in etiquetas if _contiene_prohibido(e)] == []
    html = render_to_string(
        "core/_vacio.html", {"titulo": "Sin derivados", "motivo": "Solicite uno."}
    )
    html += render_to_string(
        "core/_error.html", {"titulo": "Sin acceso", "detalle": "No tiene permiso."}
    )
    assert _contiene_prohibido(_texto_visible(html)) == []


@pytest.mark.parametrize("inyeccion", ["Info", "Warning", "N/A", "vacío", "Demo", "OK", "Alerta"])
def test_control_negativo_un_termino_no_usar_se_detecta(inyeccion):
    assert inyeccion in _contiene_prohibido(f"Estado: {inyeccion}")
    assert _contiene_prohibido("Información correcta") == []


def test_la_presentacion_no_duplica_cadenas_de_textos_py():
    en_textos = {v for k, v in vars(textos).items() if isinstance(v, str) and not k.startswith("_")}
    en_textos |= {
        s for v in vars(textos).values() if isinstance(v, tuple) for s in v if isinstance(s, str)
    }
    propias = {
        v
        for k, v in vars(presentacion).items()
        if isinstance(v, str) and not k.startswith("_") and len(v) > 12
    }
    assert propias & en_textos == set()
    assert textos.QUE_NO_DEMUESTRA[0].startswith(georref_estado.FRASE_NO_VALIDADA)


# --- cajetín y parciales -----------------------------------------------------------------------------
def _lev(fixture=True):
    return SimpleNamespace(tipo="COPC", sha256=SHA_FX, es_fixture=fixture)


def _marco(estado="EPSG_DECLARADO", **datos):
    base = {
        "crs_horizontal": {"epsg": None},
        "crs_vertical": {"descripcion": "PENDIENTE", "epsg": None},
        "unidades_lineales": {"valor": "PENDIENTE"},
        "declaracion": None,
    }
    base.update(datos)
    return SimpleNamespace(datos=base, estado=estado, version=3, marco_id="MARCO-12-V3")


def _cajetin(lev, marco) -> str:
    return render_to_string(
        "core/_cajetin.html", {"celdas": presentacion.celdas_cajetin(lev, marco)}
    )


def test_cajetin_muestra_sha_truncado_y_completo_en_el_documento():
    html = _cajetin(_lev(), _marco())
    assert truncar_medio(SHA_FX) == "3f9a1c0e…e02b11" and SHA_FX in html
    assert 'aria-hidden="true">3f9a1c0e…e02b11<' in html
    assert 'data-copia="' + SHA_FX + '"' in html


def test_cajetin_sin_dato_literal_cuando_el_marco_no_trae_el_valor():
    html = _texto_visible(_cajetin(_lev(), _marco()))
    for etiqueta in ("EPSG declarado", "Datum vertical", "Unidad", "Declaró", "Declarado el"):
        assert re.search(rf"{etiqueta} sin dato", html), etiqueta
    assert "nan" not in html.lower().split()
    assert '<span class="sin-dato">sin dato</span>' in _cajetin(_lev(), _marco())


def test_cajetin_franja_en_georreferencia_no_validada_y_en_fixture_solo():
    html = _cajetin(_lev(fixture=True), _marco("EPSG_DECLARADO"))
    assert html.count("no-verificado") == 4  # dos celdas y sus dos estados
    validada = _cajetin(_lev(fixture=False), _marco("EPSG_VALIDADO"))
    assert "no-verificado" not in validada  # control negativo: validado y sin FIXTURE
    assert "sin marca FIXTURE" in validada


def test_cajetin_declaracion_y_unidad_salen_del_marco():
    marco = _marco(
        crs_horizontal={"epsg": 987654},  # FIXTURE: código sintético
        crs_vertical={"descripcion": "FIXTURE: datum vertical sintético", "epsg": None},
        unidades_lineales={"valor": "m"},
        declaracion={"persona": None, "fecha": "2026-12-12T13:41:00Z"},
    )
    html = _texto_visible(_cajetin(_lev(), marco))
    assert "EPSG declarado 987654" in html and "Unidad m" in html
    assert "Declarado el 12-12-2026 10:41" in html  # 13:41Z -> hora de Chile en verano (UTC-3)


def test_vacio_y_error_son_parciales_simples():
    v = render_to_string(
        "core/_vacio.html", {"titulo": "Sin puntos de control", "motivo": "No hay puntos."}
    )
    assert 'class="vacio"' in v and "Sin puntos de control" in v
    e = render_to_string(
        "core/_error.html", {"titulo": "Sin acceso", "detalle": "x", "alerta": True}
    )
    assert 'role="alert"' in e and "Error" in e and "no-verificado" not in e
    assert 'role="alert"' not in render_to_string("core/_error.html", {"titulo": "Sin acceso"})


def test_truncar_y_fecha_casos_borde():
    assert truncar_medio("corto") == "corto"
    assert truncar_medio("a" * 15) == "a" * 15  # 8 + 6 + 1: cabe entero
    assert truncar_medio("a" * 16) == "aaaaaaaa…aaaaaa"
    assert truncar_medio(None) == "sin dato"
    assert fecha_hora_cl(None) == "sin dato" and fecha_hora_cl("no es fecha") == "sin dato"


# --- un mensaje, un recuadro (E41b T2, V-05 a V-07) -------------------------------------------------------


def _hoja() -> str:
    css = (RAIZ / "server" / "core" / "static" / "ui" / "gestion.css").read_text(encoding="utf-8")
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _regla(selector: str) -> str:
    """Cuerpo de las reglas cuyo selector es exactamente `selector`."""
    return "".join(
        cuerpo
        for selectores, cuerpo in re.findall(r"([^{}]+)\{([^{}]*)\}", _hoja())
        if selector in [s.strip() for s in selectores.split(",")]
    )


def test_el_estado_dentro_del_error_no_dibuja_otra_caja():
    cuerpo = _regla(".error-pagina .estado")
    for declaracion in ("border: 0", "background: transparent", "padding: 0"):
        assert declaracion in cuerpo
    assert "border-color: var(--error-fg)" in _regla(".error-pagina")
    assert _regla(".estado") and "border: 0" not in _regla(".estado")  # fuera del error no cambia


@pytest.mark.parametrize(
    ("selector", "token"),
    [
        (".seg-aviso > .ico", "--aviso-fg"),
        (".seg-aviso--error > .ico", "--error-fg"),
        (".seg-aviso--ok > .ico", "--ok-fg"),
    ],
)
def test_el_icono_del_aviso_tiene_el_color_del_borde(selector, token):
    assert f"color: var({token})" in _regla(selector)


def test_el_elemento_que_cambio_usa_el_mismo_aviso_que_los_demas():
    html = render_to_string(
        "seguimiento/_detalle.html",
        {
            "f": {"aviso": "El elemento cambió.", "estado": {}},
            "inc": {},
            "project": {"codigo": "FX"},
        },
    )
    assert re.search(
        r'<p class="aviso seg-aviso"><svg[^>]*>\s*<use href="[^"]*#alert-triangle"></use></svg>\s*'
        r"<span>El elemento cambió\. El estado de la incidencia no cambió\.</span></p>",
        html,
    )


# --- E41c C4: una fila de glosario por concepto ----------------------------------------------------------

#: términos que nombran cosas distintas y por eso tienen dos filas
_REPETIDOS_PERMITIDOS = {"Corte", "EPSG declarado", "En curso"}


def _repetidos(filas: list[list[str]]) -> set[str]:
    terminos = [f[0] for f in filas if f[0] != "Término"]
    return {t for t in terminos if terminos.count(t) > 1}


def test_cada_termino_del_glosario_tiene_una_sola_fila():
    assert _repetidos(_filas_glosario()) == _REPETIDOS_PERMITIDOS


def test_control_negativo_una_fila_repetida_se_detecta():
    filas = _filas_glosario()
    marco = next(f for f in filas if f[0] == "Marco")
    assert "Marco" in _repetidos([*filas, marco])
