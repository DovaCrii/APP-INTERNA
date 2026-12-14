"""T4: `python -m jej_paquete armar --fx` produce la estructura que lee el visor y la valida.

Oráculos independientes del código bajo prueba: SHA recalculados con hashlib en la prueba, el
esperado de C1 de los fixtures (`c1_esperado_v1_v2.json`) y la lista de archivos que pide el visor.
"""

import ast
import hashlib
import json
from pathlib import Path

import pytest
from jej_kernel import comparar, contratos
from jej_paquete import __main__ as cli
from jej_paquete import armar

from ..kernel import helpers as h

RAIZ = Path(__file__).resolve().parents[3]
SERVER = RAIZ / "server"
TOL = contratos.cargar_json(RAIZ / "scripts" / "datos_fx" / "c1_tolerancia_fx.json")[
    "c1_tol_pos_mm"
]
ESP = h.cargar("c1_esperado_v1_v2.json")

# Lo que el visor pide por HTTP (web-viewer/src/app/app.ts) más el índice del paquete.
ESPERADOS = {
    "paquete.json",
    "versiones.json",
    "georef.json",
    "georef-validada.json",
    "comparacion-v1-v2.json",
    "hidraulica/fx-caso-linea.resultado.json",
    *{f"scene-config-v{n}.json" for n in (1, 2, 3, 4)},
    *{
        f"v{n}/{a}"
        for n in (1, 2, 3, 4)
        for a in ("modelo.glb", "meta.json", "manifiesto.json", "bom.json")
    },
}


