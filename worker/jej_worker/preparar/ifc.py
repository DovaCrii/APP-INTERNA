"""IFC -> paquete `viewer-package-1` en 3D Tiles 1.1 (ADR 0048, «Teselas IFC»).

Necesita IfcOpenShell y numpy (entorno `geo`, importados de forma diferida). Las tolerancias de
triangulación son argumentos obligatorios, sin valor por defecto, y quedan en `parametros` con su
fuente. Teselas GLB Y-up en metros (el GLB del modelo de línea va en mm: son productos distintos),
con el origen de cada tesela en float64 dentro de `transform`. No aplica ni declara georreferencia.
"""

from __future__ import annotations

import json
import math
import struct
import tempfile
from collections.abc import Callable
from pathlib import Path

from jej_kernel import contratos
from jej_topo import cabecera

from jej_worker.preparar.nube import MANIFIESTO, EntradaInvalida, publicar

LADO_MAX_TESELA_M = 256.0  # con float32 relativo al origen de la tesela (ADR 0004)
ENTRADA = "tileset.json"
ELEMENTOS = "elementos.json"
QUE_NO_DEMUESTRA = (
    "No demuestra que el modelo coincida con lo construido ni su georreferencia.",
    "Las superficies curvas son caras planas dentro de la tolerancia declarada.",
    "No reemplaza al archivo original.",
)
_ESQUEMA_ELEMENTOS = "jej.viewer-ifc-elements/1"
# Gris (RGBA, en lineal) de las partes sin color legible: es presentación, no un dato del modelo
GRIS_SIN_COLOR = (0.318547, 0.318547, 0.318547, 1.0)
SIN_NOMBRE = "(sin nombre en el IFC)"


def _codigo_por_clase(elemento) -> str | None:
    """Huecos y espacios no se muestran: se informan."""
    if elemento.is_a("IfcFeatureElementSubtraction"):
        return "HUECO"
    if elemento.is_a("IfcSpace"):
        return "ESPACIO"
    return None


def _lineal_a_srgb(c: float) -> float:
    """glTF espera el color base en lineal.

    Leer el color del IFC como sRGB es una convención de visualización: el IFC no lo declara.
    """
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _color(material) -> tuple[float, float, float, float] | None:
    """RGBA del material, o None si el color falta o no es finito."""
    try:
        d = material.diffuse
        rgb = (d.r(), d.g(), d.b())
    except (AttributeError, RuntimeError, TypeError):
        return None
    if not all(math.isfinite(v) for v in rgb):
        return None
    t = material.transparency
    alfa = 1.0 - t if isinstance(t, float) and math.isfinite(t) else 1.0
    return (
        *(round(_lineal_a_srgb(v), 6) for v in rgb),
        round(min(max(alfa, 0.0), 1.0), 6),
    )


def _triangular(ajustes, elemento):
    """(vértices float64 en m del modelo, {color: índices de vértice por cara}, hay partes en gris)."""
    import ifcopenshell.geom
    import numpy as np

    # la forma debe seguir viva mientras se lee su geometría: si se libera, los vértices quedan vacíos
    forma = ifcopenshell.geom.create_shape(ajustes, elemento)
    g = forma.geometry
    vertices = np.array(g.verts, dtype=np.float64).reshape(-1, 3)
    caras = np.array(g.faces, dtype=np.int64).reshape(-1, 3)
    materiales = [_color(m) for m in g.materials]
    ids = list(g.material_ids)
    grupos: dict[tuple, list] = {}
    sin_color = False
    for cara, i in zip(caras, ids, strict=True):
        color = materiales[i] if 0 <= i < len(materiales) else None
        if color is None:
            color, sin_color = GRIS_SIN_COLOR, True
        grupos.setdefault(color, []).append(cara)
    return vertices, {c: np.array(v) for c, v in grupos.items()}, sin_color


def _agrupar(elementos: list[dict]) -> list[list[dict]]:
    """Teselas de hasta 256 m por eje; un elemento no se divide y, si mide más, va solo."""
    import numpy as np

    def celda(e):
        return (*np.floor((e["min"] + e["max"]) / 2 / LADO_MAX_TESELA_M).tolist(), e["numero"])

    teselas: list[list[dict]] = []
    abierta, minimo, maximo = None, None, None
    for e in sorted(elementos, key=celda):
        if (e["max"] - e["min"] > LADO_MAX_TESELA_M).any():
            teselas.append([e])
            continue
        if abierta is not None:
            a, b = np.minimum(minimo, e["min"]), np.maximum(maximo, e["max"])
            if (b - a <= LADO_MAX_TESELA_M).all():
                abierta.append(e)
                minimo, maximo = a, b
                continue
        abierta, minimo, maximo = [e], e["min"], e["max"]
        teselas.append(abierta)
    return teselas


