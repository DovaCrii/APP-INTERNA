"""Encargo 21 (ADR 0045): vuelo AeroGeo como candidato. Todo sintético (EPSG 9900xx); no importa código de AeroGeo."""

import csv
import importlib.util
import io
import json
import re
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
FX = RAIZ / "scripts" / "datos_fx" / "aerogeo" / "vuelo_fx"
GEN = RAIZ / "scripts" / "datos_fx" / "aerogeo" / "generar_vuelo_fx.py"

_spec = importlib.util.spec_from_file_location("generar_vuelo_fx", GEN)
generador = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(generador)

RANGO_FIXTURE = range(990000, 990100)  # 9900xx: códigos que NO existen en el registro EPSG


def epsg_fuera_de_fixture(carpeta: Path) -> list[str]:
    """Hallazgos: todo `epsg*` entero (JSON), toda columna `epsg*` (CSV) y todo texto «EPSG:n» debe ser 9900xx."""
    hallazgos: list[str] = []

    def en_json(obj, donde):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k.startswith("epsg") and isinstance(v, int) and v not in RANGO_FIXTURE:
                    hallazgos.append(f"{donde}: {k}={v}")
                en_json(v, donde)
        elif isinstance(obj, list):
            for v in obj:
                en_json(v, donde)

    for f in sorted(carpeta.rglob("*")):
        if not f.is_file():
            continue
        texto = f.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"EPSG\s*:\s*(\d+)", texto):
            if int(m.group(1)) not in RANGO_FIXTURE:
                hallazgos.append(f"{f.name}: EPSG:{m.group(1)}")
        if f.suffix in (".json", ".geojson"):
            en_json(json.loads(texto), f.name)
        elif f.suffix == ".csv":
            for fila in csv.DictReader(io.StringIO(texto)):
                for k, v in fila.items():
                    if k.startswith("epsg") and v.isdigit() and int(v) not in RANGO_FIXTURE:
                        hallazgos.append(f"{f.name}: {k}={v}")
    return hallazgos


def test_fixture_sin_epsg_reales():
    assert epsg_fuera_de_fixture(FX) == []


def test_control_negativo_11_fixture_con_epsg_real_falla(tmp_path):
    for origen in ("csv", "manifiesto", "texto"):
        copia = tmp_path / origen
        shutil.copytree(FX, copia)
        if origen == "csv":
            f = copia / "fotos.csv"
            f.write_text(f.read_text(encoding="utf-8").replace("990002", "20049"), encoding="utf-8")
        elif origen == "manifiesto":
            f = copia / "manifiesto.json"
            f.write_text(f.read_text(encoding="utf-8").replace("990003", "5773"), encoding="utf-8")
        else:
            (copia / "hallazgos.json").write_text('{"nota": "EPSG:32719"}', encoding="utf-8")
        assert epsg_fuera_de_fixture(copia), origen


def test_el_generador_es_determinista_y_no_deja_diff(tmp_path):
    generador.construir(tmp_path / "otra")
    for f in sorted(FX.iterdir()):
        assert (tmp_path / "otra" / f.name).read_bytes() == f.read_bytes(), f.name


# --- T7: ingesta del vuelo (ADR 0045) ----------------------------------------------------------------------------

import ast  # noqa: E402
import copy  # noqa: E402

import pytest  # noqa: E402
from jej_kernel import contratos, georref_estado  # noqa: E402
from jej_worker import aerogeo_ingerir as ai  # noqa: E402
from jej_worker import aerogeo_vuelo as av  # noqa: E402

PROC = generador.PROCEDENCIA_FX
FIX_CONTRATO = contratos.DIR_FIXTURES / "aerogeo_flight"


def _leer_csv(carpeta):
    filas = list(csv.reader(io.StringIO((carpeta / "fotos.csv").read_text(encoding="utf-8"))))
    return filas[0], filas[1:]


def _escribir_csv(carpeta, cab, filas):
    sal = io.StringIO()
    w = csv.writer(sal, lineterminator="\n")
    w.writerow(cab)
    w.writerows(filas)
    (carpeta / "fotos.csv").write_bytes(sal.getvalue().encode("utf-8"))


