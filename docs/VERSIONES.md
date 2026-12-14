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
| vite | 8.4.2 | npm (visor) |
| @playwright/test | 1.65.2 | npm (E2E con el Chrome instalado, `channel: "chrome"`) |
| @types/three | 0.187.0 | npm |
| @fontsource/inter | 5.3.1 | npm (devDependency, OFL-1.1; solo `latin-400` y `latin-600`; autoalojada en el build, sin CDN) |
| @fontsource/space-grotesk | 5.3.1 | npm (devDependency, OFL-1.1; solo `latin-700`; marca y títulos) |
| @tabler/icons | 3.57.0 | npm (devDependency, MIT, LICENSE del paquete comprobado; visor v3: solo SVG de trazo importados con `?raw` e incrustados en el build, sin fuente de íconos ni CDN; 
pm audit 0 vulnerabilidades) |
| @fontsource/jetbrains-mono | 5.3.1 | npm (devDependency, OFL-1.1, LICENSE comprobado; visor v3: solo `latin-400`, para IDs y SHA; autoalojada) |
| @axe-core/playwright | 4.14.1 | npm (devDependency; arrastra axe-core 4.14.1, MPL-2.0; solo pruebas) |
| vitest | 5.1.2 | npm (devDependency; E5: sube desde 2.1.9, compatible con vite 8.4.2, 0 vulnerabilidades en npm audit) |
| @vitest/coverage-v8 | 5.1.2 | npm (devDependency; E7; tarea `cov-ts`, misma versión que vitest) |
| pixi | 0.86.0 | scoop |
| Caddy | 2.11.9 | scoop (no usado en el encargo 1) |

Entorno `geo` (GDAL, PDAL, IfcOpenShell 0.8.x, cadquery, trimesh): definido en `pixi.toml`, **no instalado** en el encargo 1.
Las versiones exactas de npm están en `web-viewer/package-lock.json`.
