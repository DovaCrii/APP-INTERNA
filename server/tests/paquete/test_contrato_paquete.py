"""Contrato project-package/1 (D6): fixture positivo y tres controles negativos."""

import pytest
from jej_kernel import contratos

FX = contratos.DIR_FIXTURES / "paquete_fx"


def test_fixture_positivo_valida():
    contratos.validar("project-package-1", contratos.cargar_json(FX / "paquete_fx.json"))


@pytest.mark.parametrize(
    "archivo,fragmento",
    [
        ("negativo_sha_mal_formado.json", "sha256"),
        ("negativo_archivo_faltante.json", "glb"),
        ("negativo_es_fixture_ausente.json", "es_fixture"),
    ],
)
def test_negativos_se_rechazan(archivo, fragmento):
    errs = contratos.errores("project-package-1", contratos.cargar_json(FX / archivo))
    assert errs and any(fragmento in e for e in errs), errs


@pytest.mark.parametrize("ruta", ["../x.json", "/abs.json", "a\\b.json", "a//b.json", ".oculto"])
def test_rutas_inseguras_se_rechazan(ruta):
    p = contratos.cargar_json(FX / "paquete_fx.json")
    p["archivos"][0]["ruta"] = ruta
    assert contratos.errores("project-package-1", p)


def test_reloj_con_fecha_sin_fuente_se_rechaza():
    p = contratos.cargar_json(FX / "paquete_fx.json")
    p["relojes"]["diseno"]["fuente"] = ""
    assert contratos.errores("project-package-1", p)


def test_que_no_demuestra_no_puede_ir_vacio():
    p = contratos.cargar_json(FX / "paquete_fx.json")
    p["que_no_demuestra"] = []
    assert contratos.errores("project-package-1", p)