def _resellar(carpeta, mutar_manifiesto=None):
    """Recalcula tamaño y SHA de lo listado (lo que haría AeroGeo) y aplica `mutar_manifiesto` después."""
    m = json.loads((carpeta / "manifiesto.json").read_text(encoding="utf-8"))
    for a in m["archivos_salida"]:
        datos = (carpeta / a["ruta"]).read_bytes()
        a["bytes"], a["sha256"] = len(datos), generador.sha(datos)
    if mutar_manifiesto:
        mutar_manifiesto(m)
    (carpeta / "manifiesto.json").write_text(
        json.dumps(m, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def _variante(tmp_path, *, con_proyectada=True, csv_fn=None, manifiesto_fn=None, nombre="v"):
    carpeta = tmp_path / nombre
    generador.construir(carpeta, con_proyectada=con_proyectada)
    if csv_fn:
        cab, filas = _leer_csv(carpeta)
        cab, filas = csv_fn(cab, filas) or (cab, filas)
        _escribir_csv(carpeta, cab, filas)
    _resellar(carpeta, manifiesto_fn)
    return carpeta


def _ingerir(carpeta):
    return av.ingerir_vuelo(carpeta, procedencia=PROC, es_fixture=True)


def _rechaza(carpeta, codigo):
    with pytest.raises(av.ErrorVuelo) as e:
        _ingerir(carpeta)
    assert e.value.codigo == codigo
    assert isinstance(e.value, ai.ErrorIngesta)


def _col(cab, nombre):
    return cab.index(nombre)


def test_golden_el_fixture_es_candidato_y_coincide_con_el_fixture_de_contrato():
    doc = _ingerir(FX)
    assert doc["estado"] == "CANDIDATO" and doc["estado_georreferencia"] == "PENDIENTE_DECLARAR"
    assert doc["estado_georreferencia"] not in georref_estado.ABSOLUTOS
    assert doc["estado_entrega"] == "CON_ENTREGA_PROYECTADA"
    assert contratos.errores("aerogeo-flight-1", doc) == []
    esperado = contratos.cargar_json(FIX_CONTRATO / "valido.json")
    assert doc == esperado
    f = {x["foto"]: x for x in doc["fotos"]}
    assert f["FX_0001.JPG"]["este_m"] == 500000.1235 and f["FX_0001.JPG"]["altura_m"] == 100.1235
    assert (
        f["FX_0004.JPG"]["este_m"],
        f["FX_0004.JPG"]["norte_m"],
        f["FX_0004.JPG"]["altura_m"],
    ) == (None, None, None)
    assert doc["referencia"]["altura"]["tipo_altura"] == "ortométrica"
    assert doc["referencia"]["entrega_proyectada"] == {
        "epsg": 990002,
        "crs_vertical": {"epsg": 990003},
    }
    assert {a["ruta"]: a["leido"] for a in doc["archivos"]} == {
        "fotos.csv": True,
        "fotos.geojson": False,
        "hallazgos.json": False,
        "vuelo.gpkg": False,
    }


def test_golden_vuelta_texto_float64_texto_reproduce_el_csv_en_el_100_por_ciento():
    doc = _ingerir(FX)
    cab, filas = _leer_csv(FX)
    ie, inn, ih = _col(cab, "este_m"), _col(cab, "norte_m"), _col(cab, "altura_m")
    con_valor = 0
    for fila, foto in zip(filas, doc["fotos"], strict=True):
        for i, clave in ((ie, "este_m"), (inn, "norte_m"), (ih, "altura_m")):
            if foto[clave] is None:
                assert fila[i] == ""
            else:
                con_valor += 1
                assert av.texto_en_metros(foto[clave]) == fila[i]
    assert con_valor == 9  # 3 fotos con posición × (E, N, H): ninguna celda sin comprobar


def test_la_ingesta_es_determinista():
    assert json.dumps(_ingerir(FX), sort_keys=True) == json.dumps(_ingerir(FX), sort_keys=True)


def test_fixtures_de_contrato_son_los_del_generador(tmp_path):
    for nombre, datos in generador.documentos_de_contrato(tmp_path).items():
        assert (FIX_CONTRATO / nombre).read_bytes() == datos, nombre


def test_no_copia_ni_importa_codigo_de_aerogeo():
    src = (RAIZ / "worker" / "jej_worker" / "aerogeo_vuelo.py").read_text(encoding="utf-8")
    arbol = ast.parse(src)
    importa = {n.module for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom)} | {
        a.name for n in ast.walk(arbol) if isinstance(n, ast.Import) for a in n.names
    }
    assert "jej_worker.aerogeo_ingerir" in importa and not any(
        m.split(".")[0] == "aerogeo" for m in importa
    )
    definidas = {n.name for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef)}
    assert not definidas & {
        "sha256_bytes",
        "sha256_arbol",
        "_procedencia",
        "_ruta_segura",
        "_requerir",
    }


