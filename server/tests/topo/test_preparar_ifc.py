"""E42-T4 (ADR 0048): IFC -> paquete 3D Tiles. Modelos 100 % sintéticos y tolerancias FIXTURE.

Necesita IfcOpenShell (entorno `geo`). La desviación de las curvas se mide sobre el GLB publicado.
"""

import json
import math
import struct

import numpy as np
import pytest

ifcopenshell = pytest.importorskip("ifcopenshell")
pytest.importorskip("ifcopenshell.geom")
from jej_kernel import contratos  # noqa: E402
from jej_worker.preparar import ifc, nube  # noqa: E402

TOL_M = 0.001  # FIXTURE
TOL_RAD = math.radians(20)  # FIXTURE


class Modelo:
    """IFC mínimo con cilindros verticales. `k` = unidades del archivo por metro."""

    def __init__(self, *, milimetros=False, unidad=True):
        self.f = ifcopenshell.file(schema="IFC4")
        self.k = 1000.0 if milimetros else 1.0
        self.eje = self.lugar((0, 0, 0))
        self.ctx = self.e(
            "IfcGeometricRepresentationContext",
            ContextType="Model",
            CoordinateSpaceDimension=3,
            WorldCoordinateSystem=self.eje,
            Precision=1e-5,
        )
        unidades = None
        if unidad:
            largo = self.e(
                "IfcSIUnit",
                UnitType="LENGTHUNIT",
                Name="METRE",
                Prefix="MILLI" if milimetros else None,
            )
            unidades = self.e("IfcUnitAssignment", Units=[largo])
        self.e(
            "IfcProject",
            GlobalId=ifcopenshell.guid.new(),
            UnitsInContext=unidades,
            RepresentationContexts=[self.ctx],
        )

    def e(self, clase, **kw):
        return self.f.create_entity(clase, **kw)

    def punto(self, xyz):
        return self.e("IfcCartesianPoint", Coordinates=[float(v) for v in xyz])

    def lugar(self, xyz_m):
        return self.e(
            "IfcAxis2Placement3D", Location=self.punto([v * getattr(self, "k", 1.0) for v in xyz_m])
        )

    def cilindro(self, diametro_m, alto_m, color=None):
        perfil = self.e("IfcCircleProfileDef", ProfileType="AREA", Radius=diametro_m / 2 * self.k)
        solido = self.e(
            "IfcExtrudedAreaSolid",
            SweptArea=perfil,
            Position=self.eje,
            ExtrudedDirection=self.e("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]),
            Depth=alto_m * self.k,
        )
        if color:
            rgb = self.e("IfcColourRgb", Red=color[0], Green=color[1], Blue=color[2])
            sombra = self.e("IfcSurfaceStyleShading", SurfaceColour=rgb, Transparency=color[3])
            estilo = self.e("IfcSurfaceStyle", Side="BOTH", Styles=[sombra])
            self.e("IfcStyledItem", Item=solido, Styles=[estilo])
        return solido

    def producto(self, clase, xyz_m, items, nombre=None, tipo="SweptSolid"):
        rep = self.e(
            "IfcShapeRepresentation",
            ContextOfItems=self.ctx,
            RepresentationIdentifier="Body",
            RepresentationType=tipo,
            Items=items,
        )
        return self.e(
            clase,
            GlobalId=ifcopenshell.guid.new(),
            Name=nombre,
            ObjectPlacement=self.e("IfcLocalPlacement", RelativePlacement=self.lugar(xyz_m)),
            Representation=self.e("IfcProductDefinitionShape", Representations=[rep]),
        )

    def columna(self, xyz_m=(0, 0, 0), diametro_m=1.0, alto_m=1.0, **kw):
        return self.producto("IfcColumn", xyz_m, [self.cilindro(diametro_m, alto_m)], **kw)

    def guardar(self, ruta):
        self.f.write(str(ruta))
        return ruta


def _preparar(tmp_path, modelo, **kw):
    args = {
        "id_paquete": "FX-PAQ-IFC-1",
        "es_fixture": True,
        "tolerancia_lineal_m": TOL_M,
        "tolerancia_angular_rad": TOL_RAD,
        "fuente_tolerancias": "FIXTURE",
        "elementos_por_bloque": 500,
    }
    origen = modelo.guardar(tmp_path / "nave_fx.ifc")
    return ifc.preparar(origen, tmp_path / "salida" / "paq", **(args | kw))


def _json(tmp_path, ruta):
    return json.loads((tmp_path / "salida" / "paq" / ruta).read_text(encoding="utf-8"))


def _primitivas(tmp_path, manifiesto):
    """(número de elemento por vértice, vértices en coordenadas del modelo, triángulos, material)."""
    raiz = _json(tmp_path, "tileset.json")["root"]
    origen = np.array(manifiesto["origen_local_m"])
    for hijo in raiz["children"]:
        datos = (tmp_path / "salida" / "paq" / hijo["content"]["uri"]).read_bytes()
        assert datos[:4] == b"glTF" and struct.unpack_from("<I", datos, 8)[0] == len(datos)
        largo = struct.unpack_from("<I", datos, 12)[0]
        doc = json.loads(datos[20 : 20 + largo])
        binario = datos[28 + largo :]

        def leer(i, doc=doc, binario=binario):
            a = doc["accessors"][i]
            v = doc["bufferViews"][a["bufferView"]]
            tipo = "<u4" if a["componentType"] == 5125 else "<f4"
            x = np.frombuffer(binario, tipo, v["byteLength"] // 4, v["byteOffset"])
            return x.reshape(-1, 3) if a["type"] == "VEC3" else x

        traslacion = np.array(hijo["transform"][12:15])
        for p in doc["meshes"][0]["primitives"]:
            y = leer(p["attributes"]["POSITION"]).astype(np.float64)
            z_arriba = np.stack([y[:, 0], -y[:, 2], y[:, 1]], axis=1)
            yield (
                leer(p["attributes"]["_FEATURE_ID_0"]),
                z_arriba + traslacion + origen,
                leer(p["indices"]).reshape(-1, 3),
                doc["materials"][p["material"]],
            )


def _desviacion_mm(vertices, caras, centro, radio):
    """Mayor separación entre las caras laterales y el cilindro verdadero (puntos medios de arista)."""
    peor = 0.0
    for cara in caras:
        p = vertices[cara]
        if np.ptp(p[:, 2]) < 1e-3:  # tapas: planas
            continue
        for i, j in ((0, 1), (1, 2), (2, 0)):
            medio = (p[i] + p[j]) / 2
            peor = max(peor, abs(radio - math.dist(medio[:2], centro)))
    return peor * 1000


@pytest.mark.parametrize("milimetros", [False, True])
@pytest.mark.parametrize("diametro", [0.1, 1.0])
def test_desviacion_de_cilindros_dentro_de_la_tolerancia(tmp_path, diametro, milimetros):
    m = Modelo(milimetros=milimetros)
    m.columna((10, 20, 0), diametro_m=diametro)
    r = _preparar(tmp_path, m)
    ((_, v, caras, _),) = _primitivas(tmp_path, r)
    assert 0 < _desviacion_mm(v, caras, (10, 20), diametro / 2) <= 1.0
    assert r["origen"]["unidad_lineal"]["factor_a_m"] == (0.001 if milimetros else 1.0)


def test_control_con_10_mm_la_desviacion_supera_1_mm(tmp_path):
    m = Modelo()
    m.columna((10, 20, 0), diametro_m=1.0)
    r = _preparar(tmp_path, m, tolerancia_lineal_m=0.010)
    ((_, v, caras, _),) = _primitivas(tmp_path, r)
    assert _desviacion_mm(v, caras, (10, 20), 0.5) > 1.0


def test_paquete_valido_con_parametros_tablas_y_color(tmp_path):
    m = Modelo()
    a = m.producto(
        "IfcColumn", (0, 0, 0), [m.cilindro(1.0, 3.0, color=(1.0, 0.5, 0.0, 0.25))], nombre="C1"
    )
    metro = m.e("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE", Prefix="CENTI")
    props = [
        m.e(
            "IfcPropertySingleValue",
            Name="Largo",
            NominalValue=m.e("IfcLengthMeasure", wrappedValue=2.5),
        ),
        m.e(
            "IfcPropertySingleValue",
            Name="Radio",
            NominalValue=m.e("IfcLengthMeasure", wrappedValue=50.0),
            Unit=metro,
        ),
        m.e("IfcPropertySingleValue", Name="Marca", NominalValue=m.e("IfcLabel", wrappedValue="X")),
    ]
    conjunto = m.e(
        "IfcPropertySet",
        GlobalId=ifcopenshell.guid.new(),
        Name="Pset_FIXTURE",
        HasProperties=props,
    )
    m.e(
        "IfcRelDefinesByProperties",
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=[a],
        RelatingPropertyDefinition=conjunto,
    )
    m.columna((5, 0, 0))
    r = _preparar(tmp_path, m, elementos_por_bloque=1)

    assert contratos.errores("viewer-package-1", _json(tmp_path, "paquete.json")) == []
    assert {x["ruta"] for x in r["archivos"]} == {
        "tileset.json",
        "elementos.json",
        "teselas/0.glb",
        "propiedades/0.json",
        "propiedades/1.json",
    }
    assert {p["nombre"]: p["valor"] for p in r["parametros"]} == {
        "tolerancia_lineal": TOL_M,
        "tolerancia_angular": TOL_RAD,
    }
    indice = _json(tmp_path, "elementos.json")["elementos"]
    numero = next(e["numero"] for e in indice if e["global_id"] == a.GlobalId)
    (conj,) = _json(tmp_path, f"propiedades/{numero}.json")["elementos"][0]["conjuntos"]
    unidades = {p["nombre"]: p["unidad"] for p in conj["propiedades"]}
    assert unidades == {"Largo": "m", "Radio": "cm", "Marca": None}
    primitivas = list(_primitivas(tmp_path, r))
    naranja = next(x for x in primitivas if x[3].get("alphaMode") == "BLEND")
    assert naranja[3]["pbrMetallicRoughness"]["baseColorFactor"] == pytest.approx(
        [1.0, 0.214041, 0.0, 0.75], abs=1e-5
    )
    assert {float(n) for x in primitivas for n in x[0]} == {0.0, 1.0}
    assert set(naranja[0].tolist()) == {float(numero)}


def test_omitidos_se_informan_y_el_conteo_cuadra(tmp_path):
    m = Modelo()
    m.columna()
    hueco = m.producto("IfcOpeningElement", (0, 0, 0), [m.cilindro(0.5, 1.0)])
    espacio = m.producto("IfcSpace", (0, 0, 0), [m.cilindro(3.0, 3.0)])
    linea = m.e("IfcPolyline", Points=[m.punto((0, 0, 0)), m.punto((1, 0, 0))])
    sin_caras = m.producto("IfcBeam", (0, 0, 0), [linea], tipo="Curve3D")
    r = _preparar(tmp_path, m)
    codigos = {o["global_id"]: o["codigo"] for o in r["ifc"]["omitidos"]}
    assert codigos[hueco.GlobalId] == "HUECO" and codigos[espacio.GlobalId] == "ESPACIO"
    assert codigos[sin_caras.GlobalId] in ("SIN_TRIANGULOS", "GEOMETRIA_FALLIDA")
    assert r["ifc"]["elementos_con_geometria_adim"] == 4
    assert r["ifc"]["elementos_publicados_adim"] + len(r["ifc"]["omitidos"]) == 4


def test_teselas_de_256_m_y_elemento_mayor_solo(tmp_path):
    m = Modelo()
    m.columna((0, 0, 0))
    m.columna((100, 0, 0))
    m.columna((900, 0, 0))
    m.columna((0, 500, 0), diametro_m=1.0, alto_m=300.0)
    r = _preparar(tmp_path, m)
    hijos = _json(tmp_path, "tileset.json")["root"]["children"]
    assert len(hijos) == 3
    lados = [[2 * h["boundingVolume"]["box"][i] for i in (3, 7, 11)] for h in hijos]
    (alta,) = [x for x in lados if max(x) > 256]  # el que mide más de 256 m va solo
    assert alta == pytest.approx([1.0, 1.0, 300.0], abs=0.01)
    assert r["ifc"]["distancia_max_al_origen_m"] == pytest.approx(150.0, abs=0.01)


def test_coordenadas_grandes_y_mapconversion_no_se_aplica(tmp_path):
    m = Modelo()
    m.columna((500_000.0, 6_300_000.0, 500.0))
    crs = m.e("IfcProjectedCRS", Name="FIXTURE:990000")
    m.e(
        "IfcMapConversion",
        SourceCRS=m.ctx,
        TargetCRS=crs,
        Eastings=1000.0,
        Northings=2000.0,
        OrthogonalHeight=30.0,
    )
    r = _preparar(tmp_path, m)
    assert r["origen"]["trae_crs"] is True
    assert r["origen_local_m"] == [499_999, 6_299_999, 500]
    ((_, v, caras, _),) = _primitivas(tmp_path, r)
    assert _desviacion_mm(v, caras, (500_000.0, 6_300_000.0), 0.5) <= 1.0
    assert v[:, 2].min() == pytest.approx(500.0, abs=1e-6)


@pytest.mark.parametrize(
    "cambio",
    [
        {"tolerancia_lineal_m": 0.0},
        {"tolerancia_angular_rad": float("nan")},
        {"fuente_tolerancias": " "},
        {"fuente_tolerancias": "Norma citada"},
        {"es_fixture": False},
        {"elementos_por_bloque": 0},
    ],
)
def test_parametros_invalidos_no_publican_nada(tmp_path, cambio):
    m = Modelo()
    m.columna()
    with pytest.raises(nube.EntradaInvalida):
        _preparar(tmp_path, m, **cambio)
    assert not (tmp_path / "salida").exists()


def test_las_tolerancias_no_tienen_valor_por_defecto():
    # solo tienen valor por defecto los dos opcionales que no son de cálculo (ADR 0055)
    assert ifc.preparar.__kwdefaults__ == {"nombre_origen": None, "al_avanzar": None}


def test_sin_unidad_de_longitud_se_rechaza(tmp_path):
    m = Modelo(unidad=False)
    m.columna()
    with pytest.raises(nube.EntradaInvalida, match="unidad"):
        _preparar(tmp_path, m)


class _Color:
    def __init__(self, *rgb):
        self.r, self.g, self.b = (lambda v=v: v for v in rgb)


class _Material:
    def __init__(self, diffuse):
        self.diffuse, self.transparency = diffuse, float("nan")


@pytest.mark.parametrize("difuso", [None, _Color(float("nan"), 0.5, 0.5)])
def test_color_ausente_o_no_finito_es_ilegible(difuso):
    assert ifc._color(_Material(difuso)) is None


@pytest.mark.parametrize(
    "n,texto",
    [
        (1, "1 elemento tiene partes sin color legible y se muestra en gris."),
        (2, "2 elementos tienen partes sin color legible y se muestran en gris."),
    ],
)
def test_concordancia_del_aviso_sin_color(n, texto):
    assert ifc._aviso_sin_color([{"sin_color": True}] * n + [{"sin_color": False}]) == [texto]


def test_material_sin_color_se_muestra_gris_y_se_avisa(tmp_path, monkeypatch):
    monkeypatch.setattr(ifc, "_color", lambda material: None)
    m = Modelo()
    m.columna()
    m.columna((5, 0, 0))
    r = _preparar(tmp_path, m)
    assert r["ifc"]["omitidos"] == []
    assert r["que_no_demuestra"][-1] == (
        "2 elementos tienen partes sin color legible y se muestran en gris."
    )
    for _, _, _, material in _primitivas(tmp_path, r):
        assert material["pbrMetallicRoughness"]["baseColorFactor"] == list(ifc.GRIS_SIN_COLOR)


def test_grilla_sin_caras_se_informa_como_sin_triangulos(tmp_path):
    m = Modelo()
    m.columna()

    def linea(a, b):
        return m.e("IfcPolyline", Points=[m.punto(a), m.punto(b)])

    u = m.e("IfcGridAxis", AxisTag="A", AxisCurve=linea((0, 0), (10, 0)), SameSense=True)
    v = m.e("IfcGridAxis", AxisTag="1", AxisCurve=linea((0, 0), (0, 10)), SameSense=True)
    curvas = m.e("IfcGeometricCurveSet", Elements=[u.AxisCurve, v.AxisCurve])
    rejilla = m.producto("IfcGrid", (0, 0, 0), [curvas], tipo="GeometricCurveSet")
    rejilla.UAxes, rejilla.VAxes = [u], [v]
    r = _preparar(tmp_path, m)
    assert [(o["global_id"], o["codigo"]) for o in r["ifc"]["omitidos"]] == [
        (rejilla.GlobalId, "SIN_TRIANGULOS")
    ]


def test_conjuntos_sin_nombre_no_se_mezclan(tmp_path):
    m = Modelo()
    col = m.columna()
    for nombre, propiedad in (("Pset_FIXTURE", "A"), (None, "B"), (None, "B")):
        valor = m.e("IfcLabel", wrappedValue=f"{nombre}-{propiedad}")
        conjunto = m.e(
            "IfcPropertySet",
            GlobalId=ifcopenshell.guid.new(),
            Name=nombre,
            HasProperties=[m.e("IfcPropertySingleValue", Name=propiedad, NominalValue=valor)],
        )
        m.e(
            "IfcRelDefinesByProperties",
            GlobalId=ifcopenshell.guid.new(),
            RelatedObjects=[col],
            RelatingPropertyDefinition=conjunto,
        )
    _preparar(tmp_path, m)
    conjuntos = _json(tmp_path, "propiedades/0.json")["elementos"][0]["conjuntos"]
    assert [(c["nombre"], [p["nombre"] for p in c["propiedades"]]) for c in conjuntos] == [
        ("(sin nombre en el IFC)", ["B"]),
        ("(sin nombre en el IFC)", ["B"]),
        ("Pset_FIXTURE", ["A"]),
    ]


def _sin_estilo_y_con_estilo(tmp_path):
    m = Modelo()
    sin = [
        m.producto(c, (5 * i, 0, 0), [m.cilindro(1.0, 1.0)])
        for i, c in enumerate(("IfcColumn", "IfcWall", "IfcBeam"))
    ]
    estilo = m.cilindro(1.0, 1.0, color=(1.0, 0.5, 0.0, 0.0))
    con = m.producto("IfcColumn", (20, 0, 0), [estilo])
    r = _preparar(tmp_path, m)
    numeros = {e["global_id"]: e["numero"] for e in _json(tmp_path, "elementos.json")["elementos"]}
    colores = {
        float(n): tuple(material["pbrMetallicRoughness"]["baseColorFactor"])
        for ids, _, _, material in _primitivas(tmp_path, r)
        for n in ids
    }
    return r, [colores[numeros[e.GlobalId]] for e in sin], colores[numeros[con.GlobalId]]


def test_sin_estilo_sale_gris_y_se_avisa(tmp_path):
    r, sin, con = _sin_estilo_y_con_estilo(tmp_path)
    assert sin == [pytest.approx(ifc.GRIS_SIN_COLOR)] * 3
    assert con == pytest.approx((1.0, 0.214041, 0.0, 1.0), abs=1e-5)
    assert r["que_no_demuestra"][-1] == (
        "3 elementos tienen partes sin color legible y se muestran en gris."
    )


def test_control_con_materiales_por_defecto_no_hay_gris(tmp_path, monkeypatch):
    import ifcopenshell.geom

    clase = type(ifcopenshell.geom.settings())
    original = clase.set

    def activada(self, nombre, valor):
        original(self, nombre, True if nombre == "apply-default-materials" else valor)

    monkeypatch.setattr(clase, "set", activada)
    r, sin, _ = _sin_estilo_y_con_estilo(tmp_path)
    assert all(c != pytest.approx(ifc.GRIS_SIN_COLOR) for c in sin)
    assert r["que_no_demuestra"] == list(ifc.QUE_NO_DEMUESTRA)


def _conjunto(m, objetos, nombre, **valores):
    propiedades = [
        m.e("IfcPropertySingleValue", Name=k, NominalValue=m.e("IfcLabel", wrappedValue=v))
        for k, v in valores.items()
    ]
    conjunto = m.e(
        "IfcPropertySet",
        GlobalId=ifcopenshell.guid.new(),
        Name=nombre,
        HasProperties=propiedades,
    )
    if objetos:
        m.e(
            "IfcRelDefinesByProperties",
            GlobalId=ifcopenshell.guid.new(),
            RelatedObjects=objetos,
            RelatingPropertyDefinition=conjunto,
        )
    return conjunto


def _tipar(m, elemento, *conjuntos):
    tipo = m.e(
        "IfcColumnType",
        GlobalId=ifcopenshell.guid.new(),
        PredefinedType="COLUMN",
        HasPropertySets=list(conjuntos),
    )
    m.e(
        "IfcRelDefinesByType",
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=[elemento],
        RelatingType=tipo,
    )


def _valores(elemento):
    return [
        (nombre, {k: d["value"] for k, d in props.items() if k != "id"})
        for nombre, props in ifc._definiciones(elemento)
    ]


def test_dos_conjuntos_de_igual_nombre_en_el_mismo_nivel_aparecen_ambos():
    m = Modelo()
    col = m.columna()
    _conjunto(m, [col], "Pset_FIXTURE", A="1")
    _conjunto(m, [col], "Pset_FIXTURE", A="2")
    assert _valores(col) == [("Pset_FIXTURE", {"A": "1"}), ("Pset_FIXTURE", {"A": "2"})]


def test_tipo_y_elemento_de_igual_nombre_se_unen_y_gana_el_elemento():
    m = Modelo()
    col = m.columna()
    _tipar(m, col, _conjunto(m, [], "Pset_FIXTURE", A="tipo", SoloTipo="t"))
    _conjunto(m, [col], "Pset_FIXTURE", A="elemento")
    assert _valores(col) == [("Pset_FIXTURE", {"A": "elemento", "SoloTipo": "t"})]


def test_repetido_en_un_nivel_deja_todos_separados():
    m = Modelo()
    col = m.columna()
    _tipar(m, col, _conjunto(m, [], "Pset_FIXTURE", A="tipo"))
    _conjunto(m, [col], "Pset_FIXTURE", A="e1")
    _conjunto(m, [col], "Pset_FIXTURE", A="e2")
    assert sorted(p["A"] for _, p in _valores(col)) == ["e1", "e2", "tipo"]


def test_sin_nombres_repetidos_es_identico_a_get_psets():
    import ifcopenshell.util.element

    m = Modelo()
    col = m.columna()
    _tipar(
        m,
        col,
        _conjunto(m, [], "Pset_Comun", A="tipo", B="tipo"),
        _conjunto(m, [], "Pset_Tipo", C="c"),
    )
    _conjunto(m, [col], "Pset_Comun", A="elemento")
    _conjunto(m, [col], "Pset_Elemento", D="d")
    cantidad = m.e("IfcQuantityLength", Name="Largo", LengthValue=2.0)
    qto = m.e(
        "IfcElementQuantity",
        GlobalId=ifcopenshell.guid.new(),
        Name="Qto_FIXTURE",
        Quantities=[cantidad],
    )
    m.e(
        "IfcRelDefinesByProperties",
        GlobalId=ifcopenshell.guid.new(),
        RelatedObjects=[col],
        RelatingPropertyDefinition=qto,
    )
    propios = ifc._definiciones(col)
    assert len(propios) == 4
    assert dict(propios) == ifcopenshell.util.element.get_psets(col, verbose=True)