def _glb(elementos: list[dict], origen) -> tuple[bytes, float]:
    """GLB Y-up en metros, relativo a `origen` (Z-up del modelo). Devuelve (bytes, distancia máxima)."""
    import numpy as np

    colores: dict[tuple, list] = {}
    lejos = 0.0
    for e in elementos:
        local = e["vertices"] - origen
        lejos = max(lejos, float(np.linalg.norm(local, axis=1).max()))
        y_arriba = np.stack([local[:, 0], local[:, 2], -local[:, 1]], axis=1).astype("<f4")
        for color, caras in e["grupos"].items():
            usados, indices = np.unique(caras, return_inverse=True)
            colores.setdefault(color, []).append(
                (y_arriba[usados], np.full(len(usados), e["numero"], "<f4"), indices.reshape(-1))
            )

    binario = bytearray()
    vistas, accesores, primitivas, materiales = [], [], [], []

    def accesor(datos, tipo, componente, destino, **extra) -> int:
        vistas.append(
            {"buffer": 0, "byteOffset": len(binario), "byteLength": datos.nbytes, "target": destino}
        )
        binario.extend(datos.tobytes())
        accesores.append(
            {
                "bufferView": len(vistas) - 1,
                "componentType": componente,
                "count": len(datos),
                "type": tipo,
                **extra,
            }
        )
        return len(accesores) - 1

    for color, partes in sorted(colores.items()):
        base, indices = 0, []
        for posiciones, _, i in partes:
            indices.append(i + base)
            base += len(posiciones)
        posiciones = np.concatenate([p[0] for p in partes])
        primitiva = {
            "attributes": {
                "POSITION": accesor(
                    posiciones,
                    "VEC3",
                    5126,
                    34962,
                    min=posiciones.min(axis=0).tolist(),
                    max=posiciones.max(axis=0).tolist(),
                ),
                "_FEATURE_ID_0": accesor(
                    np.concatenate([p[1] for p in partes]), "SCALAR", 5126, 34962
                ),
            },
            "indices": accesor(np.concatenate(indices).astype("<u4"), "SCALAR", 5125, 34963),
            "material": len(materiales),
        }
        material = {
            "pbrMetallicRoughness": {
                "baseColorFactor": list(color),
                "metallicFactor": 0.0,
                "roughnessFactor": 1.0,
            },
            "doubleSided": True,
        }
        if color[3] < 1.0:
            material["alphaMode"] = "BLEND"
        materiales.append(material)
        primitivas.append(primitiva)

    documento = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": primitivas}],
        "materials": materiales,
        "accessors": accesores,
        "bufferViews": vistas,
        "buffers": [{"byteLength": len(binario)}],
    }
    texto = json.dumps(documento, separators=(",", ":"), allow_nan=False).encode()
    texto += b" " * (-len(texto) % 4)
    binario.extend(b"\0" * (-len(binario) % 4))
    total = 12 + 8 + len(texto) + 8 + len(binario)
    return (
        struct.pack("<4sII", b"glTF", 2, total)
        + struct.pack("<I4s", len(texto), b"JSON")
        + texto
        + struct.pack("<I4s", len(binario), b"BIN\0")
        + bytes(binario),
        lejos,
    )


def _caja(minimo, maximo) -> list[float]:
    centro, medio = (minimo + maximo) / 2, (maximo - minimo) / 2
    return [
        *centro.tolist(),
        float(medio[0]),
        0.0,
        0.0,
        0.0,
        float(medio[1]),
        0.0,
        0.0,
        0.0,
        float(medio[2]),
    ]


def _valor(v):
    if v is None or isinstance(v, bool | str | int):
        return v
    if isinstance(v, float):
        return v if math.isfinite(v) else None
    return json.dumps(v, ensure_ascii=False, default=str)


