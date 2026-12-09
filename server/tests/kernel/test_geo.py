import numpy as np
import pytest
from jej_kernel import contratos, geo

G = contratos.cargar_json(contratos.DIR_FIXTURES / "geo" / "golden_geo.json")
MARCOS = {k: geo.Marco(**v) for k, v in G["marcos"].items()}
TOL_MM = G["tolerancia_mm"]


@pytest.mark.parametrize("c", G["glb_a_proyectado"], ids=lambda c: c["id"])
def test_glb_a_proyectado(c):
    m = MARCOS[c["marco"]]
    s = geo.glb_a_escena(tuple(c["glb_mm"]))
    assert s == pytest.approx(tuple(c["escena_mm"]), abs=1e-9)
    u = geo.glb_a_proyectado(tuple(c["glb_mm"]), m)
    for a, b in zip(u, c["proyectado_m"], strict=True):
        assert abs(a - b) * 1000.0 <= TOL_MM  # m -> mm


@pytest.mark.parametrize("c", G["proyectado_a_glb"], ids=lambda c: c["id"])
def test_proyectado_a_glb(c):
    m = MARCOS[c["marco"]]
    s = geo.proyectado_a_escena(tuple(c["proyectado_m"]), m)
    assert s == pytest.approx(tuple(c["escena_mm"]), abs=TOL_MM)
    g = geo.proyectado_a_glb(tuple(c["proyectado_m"]), m)
    assert g == pytest.approx(tuple(c["glb_mm"]), abs=TOL_MM)


def test_r1_calculo_manual():
    # c*sx - s*sy = 866.0254037844386 - 1000 ; x0.9996/1000
    u = geo.escena_a_proyectado((1000.0, 2000.0, 500.0), MARCOS["M1"])
    assert u[0] == pytest.approx(489572.866078993623, abs=1e-9)
    assert u[1] == pytest.approx(7456837.231157987, abs=1e-9)
    assert u[2] == pytest.approx(2230.5, abs=1e-12)


@pytest.mark.parametrize("nombre", G["ida_y_vuelta"]["marcos"])
def test_ida_y_vuelta_mil_puntos(nombre):
    cfg = G["ida_y_vuelta"]
    rng = np.random.default_rng(cfg["semilla"])
    lo, hi = cfg["rango_escena_mm"]
    s = rng.uniform(lo, hi, size=(cfg["n_puntos"], 3))
    m = MARCOS[nombre]
    max_err_s = 0.0
    max_err_g = 0.0
    for fila in s:
        u = geo.escena_a_proyectado(tuple(fila), m)
        back = geo.proyectado_a_escena(u, m)
        max_err_s = max(max_err_s, max(abs(back[i] - fila[i]) for i in range(3)))
        g = geo.escena_a_glb(tuple(fila))
        ug = geo.glb_a_proyectado(g, m)
        gback = geo.proyectado_a_glb(ug, m)
        max_err_g = max(max_err_g, max(abs(gback[i] - g[i]) for i in range(3)))
    assert max_err_s < cfg["error_max_mm"]
    assert max_err_g < cfg["error_max_mm"]


def test_lote_coincide_con_escalar():
    rng = np.random.default_rng(1)
    s = rng.uniform(-1e6, 1e6, size=(50, 3))
    lote = geo.escena_a_proyectado_lote(s, MARCOS["M1"])
    for i in range(50):
        esc = geo.escena_a_proyectado(tuple(s[i]), MARCOS["M1"])
        assert tuple(lote[i]) == pytest.approx(esc, abs=1e-9)


@pytest.mark.parametrize("c", G["rtc_float32"], ids=lambda c: c["id"])
def test_rtc_float32(c):
    assert geo.cota_error_float32_mm(abs(c["valor_mm"] - c["centro_mm"])) == pytest.approx(
        c["cota_mm"], rel=1e-12
    )
    assert (
        geo.rtc_dentro_de_presupuesto(abs(c["valor_mm"] - c["centro_mm"]))
        is c["dentro_presupuesto"]
    )
    if "float32_mm" in c:
        r = geo.a_rtc_float32(np.array([[c["valor_mm"], 0.0, 0.0]]), (c["centro_mm"], 0.0, 0.0))
        assert r.dtype == np.float32
        assert float(r[0, 0]) == pytest.approx(c["float32_mm"], abs=1e-9)
        assert abs(float(r[0, 0]) - (c["valor_mm"] - c["centro_mm"])) == pytest.approx(
            c["error_mm"], abs=1e-9
        )


def test_radio_maximo_rtc_constante():
    assert geo.RTC_RADIO_MAX_MM == 262143.0
    assert geo.rtc_dentro_de_presupuesto(geo.RTC_RADIO_MAX_MM)
    assert not geo.rtc_dentro_de_presupuesto(geo.RTC_RADIO_MAX_MM + 1)


def test_marco_desde_georeference():
    g = contratos.cargar_json(contratos.DIR_FIXTURES / "linea_fx" / "georef_fx.json")
    m = geo.marco_desde_georeference(g)
    assert (m.e0_m, m.n0_m, m.h0_m) == (300000.0, 6000000.0, 100.0)
