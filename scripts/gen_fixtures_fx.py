"""Genera los fixtures sintéticos FX de contracts/fixtures (una sola vez; los archivos se versionan).

Todo valor numérico de ingeniería es FIXTURE: no es un parámetro de proyecto.
"""

import copy
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FX = RAIZ / "contracts" / "fixtures"

RELOJES = {
    "diseno": {
        "valor": "2026-12-09T00:00:00Z",
        "procedencia": "FIXTURE",
        "fuente": "fixture sintético",
    },
    "captura": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
    "planificacion": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
    "ejecucion": {"valor": None, "procedencia": "NO_APLICA", "fuente": ""},
}


def escribir(ruta: Path, datos) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- geo
GOLDEN = {
    "aviso": "FIXTURE de aritmética. El origen 489573/7456835/2230 se usa solo para probar números grandes; NO valida EPSG, datum ni tipo de coordenadas (C-15 abierto).",
    "tolerancia_mm": 0.01,
    "marcos": {
        "M0": {
            "e0_m": 489573.0,
            "n0_m": 7456835.0,
            "h0_m": 2230.0,
            "rotacion_deg": 0.0,
            "factor_escala": 1.0,
        },
        "M1": {
            "e0_m": 489573.0,
            "n0_m": 7456835.0,
            "h0_m": 2230.0,
            "rotacion_deg": 30.0,
            "factor_escala": 0.9996,
        },
    },
    "glb_a_proyectado": [
        {
            "id": "G1",
            "marco": "M0",
            "glb_mm": [0, 0, 0],
            "escena_mm": [0, 0, 0],
            "proyectado_m": [489573.0, 7456835.0, 2230.0],
        },
        {
            "id": "G2",
            "marco": "M0",
            "glb_mm": [1000, 0, 0],
            "escena_mm": [1000, 0, 0],
            "proyectado_m": [489574.0, 7456835.0, 2230.0],
        },
        {
            "id": "G3",
            "marco": "M0",
            "glb_mm": [0, 1000, 0],
            "escena_mm": [0, 0, 1000],
            "proyectado_m": [489573.0, 7456835.0, 2231.0],
        },
        {
            "id": "G4",
            "marco": "M0",
            "glb_mm": [0, 0, 1000],
            "escena_mm": [0, -1000, 0],
            "proyectado_m": [489573.0, 7456834.0, 2230.0],
        },
        {
            "id": "G5",
            "marco": "M0",
            "glb_mm": [12345.678, -2345.5, -98765.432],
            "escena_mm": [12345.678, 98765.432, -2345.5],
            "proyectado_m": [489585.345678, 7456933.765432, 2227.6545],
        },
        {
            "id": "G6",
            "marco": "M0",
            "glb_mm": [523456.789, 10.0, -987654.321],
            "escena_mm": [523456.789, 987654.321, 10.0],
            "proyectado_m": [490096.456789, 7457822.654321, 2230.01],
        },
        {
            "id": "R1",
            "marco": "M1",
            "glb_mm": [1000, 500, -2000],
            "escena_mm": [1000, 2000, 500],
            "proyectado_m": [489572.866079, 7456837.231158, 2230.5],
        },
    ],
    "proyectado_a_glb": [
        {
            "id": "U1",
            "marco": "M0",
            "proyectado_m": [489600.125, 7456800.5, 2235.25],
            "escena_mm": [27125, -34500, 5250],
            "glb_mm": [27125, 5250, 34500],
        },
    ],
    "ida_y_vuelta": {
        "n_puntos": 1000,
        "semilla": 20261209,
        "rango_escena_mm": [-10000000, 10000000],
        "marcos": ["M0", "M1"],
        "error_max_mm": 0.01,
    },
    "rtc_float32": [
        {
            "id": "F1",
            "valor_mm": 123456.789,
            "centro_mm": 0,
            "float32_mm": 123456.7890625,
            "error_mm": 0.0000625,
            "cota_mm": 0.00390625,
            "dentro_presupuesto": True,
        },
        {
            "id": "F2",
            "valor_mm": 1000000.03,
            "centro_mm": 0,
            "float32_mm": 1000000.0,
            "error_mm": 0.03,
            "cota_mm": 0.03125,
            "dentro_presupuesto": False,
        },
        {
            "id": "F3",
            "valor_mm": 1000000.03,
            "centro_mm": 1000000.0,
            "float32_mm": 0.03,
            "error_mm": 0.0,
            "cota_mm": 5.960464477539063e-08,
            "dentro_presupuesto": True,
        },
        {
            "id": "F4",
            "valor_mm": 262143.0,
            "centro_mm": 0,
            "cota_mm": 0.0078125,
            "dentro_presupuesto": True,
        },
        {
            "id": "F5",
            "valor_mm": 262144.0,
            "centro_mm": 0,
            "cota_mm": 0.015625,
            "dentro_presupuesto": False,
        },
    ],
}