# 1. esquema y herramienta
@pytest.mark.parametrize(
    "campo,valor,codigo",
    [
        ("esquema", "aerogeo/manifiesto@2", "esquema-no-admitido"),
        ("esquema", None, "esquema-no-admitido"),
        ("herramienta", "vuelo-rtk", "herramienta-no-admitida"),
        ("herramienta", "convertir-rinex", "herramienta-no-admitida"),
    ],
)
def test_control_1_esquema_o_herramienta_distintos_se_rechazan_con_codigo_estable(
    tmp_path, campo, valor, codigo
):
    c = _variante(tmp_path, manifiesto_fn=lambda m: m.__setitem__(campo, valor))
    _rechaza(c, codigo)


def test_control_1b_manifiesto_rechazado_por_aerogeo_no_se_ingiere(tmp_path):
    c = _variante(tmp_path, manifiesto_fn=lambda m: m.__setitem__("estado", "rechazado"))
    _rechaza(c, "manifiesto-rechazado")


# 2. SHA distinto → todo o nada
@pytest.mark.parametrize("archivo", ["fotos.csv", "vuelo.gpkg", "fotos.geojson", "hallazgos.json"])
def test_control_2_sha_distinto_rechaza_todo_sin_candidato_parcial(tmp_path, archivo):
    c = _variante(tmp_path)
    (c / archivo).write_bytes(
        (c / archivo).read_bytes() + b" "
    )  # alterado después de sellar el manifiesto
    _rechaza(c, "sha-no-coincide")


def test_control_2b_archivo_listado_ausente_se_rechaza(tmp_path):
    c = _variante(tmp_path)
    (c / "vuelo.gpkg").unlink()
    _rechaza(c, "archivo-ausente")


# 3. EPSG proyectado de una fila
def test_control_3_epsg_proyectado_de_una_fila_distinto_del_declarado_se_rechaza(tmp_path):
    def mut(cab, filas):
        filas[1][_col(cab, "epsg_proyectado")] = "990009"

    _rechaza(_variante(tmp_path, csv_fn=mut), "epsg-proyectado-no-coincide")


# 4. alturas nunca se mezclan
@pytest.mark.parametrize(
    "columna,valor",
    [
        ("tipo_altura", "elipsoidal"),
        ("tipo_altura", "no declarada"),
        ("modelo_geoide", "OTRO-GEOIDE"),
        ("modelo_geoide", ""),
    ],
)
def test_control_4_tipo_altura_o_geoide_distintos_de_la_referencia_se_rechazan(
    tmp_path, columna, valor
):
    def mut(cab, filas):
        filas[2][_col(cab, columna)] = valor

    _rechaza(_variante(tmp_path, csv_fn=mut), "altura-mezclada")


# 5. formato numérico
@pytest.mark.parametrize(
    "columna,valor",
    [
        ("este_m", "500000,1235"),
        ("norte_m", "4,000,000.5000"),
        ("este_m", "500 000.1235"),
        ("este_m", "-0.0000"),
        ("norte_m", "-0.0000"),
        ("este_m", "abc"),
        ("norte_m", "4000000.5"),
        ("este_m", "5e5"),
        ("altura_m", "100,1235"),
        ("altura_m", "-0.0000"),
        ("este_m", "nan"),
        ("este_m", "500000.1235\n"),
    ],
)
def test_control_5_numeros_mal_formados_se_rechazan(tmp_path, columna, valor):
    def mut(cab, filas):
        filas[0][_col(cab, columna)] = valor

    _rechaza(_variante(tmp_path, csv_fn=mut), "numero-invalido")


