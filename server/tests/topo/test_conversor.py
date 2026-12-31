"""Conversor de las cargas web (encargo 66, T6; ADR 0055). Datos FIXTURE.

La vigilancia (plazo, cancelación, disco, reinicio) corre sin PDAL, con un hijo de prueba. La conversión en sí
necesita el entorno `geo` y usa un convertidor de prueba.
"""

from __future__ import annotations

import json
import sys
import time
import uuid

import pytest
from jej_worker import conversor

# hijo de prueba: deja restos y se queda esperando, o sale con un código
_DUERME = "import pathlib,sys,time; pathlib.Path(sys.argv[1],'resto.laz').write_bytes(b'x'); time.sleep(60)"
_MUERE = "import sys; sys.exit(137)"


@pytest.fixture
def cfg(tmp_path):
    return {
        "cargas": tmp_path / "cargas",
        "conversion": tmp_path / "conversion",
        "convertidor": tmp_path / "PotreeConverter",
        "version_convertidor": "FIXTURE",
        "plazo_s": 60,
        "reserva_bytes": 0,
    }


def orden(cfg, tipo="NUBE", archivo="original.laz", **cambios) -> tuple:
    ident = str(uuid.uuid4())
    datos = {
        "id": ident, "tipo": tipo, "archivo": archivo, "es_fixture": True,
        "id_paquete": f"CARGA-{ident.upper()}", "nombre_origen": "patio <b>.laz",
        "unidad": {"nombre": "metro", "factor_a_m": 1.0, "fuente": "FIXTURE"},
    }  # fmt: skip
    datos.update(cambios)
    ruta = cfg["cargas"] / "ordenes" / f"{ident}.json"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    return ruta, datos


def hijo(codigo):
    return lambda ruta: [
        sys.executable,
        "-c",
        codigo,
        str(ruta.parents[2] / "conversion" / ruta.stem),
    ]


def resultado(cfg, ruta) -> dict:
    return json.loads((cfg["conversion"] / ruta.stem / "resultado.json").read_text("utf-8"))


def restos(cfg, ruta) -> set:
    return {p.name for p in (cfg["conversion"] / ruta.stem).iterdir()}


def test_plazo_vencido_termina_y_no_deja_restos(cfg):
    ruta, _ = orden(cfg)
    cfg["plazo_s"] = 2
    antes = time.monotonic()
    assert conversor.atender(cfg, hijo(_DUERME))["codigo"] == "PLAZO"
    assert time.monotonic() - antes < 30
    assert restos(cfg, ruta) == {"resultado.json"}


def test_disco_bajo_la_reserva_corta(cfg):
    ruta, _ = orden(cfg)
    cfg["reserva_bytes"] = 2**62
    assert conversor.atender(cfg, hijo(_DUERME))["codigo"] == "DISCO"
    assert restos(cfg, ruta) == {"resultado.json"}


def test_orden_retirada_cancela(cfg, monkeypatch):
    ruta, _ = orden(cfg)
    monkeypatch.setattr(conversor.time, "sleep", lambda s: ruta.unlink(missing_ok=True))
    assert conversor.atender(cfg, hijo(_DUERME))["codigo"] == "CANCELADA"
    assert restos(cfg, ruta) == {"resultado.json"}


def test_hijo_muerto_sin_motivo_es_falta_de_memoria(cfg):
    ruta, _ = orden(cfg)
    assert conversor.atender(cfg, hijo(_MUERE))["codigo"] == "MEMORIA"
    assert resultado(cfg, ruta)["ok"] is False


def test_no_se_repite_sola_y_lo_interrumpido_falla(cfg):
    ruta, _ = orden(cfg)
    a_medias = cfg["conversion"] / ruta.stem
    a_medias.mkdir(parents=True)
    (a_medias / "tmp123").mkdir()
    assert conversor.atender(cfg, hijo(_MUERE)) is None  # ya tiene carpeta: no se toca
    conversor.recuperar(cfg)
    assert resultado(cfg, ruta)["codigo"] == "INTERRUMPIDA"
    assert restos(cfg, ruta) == {"resultado.json"}
    assert conversor.atender(cfg, hijo(_MUERE)) is None


