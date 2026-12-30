"""Copia a `server/static_gen/ui/` lo que las pantallas de gestión (Django) comparten con el visor (ADR 0035, T1).

- `tokens.css`: copia BYTE A BYTE de `web-viewer/src/ui/tokens.css` (único origen de los colores; ESPEC v01).
  Se comprueba por SHA-256; la copia nunca se edita.
- Fuentes autoalojadas (solo latín, `@fontsource`, OFL-1.1): IBM Plex Sans 400/500/600 e IBM Plex Mono 400/500, con el
  `LICENSE` de cada paquete en `licencias/`.
- Los dos íconos LD de `web-viewer/public/marca/`, en `marca/`.
- Un sprite SVG con 16 íconos Tabler (MIT) y 4 propios (`server/core/iconos_propios/`), de trazo y `currentColor`,
  para estados, «Copiar» y la barra lateral.

- El visor de datos compilado (`web-viewer/dist/`, lo genera `pixi run build-visor`), en `server/static_gen/visor/`:
  solo lo que usa `visor.html` según el manifiesto de Vite (encargo 42). Si no está compilado, no se copia.

Salvo los íconos propios, todo sale de `web-viewer/node_modules` (instalado por `pixi run npm-ci`). Sin red, sin CDN. El destino está en
`.gitignore`: se regenera con `pixi run sync-estaticos`. No modifica el visor.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TOKENS = RAIZ / "web-viewer" / "src" / "ui" / "tokens.css"
NODE_MODULES = RAIZ / "web-viewer" / "node_modules"
DESTINO = RAIZ / "server" / "static_gen" / "ui"
DIR_PROPIOS = RAIZ / "server" / "core" / "iconos_propios"
DIR_MARCA = RAIZ / "web-viewer" / "public" / "marca"
DIST = RAIZ / "web-viewer" / "dist"
DESTINO_VISOR = RAIZ / "server" / "static_gen" / "visor"
#: Lo genera Vite (`build.manifest` en vite.config.ts) y Django lo lee para armar la página del visor.
MANIFIESTO_VITE = "manifiesto-vite.json"

#: (paquete @fontsource, peso). Solo subconjunto latino, estilo normal.
FUENTES = (
    ("ibm-plex-sans", 400),
    ("ibm-plex-sans", 500),
    ("ibm-plex-sans", 600),
    ("ibm-plex-mono", 400),
    ("ibm-plex-mono", 500),
)
#: Íconos LD (marca); se copian tal cual desde el visor.
MARCA = (
    "LD_icono_claro.svg",
    "LD_icono_oscuro.svg",
    # SOFOS Viewer (ADR 0050): página del visor de datos
    "sofos_atlas_horizontal_oscuro.svg",
    "sofos_atlas_16px_oscuro.svg",
    "sofos_atlas_16px_claro.svg",
)
#: Licencias de letras que no vienen de un paquete (viven en el repositorio).
LICENCIAS_PROPIAS = (RAIZ / "web-viewer" / "public" / "licencias" / "OFL-Inter.txt",)
#: Íconos Tabler de navegación (barra lateral, maqueta D2): Inicio, secciones, plegar, «Menú» y cerrar.
ICONOS_NAV = (
    "home",
    "file-text",
    "mountain",
    "cube",
    "users",
    "chevrons-left",
    "chevrons-right",
    "menu-2",
    "x",
    "list-check",
)
#: Íconos Tabler de trazo (ADR 0027 §4): estados (ADR 0035), copiar, navegación y seguimiento (encargo 30).
ICONOS = ("alert-triangle", "circle-check", "copy", "clock", "flag", "versions", *ICONOS_NAV)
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


def nombre_licencia(paquete: str) -> str:
    return f"{paquete}-LICENSE.txt"


def copiar_licencias(destino: Path, node_modules: Path = NODE_MODULES) -> list[Path]:
    """El `LICENSE` de cada paquete de fuentes viaja con los `.woff2` (OFL-1.1 lo exige)."""
    salida = destino / "licencias"
    salida.mkdir(parents=True, exist_ok=True)
    copiadas = []
    for paquete in dict.fromkeys(p for p, _ in FUENTES):
        origen = _existe(node_modules / "@fontsource" / paquete / "LICENSE")
        copiadas.append(Path(shutil.copyfile(origen, salida / nombre_licencia(paquete))))
    for propia in LICENCIAS_PROPIAS:
        copiadas.append(Path(shutil.copyfile(_existe(propia), salida / propia.name)))
    return copiadas


def copiar_marca(destino: Path, dir_marca: Path = DIR_MARCA) -> list[Path]:
    salida = destino / "marca"
    salida.mkdir(parents=True, exist_ok=True)
    return [Path(shutil.copyfile(_existe(dir_marca / n), salida / n)) for n in MARCA]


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


def archivos_del_visor(manifiesto: dict, entrada: str = "visor.html") -> list[str]:
    """Archivos compilados que necesita `entrada`: su código, estilos, recursos y lo que importa."""
    pendientes, vistos, archivos = [entrada], set(), {}
    while pendientes:
        clave = pendientes.pop()
        if clave in vistos:
            continue
        vistos.add(clave)
        trozo = manifiesto[clave]
        for nombre in [trozo["file"], *trozo.get("css", []), *trozo.get("assets", [])]:
            archivos[nombre] = None
        pendientes += [*trozo.get("imports", []), *trozo.get("dynamicImports", [])]
    return sorted(archivos)


def copiar_visor(destino: Path = DESTINO_VISOR, dist: Path = DIST) -> int | None:
    """Reemplaza `destino` por el visor compilado; None (y sin visor) si no se ha compilado."""
    if destino.exists():
        shutil.rmtree(destino)  # carpeta generada: nunca queda una compilación vieja
    origen = dist / MANIFIESTO_VITE
    if not origen.is_file():
        return None
    nombres = archivos_del_visor(json.loads(origen.read_text(encoding="utf-8")))
    for nombre in [*nombres, MANIFIESTO_VITE]:
        salida = destino / nombre
        salida.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(_existe(dist / nombre), salida)
    return len(nombres)


def sincronizar(
    destino: Path = DESTINO, origen_tokens: Path = TOKENS, node_modules: Path = NODE_MODULES
) -> dict[str, str]:
    """Copia todo y devuelve {archivo relativo: SHA-256}."""
    copiar_tokens(destino, origen_tokens)
    if not tokens_coinciden(destino, origen_tokens):  # pragma: no cover - copyfile es exacto
        raise RuntimeError("tokens.css copiado no coincide con el original")
    copiar_fuentes(destino, node_modules)
    copiar_licencias(destino, node_modules)
    copiar_marca(destino)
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
    n = copiar_visor()
    if n is None:
        print("sync-estaticos: visor sin compilar (`pixi run build-visor`): no se copia")
    else:
        print(f"sync-estaticos: visor: {n} archivos en {DESTINO_VISOR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