def test_control_5b_celda_vacia_en_foto_sin_posicion_queda_sin_en_y_sin_valor_inventado():
    f = {x["foto"]: x for x in _ingerir(FX)["fotos"]}["FX_0004.JPG"]
    assert (f["este_m"], f["norte_m"], f["altura_m"]) == (None, None, None) and f["calidad"] == ""


def test_control_5c_solo_una_de_las_dos_celdas_vacia_es_inconsistente(tmp_path):
    def mut(cab, filas):
        filas[0][_col(cab, "norte_m")] = ""

    _rechaza(_variante(tmp_path, csv_fn=mut), "posicion-inconsistente")


# 6. calidad (D-A5)
@pytest.mark.parametrize(
    "calidad",
    [
        "",  # vacía en una foto con posición
        "código -1",
        "código 7a",
        "Fija",
        "FIJA",
        "fija ",
        "código  7",
        "código 07",
        "código",
        "código x",
        "código 7\n",
        "no reconocida",
        "no reconocida (código -1)",
        "no reconocida (código 3a)",
        "no reconocida (código  3)",
        "buena",
    ],
)
def test_control_6_calidad_fuera_de_la_lista_se_rechaza(tmp_path, calidad):
    def mut(cab, filas):
        filas[0][_col(cab, "calidad")] = calidad

    _rechaza(_variante(tmp_path, csv_fn=mut), "calidad-invalida")


@pytest.mark.parametrize("calidad", sorted(av.CALIDADES_FIJAS))
def test_control_6b_los_nueve_textos_fijos_se_aceptan_y_quedan_listados(tmp_path, calidad):
    def mut(cab, filas):
        filas[0][_col(cab, "calidad")] = calidad

    foto = _ingerir(_variante(tmp_path, csv_fn=mut))["fotos"][0]
    assert foto["calidad"] == calidad and foto["calidad_listada"] is True


@pytest.mark.parametrize(
    "calidad", ["código 7", "código 0", "no reconocida (código 3)", "no reconocida (código 99)"]
)
def test_control_6c_formas_abiertas_se_aceptan_por_patron_y_no_quedan_listadas(tmp_path, calidad):
    def mut(cab, filas):
        filas[0][_col(cab, "calidad")] = calidad

    foto = _ingerir(_variante(tmp_path, csv_fn=mut))["fotos"][0]
    assert foto["calidad"] == calidad and foto["calidad_listada"] is False


def test_control_6d_son_nueve_textos_fijos():
    assert len(av.CALIDADES_FIJAS) == 9


def test_control_6e_celda_vacia_se_acepta_solo_en_foto_sin_posicion():
    f = {x["foto"]: x for x in _ingerir(FX)["fotos"]}
    assert f["FX_0004.JPG"]["calidad"] == "" and f["FX_0004.JPG"]["calidad_listada"] is False
    assert f["FX_0001.JPG"]["calidad_listada"] is True


def test_control_6f_calidad_invalida_en_foto_sin_posicion_tambien_se_rechaza(tmp_path):
    def mut(cab, filas):
        filas[3][_col(cab, "calidad")] = "buena"

    _rechaza(_variante(tmp_path, csv_fn=mut), "calidad-invalida")


# 7. rutas inseguras
@pytest.mark.parametrize(
    "ruta", ["../fotos.csv", "sub/../../x.csv", "/etc/fotos.csv", "C:/x/fotos.csv", "a\\b.csv"]
)
def test_control_7_ruta_insegura_en_el_manifiesto_se_rechaza(tmp_path, ruta):
    def mut(m):
        m["archivos_salida"][0]["ruta"] = ruta

    _rechaza(_variante(tmp_path, manifiesto_fn=mut), "ruta-insegura")


