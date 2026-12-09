"""Primitivas de malla en float64 (marco escena: Z-up, mm). Triángulos con índices uint32.

Todas devuelven (vertices[N,3], triangulos[M,3]). Los extremos de tubo/cilindro son los dos ÚLTIMOS
vértices (centros de las tapas): permiten verificar el eje del modelo contra el route-model.
"""

from __future__ import annotations

import math

import numpy as np


def unitario(v) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    n = float(np.linalg.norm(v))
    if n < 1e-12:
        raise ValueError("vector nulo")
    return v / n


def base_ortonormal(d) -> tuple[np.ndarray, np.ndarray]:
    d = unitario(d)
    ref = np.array([0.0, 0.0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = unitario(np.cross(d, ref))
    v = np.cross(d, u)
    return u, v


def n_segmentos(radio_mm: float, tol_mm: float) -> int:
    """Segmentos radiales para que la flecha de la cuerda sea <= tol (mín 8, máx 64)."""
    if tol_mm >= radio_mm:
        return 8
    n = math.ceil(math.pi / math.acos(1.0 - tol_mm / radio_mm))
    return max(8, min(int(n), 64))


def _anillos(centros, normales, binormales, radio, n):
    """Anillos de n puntos alrededor de cada centro; devuelve vértices (k*n,3)."""
    ang = np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
    c, s = np.cos(ang)[:, None], np.sin(ang)[:, None]
    anillos = []
    for p, a, b in zip(centros, normales, binormales, strict=True):
        anillos.append(p + radio * (c * a + s * b))
    return np.vstack(anillos)


def _conectar(k: int, n: int) -> np.ndarray:
    tris = []
    for r in range(k - 1):
        for i in range(n):
            j = (i + 1) % n
            a, b = r * n + i, r * n + j
            c, d = (r + 1) * n + i, (r + 1) * n + j
            tris.append((a, b, d))
            tris.append((a, d, c))
    return np.array(tris, dtype=np.uint32)


def tubo(p0, p1, radio_mm: float, n: int) -> tuple[np.ndarray, np.ndarray]:
    p0, p1 = np.asarray(p0, np.float64), np.asarray(p1, np.float64)
    d = unitario(p1 - p0)
    u, v = base_ortonormal(d)
    verts = _anillos([p0, p1], [u, u], [v, v], radio_mm, n)
    tris = _conectar(2, n)
    c0, c1 = 2 * n, 2 * n + 1
    verts = np.vstack([verts, p0, p1])
    tapa0 = [(c0, (i + 1) % n, i) for i in range(n)]
    tapa1 = [(c1, n + i, n + (i + 1) % n) for i in range(n)]
    tris = np.vstack([tris, np.array(tapa0 + tapa1, dtype=np.uint32)])
    return verts, tris


cilindro = tubo


def geometria_codo(c_nodo, d_in, d_out, radio_curva_mm: float) -> dict | None:
    """Codo circular entre dos tramos concurrentes en `c_nodo`.

    d_in, d_out: direcciones unitarias de entrada y salida. Devuelve None si son colineales.
    t = R*tan(phi/2) es el recorte de cada tubo; A = C - d_in*t; B = C + d_out*t.
    """
    d1, d2 = unitario(d_in), unitario(d_out)
    cos_phi = float(np.clip(np.dot(d1, d2), -1.0, 1.0))
    phi = math.acos(cos_phi)
    if phi < 1e-6:
        return None
    if phi > math.pi - 1e-3:
        raise ValueError("codo degenerado (giro ~180°)")
    t = radio_curva_mm * math.tan(phi / 2.0)
    c = np.asarray(c_nodo, np.float64)
    a = c - d1 * t
    b = c + d2 * t
    interior = unitario(d2 - d1 * cos_phi)
    o = a + interior * radio_curva_mm
    eje = unitario(np.cross(d1, d2))
    return {"phi": phi, "t": t, "A": a, "B": b, "O": o, "eje": eje}


def codo(geo: dict, radio_tubo_mm: float, radio_curva_mm: float, n: int, n_arco: int | None = None):
    o, a, eje, phi = geo["O"], geo["A"], geo["eje"], geo["phi"]
    e1 = unitario(a - o)
    e2 = np.cross(eje, e1)
    m = n_arco or max(4, math.ceil(phi / (math.pi / 2.0) * 12))
    centros, normales, binormales = [], [], []
    for k in range(m + 1):
        ang = phi * k / m
        radial = math.cos(ang) * e1 + math.sin(ang) * e2
        centros.append(o + radio_curva_mm * radial)
        normales.append(radial)
        binormales.append(eje)
    verts = _anillos(centros, normales, binormales, radio_tubo_mm, n)
    return verts, _conectar(m + 1, n)


def caja(centro, ejes, dims) -> tuple[np.ndarray, np.ndarray]:
    """ejes: tres vectores unitarios ortogonales; dims: tres largos (mm)."""
    c = np.asarray(centro, np.float64)
    ex, ey, ez = (unitario(e) for e in ejes)
    hx, hy, hz = (float(d) / 2.0 for d in dims)
    verts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                verts.append(c + sx * hx * ex + sy * hy * ey + sz * hz * ez)
    tris = [
        (0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5),
        (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6),
        (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3),
    ]  # fmt: skip
    return np.array(verts), np.array(tris, dtype=np.uint32)


def plano(x0, y0, x1, y1, z) -> tuple[np.ndarray, np.ndarray]:
    verts = np.array([[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]], dtype=np.float64)
    return verts, np.array([(0, 1, 2), (0, 2, 3)], dtype=np.uint32)
