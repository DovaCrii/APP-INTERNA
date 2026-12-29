"""Compara un octree Potree 2 con la verdad del LAZ: conteo, repetidos, precisión y peso. Spike E42 T0.

  python -I verificar.py <carpeta_potree> <verdad.npz> <archivo.laz> <x> <y> <z>

x y z: punto conocido en metros (se identifica por la intensidad 65535).
"""

import json
import struct
import sys
from pathlib import Path

import numpy as np


def jerarquia(datos: bytes, clave: str, inicio: int, largo: int, nodos: dict) -> None:
    cola, i = [clave], 0
    for pos in range(inicio, inicio + largo - 21, 22):
        tipo, mascara, n, desde, tam = struct.unpack_from("<BBIqq", datos, pos)
        actual = cola[i]
        i += 1
        if tipo == 2 and pos != inicio:
            jerarquia(datos, actual, desde, tam, nodos)
            continue
        nodos[actual] = (desde, tam)
        cola += [actual + str(o) for o in range(8) if mascara & (1 << o)]


def caja(nombre: str, mn, mx):
    mn, mx = np.array(mn, float), np.array(mx, float)
    for c in nombre[1:]:
        medio = (mn + mx) / 2
        bits = np.array([int(c) & 4, int(c) & 2, int(c) & 1], bool)
        mn, mx = np.where(bits, medio, mn), np.where(bits, mx, medio)
    return mn, mx


def leer(carpeta: Path):
    meta = json.loads((carpeta / "metadata.json").read_text())
    h = (carpeta / "hierarchy.bin").read_bytes()
    nodos: dict = {}
    jerarquia(h, "r", 0, meta["hierarchy"]["firstChunkSize"], nodos)
    desplazamientos, paso = {}, 0
    for a in meta["attributes"]:
        desplazamientos[a["name"]] = paso
        paso += a["size"]
    octree = np.memmap(carpeta / "octree.bin", dtype=np.uint8, mode="r")
    bloques = {k: octree[d:d + t].reshape(-1, paso) for k, (d, t) in nodos.items() if t}
    return meta, bloques, desplazamientos, paso


def campo(bloque, desde, tipo, n):
    ancho = np.dtype(tipo).itemsize * n
    return np.ascontiguousarray(bloque[:, desde:desde + ancho]).view(tipo).reshape(-1, n)


def ordenar(t: np.ndarray) -> np.ndarray:
    return t[np.lexsort(t.T[::-1])]


def main(carpeta: Path, verdad: Path, laz: Path, conocido: np.ndarray) -> None:
    meta, bloques, desp, paso = leer(carpeta)
    v = np.load(verdad)
    escala, offset = np.array(meta["scale"]), np.array(meta["offset"])
    mn, mx = meta["boundingBox"]["min"], meta["boundingBox"]["max"]
    color = "rgb" if "rgb" in desp else None

    partes, mundos, err_chico, err_grande, lado_max_chico = [], [], 0.0, 0.0, 0.0
    paso_verdad = float(v["escala"])
    for nombre, b in bloques.items():
        mundo = campo(b, desp["position"], "<i4", 3) * escala + offset  # float64, como el lector
        cmin, cmax = caja(nombre, mn, mx)
        centro = (cmin + cmax) / 2
        reconstruido = centro + (mundo - centro).astype(np.float32).astype(np.float64)
        e = float(np.linalg.norm(reconstruido - mundo, axis=1).max() * 1000)
        lado = float((cmax - cmin).max())
        if lado <= 256:
            err_chico, lado_max_chico = max(err_chico, e), max(lado_max_chico, lado)
        else:
            err_grande = max(err_grande, e)
        mundos.append(mundo)
        columnas = [np.rint((mundo - v["offset"]) / paso_verdad).astype(np.int64)]
        columnas.append(campo(b, desp["intensity"], "<u2", 1).astype(np.int64))
        if color:
            columnas.append(campo(b, desp[color], "<u2", 3).astype(np.int64))
        partes.append(np.hstack(columnas))

    publicado = np.vstack(partes)
    columnas = [v["pasos"], v["intensidad"].astype(np.int64)[:, None]]
    if color:
        columnas.append(v["rgb"].astype(np.int64))
    esperado = ordenar(np.hstack(columnas))
    iguales = lambda p: p.shape == esperado.shape and bool(np.array_equal(ordenar(p), esperado))

    corrido = publicado.copy()
    corrido[:, 0] += round(0.002 / paso_verdad)  # origen corrido 2 mm

    # contra la fuente (antes de guardar): se emparejan ambos conjuntos ordenados por milímetro
    todo = np.vstack(mundos)

    def por_mm(a):
        k = np.rint((a - v["offset"]) * 1000).astype(np.int64)
        return a[np.lexsort(k.T[::-1])], k[np.lexsort(k.T[::-1])]

    (a, ka), (b, kb) = por_mm(todo), por_mm(v["fuente"])
    mismo_mm = a.shape == b.shape and bool(np.array_equal(ka, kb))
    pasos_dif = None
    if not iguales(publicado):
        d = ordenar(publicado[:, :1]) - ordenar(esperado[:, :1])
        pasos_dif = [int(d.min()), int(d.max())]
    marcados = todo[publicado[:, 3] == 65535]
    bytes_potree = sum((carpeta / f).stat().st_size for f in ("metadata.json", "hierarchy.bin", "octree.bin"))
    n = len(esperado)
    informe = {
        "puntos_original": n, "puntos_publicados": len(publicado),
        "meta_points": meta["points"], "conjunto_igual": iguales(publicado),
        "control_falta_un_punto_detectado": not iguales(publicado[1:]),
        "control_origen_2mm_detectado": not iguales(corrido),
        "diferencia_en_pasos_eje_x": pasos_dif,
        "igual_a_la_fuente_al_milimetro": mismo_mm,
        "error_max_contra_fuente_mm": round(float(np.abs(a - b).max() * 1000), 5) if mismo_mm else None,  # sin igualdad no hay emparejamiento fiable
        "punto_conocido_error_mm": [round(float(np.linalg.norm(p - conocido) * 1000), 5) for p in marcados],
        "nodos": len(bloques), "codificacion": meta["encoding"], "escala": meta["scale"],
        "atributos": [a["name"] for a in meta["attributes"]], "bytes_por_registro": paso,
        "lado_raiz_m": float(max(np.subtract(mx, mn))),
        "error_float32_max_mm_nodos_hasta_256m": round(err_chico, 5), "lado_mayor_medido_m": round(lado_max_chico, 1),
        "error_float32_max_mm_nodos_mayores": round(err_grande, 5),
        "bytes_por_punto_potree": round(bytes_potree / n, 2),
        "bytes_por_punto_laz": round(laz.stat().st_size / n, 2),
        "nodo_mayor_bytes": max(b.size for b in bloques.values()),
    }
    print(json.dumps(informe, indent=1))
    if not (informe["conjunto_igual"] and informe["control_falta_un_punto_detectado"]):
        sys.exit(1)


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:4]), np.array([float(a) for a in sys.argv[4:7]]))