# ---------------------------------------------------------------- línea FX-L1
ELS = [100.0, 99.9, 99.8, 99.7, 99.65, 99.6, 99.5, 99.4, 99.3, 99.2, 99.1, 99.0]
EN = [
    (300000.0, 6000000.0),
    (300010.0, 6000000.0),
    (300020.0, 6000000.0),
    (300030.0, 6000000.0),
    (300030.0, 6000010.0),
    (300030.0, 6000020.0),
    (300040.0, 6000020.0),
    (300050.0, 6000020.0),
    (300060.0, 6000020.0),
    (300070.0, 6000020.0),
    (300080.0, 6000020.0),
    (300090.0, 6000020.0),
]
TIPOS = [
    "TIE_IN",
    "LIBRE",
    "LIBRE",
    "CODO",
    "LIBRE",
    "CODO",
    "LIBRE",
    "LIBRE",
    "LIBRE",
    "LIBRE",
    "LIBRE",
    "TIE_OUT",
]

nodos = []
for i in range(12):
    n = {
        "id": f"FX-L1-N{i + 1:02d}",
        "tipo": TIPOS[i],
        "e_m": EN[i][0],
        "n_m": EN[i][1],
        "el_m": ELS[i],
    }
    if i in (0, 11):
        n["ancla"] = {"e_m": EN[i][0], "n_m": EN[i][1], "el_m": ELS[i], "fuente": "FIXTURE"}
    nodos.append(n)
tramos = [
    {
        "id": f"FX-L1-S{i + 1:02d}",
        "desde": f"FX-L1-N{i + 1:02d}",
        "hasta": f"FX-L1-N{i + 2:02d}",
        "od_mm": 100.0,
        "sdr": 10.0,
        "material": "FX-MAT-A",
        "spec_ref": "FX-SPEC@1",
    }
    for i in range(11)
]
ROUTE_V1 = {
    "schema": "jej.route-model/1",
    "es_fixture": True,
    "linea": {"id": "FX-L1", "codigo": "FX-L1", "dueno": "PLATAFORMA"},
    "georeference_id": "FX-GEO-1",
    "nodos": nodos,
    "tramos": tramos,
    "componentes": [
        {
            "id": "FX-L1-V1",
            "tipo": "VALVULA",
            "tramo": "FX-L1-S09",
            "offset_m": 5.0,
            "catalog_item": "FX-VALV-A",
            "od_mm": 100.0,
            "tag": "FX-V1",
        }
    ],
    "soportes": [
        {
            "id": "FX-L1-SP1",
            "tipo": "FX-SOP-TIPO-A",
            "tramo": "FX-L1-S04",
            "offset_m": 0.0,
            "catalog_item": "FX-SOP-A",
        },
        {
            "id": "FX-L1-SP2",
            "tipo": "FX-SOP-TIPO-A",
            "tramo": "FX-L1-S08",
            "offset_m": 0.0,
            "catalog_item": "FX-SOP-A",
        },
    ],
    "relojes": RELOJES,
}

EXCHANGE_V1 = {
    "schema": "jej.exchange/1",
    "es_fixture": True,
    "origen_herramienta": {
        "herramienta": "PIPELINE_JEJ",
        "version": "FIXTURE",
        "archivo_sha256": None,
        "exportador": "fixture",
        "exportador_version": "1",
    },
    "unidades_lineales": "m",
    "georeference_id": "FX-GEO-1",
    "linea": {"codigo": "FX-L1"},
    "nodos": [{k: v for k, v in n.items() if k != "ancla"} for n in ROUTE_V1["nodos"]],
    "tramos": copy.deepcopy(ROUTE_V1["tramos"]),
    "componentes": copy.deepcopy(ROUTE_V1["componentes"]),
    "soportes": copy.deepcopy(ROUTE_V1["soportes"]),
    "relojes": RELOJES,
}

