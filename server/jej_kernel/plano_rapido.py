"""Plano rápido mínimo (planta + corte por estación) solo con ezdxf. BORRADOR – NO OFICIAL.

Entradas: route-model + drawing-view/1. Salida: DXF R2018 ($INSUNITS=6). Sin PDF ni HLR en el encargo 1.
Todo TEXT lleva XDATA JEJ: ref=<elemento_id>, campo=<EL|PEND|L3D|TAG|SOP|EST|OD|ROTULO>.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import ezdxf

from jej_kernel import contratos, ruta

GENERADOR = "jej.plano_rapido"
DENOMINADORES = [20, 50, 100, 200, 250, 500, 1000, 2000]
HOJA_A3_MM = (420.0, 297.0)
AREA_UTIL_MM = (400.0, 277.0)
ROTULO_MM = (180.0, 40.0)
ALTO_TEXTO_MM = 2.5
SKIP_HEADER = {
    "$TDCREATE",
    "$TDUCREATE",
    "$TDUPDATE",
    "$TDUUPDATE",
    "$TDINDWG",
    "$TDUSRTIMER",
    "$FINGERPRINTGUID",
    "$VERSIONGUID",
}
_GUID = re.compile(r"^\{[0-9A-Fa-f]{8}(-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}\}$")
_SELLO_EZDXF = re.compile(r"^\d+\.\d+(\.\d+)? @ \d{4}-\d{2}-\d{2}T")
CAPAS = ["JEJ-QP-EJE", "JEJ-QP-TXT", "JEJ-QP-SOP", "JEJ-QP-VAL", "JEJ-QP-CORTE", "JEJ-QP-MARCO"]


class NoCabeEnHoja(ValueError):
    def __init__(self, denominador_sugerido: int | None):
        super().__init__(f"NO_CABE_EN_HOJA (denominador_sugerido={denominador_sugerido})")
        self.codigo = "NO_CABE_EN_HOJA"
        self.denominador_sugerido = denominador_sugerido


class EstacionFueraDeRango(ValueError):
    codigo = "ESTACION_FUERA_DE_RANGO"


def _sugerir(ancho_m: float, alto_m: float) -> int | None:
    for d in DENOMINADORES:
        if ancho_m * 1000 / d <= AREA_UTIL_MM[0] and alto_m * 1000 / d <= AREA_UTIL_MM[1]:
            return d
    return None


class _Dibujo:
    def __init__(self, vista: dict):
        self.vista = vista
        self.den = vista["escala_denominador"]
        self.h = ALTO_TEXTO_MM * self.den / 1000.0
        self.doc = ezdxf.new("R2018")
        self.doc.header["$INSUNITS"] = 6
        self.doc.appids.add("JEJ")
        for c in CAPAS:
            self.doc.layers.add(c)
        self.msp = self.doc.modelspace()

    def texto(self, txt, pos, capa, ref, campo):
        t = self.msp.add_text(txt, height=self.h, dxfattribs={"layer": capa})
        t.set_placement(pos)
        t.set_xdata("JEJ", [(1000, f"ref={ref}"), (1000, f"campo={campo}")])
        return t

    def marco_y_rotulo(self, bbox):
        (x0, y0, x1, y1) = bbox
        ancho_m, alto_m = x1 - x0, y1 - y0
        if (
            ancho_m * 1000 / self.den > AREA_UTIL_MM[0]
            or alto_m * 1000 / self.den > AREA_UTIL_MM[1]
        ):
            raise NoCabeEnHoja(_sugerir(ancho_m, alto_m))
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        k = self.den / 1000.0
        hx, hy = HOJA_A3_MM[0] * k / 2, HOJA_A3_MM[1] * k / 2
        self.msp.add_lwpolyline(
            [(cx - hx, cy - hy), (cx + hx, cy - hy), (cx + hx, cy + hy), (cx - hx, cy + hy)],
            close=True,
            dxfattribs={"layer": "JEJ-QP-MARCO"},
        )
        rx0, ry0 = cx + hx - ROTULO_MM[0] * k, cy - hy
        rx1, ry1 = cx + hx, cy - hy + ROTULO_MM[1] * k
        self.msp.add_lwpolyline(
            [(rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1)],
            close=True,
            dxfattribs={"layer": "JEJ-QP-MARCO"},
        )
        v = self.vista
        r = v["rotulo"]
        lineas = [
            "BORRADOR – NO OFICIAL",
            f"PROYECTO {r['proyecto']}",
            f"TITULO {r['titulo']}",
            f"LINEA {v['linea_id']}",
            f"VERSION DISEÑO {v['design_version_numero']}",
            f"ESCALA 1:{self.den}",
            f"FECHA {r['fecha_documento']}",
            f"GENERADOR {GENERADOR} {v['generador']['version']}",
            f"ID {v['id']}",
        ]
        paso = 4.0 * k
        for i, linea in enumerate(lineas):
            self.texto(linea, (rx0 + k, ry1 - (i + 1) * paso), "JEJ-QP-TXT", v["id"], "ROTULO")

    def guardar(self, destino):
        self.doc.saveas(str(destino))


def generar(route: dict, vista: dict, destino: str | Path) -> None:
    contratos.validar("drawing-view-1", vista)
    if vista["tipo"] == "PLANTA":
        _planta(route, vista, destino)
    else:
        _corte(route, vista, destino)


def _planta(route, vista, destino):
    d = _Dibujo(vista)
    idx = ruta.indices(route)
    puntos = [(n["e_m"], n["n_m"]) for n in route["nodos"]]
    orden, _ = ruta.cadena(route)
    if orden:
        puntos = [(idx["nodos"][orden[0]["desde"]]["e_m"], idx["nodos"][orden[0]["desde"]]["n_m"])]
        puntos += [
            (idx["nodos"][t["hasta"]]["e_m"], idx["nodos"][t["hasta"]]["n_m"]) for t in orden
        ]
    d.msp.add_lwpolyline(puntos, dxfattribs={"layer": "JEJ-QP-EJE"})
    for n in route["nodos"]:
        d.texto(f"EL {n['el_m']:.3f}", (n["e_m"], n["n_m"]), "JEJ-QP-TXT", n["id"], "EL")
    for t in route["tramos"]:
        g = ruta.geometria_tramo(route, t, idx)
        a, b = idx["nodos"][t["desde"]], idx["nodos"][t["hasta"]]
        mx, my = (a["e_m"] + b["e_m"]) / 2, (a["n_m"] + b["n_m"]) / 2
        pend = "n/d" if g["pend_pct"] is None else f"{g['pend_pct']:+.2f}"
        d.texto(f"{pend} %", (mx, my + d.h * 1.2), "JEJ-QP-TXT", t["id"], "PEND")
        d.texto(f"L={g['l3d_m']:.3f} m", (mx, my - d.h * 2.4), "JEJ-QP-TXT", t["id"], "L3D")
    for c in route["componentes"]:
        p = ruta.posicion(route, c["tramo"], c["offset_m"])
        d.msp.add_circle((p[0], p[1]), 0.25, dxfattribs={"layer": "JEJ-QP-VAL"})
        d.texto(c["tag"], (p[0] + 0.3, p[1] + 0.3), "JEJ-QP-VAL", c["id"], "TAG")
    for s in route["soportes"]:
        p = ruta.posicion(route, s["tramo"], s["offset_m"])
        t = idx["tramos"][s["tramo"]]
        g = ruta.geometria_tramo(route, t, idx)
        if g["l_h_m"] > 1e-9:
            ux, uy = -g["d_n_m"] / g["l_h_m"], g["d_e_m"] / g["l_h_m"]
        else:
            ux, uy = 0.0, 1.0
        d.msp.add_line(
            (p[0] - 0.25 * ux, p[1] - 0.25 * uy),
            (p[0] + 0.25 * ux, p[1] + 0.25 * uy),
            dxfattribs={"layer": "JEJ-QP-SOP"},
        )
        d.texto(f"SOP {s['id']}", (p[0] + 0.3 * ux, p[1] + 0.3 * uy), "JEJ-QP-SOP", s["id"], "SOP")
    xs = [p[0] for p in puntos]
    ys = [p[1] for p in puntos]
    d.marco_y_rotulo((min(xs), min(ys), max(xs), max(ys)))
    d.guardar(destino)


def _corte(route, vista, destino):
    d = _Dibujo(vista)
    est = ruta.estaciones(route)
    if est is None:
        raise ValueError("CADENA_ROTA: no se puede cortar un trazado sin cadena completa")
    s = vista["estacion_m"]
    total = ruta.estacion_total_m(est)
    if s < 0 or s > total:
        raise EstacionFueraDeRango(f"estación {s} fuera de [0, {total:.3f}]")
    idx = ruta.indices(route)
    orden, _ = ruta.cadena(route)
    elegido = None
    for i, t in enumerate(orden):
        e0, e1, _l = est["tramos"][t["id"]]
        if e0 <= s < e1 or (i == len(orden) - 1 and e0 <= s <= e1):
            elegido = t
            break
    e0, _e1, l3d = est["tramos"][elegido["id"]]
    f = (s - e0) / l3d
    a, b = idx["nodos"][elegido["desde"]], idx["nodos"][elegido["hasta"]]
    el_p = a["el_m"] + (b["el_m"] - a["el_m"]) * f
    d.msp.add_circle((0.0, el_p), elegido["od_mm"] / 2000.0, dxfattribs={"layer": "JEJ-QP-CORTE"})
    d.texto(f"EST {s:.3f} m", (0.3, el_p + 0.4), "JEJ-QP-TXT", elegido["id"], "EST")
    d.texto(f"EL {el_p:.3f}", (0.3, el_p), "JEJ-QP-TXT", elegido["id"], "EL")
    d.texto(
        f"OD {elegido['od_mm']:.1f} SDR {elegido['sdr']:g}",
        (0.3, el_p - 0.4),
        "JEJ-QP-TXT",
        elegido["id"],
        "OD",
    )
    w = vista["ancho_ventana_m"]
    d.marco_y_rotulo((-w / 2, el_p - w / 2, w / 2, el_p + w / 2))
    d.guardar(destino)


def sha_normalizado(path: str | Path) -> str:
    """SHA-256 del DXF sin las variables de fecha/GUID del HEADER (comparación determinista)."""
    lineas = Path(path).read_text(encoding="utf-8").splitlines()
    pares = [(lineas[i].strip(), lineas[i + 1]) for i in range(0, len(lineas) - 1, 2)]
    salida: list[str] = []
    en_header = False
    omitiendo = False
    for codigo, valor in pares:
        if codigo == "2" and valor.strip() == "HEADER":
            en_header = True
        if en_header and codigo == "0" and valor.strip() == "ENDSEC":
            en_header = False
            omitiendo = False
        if en_header and codigo == "9":
            omitiendo = valor.strip() in SKIP_HEADER
        if omitiendo:
            continue
        # Valores no deterministas fuera del HEADER: GUID y sello "versión @ fecha" de ezdxf.
        if _GUID.match(valor.strip()) or _SELLO_EZDXF.match(valor.strip()):
            continue
        salida.append(f"{codigo}\n{valor}")
    return hashlib.sha256("\n".join(salida).encode("utf-8")).hexdigest()


def leer_textos(path: str | Path) -> list[dict]:
    """[{texto, ref, campo, capa}] de todos los TEXT del DXF."""
    doc = ezdxf.readfile(str(path))
    out = []
    for e in doc.modelspace().query("TEXT"):
        tags = [t.value for t in e.get_xdata("JEJ")]
        kv = dict(v.split("=", 1) for v in tags)
        out.append(
            {"texto": e.dxf.text, "ref": kv["ref"], "campo": kv["campo"], "capa": e.dxf.layer}
        )
    return out


__all__ = ["generar", "sha_normalizado", "leer_textos", "NoCabeEnHoja", "EstacionFueraDeRango"]