def _definiciones(elemento) -> list[tuple]:
    """Conjuntos del tipo y del elemento como (nombre, propiedades), ordenados por nombre e id().

    Se leen desde las relaciones: `get_psets` agrupa por nombre y pierde propiedades cuando hay dos
    conjuntos con el mismo nombre en un nivel. Uno del tipo y uno del elemento con igual nombre se
    unen propiedad a propiedad y gana el elemento; en cualquier otro caso quedan separados.
    """
    import ifcopenshell.util.element as util

    tipo = util.get_type(elemento)
    del_tipo = list(getattr(tipo, "HasPropertySets", None) or []) if tipo != elemento else []
    del_elemento = [
        r.RelatingPropertyDefinition
        for r in getattr(elemento, "IsDefinedBy", None) or []
        if r.is_a("IfcRelDefinesByProperties")
    ]
    nombres: dict[str, tuple[list, list]] = {}
    sueltos = []
    for nivel, definiciones in enumerate((del_tipo, del_elemento)):
        for d in {d.id(): d for d in definiciones}.values():
            if d.Name:
                nombres.setdefault(d.Name, ([], []))[nivel].append(d)
            else:
                sueltos.append(("", d.id(), None, util.get_property_definition(d, verbose=True)))

    def leer(d) -> dict:
        return util.get_property_definition(d, verbose=True) or {}

    for nombre, (t, o) in nombres.items():
        if len(t) == 1 and len(o) == 1:
            sueltos.append((nombre, o[0].id(), nombre, {**leer(t[0]), **leer(o[0])}))
        else:
            sueltos.extend((nombre, d.id(), nombre, leer(d)) for d in (*t, *o))
    return [(nombre, p or {}) for _, _, nombre, p in sorted(sueltos, key=lambda x: x[:2])]


def _conjuntos(modelo, elemento) -> list[dict]:
    """Conjuntos de propiedades y cantidades; la unidad es la que declara el IFC, o null."""
    import ifcopenshell.util.unit

    salida = []
    for nombre, propiedades in _definiciones(elemento):
        filas = []
        for clave, dato in sorted(propiedades.items(), key=lambda par: par[0] or ""):
            if clave == "id":
                continue
            unidad = None
            prop = modelo.by_id(dato["id"]) if dato.get("id") else None
            declarada = prop and ifcopenshell.util.unit.get_property_unit(prop, modelo)
            if declarada:
                unidad = ifcopenshell.util.unit.get_unit_symbol(declarada) or None
            filas.append(
                {
                    "nombre": clave or SIN_NOMBRE,
                    "valor": _valor(dato.get("value")),
                    "unidad": unidad,
                }
            )
        salida.append({"nombre": nombre or SIN_NOMBRE, "propiedades": filas})
    return salida


def _unidad_lineal(modelo) -> dict:
    import ifcopenshell.util.unit

    unidad = ifcopenshell.util.unit.get_project_unit(modelo, "LENGTHUNIT")
    if unidad is None:
        raise EntradaInvalida("el IFC no declara su unidad de longitud: no se supone")
    nombre = f"{getattr(unidad, 'Prefix', None) or ''}{unidad.Name}"
    return {
        "nombre": nombre,
        "factor_a_m": float(ifcopenshell.util.unit.calculate_unit_scale(modelo)),
        "fuente": "IfcProject.UnitsInContext",
    }


def _trae_crs(modelo) -> bool:
    for clase in ("IfcCoordinateOperation", "IfcCoordinateReferenceSystem"):
        try:
            if modelo.by_type(clase):
                return True
        except RuntimeError:  # la clase no existe en IFC2X3
            continue
    return False


def _aviso_sin_color(publicados: list[dict]) -> list[str]:
    n = sum(e["sin_color"] for e in publicados)
    if n == 1:
        return ["1 elemento tiene partes sin color legible y se muestra en gris."]
    return [f"{n} elementos tienen partes sin color legible y se muestran en gris."] if n else []