GEOREF_FX = {
    "schema": "jej.georeference/1",
    "id": "FX-GEO-1",
    "nombre": "FIXTURE marco sintético",
    "es_fixture": True,
    "tipo_coordenadas": {"valor": "PENDIENTE", "estado": "PENDIENTE"},
    "crs_horizontal": {"epsg": None, "wkt": None, "estado": "PENDIENTE", "fuente": ""},
    "crs_vertical": {
        "descripcion": "PENDIENTE",
        "epsg": None,
        "modelo_geoide": None,
        "estado": "PENDIENTE",
        "fuente": "",
    },
    "origen": {
        "e_m": 300000.0,
        "n_m": 6000000.0,
        "el_m": 100.0,
        "estado": "INFORMADO",
        "fuente": "FIXTURE",
    },
    "rotacion_deg": 0.0,
    "factor_escala": 1.0,
    "convenciones": {"glb": "Y_UP_MM_LOCAL", "escena": "Z_UP_MM_LOCAL", "proyectado": "ENH_M"},
    "puntos_comprobacion": [],
    "validacion": {"estado": "PENDIENTE", "validador": None, "fecha": None},
    "relojes": RELOJES,
}


def _p(valor, unidad):
    return {
        "valor": valor,
        "unidad": unidad,
        "procedencia": "FIXTURE",
        "fuente": "FIXTURE",
        "motivo": "prueba",
    }


PARAMETROS_FX = {
    "schema": "jej.project-parameters/1",
    "proyecto": "FX-PROY",
    "version": 1,
    "estado": "VIGENTE",
    "es_fixture": True,
    "parametros": {
        "pend_min_pct": _p(-2.0, "pct"),
        "pend_max_pct": _p(-0.3, "pct"),
        "cota_tol_pos_mm": _p(10.0, "mm"),
        "cota_tol_el_mm": _p(5.0, "mm"),
        "vano_max_m": _p(45.0, "m"),
        "cont_largo_min_m": _p(0.001, "m"),
        "imp_tol_extremo_mm": _p(1.0, "mm"),
        "imp_tol_insercion_mm": _p(1.0, "mm"),
        "c1_tol_pos_mm": _p(10.0, "mm"),
    },
    "relojes": RELOJES,
}

ANCLAS_FX = {
    "FX-L1-N01": {"e_m": 300000.0, "n_m": 6000000.0, "el_m": 100.0, "fuente": "FIXTURE"},
    "FX-L1-N12": {"e_m": 300090.0, "n_m": 6000020.0, "el_m": 99.0, "fuente": "FIXTURE"},
}

LAYER_MAP_FX = {
    "schema": "jej.layer-map/1",
    "proyecto": "FX-PROY",
    "version": 1,
    "es_fixture": True,
    "convencion": "jej.dxf-conv/1",
    "app_xdata": "JEJ",
    "capas": [
        {"nombre": "JEJ-ME-FX-L1-EJE", "linea_codigo": "FX-L1", "rol": "EJE"},
        {"nombre": "JEJ-ME-FX-L1-SOP", "linea_codigo": "FX-L1", "rol": "SOPORTE"},
        {"nombre": "JEJ-ME-FX-L1-VAL", "linea_codigo": "FX-L1", "rol": "COMPONENTE"},
    ],
    "bloques": [
        {"nombre": "FX_SOPORTE_A", "rol": "SOPORTE", "tipo": "FX-SOP-TIPO-A"},
        {"nombre": "FX_VALVULA", "rol": "COMPONENTE", "tipo": "VALVULA"},
    ],
    "relojes": RELOJES,
}

_PEND = {f"FX-L1-S{i:02d}": ["OK", -1.0] for i in range(1, 12)}
_PEND["FX-L1-S04"] = ["OK", -0.5]
_PEND["FX-L1-S05"] = ["OK", -0.5]
QA_ESPERADO_V1 = {
    "R-PEND": _PEND,
    "R-COTA": {
        "FX-L1-N01#POS": ["OK", 0.0],
        "FX-L1-N01#EL": ["OK", 0.0],
        "FX-L1-N12#POS": ["OK", 0.0],
        "FX-L1-N12#EL": ["OK", 0.0],
    },
    "R-VANO": {
        "VANO:FX-L1-N01->FX-L1-SP1": ["OK", 30.001499962501875],
        "VANO:FX-L1-SP1->FX-L1-SP2": ["OK", 40.00124997343877],
        "VANO:FX-L1-SP2->FX-L1-N12": ["OK", 40.0019999500025],
    },
    "R-CONT": {"todos": "OK", "n_resultados": 26},
    "resumen": {"ok": 44, "falla": 0, "no_evaluado": 0},
    "publicable": True,
    "tolerancia_valor": {"pct": 1e-6, "mm": 1e-6, "m": 1e-9},
}

