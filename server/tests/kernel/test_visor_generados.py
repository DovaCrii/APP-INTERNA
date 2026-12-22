"""E24b: los archivos generados y versionados del visor siguen al kernel (sin deriva)."""

import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("gen_visor_fx", RAIZ / "scripts" / "gen_visor_fx.py")
gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen)


def test_los_archivos_generados_del_visor_estan_al_dia():
    for ruta, texto in gen.generados().items():
        assert ruta.read_bytes() == texto.encode("utf-8"), (
            f"{ruta.name}: corre pixi run gen-visor-fx"
        )
