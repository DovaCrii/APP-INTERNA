"""Escritor GLB (glTF 2.0 binario) determinista, solo con struct + json + numpy.

Convenciones (ADR 0004): vértices relativos al centro de cada pieza, en Y-up y mm (float32);
`node.translation` = centro de la pieza en Y-up mm (número JSON, doble precisión);
`node.extras = {jej_id, capa, tipo, grupo}`; un material por capa; orden por jej_id; claves JSON ordenadas.
"""

from __future__ import annotations

import json
import struct

import numpy as np

from jej_kernel import geo

MAGIC_GLB = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942


def _hex_a_rgb(h: str) -> list[float]:
    h = h.lstrip("#")
    return [round(int(h[i : i + 2], 16) / 255.0, 6) for i in (0, 2, 4)]


def _relleno(b: bytes, caracter: bytes) -> bytes:
    return b + caracter * ((4 - len(b) % 4) % 4)


def escribir_glb(elementos: list[dict], colores: dict[str, str]) -> bytes:
    """elementos: [{jej_id, nodo_glb, capa, tipo, grupo, verts(N,3 escena mm), tris(M,3)}]."""
    elementos = sorted(elementos, key=lambda e: e["jej_id"])
    capas = sorted({e["capa"] for e in elementos})
    indice_capa = {c: i for i, c in enumerate(capas)}
    materiales = [
        {
            "name": c,
            "pbrMetallicRoughness": {
                "baseColorFactor": [*_hex_a_rgb(colores[c]), 1.0],
                "metallicFactor": 0.1,
                "roughnessFactor": 0.8,
            },
            "doubleSided": True,
        }
        for c in capas
    ]
    binario = bytearray()
    vistas, accesores, nodos, mallas = [], [], [], []
    for i, e in enumerate(elementos):
        v = np.asarray(e["verts"], dtype=np.float64)
        centro = (v.min(axis=0) + v.max(axis=0)) / 2.0
        local = v - centro
        # escena (Z-up) -> GLB (Y-up): g = (sx, sz, -sy)
        local_glb = np.column_stack([local[:, 0], local[:, 2], -local[:, 1]]).astype("<f4")
        traslacion = geo.escena_a_glb(tuple(float(c) for c in centro))
        tris = np.asarray(e["tris"], dtype="<u4")

        ini_pos = len(binario)
        binario += local_glb.tobytes()
        vistas.append(
            {"buffer": 0, "byteOffset": ini_pos, "byteLength": local_glb.nbytes, "target": 34962}
        )
        accesores.append(
            {
                "bufferView": len(vistas) - 1,
                "componentType": 5126,
                "count": int(local_glb.shape[0]),
                "type": "VEC3",
                "min": [float(x) for x in local_glb.min(axis=0)],
                "max": [float(x) for x in local_glb.max(axis=0)],
            }
        )
        a_pos = len(accesores) - 1
        ini_idx = len(binario)
        binario += tris.tobytes()
        vistas.append(
            {"buffer": 0, "byteOffset": ini_idx, "byteLength": tris.nbytes, "target": 34963}
        )
        accesores.append(
            {
                "bufferView": len(vistas) - 1,
                "componentType": 5125,
                "count": int(tris.size),
                "type": "SCALAR",
            }
        )
        a_idx = len(accesores) - 1
        mallas.append(
            {
                "name": e["nodo_glb"],
                "primitives": [
                    {
                        "attributes": {"POSITION": a_pos},
                        "indices": a_idx,
                        "material": indice_capa[e["capa"]],
                        "mode": 4,
                    }
                ],
            }
        )
        nodos.append(
            {
                "name": e["nodo_glb"],
                "mesh": i,
                "translation": [float(x) for x in traslacion],
                "extras": {
                    "jej_id": e["jej_id"],
                    "capa": e["capa"],
                    "tipo": e["tipo"],
                    "grupo": e.get("grupo"),
                },
            }
        )
    doc = {
        "asset": {"version": "2.0", "generator": "jej.modelo 0.1.0"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodos)))}],
        "nodes": nodos,
        "meshes": mallas,
        "materials": materiales,
        "accessors": accesores,
        "bufferViews": vistas,
        "buffers": [{"byteLength": len(binario)}],
    }
    cuerpo_json = _relleno(
        json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
        b" ",
    )
    cuerpo_bin = _relleno(bytes(binario), b"\x00")
    total = 12 + 8 + len(cuerpo_json) + 8 + len(cuerpo_bin)
    return (
        struct.pack("<III", MAGIC_GLB, 2, total)
        + struct.pack("<II", len(cuerpo_json), CHUNK_JSON)
        + cuerpo_json
        + struct.pack("<II", len(cuerpo_bin), CHUNK_BIN)
        + cuerpo_bin
    )


def leer_glb(datos: bytes) -> tuple[dict, bytes]:
    """Lector independiente (solo para pruebas): devuelve (json, binario)."""
    magic, version, total = struct.unpack_from("<III", datos, 0)
    if magic != MAGIC_GLB or version != 2 or total != len(datos):
        raise ValueError("GLB inválido")
    largo_json, tipo = struct.unpack_from("<II", datos, 12)
    if tipo != CHUNK_JSON:
        raise ValueError("falta chunk JSON")
    doc = json.loads(datos[20 : 20 + largo_json].decode("utf-8"))
    pos = 20 + largo_json
    largo_bin, tipo = struct.unpack_from("<II", datos, pos)
    if tipo != CHUNK_BIN:
        raise ValueError("falta chunk BIN")
    return doc, datos[pos + 8 : pos + 8 + largo_bin]