@pytest.mark.parametrize(
    "cambios",
    [
        {"archivo": "../../etc/passwd"},
        {"archivo": "patio.laz"},
        {"id_paquete": "OTRO"},
        {"tipo": "OCTREE"},
        {"id": str(uuid.uuid4())},
    ],
)
def test_orden_manipulada_se_rechaza(cfg, cambios):
    ruta, _ = orden(cfg, **cambios)
    with pytest.raises(ValueError):
        conversor.leer_orden(ruta)


def test_sin_alguna_variable_no_inicia():
    completo = {n: "1" for n in conversor._VARIABLES}
    assert conversor.configuracion(completo)["plazo_s"] == 1
    for falta in conversor._VARIABLES:
        with pytest.raises(conversor.SinConfiguracion, match=falta):
            conversor.configuracion({k: v for k, v in completo.items() if k != falta})
    with pytest.raises(conversor.SinConfiguracion):
        conversor.configuracion({**completo, "CONVERSION_PLAZO_S": "0"})


# --- con PDAL o IfcOpenShell (entorno geo) ------------------------------------------------------


def _con_original(cfg, datos, origen) -> None:
    destino = cfg["cargas"] / "originales" / datos["id"] / datos["archivo"]
    destino.parent.mkdir(parents=True)
    destino.write_bytes(origen.read_bytes())
    cfg["convertidor"].write_bytes(b"FIXTURE")
    (cfg["conversion"] / datos["id"]).mkdir(parents=True)


def test_nube_deja_el_paquete_con_las_etapas_y_el_nombre_de_la_persona(cfg, tmp_path):
    pytest.importorskip("pdal")
    from tests.topo.test_preparar_nube import _nube, falso_convertidor

    ruta, datos = orden(cfg)
    _con_original(cfg, datos, _nube(tmp_path))
    etapas = []
    m = conversor.convertir_orden(
        datos, cfg, cfg["conversion"] / datos["id"], convertir=falso_convertidor(),
        al_avanzar=etapas.append,
    )  # fmt: skip
    assert etapas == ["MIDIENDO", "AJUSTANDO", "CREANDO_OCTREE", "COMPROBANDO"]
    assert m["id"] == datos["id_paquete"] and m["origen"]["nombre"] == "patio <b>.laz"
    assert (cfg["conversion"] / datos["id"] / "paquete" / "paquete.json").is_file()


def test_nodo_corrupto_deja_motivo_y_ningun_paquete(cfg, tmp_path):
    pytest.importorskip("pdal")
    from tests.topo.test_preparar_nube import _nube, _quitar_uno, falso_convertidor

    ruta, datos = orden(cfg)
    _con_original(cfg, datos, _nube(tmp_path))
    assert conversor.ejecutar_hijo(ruta, cfg, convertir=falso_convertidor(_quitar_uno)) == 1
    trabajo = cfg["conversion"] / datos["id"]
    assert json.loads((trabajo / "error.json").read_text("utf-8"))["codigo"] == "CONVERSION"
    assert not (trabajo / "paquete").exists()


def test_archivo_que_no_es_nube_es_error_de_entrada(cfg, tmp_path):
    pytest.importorskip("pdal")
    ruta, datos = orden(cfg)
    falso = tmp_path / "falso.laz"
    falso.write_bytes(b"LASF" + b"\0" * 100)
    _con_original(cfg, datos, falso)
    assert conversor.ejecutar_hijo(ruta, cfg) == 1
    error = json.loads((cfg["conversion"] / datos["id"] / "error.json").read_text("utf-8"))
    assert error["codigo"] == "ENTRADA"
