"""ingreso (G1-T6): la cabecera sugiere, nunca declara ni valida. Códigos EPSG sintéticos."""

import copy

import pytest
from jej_kernel import contratos, georref_estado
from jej_topo import cabecera, ingreso

from .constructor import las_bytes, tiff_bytes

EPSG_FX = 65432  # sintético (cabe en los 16 bits de la geoclave): se trata como código ficticio
EPSG_OTRO_FX = 65433


def _cab(tmp_path, datos, nombre="a.las"):
    ruta = tmp_path / nombre
    ruta.write_bytes(datos)
    return cabecera.leer_cabecera(ruta)


def test_las_con_epsg_sugiere_caso_a_con_confirmacion_y_sigue_pendiente(tmp_path):
    s = ingreso.sugerir_declaracion(_cab(tmp_path, las_bytes(epsg=EPSG_FX)))
    assert s["caso_sugerido"] == "A" and s["requiere_confirmacion"] is True
    assert s["requiere_decision_humana"] is False
    assert s["estado_georreferencia"] == "PENDIENTE_DECLARAR"
    assert s["crs_horizontal_sugerido"]["epsg"] == EPSG_FX
    assert s["crs_horizontal_sugerido"]["estado"] == "POR_VERIFICAR"
    assert len(s["levantamiento_sha256"]) == 64


def test_las_sin_epsg_exige_decision_humana_y_no_infiere(tmp_path):
    s = ingreso.sugerir_declaracion(_cab(tmp_path, las_bytes(epsg=None)))
    assert s["caso_sugerido"] is None and s["crs_horizontal_sugerido"] is None
    assert s["requiere_decision_humana"] is True and s["requiere_confirmacion"] is False
    assert s["estado_georreferencia"] == "PENDIENTE_DECLARAR"


def test_wkt_sin_codigo_no_se_convierte_en_sugerencia(tmp_path):
    s = ingreso.sugerir_declaracion(
        _cab(tmp_path, las_bytes(epsg=None, wkt='PROJCS["FIXTURE: CRS sintético"]'))
    )
    assert s["caso_sugerido"] is None and s["requiere_decision_humana"] is True


def test_geotiff_con_epsg_tambien_solo_sugiere(tmp_path):
    s = ingreso.sugerir_declaracion(_cab(tmp_path, tiff_bytes(epsg=EPSG_FX), "a.tif"))
    assert s["caso_sugerido"] == "A" and s["estado_georreferencia"] == "PENDIENTE_DECLARAR"


@pytest.mark.parametrize("epsg", [EPSG_FX, None])
def test_ninguna_salida_devuelve_vinculado_ni_validado(tmp_path, epsg):
    s = ingreso.sugerir_declaracion(_cab(tmp_path, las_bytes(epsg=epsg)))
    assert s["estado_georreferencia"] not in ("VINCULADO", "EPSG_VALIDADO", "EPSG_DECLARADO")
    assert (
        "VALIDADO" not in repr(s["estado_georreferencia"])
        and s["estado_georreferencia"] in georref_estado.ESTADOS
    )


def test_aviso_si_el_crs_de_la_cabecera_difiere_del_declarado(tmp_path):
    marco = contratos.cargar_json(
        contratos.DIR_FIXTURES / "georref" / "marco_epsg_declarado_fx.json"
    )
    marco["crs_horizontal"]["epsg"] = EPSG_FX
    igual = _cab(tmp_path, las_bytes(epsg=EPSG_FX))
    assert ingreso.avisos_de_cabecera(igual, marco) == []  # control negativo
    otra = _cab(tmp_path, las_bytes(epsg=EPSG_OTRO_FX), "b.las")
    assert ingreso.avisos_de_cabecera(otra, marco) == [
        "El CRS de la cabecera difiere del declarado"
    ]
    sin_epsg = copy.deepcopy(marco)
    sin_epsg["crs_horizontal"]["epsg"] = None
    assert ingreso.avisos_de_cabecera(otra, sin_epsg) == []
