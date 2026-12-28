# Versiones resueltas (pixi.lock / package-lock.json), 2026-12-09

| Componente | Versión | Origen |
|---|---|---|
| Python | 3.12.16 | conda-forge |
| Django | 6.1.4 | conda-forge |
| django-ninja | 1.8.0 | PyPI |
| django-tasks-db | 0.13.0 | PyPI |
| ezdxf | 1.4.2 | conda-forge (S0 resolvió 1.4.4 en otro entorno; la ficha pedía 1.4.*) |
| numpy | 2.4.6 | conda-forge |
| jsonschema | 4.26.0 | conda-forge |
| pytest | 9.2.0 | conda-forge |
| pytest-cov | 7.1.0 | conda-forge (E7; tarea `cov-py`, solo medición, sin umbrales) |
| ruff | 0.17.6 | conda-forge |
| uvicorn | 0.55.0 | conda-forge |
| Node.js | 26.14.0 | conda-forge |
| trimesh | 5.2.3 | conda-forge (lector independiente de GLB en pruebas) |
| scipy | 1.18.1 | conda-forge (BSD-3-Clause; H1: solver lineal disperso y raíces del motor hidráulico propio) |
| fluids | 1.3.1 | conda-forge (MIT; H1: solo oráculo de prueba de fricción y Colebrook, nunca solver de producción; ADR 0025) |
| three | 0.187.0 | npm (visor) |
| three-mesh-bvh | 0.10.0 | npm (visor; `indirect: true`) |
| 3d-tiles-renderer | 0.5.5 (fija) | npm (visor de datos, E42; Apache-2.0 según `package-lock.json`; arrastra pbf, pmtiles, @mapbox/vector-tile y sus dependencias) |
| vite | 8.4.2 | npm (visor) |
| @playwright/test | 1.65.2 | npm (E2E con el Chrome instalado, `channel: "chrome"`) |
| @types/three | 0.187.0 | npm |
| @fontsource/ibm-plex-sans | 5.3.1 | npm (devDependency, OFL-1.1; solo latín: 400/600 en el visor y 400/500/600 en gestión; autoalojada, sin CDN) |
| @fontsource/ibm-plex-mono | 5.3.2 | npm (devDependency, OFL-1.1; solo latín: 400 en el visor y 400/500 en gestión; autoalojada) |
| @tabler/icons | 3.57.0 | npm (devDependency, MIT, LICENSE del paquete comprobado; visor v3: solo SVG de trazo importados con `?raw` e incrustados en el build, sin fuente de íconos ni CDN; 
pm audit 0 vulnerabilidades) |
| @axe-core/playwright | 4.14.1 | npm (devDependency; arrastra axe-core 4.14.1, MPL-2.0; solo pruebas) |
| vitest | 5.1.2 | npm (devDependency; E5: sube desde 2.1.9, compatible con vite 8.4.2, 0 vulnerabilidades en npm audit) |
| @vitest/coverage-v8 | 5.1.2 | npm (devDependency; E7; tarea `cov-ts`, misma versión que vitest) |
| pixi | 0.86.0 | scoop |
| Caddy | 2.11.9 | scoop (no usado en el encargo 1) |

Entorno `geo` (GDAL, PDAL, IfcOpenShell 0.8.x, cadquery, trimesh): definido en `pixi.toml`, **no instalado** en el encargo 1.

## Entorno `geo`: sondeo T2 de Topografía (2026-12-14, ADR 0034)
Instalado con `pixi install -e geo` en ~1 min (sin fallos). Sondeo con `pixi run -e geo ...`; [H] = hecho verificado en esta máquina (win-64).

| Componente | Versión | Resultado |
|---|---|---|
| PDAL | 2.10.2 | [H] `pdal --version` |
| GDAL | 3.13.3 | [H] `gdalinfo --version` |
| python-pdal | 3.5.5 | [H] `pixi list -e geo` |
| PROJ / pyproj | 9.8.1 / 3.8.0 | [H] `pixi list -e geo` |
| IfcOpenShell / cadquery | 0.8.5 / 2.8.0 | [H] `pixi list -e geo` |
| `writers.copc` | presente | [H] `pdal --drivers`; humo: LAS sintético de 441 puntos → COPC con `pdal translate`, lectura con `readers.copc` |
| `filters.smrf` | presente | [H] `pdal --drivers` (también `filters.csf`, `filters.pmf`) |
| `writers.gdal` | presente | [H] `pdal --drivers` |
| `readers.e57` | presente | [H] solo se informa: listado en `pdal --drivers`; NO se probó con un E57 y su licencia/uso queda NV |
| pye57 | 0.6.0 (fija) | PyPI, MIT (metadatos del wheel); incluye libE57Format (BSL-1.0) y Xerces-C (Apache-2.0). Lee el E57 en `jej_worker.preparar.e57` (E42) |
| pyquaternion | 0.9.9 (fija) | PyPI, MIT (metadatos y `LICENSE.txt` del wheel); dependencia de pye57 |
| `COG` (GDAL) | presente, escritura | [H] `gdalinfo --formats` → `COG -raster- (w+v)`; también `GTiff` |

Límites: que el driver esté listado no demuestra que el job produzca resultados correctos; cada job (T5 en adelante) tendrá su propia prueba. El entorno `geo` no entra en `pixi run test-py` ni en la CI por defecto.
Las versiones exactas de npm están en `web-viewer/package-lock.json`.