# 8. lectura por nombre de columna
def test_control_8_columnas_reordenadas_o_aditivas_dan_el_mismo_resultado(tmp_path):
    base = _ingerir(FX)

    def reordenar(cab, filas):
        orden = list(reversed(range(len(cab))))
        return [cab[i] for i in orden], [[f[i] for i in orden] for f in filas]

    def aditiva(cab, filas):
        return [*cab, "columna_nueva_de_aerogeo"], [[*f, "x"] for f in filas]

    def aditiva_al_medio(cab, filas):
        return [*cab[:5], "otra", *cab[5:]], [[*f[:5], "y", *f[5:]] for f in filas]

    for i, fn in enumerate((reordenar, aditiva, aditiva_al_medio)):
        doc = _ingerir(_variante(tmp_path, csv_fn=fn, nombre=f"v{i}"))
        # El SHA del CSV cambia (los bytes son otros); el resto, incluidas las fotos, es idéntico.
        assert doc["fotos"] == base["fotos"] and doc["referencia"] == base["referencia"]
        assert doc["estado"] == base["estado"] and doc["estado_entrega"] == base["estado_entrega"]


def test_control_8b_columna_exigida_ausente_se_rechaza(tmp_path):
    def quitar(cab, filas):
        i = _col(cab, "tipo_altura")
        return [c for j, c in enumerate(cab) if j != i], [
            [v for j, v in enumerate(f) if j != i] for f in filas
        ]

    _rechaza(_variante(tmp_path, csv_fn=quitar), "columna-faltante")


# 10. D-A2: sin entrega proyectada
def test_control_10_sin_entrega_proyectada_es_candidato_sin_en(tmp_path):
    doc = _ingerir(_variante(tmp_path, con_proyectada=False))
    assert doc["estado_entrega"] == "SIN_ENTREGA_PROYECTADA" and doc["estado"] == "CANDIDATO"
    assert doc["estado_georreferencia"] == "PENDIENTE_DECLARAR"
    assert doc["referencia"]["entrega_proyectada"] is None
    assert all(f["este_m"] is None and f["norte_m"] is None for f in doc["fotos"])
    assert doc["fotos"][0]["altura_m"] == 100.1235  # la altura se copia; no se inventa E/N
    assert any("SIN_ENTREGA_PROYECTADA" in a for a in doc["avisos"])
    assert contratos.errores("aerogeo-flight-1", doc) == []
    # El fixture de contrato sale de la carpeta tal como la escribe el generador (sin re-sellar el manifiesto).
    generador.construir(tmp_path / "gen", con_proyectada=False)
    assert _ingerir(tmp_path / "gen") == contratos.cargar_json(FIX_CONTRATO / "sin_proyectada.json")


def test_control_10b_manifiesto_con_entrega_pero_csv_sin_columnas_se_rechaza(tmp_path):
    c = _variante(tmp_path, con_proyectada=False)

    def con_entrega(m):
        m["referencia"]["entrega_proyectada"] = copy.deepcopy(
            json.loads((FX / "manifiesto.json").read_text(encoding="utf-8"))["referencia"][
                "entrega_proyectada"
            ]
        )

    _resellar(c, con_entrega)
    _rechaza(c, "columna-faltante")


# otros rechazos de la ingesta
def test_nombre_de_foto_con_ruta_o_repetido_se_rechaza(tmp_path):
    _rechaza(
        _variante(tmp_path, csv_fn=lambda cab, f: f[0].__setitem__(0, "../x.jpg")), "foto-invalida"
    )
    _rechaza(
        _variante(tmp_path, csv_fn=lambda cab, f: f[1].__setitem__(0, f[0][0]), nombre="r"),
        "foto-invalida",
    )


def test_referencia_de_la_fila_distinta_del_manifiesto_se_rechaza(tmp_path):
    def mut(cab, filas):
        filas[0][_col(cab, "epsg_geografico")] = "990009"

    _rechaza(_variante(tmp_path, csv_fn=mut), "referencia-no-coincide")


def test_procedencia_invalida_se_rechaza():
    with pytest.raises(av.ErrorVuelo) as e:
        av.ingerir_vuelo(FX, procedencia={"tipo": "ARBOL", "version": "", "sha256": "ab" * 32})
    assert e.value.codigo == "procedencia-invalida"


