"""T10 (ADR 0034): adaptador AeroGeo por manifiesto y huella. Todo sintético; no importa código de AeroGeo."""

import ast
import copy
import json
from pathlib import Path

import pytest
from jej_kernel import georref_estado
from jej_worker import aerogeo_ingerir as ai

FX = Path(__file__).resolve().parents[3] / "scripts" / "datos_fx" / "aerogeo"
PROC = {"tipo": "ARBOL", "version": "0.0.0-fixture", "sha256": "ab" * 32}


def _doc(nombre):
    return json.loads((FX / nombre).read_text(encoding="utf-8"))


def _escribir(tmp_path, doc, nombre="doc.json"):
    f = tmp_path / nombre
    f.write_text(json.dumps(doc), encoding="utf-8")
    return f


def test_plano_local_confirmado_es_candidato_caso_c_y_no_sube_el_estado():
    r = ai.ingerir(FX / "plano_local_fx.json", procedencia=PROC)
    assert r["tipo"] == "PLANO_LOCAL_AEROGEO" and r["estado"] == "CANDIDATO"
    assert r["estado_georreferencia"] == "PENDIENTE_DECLARAR"
    assert r["estado_georreferencia"] not in georref_estado.ABSOLUTOS
    c = r["candidato"]
    assert c["caso_sugerido"] == "C"
    assert c["sistema_local"]["plano_local_huella_sha256"] == "1" * 64
    assert r["archivo"]["sha256"] in c["sistema_local"]["fuente"]
    # Un EPSG ficticio no se rechaza: la plataforma no valida EPSG ni datum.
    assert c["base_2d"] == 990002
    assert r["procedencia"]["sha256"] == PROC["sha256"] and r["procedencia"]["licencia"] == "MIT"


def test_plano_borrador_se_avisa_y_no_arrastra_confirmacion(tmp_path):
    d = _doc("plano_local_fx.json")
    d["estado"], d["confirmacion"] = "borrador", None
    r = ai.ingerir(_escribir(tmp_path, d), procedencia=PROC)
    assert r["candidato"]["confirmacion_aerogeo"] is None
    assert any("borrador" in a for a in r["avisos"])


def test_manifiesto_es_candidato_sin_rutas_locales_ni_estado_alto():
    r = ai.ingerir(FX / "manifiesto_vuelo_fx.json", procedencia=PROC)
    assert r["tipo"] == "MANIFIESTO_AEROGEO" and r["estado_georreferencia"] == "PENDIENTE_DECLARAR"
    assert r["candidato"]["referencia_candidata"]["marco"] == "FIXTURE-MARCO"
    assert r["candidato"]["entradas"][0]["nombre"] == "rover.obs"
    assert "Users" not in json.dumps(r) and "C:" not in json.dumps(r)
    assert any("confirmaciones" in a for a in r["avisos"])
    assert r["verificacion"]["estado"] == "NO_VERIFICADO"


def test_manifiesto_rechazado_no_entrega_referencia(tmp_path):
    d = _doc("manifiesto_vuelo_fx.json")
    d.update(estado="rechazado", motivo="x", codigo_motivo="base-sin-confirmar", salidas=[])
    r = ai.ingerir(_escribir(tmp_path, d), procedencia=PROC)
    assert r["candidato"]["referencia_candidata"] is None


def test_archivos_de_salida_se_contrastan_por_sha(tmp_path):
    salida = tmp_path / "salida"
    salida.mkdir()
    (salida / "pos.txt").write_bytes(b"datos sinteticos")
    d = _doc("manifiesto_vuelo_fx.json")
    d["archivos_salida"] = [{"ruta": "pos.txt", "sha256": ai.sha256_bytes(b"datos sinteticos")}]
    f = _escribir(tmp_path, d)
    r = ai.ingerir(f, procedencia=PROC, carpeta_salida=salida)
    assert r["verificacion"]["estado"] == "COINCIDE"
    # Control negativo: un byte distinto, o un archivo ausente, rechazan el manifiesto.
    (salida / "pos.txt").write_bytes(b"datos sinteticoz")
    with pytest.raises(ai.ErrorIngesta, match="SHA_DISTINTO"):
        ai.ingerir(f, procedencia=PROC, carpeta_salida=salida)
    (salida / "pos.txt").unlink()
    with pytest.raises(ai.ErrorIngesta, match="AUSENTE"):
        ai.ingerir(f, procedencia=PROC, carpeta_salida=salida)


