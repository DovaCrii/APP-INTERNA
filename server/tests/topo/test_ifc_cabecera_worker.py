"""Adaptador ifcopenshell del worker (R-T3). Se omite si ifcopenshell no está en el entorno (solo en `geo`)."""

import hashlib
import math

import pytest

pytest.importorskip("ifcopenshell")
import ifcopenshell  # noqa: E402
import ifcopenshell.api  # noqa: E402
from jej_worker import ifc_cabecera  # noqa: E402

EPSG_FX = "EPSG:65432"  # ficticio


def _base(esquema):
    f = ifcopenshell.file(schema=esquema)
    ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="FX")
    ifcopenshell.api.run("unit.assign_unit", f)  # milímetros por defecto de la API
    ifcopenshell.api.run("context.add_context", f, context_type="Model")
    return f


def _ifc2x3(tmp_path, nombre, sitio=None):
    """IFC2X3 mínimo escrito como texto STEP (la API exige usuario y aplicación en este esquema)."""
    extra = (
        f"#2=IFCSITE('0000000000000000000002',$,'Sitio',$,$,$,$,$,.ELEMENT.,{sitio},$,$,$);\n"
        if sitio
        else ""
    )
    ruta = tmp_path / nombre
    ruta.write_text(
        "ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');\n"
        "FILE_NAME('x.ifc','2026-12-10T00:00:00',(''),(''),'','','');\nFILE_SCHEMA(('IFC2X3'));\nENDSEC;\nDATA;\n"
        "#1=IFCPROJECT('0000000000000000000001',$,'FX',$,$,$,$,$,$);\n"
        + extra
        + "ENDSEC;\nEND-ISO-10303-21;\n",
        encoding="utf-8",
    )
    return ruta


def _sitio(f, nombre, lat, lon):
    s = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcSite", name=nombre)
    s.RefLatitude, s.RefLongitude = lat, lon
    return s


def _escribir(f, tmp_path, nombre):
    ruta = tmp_path / nombre
    f.write(str(ruta))
    return ruta


def test_ifc4_con_conversion_da_giro_30_y_sha_coincide(tmp_path):
    f = _base("IFC4")
    ifcopenshell.api.run("georeference.add_georeferencing", f)
    ifcopenshell.api.run(
        "georeference.edit_georeferencing", f,
        projected_crs={"Name": EPSG_FX},
        coordinate_operation={
            "Eastings": 1000.0, "Northings": 2000.0, "OrthogonalHeight": 5.0,
            "XAxisAbscissa": math.cos(math.radians(30)), "XAxisOrdinate": math.sin(math.radians(30)), "Scale": 1.0,
        },
    )  # fmt: skip
    ruta = _escribir(f, tmp_path, "a.ifc")
    r = ifc_cabecera.leer_georreferencia(ruta)
    assert r["via"] == "IfcMapConversion" and r["esquema"] == "IFC4"
    c = r["conversiones"][0]
    assert c["giro_deg"] == pytest.approx(30.0, abs=1e-9)
    assert (c["este"], c["norte"], c["altura"], c["escala"]) == (1000.0, 2000.0, 5.0, 1.0)
    assert (
        c["epsg"] == 65432 and c["crs"]["metros_por_unidad_mapa"] is None
    )  # MapUnit ausente: no se supone
    assert r["sha256"] == hashlib.sha256(ruta.read_bytes()).hexdigest()
    assert r["metros_por_unidad_local"] == pytest.approx(
        0.001
    )  # unidad local declarada: mm, no se supone m


def test_ifc2x3_sin_conversion_da_via_vacia_sin_excepcion(tmp_path):
    r = ifc_cabecera.leer_georreferencia(_ifc2x3(tmp_path, "b.ifc"))
    assert r["esquema"] == "IFC2X3" and r["via"] == "" and r["conversiones"] == []


def test_solo_ifcsite_con_latitud_negativa_conserva_el_signo(tmp_path):
    # IfcSite en IFC2X3: RefLatitude y RefLongitude son los atributos 9 y 10 (signo en el control del original)
    r = ifc_cabecera.leer_georreferencia(
        _ifc2x3(tmp_path, "c.ifc", sitio="(0,-30,0),(-70,-40,-30)")
    )
    s = r["sitios"][0]
    assert r["via"] == "IfcSite" and s["latitud"] == pytest.approx(-0.5)
    assert s["longitud"] == pytest.approx(-(70 + 40 / 60 + 30 / 3600)) and s["situa"] is True


def test_sitio_en_cero_no_situa_y_archivo_ilegible_no_levanta(tmp_path):
    f = _base("IFC4")
    _sitio(f, "Marcador", (0, 0, 0, 0), (0, 0, 0, 0))
    r = ifc_cabecera.leer_georreferencia(_escribir(f, tmp_path, "d.ifc"))
    assert r["via"] == "" and r["sitios"][0]["situa"] is False
    malo = tmp_path / "e.ifc"
    malo.write_bytes(b"no es un ifc")
    assert "error" in ifc_cabecera.leer_georreferencia(malo)
    assert "error" in ifc_cabecera.leer_georreferencia(tmp_path / "no_existe.ifc")