def test_cli_escribe_el_documento_y_rechaza_con_codigo_de_salida(tmp_path, capsys):
    salida = tmp_path / "doc.json"
    args = [str(FX), "--version", "0.0.0-fixture", "--sha256", "ab" * 32, "--salida", str(salida)]
    assert av.main(args) == 0
    assert (
        contratos.errores("aerogeo-flight-1", json.loads(salida.read_text(encoding="utf-8"))) == []
    )
    malo = _variante(tmp_path, manifiesto_fn=lambda m: m.__setitem__("herramienta", "x"))
    assert av.main([str(malo), *args[1:5]]) == 1
    assert "herramienta-no-admitida" in capsys.readouterr().err


# contrato: negativos de forma
@pytest.mark.parametrize(
    "mutar",
    [
        lambda d: d.__setitem__("estado", "DECLARADO"),
        lambda d: d.__setitem__("estado_georreferencia", "EPSG_DECLARADO"),
        lambda d: d.pop("que_no_demuestra"),
        lambda d: d.__setitem__("que_no_demuestra", []),
        lambda d: d["procedencia"].pop("sha256"),
        lambda d: d["archivos"][0].__setitem__("sha256", "xyz"),
        lambda d: d["referencia"]["altura"].__setitem__("tipo_altura", "mixta"),
        lambda d: d["referencia"].__setitem__("entrega_proyectada", None),  # con estado CON
        lambda d: d.__setitem__("estado_entrega", "SIN_ENTREGA_PROYECTADA"),  # con entrega presente
        lambda d: d.__setitem__("campo_extra", 1),
        lambda d: d["fotos"][0].pop("calidad_listada"),
        lambda d: d["fotos"][0].__setitem__("calidad_listada", "si"),
    ],
)
def test_contrato_rechaza_documentos_mal_formados(mutar):
    d = contratos.cargar_json(FIX_CONTRATO / "valido.json")
    mutar(d)
    assert contratos.errores("aerogeo-flight-1", d)


# --- Hallazgos del reviewer (ramas de rechazo sin prueba) ---------------------------------------------------------
def test_epoca_de_la_fila_distinta_del_manifiesto_se_rechaza(tmp_path):
    def mut(cab, filas):
        filas[0][_col(cab, "epoca")] = "2001.0000"

    _rechaza(_variante(tmp_path, csv_fn=mut), "referencia-no-coincide")


def test_rutas_repetidas_en_archivos_salida_se_rechazan(tmp_path):
    def mut(m):
        m["archivos_salida"].append(copy.deepcopy(m["archivos_salida"][0]))

    _rechaza(_variante(tmp_path, manifiesto_fn=mut), "ruta-repetida")


def test_cabeceras_duplicadas_filas_cortas_y_csv_sin_filas_se_rechazan(tmp_path):
    _rechaza(
        _variante(tmp_path, csv_fn=lambda cab, f: ([*cab, "foto"], [[*x, "z"] for x in f])),
        "csv-ilegible",
    )
    _rechaza(
        _variante(tmp_path, csv_fn=lambda cab, f: (cab, [f[0][:-3], *f[1:]]), nombre="c"),
        "csv-ilegible",
    )
    _rechaza(_variante(tmp_path, csv_fn=lambda cab, f: (cab, []), nombre="s"), "csv-ilegible")


def test_csv_que_no_es_utf8_se_rechaza(tmp_path):
    c = _variante(tmp_path)
    (c / "fotos.csv").write_bytes(b"foto,disparo\n\xff\xfe,1\n")
    _resellar(c)
    _rechaza(c, "csv-ilegible")


def test_manifiesto_ilegible_ausente_o_incompleto(tmp_path):
    c = _variante(tmp_path, nombre="a")
    (c / "manifiesto.json").write_text("no es json", encoding="utf-8")
    _rechaza(c, "manifiesto-ilegible")
    c = _variante(tmp_path, nombre="b")
    (c / "manifiesto.json").unlink()
    _rechaza(c, "manifiesto-ausente")
    _rechaza(
        _variante(tmp_path, manifiesto_fn=lambda m: m.pop("archivos_salida"), nombre="d"),
        "manifiesto-incompleto",
    )


