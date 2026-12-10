"""route-model -> GLB + meta + manifiesto + BOM (determinista).

Sin valores por defecto de ingeniería: la geometría usa `model-generator-params/1` (todo FIXTURE en pruebas).
Geometría en float64 en el marco escena (Z-up, mm, relativo al origen de la georreferencia).
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid

import numpy as np

from jej_kernel import canonico, contratos, geo, ruta
from jej_kernel.modelo import glb as glb_mod
from jej_kernel.modelo import malla

NS_JEJ = uuid.UUID("6a656a2d-0000-4000-8000-6a656a2e6d6f")  # fijo; documentado en ADR 0005
_ALFABETO_IFC = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"
GENERADOR = "jej.modelo"
GENERADOR_VERSION = "0.1.0"


def ifc_guid_desde(jej_id: str) -> str:
    """GUID IFC de 22 caracteres, determinista: compress(uuid5(NS_JEJ, jej_id))."""
    n = uuid.uuid5(NS_JEJ, jej_id).int
    digitos = [(n >> 126) & 0x3]
    for k in range(21):
        digitos.append((n >> (120 - 6 * k)) & 0x3F)
    return "".join(_ALFABETO_IFC[d] for d in digitos)


def _p(params: dict, clave: str) -> float:
    return float(params[clave]["valor"])


def _json(obj) -> bytes:
    return (json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _ejes_tramo(d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(horizontal lateral, vertical) ortogonales a la dirección d del tramo, con +Z hacia arriba."""
    z = np.array([0.0, 0.0, 1.0])
    lateral = np.cross(d, z)
    if np.linalg.norm(lateral) < 1e-9:
        lateral = np.array([1.0, 0.0, 0.0])
    lateral = malla.unitario(lateral)
    vertical = malla.unitario(np.cross(lateral, d))
    if vertical[2] < 0:
        vertical = -vertical
    return lateral, vertical


