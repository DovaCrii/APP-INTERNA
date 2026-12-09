"""Adaptador E2: DXF con convención `jej.dxf-conv/1` -> exchange/1 (Python puro + ezdxf).

Convención (ficha §5.1): DXF R2018, $INSUNITS=6 (m).
- Eje: POLYLINE 3D en la capa del layer-map con rol EJE; XDATA app JEJ, solo códigos 1000:
    schema=jej.dxf-conv/1 ; linea=<codigo> ; nodo.<i>=<id>;<tipo> ; tramo.<i>=<id>;<od_mm>;<sdr>;<material>;<spec_ref>
- Soportes/componentes: INSERT en capas con rol SOPORTE/COMPONENTE; bloque mapeado en layer-map.bloques;
  ATTRIB: soportes JEJ_ID, CAT; componentes JEJ_ID, TAG, CAT, OD_MM.
Cualquier error rechaza la importación completa (ImportacionRechazada); no hay importación parcial.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

import ezdxf

SCHEMA = "jej.dxf-conv/1"
EXPORTADOR = "jej.dxf_e2"
EXPORTADOR_VERSION = "1.0.0"
# Límites contra archivos no confiables (estimación de Opus; el tiempo máximo lo impone el worker).
MAX_BYTES = 50 * 1024 * 1024
MAX_ENTIDADES = 500_000
ATTR_SOPORTE = ("JEJ_ID", "CAT")
ATTR_COMPONENTE = ("JEJ_ID", "TAG", "CAT", "OD_MM")


class ImportacionRechazada(Exception):
    def __init__(self, errores: list[dict]):
        super().__init__("; ".join(e["codigo"] for e in errores))
        self.errores = errores


def _xdata(pl, handle, errores):
    try:
        tags = [(t.code, t.value) for t in pl.get_xdata("JEJ")]
    except Exception:  # noqa: BLE001
        tags = []
    if not tags or any(c != 1000 for c, _ in tags):
        errores.append({"codigo": "XDATA_INVALIDO", "handle": handle})
        return None
    vals = [v for _, v in tags]
    if len(vals) < 2 or vals[0] != f"schema={SCHEMA}" or not vals[1].startswith("linea="):
        errores.append({"codigo": "XDATA_INVALIDO", "handle": handle})
        return None
    nodos, tramos = [], []
    try:
        for v in vals[2:]:
            clave, _, resto = v.partition("=")
            partes = resto.split(";")
            if clave.startswith("nodo."):
                nodos.append({"id": partes[0], "tipo": partes[1]})
            elif clave.startswith("tramo."):
                tramos.append(
                    {
                        "id": partes[0],
                        "od_mm": float(partes[1]),
                        "sdr": float(partes[2]),
                        "material": partes[3],
                        "spec_ref": partes[4],
                    }
                )
            else:
                raise ValueError(clave)
    except (ValueError, IndexError):
        errores.append({"codigo": "XDATA_INVALIDO", "handle": handle})
        return None
    return {"linea": vals[1].partition("=")[2], "nodos": nodos, "tramos": tramos}


def _dist_mm(p, q):
    return 1000.0 * math.dist(p, q)


def importar_dxf(
    ruta_dxf: str | Path,
    layer_map: dict,
    georeference_id: str,
    imp_tol_extremo_mm: float,
    imp_tol_insercion_mm: float,
    relojes: dict,
    es_fixture: bool = False,
    max_bytes: int = MAX_BYTES,
    max_entidades: int = MAX_ENTIDADES,
) -> tuple[dict, list[dict]]:
    """Devuelve (exchange/1, avisos). Lanza ImportacionRechazada ante cualquier error."""
    ruta_dxf = Path(ruta_dxf)
    tam = ruta_dxf.stat().st_size
    if tam > max_bytes:
        raise ImportacionRechazada(
            [{"codigo": "ARCHIVO_DEMASIADO_GRANDE", "bytes": tam, "max_bytes": max_bytes}]
        )
    sha = hashlib.sha256(ruta_dxf.read_bytes()).hexdigest()
    doc = ezdxf.readfile(str(ruta_dxf))
    n_entidades = len(doc.modelspace())
    if n_entidades > max_entidades:
        raise ImportacionRechazada(
            [
                {
                    "codigo": "DEMASIADAS_ENTIDADES",
                    "entidades": n_entidades,
                    "max_entidades": max_entidades,
                }
            ]
        )
    errores: list[dict] = []
    avisos: list[dict] = []
    if int(doc.header.get("$INSUNITS", 0)) != 6:
        raise ImportacionRechazada([{"codigo": "UNIDADES_NO_SOPORTADAS"}])

    capas = {c["nombre"]: c for c in layer_map["capas"]}
    bloques = {b["nombre"]: b for b in layer_map["bloques"]}
    msp = doc.modelspace()

    # 1) Ejes
    polis = []
    codigo_linea = None
    for pl in msp.query("POLYLINE"):
        capa = capas.get(pl.dxf.layer)
        if capa is None:
            avisos.append({"codigo": "CAPA_NO_MAPEADA", "capa": pl.dxf.layer})
            continue
        if capa["rol"] != "EJE":
            continue
        handle = pl.dxf.handle
        x = _xdata(pl, handle, errores)
        if x is None:
            continue
        verts = [tuple(float(c) for c in v.dxf.location) for v in pl.vertices]
        if len(x["nodos"]) != len(verts) or len(x["tramos"]) != len(verts) - 1:
            errores.append({"codigo": "XDATA_INCONSISTENTE", "handle": handle})
            continue
        codigo_linea = codigo_linea or capa["linea_codigo"]
        polis.append({"handle": handle, "verts": verts, **x})

    nodos, tramos = [], []
    if polis:
        ultimos = {p["nodos"][-1]["id"] for p in polis}
        inicios = [p for p in polis if p["nodos"][0]["id"] not in ultimos]
        if len(inicios) != 1:
            errores.append({"codigo": "CADENA_ROTA"})
        else:
            restantes = [p for p in polis if p is not inicios[0]]
            actual = inicios[0]
            cadena = [actual]
            while True:
                siguiente = next(
                    (p for p in restantes if p["nodos"][0]["id"] == actual["nodos"][-1]["id"]), None
                )
                if siguiente is None:
                    break
                restantes.remove(siguiente)
                cadena.append(siguiente)
                actual = siguiente
            if restantes:
                errores.append({"codigo": "CADENA_ROTA"})
            for i, p in enumerate(cadena):
                for j, n in enumerate(p["nodos"]):
                    if i > 0 and j == 0:
                        previo = nodos[-1]
                        gap = _dist_mm(
                            (previo["e_m"], previo["n_m"], previo["el_m"]), p["verts"][0]
                        )
                        if gap > imp_tol_extremo_mm:
                            errores.append(
                                {
                                    "codigo": "EXTREMO_ABIERTO",
                                    "nodo_id": n["id"],
                                    "gap_mm": round(gap, 3),
                                }
                            )
                        continue  # se funde: se conserva la coordenada de la primera polilínea
                    e, nn, el = p["verts"][j]
                    nodos.append(
                        {
                            "id": n["id"],
                            "tipo": n["tipo"],
                            "e_m": e,
                            "n_m": nn,
                            "el_m": el,
                            "ref_herramienta": {"tipo": "HANDLE_DWG", "valor": p["handle"]},
                        }
                    )
                for k, t in enumerate(p["tramos"]):
                    tramos.append(
                        {
                            "id": t["id"],
                            "desde": p["nodos"][k]["id"],
                            "hasta": p["nodos"][k + 1]["id"],
                            "od_mm": t["od_mm"],
                            "sdr": t["sdr"],
                            "material": t["material"],
                            "spec_ref": t["spec_ref"],
                            "ref_herramienta": {"tipo": "HANDLE_DWG", "valor": p["handle"]},
                        }
                    )

    # 2) Soportes y componentes
    pos = {n["id"]: (n["e_m"], n["n_m"], n["el_m"]) for n in nodos}
    geom = []
    for t in tramos:
        a, b = pos[t["desde"]], pos[t["hasta"]]
        geom.append((t, a, b, math.dist(a, b)))

    def ubicar(p, id_):
        d_min = None
        for i, (t, a, b, largo) in enumerate(geom):
            if largo == 0:
                continue
            ab = [b[k] - a[k] for k in range(3)]
            ap = [p[k] - a[k] for k in range(3)]
            tt = sum(ap[k] * ab[k] for k in range(3)) / (largo * largo)
            proy = [a[k] + tt * ab[k] for k in range(3)]
            d = 1000.0 * math.dist(p, proy)
            d_min = d if d_min is None else min(d_min, d)
            ultimo = i == len(geom) - 1
            if d <= imp_tol_insercion_mm and 0 <= tt and (tt < 1 or (ultimo and tt <= 1)):
                return t["id"], tt * largo
        errores.append(
            {
                "codigo": "INSERCION_FUERA_DE_EJE",
                "id": id_,
                "d_min_mm": None if d_min is None else round(d_min, 3),
            }
        )
        return None

    soportes, componentes = [], []
    for ins in msp.query("INSERT"):
        capa = capas.get(ins.dxf.layer)
        if capa is None:
            avisos.append({"codigo": "CAPA_NO_MAPEADA", "capa": ins.dxf.layer})
            continue
        if capa["rol"] not in ("SOPORTE", "COMPONENTE"):
            continue
        handle = ins.dxf.handle
        blq = bloques.get(ins.dxf.name)
        if blq is None:
            errores.append(
                {"codigo": "BLOQUE_NO_MAPEADO", "bloque": ins.dxf.name, "handle": handle}
            )
            continue
        attrs = {a.dxf.tag: a.dxf.text for a in ins.attribs}
        req = ATTR_SOPORTE if blq["rol"] == "SOPORTE" else ATTR_COMPONENTE
        faltan = [k for k in req if k not in attrs or attrs[k] == ""]
        if faltan:
            errores.append({"codigo": "ATRIBUTO_FALTANTE", "handle": handle, "atributos": faltan})
            continue
        punto = tuple(float(c) for c in ins.dxf.insert)
        ubic = ubicar(punto, attrs["JEJ_ID"])
        if ubic is None or not geom:
            continue
        tramo_id, offset_m = ubic
        ref = {"tipo": "HANDLE_DWG", "valor": handle}
        if blq["rol"] == "SOPORTE":
            soportes.append(
                {
                    "id": attrs["JEJ_ID"],
                    "tipo": blq["tipo"],
                    "tramo": tramo_id,
                    "offset_m": offset_m,
                    "catalog_item": attrs["CAT"],
                    "ref_herramienta": ref,
                }
            )
        else:
            componentes.append(
                {
                    "id": attrs["JEJ_ID"],
                    "tipo": blq["tipo"],
                    "tramo": tramo_id,
                    "offset_m": offset_m,
                    "catalog_item": attrs["CAT"],
                    "od_mm": float(attrs["OD_MM"]),
                    "tag": attrs["TAG"],
                    "ref_herramienta": ref,
                }
            )

    if errores:
        raise ImportacionRechazada(errores)

    soportes.sort(key=lambda e: e["id"])
    componentes.sort(key=lambda e: e["id"])
    exchange = {
        "schema": "jej.exchange/1",
        "es_fixture": es_fixture,
        "origen_herramienta": {
            "herramienta": "OTRO",
            "version": str(doc.header.get("$ACADVER", "")),
            "archivo_sha256": sha,
            "exportador": EXPORTADOR,
            "exportador_version": EXPORTADOR_VERSION,
        },
        "unidades_lineales": "m",
        "georeference_id": georeference_id,
        "linea": {"codigo": codigo_linea},
        "nodos": nodos,
        "tramos": tramos,
        "componentes": componentes,
        "soportes": soportes,
        "relojes": relojes,
    }
    return exchange, avisos