def test_sha_mal_formado_o_con_salto_de_linea_se_rechaza(tmp_path):
    for i, valor in enumerate(["xyz", "a" * 64 + "\n", ""]):
        _rechaza(
            _variante(
                tmp_path,
                manifiesto_fn=lambda m, v=valor: m["archivos_salida"][0].__setitem__("sha256", v),
                nombre=f"h{i}",
            ),
            "sha-mal-formado",
        )


def test_referencia_incompleta_entrega_invalida_y_altura_no_reconocida(tmp_path):
    _rechaza(
        _variante(tmp_path, manifiesto_fn=lambda m: m["referencia"].pop("marco"), nombre="a"),
        "referencia-incompleta",
    )
    _rechaza(
        _variante(tmp_path, manifiesto_fn=lambda m: m.__setitem__("referencia", None), nombre="b"),
        "referencia-incompleta",
    )
    _rechaza(
        _variante(
            tmp_path,
            manifiesto_fn=lambda m: m["referencia"].__setitem__("altura", "msnm"),
            nombre="c",
        ),
        "altura-no-reconocida",
    )
    _rechaza(
        _variante(
            tmp_path,
            manifiesto_fn=lambda m: m["referencia"].__setitem__("altura", "ortométrica (X)\n"),
            nombre="d",
        ),
        "altura-no-reconocida",
    )
    _rechaza(
        _variante(
            tmp_path,
            manifiesto_fn=lambda m: m["referencia"]["entrega_proyectada"].__setitem__(
                "epsg", "990002"
            ),
            nombre="e",
        ),
        "entrega-proyectada-invalida",
    )
    _rechaza(
        _variante(
            tmp_path,
            manifiesto_fn=lambda m: m["referencia"]["entrega_proyectada"].__setitem__(
                "columnas", ["x"]
            ),
            nombre="f",
        ),
        "entrega-proyectada-invalida",
    )


def test_disparo_no_entero_se_rechaza(tmp_path):
    for i, valor in enumerate(["a", "1.5", "-1", ""]):
        _rechaza(
            _variante(
                tmp_path, csv_fn=lambda cab, f, v=valor: f[0].__setitem__(1, v), nombre=f"d{i}"
            ),
            "numero-invalido",
        )


def test_el_cli_no_sobrescribe_una_salida_existente(tmp_path, capsys):
    salida = tmp_path / "doc.json"
    salida.write_text("previo", encoding="utf-8")
    args = [str(FX), "--version", "0.0.0-fixture", "--sha256", "ab" * 32, "--salida", str(salida)]
    assert av.main(args) == 1 and salida.read_text(encoding="utf-8") == "previo"
    assert "salida-existe" in capsys.readouterr().err


def test_enlace_simbolico_que_sale_de_la_carpeta_se_rechaza(tmp_path):
    c = _variante(tmp_path)
    fuera = tmp_path / "fuera.gpkg"
    fuera.write_bytes((c / "vuelo.gpkg").read_bytes())
    (c / "vuelo.gpkg").unlink()
    try:
        (c / "vuelo.gpkg").symlink_to(fuera)
    except OSError:
        pytest.skip("sin permiso para crear enlaces simbólicos")
    _rechaza(c, "ruta-insegura")


# --- E22 Parte A: endurecer los patrones del contrato (D-E1, D-E2) ---------------------------------------------------
def _doc_valido():
    return copy.deepcopy(contratos.cargar_json(FIX_CONTRATO / "valido.json"))


CASOS_ESQUEMA = {
    "epoca_texto con salto final": (
        lambda d: d["referencia"].__setitem__("epoca_texto", "2026.0000\n"),
        "epoca_texto",
    ),
    "disparo con salto final": (lambda d: d["fotos"][0].__setitem__("disparo", "12\n"), "disparo"),
    "foto con salto interno": (lambda d: d["fotos"][0].__setitem__("foto", "a\nb.jpg"), "foto"),
    "foto con salto final": (lambda d: d["fotos"][0].__setitem__("foto", "a.jpg\n"), "foto"),
    "foto con tabulación": (lambda d: d["fotos"][0].__setitem__("foto", "a\tb.jpg"), "foto"),
    "foto con nulo": (lambda d: d["fotos"][0].__setitem__("foto", "a\x00b.jpg"), "foto"),
    "ruta con salto final": (lambda d: d["archivos"][0].__setitem__("ruta", "fotos.csv\n"), "ruta"),
    "ruta con salto interno": (lambda d: d["archivos"][0].__setitem__("ruta", "a\nb.csv"), "ruta"),
}


