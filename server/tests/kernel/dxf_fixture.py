"""Generador de DXF de prueba (NO es código de producción). Usa ezdxf."""

from __future__ import annotations

import ezdxf

from jej_kernel import ruta

CAPA_EJE = "JEJ-ME-FX-L1-EJE"
CAPA_SOP = "JEJ-ME-FX-L1-SOP"
CAPA_VAL = "JEJ-ME-FX-L1-VAL"


def _bloque(doc, nombre, atributos):
    blk = doc.blocks.new(name=nombre)
    blk.add_circle((0, 0, 0), 0.1)
    for tag in atributos:
        blk.add_attdef(tag, (0, 0, 0), dxfattribs={"height": 0.1})


def _xdata(codigo, nodos, tramos):
    tags = [(1000, "schema=jej.dxf-conv/1"), (1000, f"linea={codigo}")]
    for i, n in enumerate(nodos):
        tags.append((1000, f"nodo.{i}={n['id']};{n['tipo']}"))
    for i, t in enumerate(tramos):
        tags.append(
            (
                1000,
                f"tramo.{i}={t['id']};{t['od_mm']!r};{t['sdr']!r};{t['material']};{t['spec_ref']}",
            )
        )
    return tags


def generar_dxf(exchange: dict, variante: str, destino) -> None:
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 6
    doc.appids.add("JEJ")
    for capa in (CAPA_EJE, CAPA_SOP, CAPA_VAL):
        doc.layers.add(capa)
    _bloque(doc, "FX_SOPORTE_A", ("JEJ_ID", "CAT"))
    _bloque(doc, "FX_VALVULA", ("JEJ_ID", "TAG", "CAT", "OD_MM"))
    _bloque(doc, "FX_BLOQUE_DESCONOCIDO", ("JEJ_ID", "TAG", "CAT", "OD_MM"))
    msp = doc.modelspace()
    codigo = exchange["linea"]["codigo"]
    nodos = exchange["nodos"]
    tramos = exchange["tramos"]

    def polilinea(ns, ts, primer_vertice_delta=(0.0, 0.0, 0.0)):
        pts = [(n["e_m"], n["n_m"], n["el_m"]) for n in ns]
        pts[0] = tuple(p + d for p, d in zip(pts[0], primer_vertice_delta, strict=True))
        pl = msp.add_polyline3d(pts, dxfattribs={"layer": CAPA_EJE})
        pl.set_xdata("JEJ", _xdata(codigo, ns, ts))

    if variante == "BASE" or variante == "BLOQUE_SIN_MAPEAR":
        polilinea(nodos, tramos)
    elif variante in ("PARTIDA_OK", "EXTREMO_ABIERTO_5MM"):
        i6 = next(i for i, n in enumerate(nodos) if n["id"] == "FX-L1-N06")
        delta = (0.0, 0.005, 0.0) if variante == "EXTREMO_ABIERTO_5MM" else (0.0, 0.0, 0.0)
        polilinea(nodos[: i6 + 1], tramos[:i6])
        polilinea(nodos[i6:], tramos[i6:], delta)
    else:
        raise ValueError(variante)

    # El generador usa el exchange como si fuera un route-model para ubicar inserciones.
    r = {"nodos": nodos, "tramos": tramos, "componentes": [], "soportes": []}
    for s in exchange["soportes"]:
        p = ruta.posicion(r, s["tramo"], s["offset_m"])
        ref = msp.add_blockref("FX_SOPORTE_A", p, dxfattribs={"layer": CAPA_SOP})
        ref.add_auto_attribs({"JEJ_ID": s["id"], "CAT": s["catalog_item"]})
    for c in exchange["componentes"]:
        p = ruta.posicion(r, c["tramo"], c["offset_m"])
        ref = msp.add_blockref("FX_VALVULA", p, dxfattribs={"layer": CAPA_VAL})
        ref.add_auto_attribs(
            {
                "JEJ_ID": c["id"],
                "TAG": c["tag"],
                "CAT": c["catalog_item"],
                "OD_MM": repr(c["od_mm"]),
            }
        )
    if variante == "BLOQUE_SIN_MAPEAR":
        n10 = next(n for n in nodos if n["id"] == "FX-L1-N10")
        ref = msp.add_blockref(
            "FX_BLOQUE_DESCONOCIDO",
            (n10["e_m"], n10["n_m"], n10["el_m"]),
            dxfattribs={"layer": CAPA_VAL},
        )
        ref.add_auto_attribs({"JEJ_ID": "FX-L1-X1", "TAG": "X1", "CAT": "X", "OD_MM": "100.0"})
    doc.saveas(str(destino))
