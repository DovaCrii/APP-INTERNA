"""Cálculo 1D de agua por subred: ensambla la ley de pérdida, resuelve y reúne resultados por tubo y nodo."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from jej_hidraulica.base import friccion as F
from jej_hidraulica.base.red import Red, Subred
from jej_hidraulica.base.valores import Motivo
from jej_hidraulica.motor_1d import solver as S

CALCULADO = "CALCULADO"
NO_EVALUADO = "NO_EVALUADO"
NO_CONVERGIDO = "NO_CONVERGIDO"


@dataclass
class Calculo:
    estado: str
    tramos: list[dict]
    nodos: list[dict]
    iteraciones: int | None
    residuo_continuidad: float | None
    residuo_energia: float | None
    advertencias: list[Motivo] = field(default_factory=list)
    no_evaluado: list[Motivo] = field(default_factory=list)


def _n(x) -> float | None:
    """Número JSON: NaN/inf -> None (nunca se emite un valor no finito)."""
    x = float(x)
    return x if math.isfinite(x) else None


def _fila_tramo(red: Red, j: int, estado: str, v: dict | None) -> dict:
    t = red.tubos[j]
    fila = {
        "id": t.tramo,
        "linea": t.linea,
        "desde": t.desde_nodo,
        "hasta": t.hasta_nodo,
        "estado": estado,
        "regimen": F.NO_EVALUADO if v is None else v["regimen"],
        "longitud_m": _n(t.longitud_m),
        "delta_z_m": _n(t.delta_z_m),
        "diametro_interno_mm": None if t.d_m is None else _n(t.d_m * 1000.0),
        "caudal_m3_s": None,
        "velocidad_m_s": None,
        "reynolds_adim": None,
        "factor_friccion_adim": None,
        "perdida_friccion_m": None,
        "perdida_local_m": None,
    }
    if v is not None:
        fila.update({k: _n(x) for k, x in v.items() if k != "regimen"})
    return fila


def _calcular_subred(red: Red, sub: Subred):
    par = red.parametros
    rho = red.catalogos.fluido.densidad.valor
    mu = red.catalogos.fluido.viscosidad.valor
    local = {g: i for i, g in enumerate(sub.grupos)}
    tubos = [red.tubos[j] for j in sub.tubos]
    desde = [local[t.desde] for t in tubos]
    hasta = [local[t.hasta] for t in tubos]
    L = np.array([t.longitud_m for t in tubos])
    D = np.array([t.d_m for t in tubos])
    eps = np.array([t.eps_m for t in tubos])
    K = np.array([t.k_total for t in tubos])
    estado_cb = {"ok": True}

    def ley(q):
        p = F.perdida_tuberia(
            q,
            L,
            D,
            eps,
            K,
            rho=rho,
            mu=mu,
            g=par.gravedad,
            re_lam_max=par.re_laminar_max,
            re_turb_min=par.re_turbulento_min,
            tol_colebrook=par.tolerancia_colebrook,
            max_iter_colebrook=par.max_iteraciones_colebrook,
            metodo_transicion=par.friccion_transicion,
        )
        estado_cb["ok"] = estado_cb["ok"] and p.colebrook_convergido
        return p.h_m, p.dh

    fijos = [i for g, i in local.items() if g in red.carga_fija_m]
    h_fijas = [red.carga_fija_m[g] for g in sub.grupos if g in red.carga_fija_m]
    dem = [red.demanda_m3_s[g] for g in sub.grupos]
    sol = S.resolver(
        desde,
        hasta,
        len(sub.grupos),
        ley,
        dem,
        fijos,
        h_fijas,
        par.tolerancia_caudal,
        par.max_iteraciones,
    )
    convergido = sol.convergido and estado_cb["ok"]
    p = F.perdida_tuberia(
        sol.q_m3_s,
        L,
        D,
        eps,
        K,
        rho=rho,
        mu=mu,
        g=par.gravedad,
        re_lam_max=par.re_laminar_max,
        re_turb_min=par.re_turbulento_min,
        tol_colebrook=par.tolerancia_colebrook,
        max_iter_colebrook=par.max_iteraciones_colebrook,
        metodo_transicion=par.friccion_transicion,
    )
    area = math.pi * D**2 / 4.0
    valores = []
    for k in range(len(tubos)):
        valores.append(
            {
                "regimen": str(p.regimen[k]),
                "caudal_m3_s": sol.q_m3_s[k],
                "velocidad_m_s": sol.q_m3_s[k] / area[k],
                "reynolds_adim": p.re[k],
                "factor_friccion_adim": p.f[k],
                "perdida_friccion_m": p.h_friccion_m[k],
                "perdida_local_m": p.h_local_m[k],
            }
        )
    adv = F.advertencias_transicion(
        [t.tramo for t in tubos], p.re, p.regimen, par.friccion_transicion
    )
    for t in tubos:
        if t.di_origen and t.di_origen.startswith("SDR:"):
            adv.append(
                Motivo(
                    "DIAMETRO_POR_SDR",
                    t.tramo,
                    f"diámetro interno por método SDR ({t.di_origen[4:]}), no por catálogo directo",
                )
            )
    diag = [] if convergido else _diagnostico_limite(red, sub, tubos, p.re)
    return sol, convergido, valores, adv, diag, sub.grupos, local


def _diagnostico_limite(red: Red, sub: Subred, tubos, re) -> list[Motivo]:
    """NO_CONVERGIDO: cuántos tubos tienen Re a menos de un ancho de banda de los límites de régimen.

    Ancho de banda = re_turbulento_min - re_laminar_max (ambos declarados). Cuenta con el último
    iterado; es diagnóstico (no prueba la causa). Sin tubos cerca, no emite nada.
    """
    lam, turb = red.parametros.re_laminar_max, red.parametros.re_turbulento_min
    ancho = turb - lam
    cerca = int(np.sum((re >= lam - ancho) & (re <= turb + ancho)))
    if cerca == 0:
        return []
    return [
        Motivo(
            "NO_CONVERGIDO_CERCA_LIMITE_REGIMEN",
            ",".join(sorted(sub.lineas)),
            f"{cerca} de {len(tubos)} tubos tienen Re a menos de un ancho de banda "
            f"({ancho:g}) de los límites de régimen [{lam:g}, {turb:g}] en el último iterado; "
            f"método de transición: {red.parametros.friccion_transicion}",
        )
    ]


def calcular(red: Red) -> Calculo:
    """Resuelve cada subred evaluable; las demás quedan NO_EVALUADO con su motivo."""
    filas_t: dict[int, dict] = {}
    carga_g: dict[int, float] = {}
    estado_g: dict[int, str] = {}
    adv: list[Motivo] = []
    noev: list[Motivo] = []
    its: list[int] = []
    r_c: list[float] = []
    r_e: list[float] = []
    peor = CALCULADO
    for sub in red.subredes:
        motivos = red.motivos_de(sub)
        if motivos:
            for m in motivos:
                if m not in noev:
                    noev.append(m)
            for j in sub.tubos:
                filas_t[j] = _fila_tramo(red, j, NO_EVALUADO, None)
            for g in sub.grupos:
                estado_g[g] = NO_EVALUADO
            if peor == CALCULADO:
                peor = NO_EVALUADO
            continue
        sol, ok, valores, a, diag, grupos, local = _calcular_subred(red, sub)
        its.append(sol.iteraciones)
        r_c.append(sol.residuo_continuidad_m3_s)
        r_e.append(sol.residuo_energia_m)
        st = CALCULADO if ok else NO_CONVERGIDO
        if not ok:
            peor = NO_CONVERGIDO
        for k, j in enumerate(sub.tubos):
            filas_t[j] = _fila_tramo(red, j, st, valores[k] if ok else None)
            if not ok:
                filas_t[j]["regimen"] = F.NO_EVALUADO
        for g in grupos:
            estado_g[g] = st
            if ok:
                carga_g[g] = sol.h_nodos_m[local[g]]
        if ok:
            adv += a
        else:
            adv += diag
    rho = red.catalogos.fluido.densidad
    gr = red.parametros.gravedad
    nodos = []
    for lid, r in red.rutas.items():
        for n in r["nodos"]:
            g = red.indice_nodo[(lid, n["id"])]
            h = carga_g.get(g)
            nodos.append(
                {
                    "linea": lid,
                    "id": n["id"],
                    "estado": estado_g.get(g, NO_EVALUADO),
                    "cota_m": _n(n["el_m"]),
                    "carga_m": None if h is None else _n(h),
                    "presion_pa": None
                    if h is None or rho is None or gr is None
                    else _n(rho.valor * gr * (h - n["el_m"])),
                }
            )
    return Calculo(
        estado=peor,
        tramos=[filas_t[j] for j in range(len(red.tubos))],
        nodos=nodos,
        iteraciones=max(its) if its else None,
        residuo_continuidad=max(r_c) if r_c else None,
        residuo_energia=max(r_e) if r_e else None,
        advertencias=adv,
        no_evaluado=noev,
    )
