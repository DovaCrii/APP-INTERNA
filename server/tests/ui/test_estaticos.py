"""Estáticos compartidos de gestión (T1, ADR 0035). Sin red; los casos con origen sintético no dependen de node_modules."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "sync_estaticos", RAIZ / "scripts" / "sync_estaticos.py"
)
sync = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sync)

REQUIERE_NODE_MODULES = pytest.mark.skipif(
    not (sync.NODE_MODULES / "@fontsource" / "ibm-plex-sans").is_dir(),
    reason="falta web-viewer/node_modules (pixi run npm-ci)",
)


def test_tokens_copiados_tienen_el_sha_del_original(tmp_path):
    sync.copiar_tokens(tmp_path)
    assert sync.tokens_coinciden(tmp_path)
    assert sync.sha256(tmp_path / "tokens.css") == sync.sha256(sync.TOKENS)


def test_control_negativo_un_byte_alterado_hace_fallar(tmp_path):
    copia = sync.copiar_tokens(tmp_path)
    datos = bytearray(copia.read_bytes())
    datos[0] ^= 0x01
    copia.write_bytes(bytes(datos))
    assert not sync.tokens_coinciden(tmp_path)


def test_control_negativo_sin_copia_no_coincide(tmp_path):
    assert not sync.tokens_coinciden(tmp_path)


def test_origen_inexistente_es_un_error_claro(tmp_path):
    with pytest.raises(sync.FaltaEntrada, match="npm-ci"):
        sync.copiar_tokens(tmp_path, tmp_path / "no_existe.css")


def _falso_node_modules(raiz: Path) -> Path:
    for paquete, peso in sync.FUENTES:
        f = raiz / "@fontsource" / paquete / "files" / sync.nombre_fuente(paquete, peso)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"wOF2-sintetico")
        (f.parent.parent / "LICENSE").write_text(f"OFL sintetica {paquete}", encoding="utf-8")
    base = raiz / "@tabler" / "icons" / "icons" / "outline"
    base.mkdir(parents=True)
    for n in sync.ICONOS:
        (base / f"{n}.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
            f'<path d="M0 0h24v24H0z" id="p-{n}"/></svg>',
            encoding="utf-8",
        )
    return raiz


def test_fuentes_y_sprite_con_origen_sintetico(tmp_path):
    nm = _falso_node_modules(tmp_path / "nm")
    destino = tmp_path / "ui"
    sync.copiar_fuentes(destino, nm)
    sprite = sync.construir_sprite(destino, nm)
    assert sorted(p.name for p in (destino / "fonts").iterdir()) == sorted(
        sync.nombre_fuente(p, w) for p, w in sync.FUENTES
    )
    texto = sprite.read_text(encoding="utf-8")
    nombres = (*sync.ICONOS, *sync.ICONOS_PROPIOS)
    assert re.findall(r'<symbol id="([^"]+)"', texto) == list(nombres)
    assert len(sync.ICONOS) == 16 and len(sync.ICONOS_PROPIOS) == 4
    assert len(set(nombres)) == 20


def _trazos_repetidos(sprite: str, nombres: tuple[str, ...]) -> set[str]:
    """Atributos `d` que aparecen en más de un ícono de `nombres`."""
    vistos, repetidos = set(), set()
    for nombre, cuerpo in re.findall(r'<symbol id="([^"]+)"[^>]*>(.*?)</symbol>', sprite, re.S):
        if nombre not in nombres:
            continue
        trazos = set(re.findall(r'\sd="([^"]+)"', cuerpo)) - {"M0 0h24v24H0z"}
        repetidos |= trazos & vistos
        vistos |= trazos
    return repetidos


def test_control_negativo_un_trazo_repetido_entre_dos_iconos_se_detecta():
    sprite = '<symbol id="a"><path d="M1 1"/></symbol><symbol id="b"><path d="M1 1"/></symbol>'
    assert _trazos_repetidos(sprite, ("a", "b")) == {"M1 1"}


@REQUIERE_NODE_MODULES
def test_los_iconos_de_navegacion_no_repiten_trazo(tmp_path):
    texto = sync.construir_sprite(tmp_path).read_text(encoding="utf-8")
    assert all(f'<symbol id="{n}"' in texto for n in sync.ICONOS_NAV)
    assert _trazos_repetidos(texto, sync.ICONOS_NAV) == set()


def test_licencias_y_marca_se_copian(tmp_path):
    nm = _falso_node_modules(tmp_path / "nm")
    destino = tmp_path / "ui"
    sync.copiar_licencias(destino, nm)
    sync.copiar_marca(destino)
    assert sorted(p.name for p in (destino / "licencias").iterdir()) == [
        "OFL-Inter.txt",  # Inter local del visor (ADR 0050): su licencia viaja con los estáticos
        "ibm-plex-mono-LICENSE.txt",
        "ibm-plex-sans-LICENSE.txt",
    ]
    assert sorted(p.name for p in (destino / "marca").iterdir()) == sorted(sync.MARCA)


def test_control_negativo_sin_license_la_sincronizacion_falla(tmp_path):
    nm = _falso_node_modules(tmp_path / "nm")
    (nm / "@fontsource" / "ibm-plex-sans" / "LICENSE").unlink()
    with pytest.raises(sync.FaltaEntrada, match="LICENSE"):
        sync.sincronizar(tmp_path / "ui", node_modules=nm)


def test_falta_un_icono_es_un_error(tmp_path):
    nm = _falso_node_modules(tmp_path / "nm")
    (nm / "@tabler" / "icons" / "icons" / "outline" / "alert-triangle.svg").unlink()
    with pytest.raises(sync.FaltaEntrada):
        sync.construir_sprite(tmp_path / "ui", nm)


@pytest.mark.parametrize("nombre", sync.ICONOS_PROPIOS)
def test_control_negativo_falta_un_icono_propio_es_un_error(tmp_path, nombre):
    nm = _falso_node_modules(tmp_path / "nm")
    propios = tmp_path / "propios"
    shutil.copytree(sync.DIR_PROPIOS, propios)
    (propios / f"{nombre}.svg").unlink()
    with pytest.raises(sync.FaltaEntrada, match=nombre):
        sync.construir_sprite(tmp_path / "ui", nm, dir_propios=propios)


def test_los_iconos_propios_no_traen_color_ni_relleno():
    for n in sync.ICONOS_PROPIOS:
        texto = (sync.DIR_PROPIOS / f"{n}.svg").read_text(encoding="utf-8")
        assert 'viewBox="0 0 24 24"' in texto
        assert not re.search(r"\b(fill|stroke|color|style)=", texto), n


@REQUIERE_NODE_MODULES
def test_sincronizar_real_deja_los_estaticos(tmp_path):
    huellas = sync.sincronizar(tmp_path)
    assert set(huellas) == {
        "tokens.css",
        "iconos.svg",
        *(f"fonts/{sync.nombre_fuente(p, w)}" for p, w in sync.FUENTES),
        *(f"licencias/{sync.nombre_licencia(p)}" for p, _ in sync.FUENTES),
        *(f"marca/{n}" for n in sync.MARCA),
        *(f"licencias/{p.name}" for p in sync.LICENCIAS_PROPIAS),
    }
    assert len(sync.FUENTES) == 5
    assert huellas["tokens.css"] == sync.sha256(sync.TOKENS)


def test_ninguna_url_http_en_css_ni_plantillas():
    """Sin CDN ni recursos remotos: ni en la hoja de gestión ni en las plantillas."""
    archivos = [
        *(RAIZ / "server" / "core" / "static").rglob("*.css"),
        *(RAIZ / "server").glob("*/templates/**/*.html"),
    ]
    con_url = [str(a) for a in archivos if _tiene_url(a.read_text(encoding="utf-8"))]
    assert con_url == []


def _tiene_url(texto: str) -> bool:
    return re.search(r"https?://", texto) is not None


def test_control_negativo_detecta_una_url_inyectada():
    assert _tiene_url('@import url("https://cdn.example/x.css");')
    assert _tiene_url('<script src="http://x/y.js"></script>')
    assert not _tiene_url('<link rel="stylesheet" href="{% static \'ui/gestion.css\' %}">')


def test_el_destino_generado_no_se_versiona():
    gitignore = (RAIZ / ".gitignore").read_text(encoding="utf-8")
    assert "server/static_gen/" in gitignore


# --- visor de datos compilado (encargo 42) --------------------------------------------------------------


def test_copiar_visor_solo_lo_que_usa_la_pagina(tmp_path):
    dist, destino = tmp_path / "dist", tmp_path / "static" / "visor"
    (dist / "assets").mkdir(parents=True)
    for nombre in ["v.js", "v.css", "f.js", "f.woff2", "index.js"]:
        (dist / "assets" / nombre).write_text(nombre)
    manifiesto = {
        "index.html": {"file": "assets/index.js", "imports": ["_f.js"]},
        "_f.js": {"file": "assets/f.js", "assets": ["assets/f.woff2"]},
        "visor.html": {"file": "assets/v.js", "css": ["assets/v.css"], "imports": ["_f.js"]},
    }
    (dist / sync.MANIFIESTO_VITE).write_text(json.dumps(manifiesto))
    (destino / "assets").mkdir(parents=True)
    (destino / "assets" / "viejo.js").write_text("compilación anterior")
    assert sync.copiar_visor(destino, dist) == 4
    copiados = sorted(p.name for p in destino.rglob("*") if p.is_file())
    assert copiados == sorted(["v.js", "v.css", "f.js", "f.woff2", sync.MANIFIESTO_VITE])


def test_copiar_visor_sin_compilar_no_deja_visor(tmp_path):
    destino = tmp_path / "visor"
    destino.mkdir()
    (destino / "viejo.js").write_text("x")
    assert sync.copiar_visor(destino, tmp_path / "dist") is None
    assert not destino.exists()
