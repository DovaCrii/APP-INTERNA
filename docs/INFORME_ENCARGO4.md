# Informe del encargo 4 — «Higiene: CI, README, vulnerabilidades, a11y y cobertura»

Ejecutor: Sonnet 5.5 (`claude-sonnet-5-5`) · Ficha: hoja de ruta aprobada (E4 T1-T3, E5, E7) · Fecha: 2026-12-10 · Rama `encargo-4-higiene` (desde `encargo-2-visor-min`). Sin push ni PR.
**Efecto sobre coordenadas, unidades y precisión: ninguno.** No se tocó `contracts/`, `reglas.py`, `geo-core`, `.claude/settings.json`, `CLAUDE.md` ni `spikes/`. El lienzo sigue en 760×692 a 1280×800 (lo prueba `UX-1`).

## Verificación (todo en verde en este PC)
| Comando | Resultado |
|---|---|
| `pixi run lint` | limpio |
| `pixi run test` | 163 pytest, 151 Vitest |
| `pixi run e2e` | 2 |
| `pixi run e2e-visor` | 46 |
| `pixi run build-visor` | ok |
| `pixi run cov-py` / `cov-ts` | ok (cifras abajo) |

Antes/después de conteos: 163 / 151 / 2 / 46 sin cambios (no se agregaron ni quitaron pruebas).

## Criterios
| ID | Resultado |
|---|---|
| E4-T1 | `knowledge/ESTADO.md`: PR #2 fusionado en `encargo-2-visor-min`; `main` sigue en el encargo 1; PR #3 abierto; línea base ya vigente. |
| E4-T2 | `README.md`: encargos 1-3, tareas pixi de CLAUDE.md §2, visor con three 0.187.0 (se quitó «sin three.js todavía»). |
| E4-T3 | `ci.yml`: `verificar` suma `pixi run e2e` y `pixi run build-visor`; job nuevo `e2e-visor` con `continue-on-error: true`. **Pendiente de confirmar en el PR**: no se pudo ejecutar la CI sin push; si `windows-latest` trae Chrome y el job pasa, quitar `continue-on-error`. |
| E5-T1/T2 | `npm audit` antes: 6 (3 moderate, 1 high, 2 critical). Vitest 2.1.9 → **5.1.2** exacta (peer `vite ^8` compatible con 8.4.2). Después: **0** (`npm audit --audit-level=high` exit 0). Vitest sigue en 151. |
| E5-T3 | `index.html`: `<h1>` real en la cabecera (antes `<strong>`); la barra CAD pasa de `div role=toolbar` a `<nav aria-label="Herramientas CAD">` para quedar en un landmark. Resto ya estaba en header/main/aside/footer. Lienzo sin cambio de tamaño. |
| E5-T4 | `a11y.spec.ts`: criterio = 0 violaciones de cualquier impacto, claro y oscuro; control negativo conservado. Pasan 46/46. |
| E7 | `pytest-cov` 7.1.0 (conda-forge) y `@vitest/coverage-v8` 5.1.2 exacta; tareas `cov-py` y `cov-ts`; salidas en `metricas/` (ignorada, junto con `.coverage`); sin umbrales. `docs/VERSIONES.md` actualizado. |

## Cobertura medida (informativa)
Python (`cov-py`, total 95 %, 2886 sentencias): `jej_kernel` 88–100 % (canonico 90, changeset 93, dxf_e2 88, generar 97, glb 95, ruta 95, reglas 98, plano_rapido 98, geo/comparar/contratos/intercambio 100); `design` 99–100; `core`/`accounts`/`projects` 98–100; `worker` 100; sin cubrir por la suite sin e2e: `config/asgi.py`, `config/urls.py`, `config/settings/local.py`, `manage.py` (0 %).
TypeScript (`cov-ts`, `src/**`, total 24,75 % sentencias): geo-core 88,9; qa-rapida 100; sketch 70,3 (snap 17,9); ui/tema 53,8; app/cache 100 pero `app.ts` 0; models (`glb`, `picking`) 0; nav 11,8 (`cadnav`, `viewcube` 0); scene 0; `main.ts` 0.

## Hallazgos
1. Vitest 5 con `vite 8.4.2` funciona sin tocar `vitest.config.ts`.
2. La cobertura TS baja es esperada: lo que depende de WebGL/DOM se prueba solo en Playwright, que no entra en la cobertura de Vitest. Las cifras no miden esa capa.
3. `app.ts` y `scene/` aparecen en 0 % por el mismo motivo; no es una brecha de pruebas en sí.

## Desviaciones
- Se cambió el selector `#cabecera strong` → `#cabecera h1` en `ux.spec.ts` (consecuencia de T3).
- `.coverage` agregado a `.gitignore` además de `metricas/` (lo genera pytest-cov en la raíz).
- `package-lock.json` cambia mucho (vitest 5 elimina 29 paquetes de la cadena vite-node/esbuild antigua).
- Se quitó `role="toolbar"` de la barra CAD (ninguna prueba lo usaba); decisión menor de implementación para resolver `region`, avisada aquí.

## Límites
- `e2e-visor` en CI sin confirmar (ver E4-T3).
- No se probó con lectores de pantalla; axe no sustituye la revisión manual.
- Cobertura sin umbrales y sin Playwright.
