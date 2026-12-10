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


# --- IFC (R-T4): la sugerencia nunca es estado ---


def _conv(**kw):
    base = {"este": 1000.0, "norte": 2000.0, "altura": 5.0, "escala": 1.0, "eje_x": [1.0, 0.0], "giro_deg": 0.0,
            "sistema": "EPSG:65432", "epsg": 65432, "crs": None}  # fmt: skip
    base.update(kw)
    return base


IFC4_EPSG = {"sha256": "a" * 64, "metros_por_unidad_local": 0.001, "via": "IfcMapConversion",
             "conversiones": [_conv()], "sitios": []}  # fmt: skip
IFC4_SIN_EPSG = {**IFC4_EPSG, "conversiones": [_conv(sistema="UTM 19S", epsg=None)]}
IFC2X3 = {
    "sha256": "b" * 64,
    "metros_por_unidad_local": 1.0,
    "via": "",
    "conversiones": [],
    "sitios": [],
}
SOLO_SITE = {
    **IFC2X3,
    "via": "IfcSite",
    "sitios": [{"nombre": "S", "latitud": -0.5, "longitud": 1.0, "situa": True}],
}


def test_ifc4_con_epsg_sugiere_caso_c_con_vinculo_informativo():
    s = ingreso.sugerir_declaracion_ifc(IFC4_EPSG)
    assert s["caso_sugerido"] == "C" and s["estado_georreferencia"] == "PENDIENTE_DECLARAR"
    assert s["requiere_confirmacion"] is True and s["requiere_puntos_comprobacion"] is True
    assert s["vinculo_declarado_en_archivo"]["epsg"] == 65432
    assert (
        "El vínculo del IFC lo declara el archivo: requiere puntos de comprobación" in s["avisos"]
    )
    assert s["crs_horizontal_sugerido"] is None  # R5: no se sugiere EPSG horizontal


def test_ifc4_sin_epsg_tambien_caso_c_sin_codigo():
    s = ingreso.sugerir_declaracion_ifc(IFC4_SIN_EPSG)
    assert s["caso_sugerido"] == "C" and s["vinculo_declarado_en_archivo"]["epsg"] is None


def test_ifc2x3_y_solo_ifcsite_exigen_decision_humana():
    for info in (IFC2X3, SOLO_SITE):
        s = ingreso.sugerir_declaracion_ifc(info)
        assert s["caso_sugerido"] is None and s["requiere_decision_humana"] is True
        assert (
            s["vinculo_declarado_en_archivo"] is None and s["requiere_puntos_comprobacion"] is False
        )
    assert "solo trae IfcSite" in " ".join(ingreso.sugerir_declaracion_ifc(SOLO_SITE)["avisos"])


def test_scale_ausente_se_avisa_y_error_de_lectura_no_levanta():
    s = ingreso.sugerir_declaracion_ifc({**IFC4_EPSG, "conversiones": [_conv(escala=None)]})
    assert s["vinculo_declarado_en_archivo"]["escala"] is None and any(
        "Scale" in a for a in s["avisos"]
    )
    e = ingreso.sugerir_declaracion_ifc({"error": "no se pudo abrir el IFC: x"})
    assert (
        e["requiere_decision_humana"] is True and e["estado_georreferencia"] == "PENDIENTE_DECLARAR"
    )


def test_ninguna_salida_ifc_contiene_vinculado_ni_validado():
    import json

    casos = [IFC4_EPSG, IFC4_SIN_EPSG, IFC2X3, SOLO_SITE, {"error": "x"}]
    for info in casos:
        texto = json.dumps(ingreso.sugerir_declaracion_ifc(info), ensure_ascii=False)
        assert (
            "VINCULADO" not in texto
            and "EPSG_VALIDADO" not in texto
            and "EPSG_DECLARADO" not in texto
        )