@pytest.fixture(scope="module")
def paquete(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("paq") / "p"
    p = armar.armar_fx(carpeta)
    return carpeta, p


def _copia(paquete, tmp_path):
    import shutil

    destino = tmp_path / "copia"
    shutil.copytree(paquete[0], destino)
    return destino


def test_estructura_exacta_que_lee_el_visor(paquete):
    carpeta, _ = paquete
    en_disco = {f.relative_to(carpeta).as_posix() for f in carpeta.rglob("*") if f.is_file()}
    assert en_disco == ESPERADOS
    assert contratos.cargar_json(carpeta / "versiones.json") == {"versiones": [1, 2, 3, 4]}


def test_valida_contra_el_contrato_y_es_fixture(paquete):
    carpeta, p = paquete
    contratos.validar("project-package-1", contratos.cargar_json(carpeta / "paquete.json"))
    assert p["es_fixture"] is True
    assert p["que_no_demuestra"]
    assert armar.validar(carpeta) == []


def test_sha_del_indice_coinciden_con_los_archivos(paquete):
    carpeta, p = paquete
    assert {a["ruta"] for a in p["archivos"]} == ESPERADOS - {"paquete.json"}
    for a in p["archivos"]:
        datos = (carpeta / a["ruta"]).read_bytes()
        assert hashlib.sha256(datos).hexdigest() == a["sha256"], a["ruta"]
        assert len(datos) == a["tamano_bytes"], a["ruta"]
    lineas = "".join(
        f"{a['ruta']}\t{a['sha256']}\n" for a in sorted(p["archivos"], key=lambda x: x["ruta"])
    )
    assert hashlib.sha256(lineas.encode()).hexdigest() == p["indice_sha256"]


def test_comparacion_identica_a_la_esperada_por_el_fixture(paquete):
    carpeta, _ = paquete
    en_paquete = contratos.cargar_json(carpeta / "comparacion-v1-v2.json")
    v2 = h.aplicar_mods(h.route_v1(), h.cargar("linea_fx_v2.mods.json")["mods"])
    esperado = comparar.comparar_c1(h.route_v1(), v2, TOL["valor"], TOL["fuente"], "v1", "v2")
    assert en_paquete == esperado
    assert en_paquete["resumen"] == ESP["resumen"]
    por_cat: dict[str, list] = {}
    for r in en_paquete["resultados"]:
        por_cat.setdefault(r["categoria"], []).append(r["elemento_id"])
    for cat in ("AGREGADO", "QUITADO", "DESPLAZADO", "MODIFICADO"):
        assert sorted(por_cat.get(cat, [])) == sorted(x[0] for x in ESP[cat]), cat
    assert sorted(por_cat["SIN_CAMBIO"]) == sorted(ESP["SIN_CAMBIO_ids"])


def test_resultado_hidraulico_calculado_con_la_ruta_vigente(paquete):
    carpeta, p = paquete
    (res,) = p["resultados_hidraulicos"]
    assert res["estado"] == "CALCULADO"
    v1 = next(v for v in p["versiones"] if v["numero"] == 1)
    assert res["lineas"] == [{"id": "FX-L1", "route_sha256": v1["route_sha256"]}]


def test_control_negativo_resultado_pasa_a_obsoleto_si_cambia_route_sha256(tmp_path):
    v2 = h.aplicar_mods(h.route_v1(), h.cargar("linea_fx_v2.mods.json")["mods"])
    ruta_v2 = tmp_path / "linea_fx_v2.route.json"
    ruta_v2.write_text(json.dumps(v2), encoding="utf-8")
    p = armar.armar_fx(tmp_path / "p", ruta_hidraulica=ruta_v2)
    (res,) = p["resultados_hidraulicos"]
    assert res["estado"] == "OBSOLETO"
    en_disco = contratos.cargar_json(tmp_path / "p" / res["archivo"])
    assert en_disco["estado"] == "OBSOLETO"
    assert en_disco["tramos"] == [] and en_disco["nodos"] == []
    (lin,) = en_disco["lineas"]
    assert lin["route_sha256_actual"] != lin["route_sha256"]
    assert armar.validar(tmp_path / "p") == []


def test_tres_corridas_dan_el_mismo_hash(tmp_path):
    runs = [armar.armar_fx(tmp_path / f"c{i}") for i in range(3)]
    assert len({p["indice_sha256"] for p in runs}) == 1
    assert len({(tmp_path / f"c{i}" / "paquete.json").read_bytes() for i in range(3)}) == 1


def test_sin_hidraulica_el_paquete_valida_sin_ese_bloque(tmp_path):
    p = armar.armar_fx(tmp_path / "p", hidraulica=False)
    assert "resultados_hidraulicos" not in p
    assert armar.validar(tmp_path / "p") == []


def test_no_sobrescribe_una_carpeta_con_contenido(tmp_path):
    (tmp_path / "x").mkdir()
    (tmp_path / "x" / "a.txt").write_text("a")
    with pytest.raises(armar.ErrorPaquete):
        armar.armar_fx(tmp_path / "x")


# --- controles negativos de la validación en disco ---


def test_negativo_archivo_alterado_se_detecta(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    (c / "v1" / "modelo.glb").write_bytes(b"alterado")
    assert any("v1/modelo.glb" in x for x in armar.validar(c))


def test_negativo_archivo_referenciado_faltante_en_disco(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    (c / "v2" / "bom.json").unlink()
    assert any("ausente" in x and "v2/bom.json" in x for x in armar.validar(c))


def test_negativo_archivo_referenciado_y_no_declarado(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    p = contratos.cargar_json(c / "paquete.json")
    p["archivos"] = [a for a in p["archivos"] if a["ruta"] != "georef.json"]
    p["indice_sha256"] = armar.indice_sha256(p["archivos"])
    (c / "paquete.json").write_text(json.dumps(p), encoding="utf-8")
    assert any("no declarado" in x and "georef.json" in x for x in armar.validar(c))


def test_negativo_archivo_extra_en_disco_sin_declarar(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    (c / "extra.json").write_text("{}")
    assert any("sin declarar" in x for x in armar.validar(c))


def test_negativo_indice_sha_distinto(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    p = contratos.cargar_json(c / "paquete.json")
    p["indice_sha256"] = "0" * 64
    (c / "paquete.json").write_text(json.dumps(p), encoding="utf-8")
    assert any("indice_sha256" in x for x in armar.validar(c))


def test_negativo_sha_mal_formado_y_es_fixture_ausente(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    p = contratos.cargar_json(c / "paquete.json")
    del p["es_fixture"]
    (c / "paquete.json").write_text(json.dumps(p), encoding="utf-8")
    assert any("es_fixture" in x for x in armar.validar(c))
    assert armar.validar(tmp_path / "no-existe") == ["falta paquete.json"]


# --- CLI ---


def test_cli_armar_y_validar(tmp_path, capsys):
    assert cli.main(["armar", "--fx", "--salida", str(tmp_path / "p")]) == 0
    assert cli.main(["validar", "--paquete", str(tmp_path / "p")]) == 0
    (tmp_path / "p" / "georef.json").write_text("{}")
    assert cli.main(["validar", "--paquete", str(tmp_path / "p")]) == 1


def test_cli_sin_fx_es_error_de_entrada(tmp_path):
    assert cli.main(["armar", "--salida", str(tmp_path / "p")]) == 2


# --- aislamiento (ADR 0028) ---


def _importados(raiz: Path) -> set[str]:
    out = set()
    for a in raiz.rglob("*.py"):
        for n in ast.walk(ast.parse(a.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Import):
                out |= {x.name.split(".")[0] for x in n.names}
            elif isinstance(n, ast.ImportFrom) and not n.level and n.module:
                out.add(n.module.split(".")[0])
    return out


@pytest.mark.parametrize("paquete_origen", ["jej_kernel", "jej_hidraulica"])
def test_kernel_e_hidraulica_no_importan_paquete_ni_topo(paquete_origen):
    assert _importados(SERVER / paquete_origen).isdisjoint({"jej_paquete", "jej_topo"})


def test_paquete_no_importa_django():
    assert "django" not in _importados(SERVER / "jej_paquete")