@pytest.mark.parametrize("caso", sorted(CASOS_ESQUEMA))
def test_e22_el_esquema_rechaza_saltos_de_linea_y_controles(caso):
    mutar, campo = CASOS_ESQUEMA[caso]
    d = _doc_valido()
    mutar(d)
    errs = contratos.errores("aerogeo-flight-1", d)
    assert any(campo in e for e in errs), (caso, errs)


def test_e22_los_positivos_siguen_validos_sin_cambiar_bytes(tmp_path):
    for nombre in ("valido.json", "sin_proyectada.json"):
        assert (
            contratos.errores("aerogeo-flight-1", contratos.cargar_json(FIX_CONTRATO / nombre))
            == []
        )
    for nombre, datos in generador.documentos_de_contrato(tmp_path).items():
        assert (FIX_CONTRATO / nombre).read_bytes() == datos


def test_e22_paridad_el_worker_tambien_rechaza_cada_caso(tmp_path):
    """Para cada caso negativo del esquema con equivalente en el worker, este rechaza con su código propio.

    `epoca_texto` no tiene paridad posible: el worker la calcula con formato desde `epoca` numérica y nunca recibe
    texto; solo el esquema la restringe."""

    def csv_con(campo, valor):
        def mut(cab, filas):
            filas[0][_col(cab, campo)] = valor

        return mut

    casos = [
        ("disparo con salto final", dict(csv_fn=csv_con("disparo", "12\n")), "numero-invalido"),
        ("foto con salto interno", dict(csv_fn=csv_con("foto", "a\nb.jpg")), "texto-con-control"),
        ("foto con salto final", dict(csv_fn=csv_con("foto", "a.jpg\n")), "texto-con-control"),
        ("foto con tabulación", dict(csv_fn=csv_con("foto", "a\tb.jpg")), "texto-con-control"),
        ("foto con nulo", dict(csv_fn=csv_con("foto", "a\x00b.jpg")), "texto-con-control"),
        (
            "ruta con salto final",
            dict(
                manifiesto_fn=lambda m: m["archivos_salida"][0].__setitem__("ruta", "fotos.csv\n")
            ),
            "archivo-ausente",
        ),
        (
            "ruta con salto interno",
            dict(manifiesto_fn=lambda m: m["archivos_salida"][0].__setitem__("ruta", "a\nb.csv")),
            "archivo-ausente",
        ),
    ]
    for i, (_nombre, kw, codigo) in enumerate(casos):
        _rechaza(_variante(tmp_path, nombre=f"p{i}", **kw), codigo)


@pytest.mark.parametrize("valor", ["a\nb.jpg", "a.jpg\n", "a\tb.jpg", "a\x1fb.jpg", "a\x00b.jpg"])
def test_e22_foto_con_caracteres_de_control_se_rechaza_con_codigo_estable(tmp_path, valor):
    def mut(cab, filas):
        filas[0][_col(cab, "foto")] = valor

    _rechaza(_variante(tmp_path, csv_fn=mut), "texto-con-control")


def _patrones(nodo):
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            if k == "pattern" and isinstance(v, str):
                yield v
            else:
                yield from _patrones(v)
    elif isinstance(nodo, list):
        for v in nodo:
            yield from _patrones(v)


def test_e22_meta_todo_patron_que_termina_en_dolar_excluye_el_salto_final():
    """`$` calza antes de un `\\n` final: cada patrón del contrato que cierra con `$` debe cerrar con `(?!\\n)$`."""
    patrones = list(_patrones(contratos.esquema("aerogeo-flight-1")))
    assert len(patrones) >= 4
    for p in patrones:
        if p.endswith("$"):
            assert p.endswith("(?!\\n)$"), p
