"""Copia a `server/static_gen/ui/` lo que las pantallas de gestión (Django) comparten con el visor (ADR 0035, T1).

- `tokens.css`: copia BYTE A BYTE de `web-viewer/src/ui/tokens.css` (único origen de los colores; ESPEC v01).
  Se comprueba por SHA-256; la copia nunca se edita.
- Fuentes autoalojadas (solo latín, `@fontsource`, OFL-1.1): Inter 400/600, Space Grotesk 700, JetBrains Mono 400.
- Un sprite SVG con 3 íconos Tabler (MIT) y 4 propios (`server/core/iconos_propios/`), de trazo y `currentColor`,
  para estados y «Copiar».

Salvo los íconos propios, todo sale de `web-viewer/node_modules` (instalado por `pixi run npm-ci`). Sin red, sin CDN. El destino está en
`.gitignore`: se regenera con `pixi run sync-estaticos`. No modifica el visor.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TOKENS = RAIZ / "web-viewer" / "src" / "ui" / "tokens.css"
NODE_MODULES = RAIZ / "web-viewer" / "node_modules"
DESTINO = RAIZ / "server" / "static_gen" / "ui"
DIR_PROPIOS = RAIZ / "server" / "core" / "iconos_propios"

#: (paquete @fontsource, peso). Solo subconjunto latino, estilo normal.
FUENTES = (("inter", 400), ("inter", 600), ("space-grotesk", 700), ("jetbrains-mono", 400))
#: Íconos Tabler de trazo (ADR 0027 §4): estados (ADR 0035) y copiar.
ICONOS = ("alert-triangle", "circle-check", "copy")
#: Formas propias de estado (encargo 27): cada una se reconoce por su silueta, no solo por el color.
ICONOS_PROPIOS = ("octagono-error", "rombo-info", "cuadro-rayado", "circulo-sin-dato")

_NS = "http://www.w3.org/2000/svg"


class FaltaEntrada(RuntimeError):
    """Falta un archivo de origen (normalmente `pixi run npm-ci` no se ejecutó)."""


def sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 16), b""):
            h.update(bloque)
    return h.hexdigest()


def _existe(ruta: Path) -> Path:
    if not ruta.is_file():
        raise FaltaEntrada(f"No existe {ruta}. Ejecute `pixi run npm-ci`.")
    return ruta


def copiar_tokens(destino: Path, origen: Path = TOKENS) -> Path:
    destino.mkdir(parents=True, exist_ok=True)
    salida = destino / "tokens.css"
    shutil.copyfile(_existe(origen), salida)
    return salida


def tokens_coinciden(destino: Path, origen: Path = TOKENS) -> bool:
    """Control: el SHA de la copia es el del original."""
    copia = destino / "tokens.css"
    return copia.is_file() and sha256(copia) == sha256(_existe(origen))


def nombre_fuente(paquete: str, peso: int) -> str:
    return f"{paquete}-latin-{peso}-normal.woff2"


def copiar_fuentes(destino: Path, node_modules: Path = NODE_MODULES) -> list[Path]:
    salida = destino / "fonts"
    salida.mkdir(parents=True, exist_ok=True)
    copiadas = []
    for paquete, peso in FUENTES:
        nombre = nombre_fuente(paquete, peso)
        origen = _existe(node_modules / "@fontsource" / paquete / "files" / nombre)
        copiadas.append(Path(shutil.copyfile(origen, salida / nombre)))
    return copiadas


def construir_sprite(
    destino: Path,
    node_modules: Path = NODE_MODULES,
    iconos: tuple[str, ...] = ICONOS,
    dir_propios: Path = DIR_PROPIOS,
) -> Path:
    """Un `<symbol id="<nombre>">` por ícono. El trazo y el relleno los fija `.ico` en gestion.css."""
    ET.register_namespace("", _NS)
    raiz = ET.Element(f"{{{_NS}}}svg")
    base_tabler = node_modules / "@tabler" / "icons" / "icons" / "outline"
    origenes = [(n, _existe(base_tabler / f"{n}.svg")) for n in iconos]
    for nombre in ICONOS_PROPIOS:
        propio = dir_propios / f"{nombre}.svg"
        if not propio.is_file():
            raise FaltaEntrada(
                f"No existe {propio}: es un ícono propio versionado en el repositorio."
            )
        origenes.append((nombre, propio))
    for nombre, origen in origenes:
        svg = ET.parse(origen).getroot()
        simbolo = ET.SubElement(
            raiz, f"{{{_NS}}}symbol", {"id": nombre, "viewBox": svg.get("viewBox", "0 0 24 24")}
        )
        for hijo in svg:
            simbolo.append(hijo)
    destino.mkdir(parents=True, exist_ok=True)
    salida = destino / "iconos.svg"
    ET.ElementTree(raiz).write(salida, encoding="utf-8", xml_declaration=True)
    return salida


def sincronizar(
    destino: Path = DESTINO, origen_tokens: Path = TOKENS, node_modules: Path = NODE_MODULES
) -> dict[str, str]:
    """Copia todo y devuelve {archivo relativo: SHA-256}."""
    copiar_tokens(destino, origen_tokens)
    if not tokens_coinciden(destino, origen_tokens):  # pragma: no cover - copyfile es exacto
        raise RuntimeError("tokens.css copiado no coincide con el original")
    copiar_fuentes(destino, node_modules)
    construir_sprite(destino, node_modules)
    return {
        str(p.relative_to(destino)).replace("\\", "/"): sha256(p)
        for p in sorted(destino.rglob("*"))
        if p.is_file()
    }


def main() -> int:
    try:
        huellas = sincronizar()
    except FaltaEntrada as e:
        print(f"sync-estaticos: {e}", file=sys.stderr)
        return 1
    for nombre, huella in huellas.items():
        print(f"{huella[:12]}  ui/{nombre}")
    print(f"sync-estaticos: {len(huellas)} archivos en {DESTINO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