def generar_modelo(
    route: dict,
    georef: dict,
    params_geom: dict,
    colores: dict[str, str],
    version_numero: int = 1,
    design_version_numero: int | None = None,
    estado: str = "VIGENTE",
    qa_informe: dict | None = None,
) -> dict:
    """Devuelve {glb, meta, manifiesto, bom} como bytes (glb) y dicts (resto) + sus bytes serializados."""
    contratos.validar("route-model-1", route)
    contratos.validar("model-generator-params-1", params_geom)
    gp = params_geom["parametros"]
    marco = geo.marco_desde_georeference(georef)
    codigo = route["linea"]["codigo"]
    fixture = bool(route["es_fixture"])
    marca = " [FIXTURE]" if fixture else ""
    idx = ruta.indices(route)

    def esc(n):
        return np.array(geo.proyectado_a_escena((n["e_m"], n["n_m"], n["el_m"]), marco))

    pos = {n["id"]: esc(n) for n in route["nodos"]}
    tol = _p(gp, "cuerda_tol_mm")
    orden, _ = ruta.cadena(route)
    if not orden:
        orden = route["tramos"]

    # recortes por codos (nodos CODO con giro)
    recorte: dict[tuple[str, str], float] = {}  # (tramo_id, 'ini'|'fin') -> t
    codos = {}
    for t0, t1 in zip(orden, orden[1:], strict=False):
        nodo = idx["nodos"][t0["hasta"]]
        if nodo["tipo"] != "CODO":
            continue
        d_in = malla.unitario(pos[t0["hasta"]] - pos[t0["desde"]])
        d_out = malla.unitario(pos[t1["hasta"]] - pos[t1["desde"]])
        radio_curva = _p(gp, "codo_r_sobre_od") * t0["od_mm"]
        g = malla.geometria_codo(pos[nodo["id"]], d_in, d_out, radio_curva)
        if g is None:
            continue
        codos[nodo["id"]] = {"geo": g, "radio_curva": radio_curva, "od_mm": t0["od_mm"]}
        recorte[(t0["id"], "fin")] = g["t"]
        recorte[(t1["id"], "ini")] = g["t"]

    elementos: list[dict] = []
    meta: dict[str, dict] = {}
    manifiesto_elems: list[dict] = []
    bom = {"tubos": [], "codos": [], "valvulas": [], "soportes": []}

    def agregar(jej_id, prefijo, capa, tipo, verts, tris, desc, props, grupo=None):
        nodo_glb = (
            f"{prefijo}_{capa}_{jej_id}" if prefijo != "VALVULA" else f"VALVULA_cuerpo_{jej_id}"
        )
        if prefijo == "ACTUADOR":
            nodo_glb = f"ACTUADOR_{jej_id}"
        elementos.append(
            {"jej_id": jej_id, "nodo_glb": nodo_glb, "capa": capa, "tipo": tipo, "grupo": grupo,
             "verts": verts, "tris": tris}
        )  # fmt: skip
        meta[nodo_glb] = {"m": capa, "d": desc + marca}
        manifiesto_elems.append(
            {
                "jej_id": jej_id,
                "ifc_guid": ifc_guid_desde(jej_id),
                "nodo_glb": nodo_glb,
                "tipo": tipo,
                "capa": capa,
                "props": {**props, "grupo": grupo},
            }
        )

    # --- tubos
    for t in route["tramos"]:
        a, b = pos[t["desde"]], pos[t["hasta"]]
        d = malla.unitario(b - a)
        p0 = a + d * recorte.get((t["id"], "ini"), 0.0)
        p1 = b - d * recorte.get((t["id"], "fin"), 0.0)
        radio = t["od_mm"] / 2.0
        verts, tris = malla.tubo(p0, p1, radio, malla.n_segmentos(radio, tol))
        g = ruta.geometria_tramo(route, t, idx)
        na, nb = idx["nodos"][t["desde"]], idx["nodos"][t["hasta"]]
        largo_recto = float(np.linalg.norm(p1 - p0))
        agregar(
            t["id"], "TUBO", "hdpe", "TUBO", verts, tris,
            f"Cañería {t['material']} OD {t['od_mm']:g} mm SDR {t['sdr']:g} · L eje = {g['l3d_m'] * 1000:.0f} mm",
            {
                "eje_desde_m": [na["e_m"], na["n_m"], na["el_m"]],
                "eje_hasta_m": [nb["e_m"], nb["n_m"], nb["el_m"]],
                "od_mm": t["od_mm"], "sdr": t["sdr"], "material": t["material"], "spec_ref": t["spec_ref"],
            },
        )  # fmt: skip
        bom["tubos"].append(
            {"id": t["id"], "od_mm": t["od_mm"], "sdr": t["sdr"], "largo_eje_m": round(g["l3d_m"], 6),
             "largo_recto_m": round(largo_recto / 1000.0, 6)}
        )  # fmt: skip

    # --- codos
    for nid, c in sorted(codos.items()):
        g = c["geo"]
        radio = c["od_mm"] / 2.0
        verts, tris = malla.codo(g, radio, c["radio_curva"], malla.n_segmentos(radio, tol))
        agregar(
            f"{nid}.CODO", "CODO", "hdpe", "CODO", verts, tris,
            f"Codo {math.degrees(g['phi']):.1f}° R = {c['radio_curva']:.0f} mm OD {c['od_mm']:g} mm",
            {"nodo": nid, "radio_curva_mm": c["radio_curva"], "angulo_deg": math.degrees(g["phi"]),
             "od_mm": c["od_mm"]},
        )  # fmt: skip
        bom["codos"].append(
            {
                "nodo": nid,
                "angulo_deg": round(math.degrees(g["phi"]), 4),
                "radio_curva_mm": c["radio_curva"],
            }
        )

    # --- válvulas (cuerpo + actuador, agrupados) y soportes
    def punto_en(tramo_id, offset_m):
        t = idx["tramos"][tramo_id]
        a, b = pos[t["desde"]], pos[t["hasta"]]
        d = malla.unitario(b - a)
        return a + d * (offset_m * 1000.0), d, t

    for c in route["componentes"]:
        if c["tipo"] != "VALVULA":
            continue
        p, d, t = punto_en(c["tramo"], c["offset_m"])
        lateral, vertical = _ejes_tramo(d)
        od = c["od_mm"]
        largo, ancho = _p(gp, "valvula_largo_sobre_od") * od, _p(gp, "valvula_ancho_sobre_od") * od
        verts, tris = malla.caja(p, [d, lateral, vertical], [largo, ancho, ancho])
        agregar(
            f"{c['id']}.CUERPO", "VALVULA", "valvula", "VALVULA_CUERPO", verts, tris,
            f"Válvula {c['tag']} ({c['catalog_item']}) OD {od:g} mm",
            {"tag": c["tag"], "catalog_item": c["catalog_item"], "od_mm": od, "tramo": c["tramo"]},
            grupo=c["id"],
        )  # fmt: skip
        z = np.array([0.0, 0.0, 1.0])
        base = p + z * (ancho / 2.0)
        alto = _p(gp, "actuador_altura_sobre_od") * od
        radio_a = _p(gp, "actuador_radio_sobre_od") * od
        verts, tris = malla.cilindro(
            base, base + z * alto, radio_a, malla.n_segmentos(radio_a, tol)
        )
        agregar(
            f"{c['id']}.ACTUADOR", "ACTUADOR", "actuador", "VALVULA_ACTUADOR", verts, tris,
            f"Actuador de la válvula {c['tag']}",
            {"tag": c["tag"], "catalog_item": c["catalog_item"], "od_mm": od, "tramo": c["tramo"]},
            grupo=c["id"],
        )  # fmt: skip
        bom["valvulas"].append(
            {"id": c["id"], "tag": c["tag"], "catalog_item": c["catalog_item"], "od_mm": od}
        )

    for s in route["soportes"]:
        p, d, t = punto_en(s["tramo"], s["offset_m"])
        lateral, _ = _ejes_tramo(d)
        od = t["od_mm"]
        z = np.array([0.0, 0.0, 1.0])
        h_dir = (
            malla.unitario(np.array([d[0], d[1], 0.0]))
            if abs(d[2]) < 0.99
            else np.array([1.0, 0.0, 0.0])
        )
        ancho, alto = _p(gp, "soporte_ancho_sobre_od") * od, _p(gp, "soporte_altura_sobre_od") * od
        centro = p - z * (od / 2.0 + alto / 2.0)
        verts, tris = malla.caja(centro, [h_dir, np.cross(z, h_dir), z], [ancho, ancho, alto])
        punto_m = geo.escena_a_proyectado(tuple(float(x) for x in p), marco)
        agregar(
            s["id"], "SOPORTE", "soporte", "SOPORTE", verts, tris,
            f"Soporte {s['catalog_item']} bajo el tramo {s['tramo']}",
            {"catalog_item": s["catalog_item"], "tramo": s["tramo"], "punto_m": list(punto_m)},
        )  # fmt: skip
        bom["soportes"].append(
            {"id": s["id"], "catalog_item": s["catalog_item"], "tramo": s["tramo"]}
        )

    # --- terreno plano (solo para probar «ignorar fondo»)
    todos = np.vstack(list(pos.values()))
    margen = _p(gp, "terreno_margen_m") * 1000.0
    z_terreno = float(todos[:, 2].min()) - _p(gp, "terreno_desnivel_m") * 1000.0
    x0, y0 = todos[:, 0].min() - margen, todos[:, 1].min() - margen
    x1, y1 = todos[:, 0].max() + margen, todos[:, 1].max() + margen
    verts, tris = malla.plano(x0, y0, x1, y1, z_terreno)
    agregar(f"{codigo}-TERRENO", "TERRENO", "terreno", "TERRENO", verts, tris,
            "Terreno plano de prueba", {})  # fmt: skip

    # --- salidas
    glb_bytes = glb_mod.escribir_glb(elementos, colores)
    meta_bytes = _json(meta)
    bom["resumen"] = {
        "tubos": len(bom["tubos"]),
        "codos": len(bom["codos"]),
        "valvulas": len(bom["valvulas"]),
        "soportes": len(bom["soportes"]),
        "largo_eje_total_m": round(sum(t["largo_eje_m"] for t in bom["tubos"]), 6),
        "largo_recto_total_m": round(sum(t["largo_recto_m"] for t in bom["tubos"]), 6),
    }
    bom_bytes = _json(bom)
    manifiesto_elems.sort(key=lambda e: e["jej_id"])
    if qa_informe is None:
        qa = {"resultado": "NO_EJECUTADO", "informe_sha256": None}
    else:
        qa = {
            "resultado": "OK" if qa_informe["publicable"] else "FALLA",
            "informe_sha256": _sha(_json(qa_informe)),
        }
    route_sha = canonico.sha256_route(route)
    manifiesto = {
        "schema": "jej.model-manifest/1",
        "es_fixture": fixture,
        "modelo": {"linea_codigo": codigo, "version_numero": version_numero, "estado": estado},
        "origen": {
            "tipo": "TRAZADO",
            "design_version_numero": design_version_numero,
            "route_sha256": route_sha,
        },
        "georeference_id": georef["id"],
        "convenciones": {
            "unidades_glb": "mm",
            "ejes_glb": "Y_UP",
            "ejes_escena": "Z_UP",
            "transformacion": "GLB_YUP_MM_A_ESCENA_ZUP_MM",
        },
        "archivos": {"glb": _sha(glb_bytes), "meta": _sha(meta_bytes), "ifc": None},
        "elementos": manifiesto_elems,
        "qa": qa,
        "procedencia": {
            "generador": GENERADOR,
            "generador_version": GENERADOR_VERSION,
            "fuentes_sha256": [route_sha],
        },
        "relojes": route["relojes"],
    }
    contratos.validar("model-manifest-1", manifiesto)
    return {
        "glb": glb_bytes,
        "meta": meta,
        "meta_bytes": meta_bytes,
        "manifiesto": manifiesto,
        "manifiesto_bytes": _json(manifiesto),
        "bom": bom,
        "bom_bytes": bom_bytes,
        "elementos": elementos,
    }


def escribir_salidas(salida: dict, carpeta) -> dict[str, str]:
    """Escribe modelo.glb, meta.json, manifiesto.json y bom.json; devuelve {archivo: sha256}."""
    from pathlib import Path

    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    out = {}
    for nombre, clave in (
        ("modelo.glb", "glb"),
        ("meta.json", "meta_bytes"),
        ("manifiesto.json", "manifiesto_bytes"),
        ("bom.json", "bom_bytes"),
    ):
        (carpeta / nombre).write_bytes(salida[clave])
        out[nombre] = _sha(salida[clave])
    return out