NEGATIVOS = {
    "PEND-NEG": {
        "mods": [
            {"op": "set", "coleccion": "nodos", "id": "FX-L1-N08", "campo": "el_m", "valor": 99.52}
        ],
        "esperado": {
            "R-PEND": {"FX-L1-S07": ["FALLA", 0.2, -0.3], "FX-L1-S08": ["FALLA", -2.2, -2.0]},
            "resto_R-PEND": "OK",
        },
    },
    "COTA-NEG-EL": {
        "mods": [
            {"op": "set", "coleccion": "nodos", "id": "FX-L1-N12", "campo": "el_m", "valor": 99.008}
        ],
        "esperado": {
            "R-COTA": {"FX-L1-N12#EL": ["FALLA", 8.0, 5.0], "FX-L1-N12#POS": ["OK", 0.0, None]}
        },
    },
    "COTA-NEG-POS": {
        "mods": [
            {
                "op": "set",
                "coleccion": "nodos",
                "id": "FX-L1-N01",
                "campo": "e_m",
                "valor": 300000.012,
            }
        ],
        "esperado": {
            "R-COTA": {"FX-L1-N01#POS": ["FALLA", 12.0, 10.0], "FX-L1-N01#EL": ["OK", 0.0, None]}
        },
    },
    "VANO-NEG": {
        "mods": [{"op": "remove", "coleccion": "soportes", "id": "FX-L1-SP2"}],
        "esperado": {
            "R-VANO": {
                "VANO:FX-L1-N01->FX-L1-SP1": ["OK", 30.001499962501875, None],
                "VANO:FX-L1-SP1->FX-L1-N12": ["FALLA", 80.00324992344127, 45.0],
            }
        },
    },
    "CONT-NEG": {
        "mods": [
            {"op": "set", "coleccion": "tramos", "id": "FX-L1-S06", "campo": "od_mm", "valor": 90.0}
        ],
        "esperado": {
            "R-CONT": {
                "FX-L1-N06": ["FALLA", "DN_SIN_REDUCCION"],
                "FX-L1-N07": ["FALLA", "DN_SIN_REDUCCION"],
            },
            "resto_R-CONT": "OK",
        },
    },
}

V2_MODS = {
    "mods": [
        {"op": "set", "coleccion": "nodos", "id": "FX-L1-N05", "campo": "n_m", "valor": 6000010.05},
        {"op": "remove", "coleccion": "soportes", "id": "FX-L1-SP1"},
        {
            "op": "add",
            "coleccion": "soportes",
            "elemento": {
                "id": "FX-L1-SP3",
                "tipo": "FX-SOP-TIPO-A",
                # Opus (revisión del encargo 1): en S04/5,0 los vanos de v2 son 35,00/35,00/40,00 m (OK);
                # en S10/0,0 el vano N01->SP2 daba 70,003 m > 45 m y v2 no era publicable.
                "tramo": "FX-L1-S04",
                "offset_m": 5.0,
                "catalog_item": "FX-SOP-A",
            },
        },
        {
            "op": "set",
            "coleccion": "componentes",
            "id": "FX-L1-V1",
            "campo": "catalog_item",
            "valor": "FX-VALV-B",
        },
    ]
}

C1_ESPERADO = {
    "AGREGADO": [["FX-L1-SP3", "SOPORTE", None]],
    "QUITADO": [["FX-L1-SP1", "SOPORTE", None]],
    "DESPLAZADO": [
        ["FX-L1-N05", "NODO", 50.0],
        ["FX-L1-S04", "TRAMO", 50.0],
        ["FX-L1-S05", "TRAMO", 50.0],
    ],
    "MODIFICADO": [["FX-L1-V1", "COMPONENTE", 0.0, ["catalog_item"]]],
    "SIN_CAMBIO_ids": [
        "FX-L1-N01",
        "FX-L1-N02",
        "FX-L1-N03",
        "FX-L1-N04",
        "FX-L1-N06",
        "FX-L1-N07",
        "FX-L1-N08",
        "FX-L1-N09",
        "FX-L1-N10",
        "FX-L1-N11",
        "FX-L1-N12",
        "FX-L1-S01",
        "FX-L1-S02",
        "FX-L1-S03",
        "FX-L1-S06",
        "FX-L1-S07",
        "FX-L1-S08",
        "FX-L1-S09",
        "FX-L1-S10",
        "FX-L1-S11",
        "FX-L1-SP2",
    ],
    "resumen": {"agregado": 1, "quitado": 1, "desplazado": 3, "modificado": 1, "sin_cambio": 21},
    "tolerancia_desplazamiento_mm": 0.001,
}