@pytest.mark.parametrize("ruta", ["../fuera.txt", "/abs.txt", "C:/x.txt", "a\\b.txt"])
def test_rutas_de_salida_inseguras_se_rechazan(tmp_path, ruta):
    d = _doc("manifiesto_vuelo_fx.json")
    d["archivos_salida"] = [{"ruta": ruta, "sha256": "0" * 64}]
    with pytest.raises(ai.ErrorIngesta, match="insegura"):
        ai.ingerir(_escribir(tmp_path, d), procedencia=PROC)


def test_documentos_no_admitidos_se_rechazan(tmp_path):
    d = _doc("manifiesto_vuelo_fx.json")
    d.pop("esquema")  # manifiesto v0
    with pytest.raises(ai.ErrorIngesta, match="no admitido"):
        ai.ingerir(_escribir(tmp_path, d), procedencia=PROC)
    d["esquema"] = "aerogeo/otro@1"
    with pytest.raises(ai.ErrorIngesta, match="no admitido"):
        ai.ingerir(_escribir(tmp_path, d), procedencia=PROC)
    (tmp_path / "x.json").write_text("no es json", encoding="utf-8")
    with pytest.raises(ai.ErrorIngesta, match="no es JSON"):
        ai.ingerir(tmp_path / "x.json", procedencia=PROC)
    incompleto = _doc("plano_local_fx.json")
    incompleto.pop("marco")
    with pytest.raises(ai.ErrorIngesta, match="faltan campos"):
        ai.ingerir(_escribir(tmp_path, incompleto), procedencia=PROC)
    mala = copy.deepcopy(_doc("plano_local_fx.json"))
    mala["huella_sha256"] = "XYZ"
    with pytest.raises(ai.ErrorIngesta, match="huella"):
        ai.ingerir(_escribir(tmp_path, mala), procedencia=PROC)


@pytest.mark.parametrize(
    "proc",
    [
        {},
        {"tipo": "ARBOL", "version": "1", "sha256": "no"},
        {"tipo": "OTRO", "version": "1", "sha256": "ab" * 32},
        {"tipo": "WHEEL", "version": " ", "sha256": "ab" * 32},
    ],
)
def test_sin_procedencia_completa_no_se_ingiere(proc):
    with pytest.raises(ai.ErrorIngesta):
        ai.ingerir(FX / "plano_local_fx.json", procedencia=proc)