def _escribir(ruta: Path, contenido: bytes | dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(contenido, dict):
        contenido = json.dumps(contenido, ensure_ascii=False, allow_nan=False).encode("utf-8")
    ruta.write_bytes(contenido)


def preparar(
    origen: Path | str,
    destino: Path | str,
    *,
    id_paquete: str,
    es_fixture: bool,
    tolerancia_lineal_m: float,
    tolerancia_angular_rad: float,
    fuente_tolerancias: str,
    elementos_por_bloque: int,
    nombre_origen: str | None = None,
    al_avanzar: Callable[[str], None] | None = None,
) -> dict:
    """Crea la carpeta `destino` (no debe existir) con el paquete completo, o nada. Devuelve el manifiesto.

    `nombre_origen`: nombre del original para el manifiesto, si el archivo leído se llama distinto.
    `al_avanzar`: recibe la etapa que empieza (MIDIENDO, AJUSTANDO, COMPROBANDO).
    """
    import ifcopenshell
    import ifcopenshell.geom
    import numpy as np

    origen, destino = Path(origen), Path(destino)
    if destino.exists():
        raise EntradaInvalida(f"el destino ya existe: {destino}")
    for nombre, valor in (
        ("tolerancia_lineal_m", tolerancia_lineal_m),
        ("tolerancia_angular_rad", tolerancia_angular_rad),
    ):
        if not (isinstance(valor, float) and math.isfinite(valor) and valor > 0):
            raise EntradaInvalida(f"{nombre}: debe ser un número mayor que cero")
    if not fuente_tolerancias.strip():
        raise EntradaInvalida("faltan las fuentes de las tolerancias")
    if es_fixture != (fuente_tolerancias.strip() == "FIXTURE"):
        raise EntradaInvalida("el rótulo FIXTURE es de paquetes FIXTURE, y solo de ellos")
    if not (isinstance(elementos_por_bloque, int) and elementos_por_bloque >= 1):
        raise EntradaInvalida("elementos_por_bloque: debe ser un entero mayor que cero")
    avanzar = al_avanzar or (lambda etapa: None)
    avanzar("MIDIENDO")
    try:
        modelo = ifcopenshell.open(str(origen))
    except Exception as e:
        raise EntradaInvalida(f"no se pudo leer el IFC ({type(e).__name__})") from e
    unidad = _unidad_lineal(modelo)

    ajustes = ifcopenshell.geom.settings()
    ajustes.set("use-world-coords", True)
    # sin colores inventados por clase: lo que no trae estilo sale gris y se avisa
    ajustes.set("apply-default-materials", False)
    ajustes.set("mesher-linear-deflection", tolerancia_lineal_m)
    ajustes.set("mesher-angular-deflection", tolerancia_angular_rad)

    candidatos = sorted(
        (p for p in modelo.by_type("IfcProduct") if p.Representation is not None),
        key=lambda p: p.GlobalId,
    )
    publicados, omitidos = [], []

    def omitir(elemento, codigo):
        omitidos.append(
            {"global_id": elemento.GlobalId, "codigo": codigo, "detalle": elemento.is_a()}
        )

    avanzar("AJUSTANDO")
    for elemento in candidatos:
        codigo = _codigo_por_clase(elemento)
        if codigo:
            omitir(elemento, codigo)
            continue
        try:
            vertices, grupos, sin_color = _triangular(ajustes, elemento)
        except Exception:  # IfcOpenShell lanza tipos variados; se informa y se sigue
            # ejes y anotaciones son líneas: que no den caras no es una falla de geometría
            lineas = elemento.is_a("IfcGrid") or elemento.is_a("IfcAnnotation")
            omitir(elemento, "SIN_TRIANGULOS" if lineas else "GEOMETRIA_FALLIDA")
            continue
        if not grupos or not np.isfinite(vertices).all():
            omitir(elemento, "SIN_TRIANGULOS" if not grupos else "GEOMETRIA_FALLIDA")
            continue
        publicados.append(
            {
                "numero": len(publicados),
                "elemento": elemento,
                "vertices": vertices,
                "grupos": grupos,
                "sin_color": sin_color,
                "min": vertices.min(axis=0),
                "max": vertices.max(axis=0),
            }
        )
    if not publicados:
        raise EntradaInvalida("el IFC no tiene elementos con geometría publicable")

    minimo = np.min([e["min"] for e in publicados], axis=0)
    maximo = np.max([e["max"] for e in publicados], axis=0)
    entero = np.floor(minimo)

    avanzar("COMPROBANDO")
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destino.parent) as tmp:
        paquete = Path(tmp) / "paquete"
        paquete.mkdir()
        rutas, hijos, lejos = [ENTRADA, ELEMENTOS], [], 0.0
        for i, tesela in enumerate(_agrupar(publicados)):
            a = np.min([e["min"] for e in tesela], axis=0)
            b = np.max([e["max"] for e in tesela], axis=0)
            centro = (a + b) / 2
            datos, distancia = _glb(tesela, centro)
            lejos = max(lejos, distancia)
            ruta = f"teselas/{i}.glb"
            _escribir(paquete / ruta, datos)
            rutas.append(ruta)
            t = (centro - entero).tolist()
            hijos.append(
                {
                    "boundingVolume": {"box": _caja(a - centro, b - centro)},
                    "geometricError": 0.0,
                    "transform": [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *t, 1],
                    "content": {"uri": ruta},
                }
            )
        diagonal = float(np.linalg.norm(maximo - minimo))
        _escribir(
            paquete / ENTRADA,
            {
                "asset": {"version": "1.1"},
                "geometricError": diagonal,
                "root": {
                    "boundingVolume": {"box": _caja(minimo - entero, maximo - entero)},
                    "geometricError": diagonal,
                    "refine": "ADD",
                    "children": hijos,
                },
            },
        )

        indice = {
            "schema": _ESQUEMA_ELEMENTOS,
            "clase": "INDICE",
            "elementos": [
                {
                    "numero": e["numero"],
                    "global_id": e["elemento"].GlobalId,
                    "clase_ifc": e["elemento"].is_a(),
                    "nombre": e["elemento"].Name,
                }
                for e in publicados
            ],
        }
        contratos.validar("viewer-ifc-elements-1", indice)
        _escribir(paquete / ELEMENTOS, indice)
        for bloque, desde in enumerate(range(0, len(publicados), elementos_por_bloque)):
            tabla = {
                "schema": _ESQUEMA_ELEMENTOS,
                "clase": "PROPIEDADES",
                "indice_adim": bloque,
                "elementos": [
                    {
                        "numero": e["numero"],
                        "global_id": e["elemento"].GlobalId,
                        "conjuntos": _conjuntos(modelo, e["elemento"]),
                    }
                    for e in publicados[desde : desde + elementos_por_bloque]
                ],
            }
            contratos.validar("viewer-ifc-elements-1", tabla)
            ruta = f"propiedades/{bloque}.json"
            _escribir(paquete / ruta, tabla)
            rutas.append(ruta)

        manifiesto = {
            "schema": "jej.viewer-package/1",
            "id": id_paquete,
            "es_fixture": es_fixture,
            "tipo": "IFC",
            "unidad": "m",
            "origen_local_m": [int(v) for v in entero],
            "caja_local_m": {"min": (minimo - entero).tolist(), "max": (maximo - entero).tolist()},
            "origen": {
                "nombre": nombre_origen or origen.name,
                "formato": "IFC",
                "sha256": cabecera.sha256_archivo(origen),
                "tamano_bytes": origen.stat().st_size,
                "unidad_lineal": unidad,
                "trae_crs": _trae_crs(modelo),
            },
            "herramientas": [{"nombre": "IfcOpenShell", "version": ifcopenshell.version}],
            "parametros": [
                {
                    "nombre": nombre,
                    "valor": valor,
                    "unidad": u,
                    "fuente": fuente_tolerancias.strip(),
                }
                for nombre, valor, u in (
                    ("tolerancia_lineal", tolerancia_lineal_m, "m"),
                    ("tolerancia_angular", tolerancia_angular_rad, "rad"),
                )
            ],
            "entrada": ENTRADA,
            "archivos": [
                {
                    "ruta": ruta,
                    "tamano_bytes": (paquete / ruta).stat().st_size,
                    "sha256": cabecera.sha256_archivo(paquete / ruta),
                }
                for ruta in rutas
            ],
            "ifc": {
                "formato": "3DTILES_1_1_GLB",
                "esquema": modelo.schema,
                "elementos_con_geometria_adim": len(candidatos),
                "elementos_publicados_adim": len(publicados),
                "omitidos": omitidos,
                "bloque_adim": elementos_por_bloque,
                "distancia_max_al_origen_m": lejos,
            },
            "que_no_demuestra": [*QUE_NO_DEMUESTRA, *_aviso_sin_color(publicados)],
        }
        contratos.validar("viewer-package-1", manifiesto)
        _escribir(paquete / MANIFIESTO, manifiesto)
        publicar(paquete, destino)
    return manifiesto
