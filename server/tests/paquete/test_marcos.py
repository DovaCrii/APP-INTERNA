"""Paquete con marcos de levantamiento y vínculo (G1-T8): roles, estado derivado y frase obligatoria."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from jej_kernel import contratos
from jej_paquete import armar

RAIZ = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def paquete(tmp_path_factory):
    carpeta = tmp_path_factory.mktemp("paqm") / "p"
    return carpeta, armar.armar_fx(carpeta, marcos=True)


def _copia(paquete, tmp_path):
    destino = tmp_path / "copia"
    shutil.copytree(paquete[0], destino)
    return destino


def _reescribir_indice(carpeta):
    """Tras alterar un archivo, deja paquete.json consistente para que el fallo sea el de CONTENIDO."""
    p = contratos.cargar_json(carpeta / "paquete.json")
    for a in p["archivos"]:
        datos = (carpeta / a["ruta"]).read_bytes()
        a["sha256"], a["tamano_bytes"] = armar.sha_bytes(datos), len(datos)
    p["indice_sha256"] = armar.indice_sha256(p["archivos"])
    (carpeta / "paquete.json").write_text(
        json.dumps(p, indent=2, ensure_ascii=False, sort_keys=True) + "\n", "utf-8"
    )


def test_roles_y_validacion(paquete):
    carpeta, p = paquete
    roles = {a["ruta"]: a["rol"] for a in p["archivos"]}
    assert all(roles[m] == "MARCO_LEVANTAMIENTO" for m in p["marcos"]) and len(p["marcos"]) == 2
    assert all(roles[v] == "VINCULO_MARCOS" for v in p["vinculos"]) and len(p["vinculos"]) == 1
    assert contratos.errores("project-package-1", p) == []
    assert armar.validar(carpeta) == []
    assert any("Georreferencia NO validada" in t for t in p["que_no_demuestra"])


def test_el_paquete_por_defecto_no_cambia(tmp_path):
    p = armar.armar_fx(tmp_path / "p")
    assert "marcos" not in p and "vinculos" not in p
    assert not any("marcos/" in a["ruta"] for a in p["archivos"])


def test_estado_copiado_distinto_del_derivado_falla(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    ruta = c / "marcos" / "FX-MARCO-4.json"
    doc = json.loads(ruta.read_text("utf-8"))
    doc["estado_georreferencia"] = (
        "LOCAL_DECLARADO"  # el derivado, con vínculo confirmado, es VINCULADO
    )
    ruta.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", "utf-8")
    _reescribir_indice(c)
    problemas = armar.validar(c)
    assert any("distinto del derivado" in x for x in problemas), problemas
    # y afirmar EPSG_VALIDADO sin comprobación ni validador ya lo frena el contrato
    doc["estado_georreferencia"] = "EPSG_VALIDADO"
    ruta.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", "utf-8")
    _reescribir_indice(c)
    assert armar.validar(c)


def test_falta_la_frase_obligatoria_en_el_paquete(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    p = contratos.cargar_json(c / "paquete.json")
    p["que_no_demuestra"] = [
        t for t in p["que_no_demuestra"] if "Georreferencia NO validada" not in t
    ]
    (c / "paquete.json").write_text(
        json.dumps(p, indent=2, ensure_ascii=False, sort_keys=True) + "\n", "utf-8"
    )
    assert any("Georreferencia NO validada" in x for x in armar.validar(c))


def test_vinculo_alterado_falla(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    ruta = c / "vinculos" / "FX-VINC-1.json"
    doc = json.loads(ruta.read_text("utf-8"))
    doc["puntos"][0]["destino_m"][0] += 0.5
    ruta.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", "utf-8")
    _reescribir_indice(c)
    assert armar.validar(c)


def test_rol_equivocado_o_marco_sin_declarar_falla(paquete, tmp_path):
    c = _copia(paquete, tmp_path)
    p = contratos.cargar_json(c / "paquete.json")
    for a in p["archivos"]:
        if a["ruta"].startswith("marcos/FX-MARCO-4"):
            a["rol"] = "GEORREFERENCIA"
    (c / "paquete.json").write_text(
        json.dumps(p, indent=2, ensure_ascii=False, sort_keys=True) + "\n", "utf-8"
    )
    assert any("se esperaba MARCO_LEVANTAMIENTO" in x for x in armar.validar(c))


def test_armar_dos_veces_es_identico_y_no_ensucia_el_repositorio(tmp_path):
    def estado_git():
        return subprocess.run(
            ["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True, check=True
        ).stdout

    antes = estado_git()
    a = armar.armar_fx(tmp_path / "a", marcos=True)
    b = armar.armar_fx(tmp_path / "b", marcos=True)
    assert a["indice_sha256"] == b["indice_sha256"]
    assert estado_git() == antes
