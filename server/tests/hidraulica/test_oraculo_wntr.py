"""Oráculo adicional: WNTR 1.5.0 + EPANET (BSD), SOLO si está instalado; nunca es solver de producción.

WNTR no está en pixi.toml (en el entorno por defecto esta prueba se omite). Se ejecutó una vez en un
entorno de prueba aparte (venv con `pip install wntr six jsonschema pytest fluids`; WNTR 1.5.0 olvida
declarar `six`). Lo medido en la red asimétrica de test_solver: |dQ| máx. 5,5e-6 m3/s y |dH| máx.
4,1e-3 m. La diferencia esperada viene de la fórmula de EPANET (Swamee-Jain) frente a Colebrook y de
sus constantes internas; por eso la cota es de ingeniería (1e-5 m3/s, 1e-2 m), no de máquina.
"""

import numpy as np
import pytest

wntr = pytest.importorskip("wntr")

from jej_hidraulica.motor_1d import solver as S  # noqa: E402

from .test_solver import KW, MU, RHO, TOL_Q, ley_de, red_asimetrica  # noqa: E402


def test_malla_asimetrica_vs_epanet(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # EPANET escribe archivos temporales en el directorio actual
    desde, hasta, ley, dem = red_asimetrica()
    L = [120.0, 90.0, 150.0, 200.0, 110.0, 95.0, 70.0, 130.0]
    D = [0.10, 0.08, 0.08, 0.10, 0.063, 0.08, 0.063, 0.05]
    K = [0.2, 0.9, 0.0, 0.0, 0.5, 0.9, 0.0, 0.2]
    eps = [1.5e-6, 1.5e-6, 4.5e-5, 1.5e-6, 4.5e-5, 1.5e-6, 4.5e-5, 1.5e-6]
    assert KW["rho"] == RHO
    sol = S.resolver(desde, hasta, 6, ley_de(L, D, eps, K), dem, [0], [140.0], TOL_Q, 100)
    wn = wntr.network.WaterNetworkModel()
    wn.add_reservoir("n0", base_head=140.0)
    for i in range(1, 6):
        wn.add_junction(f"n{i}", base_demand=dem[i], elevation=0.0)
    for p in range(8):
        wn.add_pipe(
            f"p{p}", f"n{desde[p]}", f"n{hasta[p]}", length=L[p], diameter=D[p], roughness=eps[p],
            minor_loss=K[p],
        )  # fmt: skip
    wn.options.hydraulic.headloss = "D-W"
    wn.options.hydraulic.viscosity = (MU / RHO) / 1.0e-6  # relativa a 1,0e-6 m2/s
    wn.options.time.duration = 0
    r = wntr.sim.EpanetSimulator(wn).run_sim()
    qw = np.array([r.link["flowrate"][f"p{p}"].iloc[0] for p in range(8)])
    hw = np.array([r.node["head"][f"n{i}"].iloc[0] for i in range(6)])
    assert np.max(np.abs(sol.q_m3_s - qw)) <= 1e-5
    assert np.max(np.abs(sol.h_nodos_m - hw)) <= 1e-2