def _vista(id_, tipo, esc, extra, titulo):
    v = {
        "schema": "jej.drawing-view/1",
        "id": id_,
        "tipo": tipo,
        "linea_id": "FX-L1",
        "design_version_numero": 1,
        "escala_denominador": esc,
        **extra,
        "estado": "BORRADOR",
        "rotulo": {
            "proyecto": "FX-PROY",
            "titulo": titulo,
            "fecha_documento": "2026-12-09",
            "autor": "fixture",
        },
        "generador": {"nombre": "jej.plano_rapido", "version": "0.1.0"},
        "relojes": RELOJES,
    }
    return v


TEXTOS_ESPERADOS = {
    "PLANTA": {
        "EL": {f"FX-L1-N{i + 1:02d}": f"EL {ELS[i]:.3f}" for i in range(12)},
        "PEND": {
            f"FX-L1-S{i:02d}": ("-0.50 %" if i in (4, 5) else "-1.00 %") for i in range(1, 12)
        },
        "L3D": {"*": "L=10.000 m"},
        "TAG": {"FX-L1-V1": "FX-V1"},
        "SOP": {"FX-L1-SP1": "SOP FX-L1-SP1", "FX-L1-SP2": "SOP FX-L1-SP2"},
        "ROTULO_contiene": [
            "BORRADOR – NO OFICIAL",
            "VERSION DISEÑO 1",
            "ESCALA 1:500",
            "ID FX-QP-PLANTA-1",
        ],
    },
    "CORTE": {
        "EST": "EST 35.000 m",
        "EL": {"FX-L1-S04": "EL 99.675"},
        "EL_valor_m": 99.675007812213,
        "centro_planta_m": [300030.0, 6000004.998437557],
        "ROTULO_contiene": ["BORRADOR – NO OFICIAL", "ESCALA 1:50"],
    },
}

CRONOGRAMA_CSV = (
    "id_externo;wbs;nombre;inicio_plan;fin_plan;predecesoras;peso_valor;peso_unidad;consulta_elementos;fuente\n"
    "FX-T1;1;Montaje tramo A;2026-12-14;2026-12-18;;40.0;m;tramo:FX-L1-S01..S04;FIXTURE\n"
    "FX-T2;2;Montaje tramo B;2026-12-21;2026-12-24;FX-T1;70.0;m;tramo:FX-L1-S05..S11;FIXTURE\n"
)


def main() -> None:
    escribir(FX / "geo" / "golden_geo.json", GOLDEN)
    d = FX / "linea_fx"
    escribir(d / "linea_fx_v1.route.json", ROUTE_V1)
    escribir(d / "linea_fx_v1.exchange.json", EXCHANGE_V1)
    escribir(d / "georef_fx.json", GEOREF_FX)
    escribir(d / "parametros_fx.json", PARAMETROS_FX)
    escribir(d / "anclas_fx.json", ANCLAS_FX)
    escribir(d / "layer_map_fx.json", LAYER_MAP_FX)
    escribir(d / "qa_esperado_v1.json", QA_ESPERADO_V1)
    escribir(d / "negativos.json", NEGATIVOS)
    escribir(d / "linea_fx_v2.mods.json", V2_MODS)
    escribir(d / "c1_esperado_v1_v2.json", C1_ESPERADO)
    dd = FX / "dibujo"
    escribir(
        dd / "vista_planta_fx.json",
        _vista("FX-QP-PLANTA-1", "PLANTA", 500, {}, "FIXTURE planta FX-L1"),
    )
    escribir(
        dd / "vista_corte_fx.json",
        _vista(
            "FX-QP-CORTE-1",
            "CORTE_ESTACION",
            50,
            {"estacion_m": 35.0, "ancho_ventana_m": 4.0},
            "FIXTURE corte FX-L1 est 35",
        ),
    )
    escribir(dd / "textos_esperados_fx.json", TEXTOS_ESPERADOS)
    c = FX / "cronograma"
    c.mkdir(parents=True, exist_ok=True)
    (c / "fx_cronograma.csv").write_text(CRONOGRAMA_CSV, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
