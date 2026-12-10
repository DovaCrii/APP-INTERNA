"""Oráculo Hardy Cross (independiente del solver) para redes con un solo nodo de carga fija.

Parte de un reparto de caudales que cumple continuidad (flujos del árbol generador desde la fuente,
cuerdas en 0) y corrige cada lazo fundamental con dQ = -sum(s*h)/sum(|dh/dQ|). La derivada es numérica
(diferencias centrales), de modo que no comparte código con el solver ni con la derivada analítica.
"""

from __future__ import annotations

from collections import deque

import numpy as np


def hardy_cross(desde, hasta, n_nodos, h_fn, demanda, raiz, tol_dq, max_iter=10_000):
    desde = list(map(int, desde))
    hasta = list(map(int, hasta))
    n_p = len(desde)
    ady = [[] for _ in range(n_nodos)]
    for p in range(n_p):
        ady[desde[p]].append((hasta[p], p))
        ady[hasta[p]].append((desde[p], p))
    padre = {raiz: None}
    via = {}
    orden = [raiz]
    cola = deque([raiz])
    while cola:
        u = cola.popleft()
        for v, p in ady[u]:
            if v not in padre:
                padre[v] = u
                via[v] = p
                orden.append(v)
                cola.append(v)
    assert len(orden) == n_nodos, "red no conexa"
    en_arbol = set(via.values())
    # flujos del árbol: lo que cuelga de cada nodo es lo que debe entregarse aguas abajo
    acum = {n: float(demanda[n]) for n in range(n_nodos)}
    for n in reversed(orden[1:]):
        acum[padre[n]] += acum[n]
    q = np.zeros(n_p)
    for n in orden[1:]:
        p = via[n]
        q[p] = acum[n] if desde[p] == padre[n] else -acum[n]

    def subir(n):  # camino de n hasta la raíz como lista de nodos
        out = [n]
        while padre[out[-1]] is not None:
            out.append(padre[out[-1]])
        return out

    lazos = []
    for c in range(n_p):
        if c in en_arbol:
            continue
        # recorrido: cuerda desde -> hasta y retorno por el árbol de hasta a desde
        ca, cb = subir(hasta[c]), subir(desde[c])
        comunes = set(ca) & set(cb)
        lca = next(n for n in ca if n in comunes)
        edges = [(c, +1)]
        for n in ca[: ca.index(lca)]:  # subiendo de `hasta` a lca
            p = via[n]
            edges.append((p, -1 if desde[p] == padre[n] else +1))
        bajada = cb[: cb.index(lca)][::-1]  # bajando de lca a `desde`
        for n in bajada:
            p = via[n]
            edges.append((p, +1 if desde[p] == padre[n] else -1))
        lazos.append(edges)

    def dh_num(p, qp):
        e = 1e-7 * max(abs(qp), 1e-9)
        return (h_fn_p(p, qp + e) - h_fn_p(p, qp - e)) / (2 * e)

    def h_fn_p(p, qp):
        v = np.zeros(n_p)
        v[p] = qp
        return float(h_fn(v)[p])

    iteraciones = 0
    for paso in range(1, max_iter + 1):
        iteraciones = paso
        peor = 0.0
        for edges in lazos:
            s = sum(sg * h_fn_p(p, q[p]) for p, sg in edges)
            d = sum(abs(dh_num(p, q[p])) for p, _ in edges)
            dq = -s / d
            for p, sg in edges:
                q[p] += sg * dq
            peor = max(peor, abs(dq))
        if peor <= tol_dq:
            break
    return q, lazos, iteraciones


def suma_por_lazo(q, lazos, h_fn):
    """sum(s*h) por lazo: debe ser ~0 en la solución."""
    h = h_fn(np.asarray(q, dtype=float))
    return [sum(sg * float(h[p]) for p, sg in edges) for edges in lazos]


def cargas_por_arbol(q, desde, hasta, n_nodos, h_fn, raiz, h_raiz):
    desde, hasta = list(map(int, desde)), list(map(int, hasta))
    h = h_fn(np.asarray(q, dtype=float))
    ady = [[] for _ in range(n_nodos)]
    for p in range(len(desde)):
        ady[desde[p]].append((hasta[p], p, -1.0))  # de desde a hasta: H_j = H_i - h
        ady[hasta[p]].append((desde[p], p, +1.0))
    H = {raiz: h_raiz}
    cola = deque([raiz])
    while cola:
        u = cola.popleft()
        for v, p, sg in ady[u]:
            if v not in H:
                H[v] = H[u] + sg * float(h[p])
                cola.append(v)
    return np.array([H[i] for i in range(n_nodos)])