def test_sha256_arbol_es_determinista_y_sensible_al_contenido(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "m.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "b.txt").write_text("hola", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "m.pyc").write_bytes(b"\x00")
    h1 = ai.sha256_arbol(tmp_path)
    assert h1 == ai.sha256_arbol(tmp_path)
    (tmp_path / "__pycache__" / "m.pyc").write_bytes(b"\x01")  # los cachés no entran
    assert ai.sha256_arbol(tmp_path) == h1
    (tmp_path / "b.txt").write_text("hola!", encoding="utf-8")
    assert ai.sha256_arbol(tmp_path) != h1


def test_el_adaptador_no_importa_codigo_de_aerogeo():
    arbol = ast.parse(Path(ai.__file__).read_text(encoding="utf-8"))
    importados = {
        n.module if isinstance(n, ast.ImportFrom) else a.name
        for n in ast.walk(arbol)
        if isinstance(n, (ast.Import, ast.ImportFrom))
        for a in (n.names if isinstance(n, ast.Import) else [n])
    }
    assert not any(m and m.split(".")[0].lower() == "aerogeo" for m in importados)


# --- Bloque aditivo `descargas` (ADR 0044): procedencia de descargas de proveedores; todo sintético ---
SHA_A, SHA_B, SHA_CAT = "a1" * 32, "b2" * 32, "c3" * 32


def _descarga(prev, **cambios):
    r = {
        "proveedor": "proveedor_fx",
        "tipo": "bia",
        "url": "https://proveedor.invalid/datos/archivo_fx.bsx",
        "host": "proveedor.invalid",
        "hora": "2026-01-01T00:00:00+00:00",
        "estado_http": 200,
        "tamano_bytes": 10,
        "sha256_bruto": SHA_A,
        "sha256_contenido": SHA_B,
        "resultado": "importado",
        "codigo_error": None,
        "version_catalogo": SHA_CAT,
        "ya_existia": False,
        "prev_sha": prev,
    }
    r.update(cambios)
    return r


def _cadena_de_dos():
    r1 = _descarga("0" * 64)
    r2 = _descarga(ai._sha_linea_auditoria(r1), tipo="sp3", sha256_bruto=SHA_B)
    return [r1, r2]


def _con_descargas(tmp_path, descargas):
    d = _doc("manifiesto_vuelo_fx.json")
    d["descargas"] = descargas
    return _escribir(tmp_path, d)


def test_manifiesto_con_dos_descargas_encadenadas_lleva_procedencia(tmp_path):
    r = ai.ingerir(_con_descargas(tmp_path, _cadena_de_dos()), procedencia=PROC)
    desc = r["candidato"]["descargas"]
    assert desc["cadena"] == {"registros": 2, "verificada": True}
    assert [x["tipo"] for x in desc["registros"]] == ["bia", "sp3"]
    assert desc["registros"][0]["sha256_contenido"] == SHA_B
    # Sigue siendo candidato: la procedencia de descargas no sube el estado.
    assert r["estado"] == "CANDIDATO" and r["estado_georreferencia"] == "PENDIENTE_DECLARAR"
    assert any("descargas" in a for a in r["avisos"])
    assert len(r["que_no_demuestra"]) == len(ai.QUE_NO_DEMUESTRA) + len(
        ai.QUE_NO_DEMUESTRAN_DESCARGAS
    )


def test_una_sola_descarga_no_verifica_cadena_y_un_rechazo_admite_sha_nulos(tmp_path):
    rechazo = _descarga(
        "0" * 64,
        resultado="rechazado",
        codigo_error="descarga-estado-http",
        estado_http=404,
        tamano_bytes=None,
        sha256_bruto=None,
        sha256_contenido=None,
        ya_existia=None,
    )
    r = ai.ingerir(_con_descargas(tmp_path, [rechazo]), procedencia=PROC)
    assert r["candidato"]["descargas"]["cadena"] == {"registros": 1, "verificada": False}
    assert r["candidato"]["descargas"]["registros"][0]["codigo_error"] == "descarga-estado-http"
    # Control negativo: SHA nulos solo se admiten en un rechazo.
    with pytest.raises(ai.ErrorDescargas, match="descargas-sha-mal-formado"):
        ai.ingerir(
            _con_descargas(tmp_path, [{**rechazo, "resultado": "importado"}]), procedencia=PROC
        )


def test_manifiesto_sin_descargas_se_ingiere_como_antes():
    r = ai.ingerir(FX / "manifiesto_vuelo_fx.json", procedencia=PROC)
    assert "descargas" not in r["candidato"]
    assert r["que_no_demuestra"] == list(ai.QUE_NO_DEMUESTRA)
    assert not any("descargas" in a for a in r["avisos"])


def _rechaza(tmp_path, descargas, codigo):
    with pytest.raises(ai.ErrorDescargas) as e:
        ai.ingerir(_con_descargas(tmp_path, descargas), procedencia=PROC)
    assert e.value.codigo == codigo, str(e.value)
    return e.value


@pytest.mark.parametrize(
    ("url", "codigo"),
    [
        ("https://usuario:s3cretoFX@proveedor.invalid/x.bsx", "descargas-url-no-publica"),
        ("https://usuario@proveedor.invalid/x.bsx", "descargas-url-no-publica"),
        ("https://proveedor.invalid/x.bsx?token=ABC", "descargas-url-no-publica"),
        ("https://proveedor.invalid/x.bsx#frag", "descargas-url-no-publica"),
        ("ftp://proveedor.invalid/x.bsx", "descargas-esquema-no-admitido"),
        ("file:///x.bsx", "descargas-esquema-no-admitido"),
    ],
)
def test_url_no_publica_o_esquema_no_admitido_se_rechaza(tmp_path, url, codigo):
    e = _rechaza(tmp_path, [_descarga("0" * 64, url=url)], codigo)
    # El mensaje no repite el valor de la URL (podría ser un secreto).
    assert "s3cretoFX" not in str(e) and "ABC" not in str(e)


@pytest.mark.parametrize(
    "campo", ["sha256_bruto", "sha256_contenido", "version_catalogo", "prev_sha"]
)
@pytest.mark.parametrize("malo", ["XYZ", "A1" * 32, "a1" * 31])
def test_sha_mal_formado_se_rechaza(tmp_path, campo, malo):
    _rechaza(tmp_path, [_descarga("0" * 64, **{campo: malo})], "descargas-sha-mal-formado")


def test_resultado_desconocido_se_rechaza(tmp_path):
    _rechaza(
        tmp_path, [_descarga("0" * 64, resultado="aceptado")], "descargas-resultado-desconocido"
    )


def test_falta_de_campo_y_campo_extra_se_rechazan(tmp_path):
    r = _descarga("0" * 64)
    r.pop("host")
    _rechaza(tmp_path, [r], "descargas-campo-faltante")
    _rechaza(tmp_path, [_descarga("0" * 64, clave_de_acceso="x")], "descargas-campo-no-permitido")


def test_hora_sin_zona_y_codigo_de_error_inestable_se_rechazan(tmp_path):
    _rechaza(tmp_path, [_descarga("0" * 64, hora="2026-01-01T00:00:00")], "descargas-hora-invalida")
    _rechaza(
        tmp_path,
        [_descarga("0" * 64, codigo_error="Falló la descarga")],
        "descargas-campo-invalido",
    )


def test_cadena_prev_sha_alterada_se_rechaza(tmp_path):
    r1, r2 = _cadena_de_dos()
    r1["tamano_bytes"] = 11  # se altera el primer registro: el prev_sha del segundo ya no calza
    e = _rechaza(tmp_path, [r1, r2], "descargas-cadena-rota")
    assert "descargas[1]" in str(e)
    _rechaza(tmp_path, [_cadena_de_dos()[0], _descarga("f" * 64)], "descargas-cadena-rota")


@pytest.mark.parametrize("malo", [{"a": 1}, "texto", 3, None])
def test_descargas_que_no_es_lista_se_rechaza(tmp_path, malo):
    _rechaza(tmp_path, malo, "descargas-no-es-lista")


def test_registro_que_no_es_objeto_se_rechaza(tmp_path):
    _rechaza(tmp_path, ["texto"], "descargas-registro-invalido")


def test_descargas_es_un_error_de_ingesta_y_no_cambia_el_estado(tmp_path):
    # El rechazo es un ErrorIngesta (compatibilidad con quien ya captura el error del módulo).
    assert issubclass(ai.ErrorDescargas, ai.ErrorIngesta)
    with pytest.raises(ai.ErrorIngesta):
        ai.ingerir(
            _con_descargas(tmp_path, [_descarga("0" * 64, url="ftp://a.invalid/x")]),
            procedencia=PROC,
        )
    ok = ai.ingerir(_con_descargas(tmp_path, _cadena_de_dos()), procedencia=PROC)
    assert ok["estado_georreferencia"] == "PENDIENTE_DECLARAR"


@pytest.mark.parametrize(
    "campo", ["sha256_bruto", "sha256_contenido", "version_catalogo", "prev_sha"]
)
def test_sha_con_salto_de_linea_final_se_rechaza(tmp_path, campo):
    _rechaza(
        tmp_path, [_descarga("0" * 64, **{campo: "a" * 64 + "\n"})], "descargas-sha-mal-formado"
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://h.org/a b",
        "https://h.org/a\n",
        "https://h.org/a\r",
        "https://h.org/a\x00",
        "https://h.org/a\t",
    ],
)
def test_url_con_espacios_o_control_se_rechaza(tmp_path, url):
    _rechaza(tmp_path, [_descarga("0" * 64, url=url, host="h.org")], "descargas-url-invalida")


def test_host_distinto_al_de_la_url_se_rechaza_y_mayusculas_se_aceptan(tmp_path):
    _rechaza(tmp_path, [_descarga("0" * 64, host="otro.invalid")], "descargas-host-no-coincide")
    # Criterio: host sin puerto, sin distinguir mayúsculas (la url con puerto o IPv6 se contrasta por hostname).
    ok = [
        _descarga("0" * 64, host="PROVEEDOR.Invalid"),
    ]
    ai.ingerir(_con_descargas(tmp_path, ok), procedencia=PROC)
    con_puerto = [_descarga("0" * 64, url="https://proveedor.invalid:8443/x.bsx")]
    ai.ingerir(_con_descargas(tmp_path, con_puerto), procedencia=PROC)
    ipv6 = [_descarga("0" * 64, url="https://[2001:db8::1]/x.bsx", host="2001:db8::1")]
    ai.ingerir(_con_descargas(tmp_path, ipv6), procedencia=PROC)
