# Protocolo de estabilidad E2E

Ficha E-H2 (2026-12-14). Aplica a `pixi run e2e-visor` y `pixi run e2e-gestion`, en local y en CI.

## 1. Alcance
- `e2e-visor` (`web-viewer/playwright.config.ts`) y `e2e-gestion` (`web-viewer/playwright.gestion.config.ts`, servidor FIXTURE `dev-fx` en 127.0.0.1:8791).
- Un solo Playwright a la vez por equipo. No correr `e2e-visor` y `e2e-gestion` en paralelo.

## 2. Registro obligatorio de cada corrida (también las rojas)
| Fecha | Commit (sha corto) | Entorno (local: equipo / CI: job + ImageOS-ImageVersion del runner) | Comando exacto | Total | Pasadas | Fallidas | Omitidas | Run id o ruta de log | Clasificación de la falla (código / prueba / entorno / sin diagnóstico) |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-15 | 6df9654 (PR 25) | CI: e2e-visor, windows-2025-vs2026 20261213.340.1 | `pixi run e2e-visor` | 389 | 389 | 0 | 0 | 49589074379 / job 152701067508 | verde; gate |
| 2026-12-15 | 6df9654 (PR 25) | CI: e2e-gestion, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-gestion` | 56 | 56 | 0 | 0 | 49589074379 / job 152701067862 | verde; gate |
| 2026-12-15 | a35040d (PR 26) | CI: e2e-visor, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-visor` | 389 | 389 | 0 | 0 | 49589649607 / job 152703181769 | verde; gate |
| 2026-12-15 | a35040d (PR 26) | CI: e2e-gestion, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-gestion` | 56 | 56 | 0 | 0 | 49589649607 / job 152703181874 | verde; gate |
| 2026-12-15 | 5d3e955 (PR 27) | CI: e2e-visor, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-visor` | 389 | 389 | 0 | 0 | 49598110607 / job 152733568024 | verde; gate |
| 2026-12-15 | 5d3e955 (PR 27) | CI: e2e-gestion, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-gestion` | 56 | 56 | 0 | 0 | 49598110607 / job 152733568451 | verde; gate |
| 2026-12-15 | 40aea3f (push a main, merge PR 27) | CI: e2e-visor, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-visor` | 389 | 389 | 0 | 0 | 49603551544 / job 152753136132 | verde; contexto (post-merge) |
| 2026-12-15 | 40aea3f (push a main, merge PR 27) | CI: e2e-gestion, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-gestion` | 56 | 56 | 0 | 0 | 49603551544 / job 152753135485 | verde; contexto (post-merge) |
| 2026-12-15 | 40aea3f (push a main, merge PR 27) | CI: verificar, windows-2025-vs2026 20261213.340.1 | `pixi run lint` (job `verificar`; falló antes, en setup-pixi) | NV | NV | NV | NV | 49603551544 / job 152753136076 | entorno/infraestructura (no código): paso «Run prefix-dev/setup-pixi@v0.8.1» falló a los 24 s al descargar `fonttools-4.69.1` («stream error received»); lint y pruebas no se ejecutaron; los otros 3 jobs pasaron. Contexto, no gate |
| 2026-12-15 | 4a6c9be (PR 28) | CI: e2e-visor, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-visor` | 389 | 389 | 0 | 0 | 49605365672 / job 152759681999 | verde; gate |
| 2026-12-15 | 4a6c9be (PR 28) | CI: e2e-gestion, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-gestion` | 56 | 56 | 0 | 0 | 49605365672 / job 152759681733 | verde; gate |
| 2026-12-15 | ec3b5d1 (PR 29, solo docs), intento 1 | CI: e2e-visor, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-visor` | 389 | 388 | 1 | 0 | 49607142579 / job 152766089758 | **PROVISIONAL: intermitente probable [E], no probada.** `e2e\v2-corte.spec.ts:113` «T4 negativo: mínimo > máximo se rechaza…», aserción en línea 131 `expect(await pickear6(page)).toBe(6)`: Expected 6 / Received 5. El PR no tocaba código; el run mostró `##[warning]` de caché (cache service 400). Registrada antes del reintento. No es gate (mismo commit, ver intento 2) |
| 2026-12-15 | ec3b5d1 (PR 29), intento 2 (`gh run rerun --failed`, solo el job fallido) | CI: e2e-visor, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-visor` | 389 | 389 | 0 | 0 | 49607142579 / job 152782447871 (26 min 29 s) | verde; gate |
| 2026-12-15 | ec3b5d1 (PR 29) | CI: e2e-gestion, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-gestion` | 56 | 56 | 0 | 0 | 49607142579 / job 152766090410 (intento 1, no se relanzó) | verde; gate |
| 2026-12-15 | 8b7f037 (PR 30) | CI: e2e-visor, windows-2025-vs2026 20261213.340.1 | `pixi run e2e-visor` | 389 | 389 | 0 | 0 | 49621224830 / job 152816753941 | verde; gate |
| 2026-12-15 | 8b7f037 (PR 30) | CI: e2e-gestion, windows-2025-vs2026 20261207.335.1 | `pixi run e2e-gestion` | 56 | 56 | 0 | 0 | 49621224830 / job 152816754011 | verde; gate |
| 2026-12-22 | árbol de T5 (encargo 27), antes de su commit | local: Windows 11 | `pixi run e2e-gestion` | 64 | 64 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-22 | cff9f82 | local: Windows 11 | `pixi run e2e-gestion` | 64 | 64 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-22 | cff9f82 | local: Windows 11 | `pixi run e2e-visor` | 389 | 389 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-22 | sin commit (C1 y C2) | local: Windows 11 | `pixi run e2e-gestion` | NV | NV | NV | 0 | log local temporal (no versionado) | entorno: cortada por un límite propio de 500 s; el servidor de pruebas no levantó |
| 2026-12-22 | sin commit (C1 y C2) | local: Windows 11 | `pixi run e2e-gestion` | NV | NV | NV | 0 | log local temporal (no versionado) | entorno: `webServer` superó 180 s (`npm ci` lento) |
| 2026-12-22 | a3ddc5e | local: Windows 11 | `pixi run e2e-gestion` | 67 | 66 | 1 | 0 | log local temporal (no versionado) | código/prueba: control negativo de C2 no distingue con la emulación de Chrome |
| 2026-12-22 | a3ddc5e | local: Windows 11 | `pixi run e2e-gestion zz-sonda` | 1 | 1 | 0 | 0 | log local temporal (no versionado) | diagnóstico con spec temporal, no versionado |
| 2026-12-22 | a3ddc5e | local: Windows 11 | `pixi run e2e-visor` | 389 | 388 | 1 | 0 | log local temporal (no versionado) | sin diagnóstico (probable entorno [E]): `a11y-v3.spec.ts:20` T14 dark compacta, tiempo agotado |
| 2026-12-22 | a3ddc5e | local: Windows 11 | `pixi run e2e-visor` | 389 | 388 | 1 | 0 | log local temporal (no versionado) | sin diagnóstico (probable entorno [E]): `a11y-v3.spec.ts:20` T14 dark cómoda, tiempo agotado |
| 2026-12-22 | T1 sin commit (luego 82284db) | local: Windows 11 | `pixi run e2e-gestion` | NV | NV | NV | 0 | log local temporal (no versionado) | entorno: `webServer` superó 180 s (`npm ci` 4 min; otro Playwright y un pytest activos) |
| 2026-12-22 | T1 sin commit (luego 82284db) | local: Windows 11 | `pixi run e2e-gestion` | 67 | 67 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate); un pytest de AeroGeo activo |
| 2026-12-22 | 82284db + mutación M1 | local: Windows 11 | `pixi run e2e-gestion -g "forced-colors: tarjetas"` | 1 | 0 | 1 | 0 | log local temporal (no versionado) | mutación temporal, rojo esperado |
| 2026-12-22 | 82284db + mutación M1b | local: Windows 11 | `pixi run e2e-gestion -g "forced-colors: tarjetas"` | 1 | 0 | 1 | 0 | log local temporal (no versionado) | mutación temporal, rojo esperado |
| 2026-12-22 | 82284db + mutación M2 | local: Windows 11 | `pixi run e2e-gestion -g "forced-colors: tarjetas"` | 1 | 0 | 1 | 0 | log local temporal (no versionado) | mutación temporal, rojo esperado |
| 2026-12-22 | 6551f80 (bloque 1A) | local: Windows 11 | `pixi run npx playwright test a11y-v3 -g "T14 .dark" --repeat-each=5 --timeout=180000` | 10 | 10 | 0 | 0 | log local temporal (no versionado) | diagnóstico (límite 180 s, no es verde); 2 de 10 sobre 60 s [E]; sin pruebas ajenas |
| 2026-12-22 | 8e6a2da (bloque 2B) | local: Windows 11 | `pixi run npx playwright test a11y-v3 -g "T14 .dark" --repeat-each=5 --timeout=180000` | 10 | 10 | 0 | 0 | log local temporal (no versionado) | diagnóstico; con pytest ajeno activo |
| 2026-12-22 | 8e6a2da (bloque 3B) | local: Windows 11 | `pixi run npx playwright test a11y-v3 -g "T14 .dark" --repeat-each=5 --timeout=180000` | 10 | 10 | 0 | 0 | log local temporal (no versionado) | diagnóstico; con pytest ajeno activo |
| 2026-12-22 | 6551f80 (bloque 4A) | local: Windows 11 | `pixi run npx playwright test a11y-v3 -g "T14 .dark" --repeat-each=5 --timeout=180000` | 10 | 10 | 0 | 0 | log local temporal (no versionado) | diagnóstico; con pytest ajeno activo |
| 2026-12-22 | 8e6a2da (5B) | local: Windows 11 | `pixi run e2e-visor` | 389 | 387 | 2 | 0 | log local temporal (no versionado) | entorno [E]: T14 light compacta y cómoda, cierre de contexto sobre 60 s; pytest ajeno en 78 de 80 muestras |
| 2026-12-22 | 8e6a2da (6B) | local: Windows 11 | `pixi run e2e-visor` | NV | NV | NV | 0 | log local temporal (no versionado) | entorno: `webServer` superó 60 s; no corrió ninguna prueba; causa del retardo NV |
| 2026-12-23 | 8e6a2da (7B) | local: Windows 11 | `pixi run e2e-visor` | 389 | 389 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate); pytest ajeno en 26 de 40 muestras |
| 2026-12-23 | 8e6a2da | local: Windows 11 | `pixi run e2e-gestion` | 67 | 67 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 728df1c (E28 T0) | local: Windows 11 | `pixi run e2e-gestion` | 67 | 67 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 728df1c (E28 T0) | local: Windows 11 | `pixi run e2e-visor` | 459 | 459 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | T2 sin commit (IBM Plex) | local: Windows 11 | `pixi run e2e-visor` | 459 | 456 | 3 | 0 | log local temporal (no versionado) | código/prueba [E]: `barra-nivel.spec.ts:292` y `mensajes.spec.ts:175` y `:190`, a 640×400 la degradación ya no llega al paso que esperan |
| 2026-12-23 | T2 sin commit (IBM Plex) | local: Windows 11 | `pixi run npx playwright test barra-nivel.spec.ts:292 mensajes.spec.ts:175 mensajes.spec.ts:190` | 3 | 0 | 3 | 0 | log local temporal (no versionado) | diagnóstico: la falla se repite; sin procesos ajenos al iniciar |
| 2026-12-23 | T2 corregida (antes de su commit) | local: Windows 11 | `pixi run npx playwright test zz-sonda` | 2 | 2 | 0 | 0 | log local temporal (no versionado) | sonda temporal C1, no versionada: lo oculto no cambia al redimensionar y volver |
| 2026-12-23 | T2 corregida (antes de su commit) | local: Windows 11 | `pixi run npx playwright test barra-nivel mensajes --repeat-each=3` | 204 | 204 | 0 | 0 | log local temporal (no versionado) | diagnóstico con repetición declarada |
| 2026-12-23 | T2 corregida (antes de su commit) | local: Windows 11 | `pixi run e2e-visor` | 460 | 460 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate); tres pruebas cambiaron de escenario (ancho), no de criterio |
| 2026-12-23 | T4 sin commit (luego 3ddb2ce) | local: Windows 11 | `pixi run e2e-gestion` | 69 | 69 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | S2 sin commit | local: Windows 11 | `pixi run e2e-gestion` | 69 | 69 | 0 | 0 | log local temporal (no versionado) | verde en E2E; 4 casos de pytest en rojo (se resolvió con la corrección S2-a) |
| 2026-12-23 | S2 antes de su commit | local: Windows 11 | `pixi run e2e-gestion` | 70 | 69 | 1 | 0 | log local temporal (no versionado) | prueba: el control negativo de nombres no cortaba con los de la siembra (spec nuevo) |
| 2026-12-23 | S2 antes de su commit | local: Windows 11 | `pixi run e2e-gestion` | 70 | 70 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | P1 y P2 antes de sus commits | local: Windows 11 | `pixi run e2e-gestion` | 71 | 71 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | S3 sin commit | local: Windows 11 | `pixi run e2e-gestion` | 85 | 84 | 1 | 0 | log local temporal (no versionado) | prueba: orden de Tab a 360, «Menú» pasa a ser la segunda parada (cambio previsto en la ficha) |
| 2026-12-23 | S3 antes de su commit | local: Windows 11 | `pixi run e2e-gestion` | 85 | 85 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | T5 antes de su commit | local: Windows 11 | `pixi run e2e-gestion` | 87 | 87 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | T6 sin commit | local: Windows 11 | `pixi run e2e-gestion` | 97 | 97 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | a04877a + T6 sin commit | local: Windows 11 | `pixi run e2e-visor` | 460 | 459 | 1 | 0 | log local temporal (no versionado) | código/prueba: `ux.spec.ts:238` espera el color de cabecera oscura anterior a D2 (T3); no se ajustó |
| 2026-12-23 | a04877a + T6 sin commit | local: Windows 11 | `pixi run npx playwright test zz-capturas-e28` | 4 | 4 | 0 | 0 | log local temporal (no versionado) | spec temporal de capturas del visor, no versionado |
| 2026-12-23 | T6 sin commit, capturas ajustadas | local: Windows 11 | `pixi run e2e-gestion` | 97 | 97 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | c697e8f | local: Windows 11 | `pixi run e2e-gestion` | 107 | 105 | 2 | 0 | log local temporal (no versionado) | código/prueba: capturas 1024×800 (prueba nueva), axe `target-size` en Resumen por la línea de marco fija sobre un enlace |
| 2026-12-23 | c697e8f | local: Windows 11 | `pixi run npx playwright test -c playwright.gestion.config.ts zz-diag (2 corridas)` | 2 | 2 | 0 | 0 | log local temporal (no versionado) | diagnóstico con spec temporal, no versionado |
| 2026-12-23 | c697e8f | local: Windows 11 | `pixi run e2e-visor` | 460 | 460 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | c697e8f | local: Windows 11 | `pixi run npx playwright test zz-medidas-e28` | 1 | 1 | 0 | 0 | log local temporal (no versionado) | medición con spec temporal, no versionado |
| 2026-12-23 | dee1689 + F1 sin commit | local: Windows 11 | `pixi run e2e-gestion` | 117 | 117 | 0 | 0 | log local temporal (no versionado) | verde; luego e0b3e4e; local, contexto (no es gate) |
| 2026-12-23 | 5e6a151 | local: Windows 11 | `pixi run e2e-gestion` | 117 | 117 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 5e6a151 | local: Windows 11 | `pixi run e2e-visor` | 460 | 460 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 5e6a151 | local: Windows 11 | `pixi run e2e` | 9 | 2 | 0 | 0 | log local temporal (no versionado) | verde, 7 omitidas; local, contexto (no es gate) |
| 2026-12-23 | f22bae5 | local: Windows 11 | `pixi run e2e-gestion` | 117 | 117 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 1debb61 + variante A sin commit | local: Windows 11 | `pixi run e2e-gestion` | 128 | 125 | 3 | 0 | log local temporal (no versionado) | código/prueba: T9-3 360 (ancho del cajetín), recorrido con Tab (anillo del activo) y categorías sobre el panel; corregido según ficha de Opus |
| 2026-12-23 | 1debb61 | local: Windows 11 | `pixi run npx playwright test -c playwright.gestion.config.ts zz-variantes (2 specs temporales)` | 2 | 2 | 0 | 0 | log local temporal (no versionado) | capturas de variantes, specs no versionados |
| 2026-12-23 | 7203307 | local: Windows 11 | `pixi run e2e-gestion` | 132 | 132 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 7203307 | local: Windows 11 | `pixi run e2e-visor` | 461 | 461 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 7203307 | local: Windows 11 | `pixi run e2e` | 9 | 2 | 0 | 0 | log local temporal (no versionado) | verde, 7 omitidas; local, contexto (no es gate) |
| 2026-12-23 | 3badf73 + T0 | local: Windows 11 | `pixi run e2e-gestion` | 132 | 132 | 0 | 0 | log local temporal (no versionado) | verde; línea base de la rama E31; local, contexto (no es gate) |
| 2026-12-23 | f94e92b + T8 sin commit | local: Windows 11 | `pixi run e2e-gestion` | 167 | 143 | 24 | 0 | log local temporal (no versionado) | código/prueba: defectos de E31 (corregidos en a2e314a) y 5 esperadas por las reglas nuevas |
| 2026-12-23 | f94e92b + T8 sin commit | local: Windows 11 | `pixi run npx playwright test -c playwright.gestion.config.ts e2e-gestion/ingreso-inicio.spec.ts` | 35 | 30 | 5 | 0 | log local temporal (no versionado) | código: CLS por intercambio de fuente |
| 2026-12-23 | f94e92b + T8 sin commit | local: Windows 11 | `pixi run npx playwright test -c playwright.gestion.config.ts e2e-gestion/ingreso-inicio.spec.ts` | 35 | 35 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | f94e92b + T8 sin commit | local: Windows 11 | `pixi run e2e-gestion` | 167 | 161 | 6 | 0 | log local temporal (no versionado) | prueba fuera de la §7 (5) y diseño pendiente (1); ver INFORME_ENCARGO31 |
| 2026-12-23 | a2e314a | local: Windows 11 | `pixi run e2e` | 9 | 2 | 0 | 7 | log local temporal (no versionado) | verde, 7 omitidas; local, contexto (no es gate) |
| 2026-12-23 | a2e314a | local: Windows 11 | `pixi run e2e-visor` | 461 | 461 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 4705256 | local: Windows 11 | `pixi run e2e-gestion` | 167 | 161 | 6 | 0 | log local temporal (no versionado) | las mismas 6; ver INFORME_ENCARGO31 |
| 2026-12-23 | 1839449 | local: Windows 11 | `pixi run e2e-gestion` | 173 | 173 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 1839449 | local: Windows 11 | `pixi run e2e-visor` | 461 | 461 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 1839449 | local: Windows 11 | `pixi run e2e` | 9 | 2 | 0 | 7 | log local temporal (no versionado) | verde, 7 omitidas; local, contexto (no es gate) |
| 2026-12-23 | 6ea7726 (E30) | local: Windows 11 | `pixi run e2e-gestion` | 216 | 216 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 6ea7726 (E30) | local: Windows 11 | `pixi run e2e-visor` | 461 | 461 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 7a551f4 (E30) | local: Windows 11 | `pixi run e2e-gestion` | 216 | 216 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 7a551f4 (E30) | local: Windows 11 | `pixi run e2e` | 9 | 2 | 0 | 7 | log local temporal (no versionado) | verde, 7 omitidas; local, contexto (no es gate) |
| 2026-12-23 | dde979a + spec sin commit (E30) | local: Windows 11 | `pixi run e2e-gestion` | 227 | 225 | 2 | 0 | log local temporal (no versionado) | código y prueba: tablas 2 a 37 px anchas a 360; selector de «Responsable» ambiguo en la prueba nueva; corregido en 39efe46 |
| 2026-12-23 | dde979a + arreglos sin commit | local: Windows 11 | `pixi run e2e-gestion seguimiento` | 54 | 54 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 39efe46 | local: Windows 11 | `pixi run e2e-gestion zz-capturas-tmp` | 2 | 2 | 0 | 0 | log local temporal (no versionado) | capturas con spec temporal, no versionado |
| 2026-12-23 | 39efe46 | local: Windows 11 | `pixi run e2e-gestion` | 227 | 227 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 96ec983 | local: Windows 11 | `pixi run e2e-gestion` | 227 | 227 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-23 | 96ec983 | local: Windows 11 | `pixi run e2e` | 9 | 2 | 0 | 7 | log local temporal (no versionado) | verde, 7 omitidas; local, contexto (no es gate) |
| 2026-12-23 | 581447e (E30, R1 a R9) | local: Windows 11 | `pixi run e2e-gestion` | 230 | 230 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-28 | d55aff1 (E42) | local: Windows 11 | `npx playwright test -c <config temporal que lanza dev_fx.py sin pixi>` | 252 | 248 | 4 | 0 | log local temporal (no versionado) | código: `target-size` en los enlaces del Resumen al haber dos secciones; corregido en 03fc2ad |
| 2026-12-28 | 03fc2ad (E42) | local: Windows 11 | `npx playwright test -c <config temporal que lanza dev_fx.py sin pixi>` | 252 | 252 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-28 | 03fc2ad + fuente.ts sin commit (E42) | local: Windows 11 | `npx playwright test` (tras `gen_visor_fx.py`) | 494 | 494 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-28 | e5bddca + sin commit (E42) | local: Windows 11 | `playwright test visor-datos` | 39 | 39 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-28 | e5bddca + sin commit (E42) | local: Windows 11 | `playwright test -c (tmp) archivos-3d` | 12 | 12 | 0 | 0 | log local temporal (no versionado) | verde; la captura mostró datos encimados a 360, corregido y con aserción |
| 2026-12-28 | e5bddca + sin commit (E42) | local: Windows 11 | `playwright test -c (tmp) archivos-3d` | 12 | 12 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-28 | b0c5286 (E42) | local: Windows 11 | `pytest -m e2e` | 12 | 2 | 0 | 10 | log local temporal (no versionado) | verde, 10 omitidas; local, contexto (no es gate) |
| 2026-12-28 | b0c5286 (E42) | local: Windows 11 | `playwright test -c (tmp gestión, sin pixi)` | 297 | 297 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-28 | b0c5286 (E42) | local: Windows 11 | `playwright test (visor)` | 500 | 500 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-29 | E42b punto 8 sin commit | local: Windows 11; Python y node de e32, sin `pixi run` | `playwright test -c <temporal> archivos-3d` (puerto 8791) | 15 | 12 | 1 | 0 | log local temporal (no versionado) | entorno: se conectó al servidor de gestión de otro árbol (e36); no vale |
| 2026-12-29 | 08b94c8 | local: Windows 11; Python y node de e32, sin `pixi run` | `playwright test` (visor) | 506 | 506 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-29 | 08b94c8 | local: Windows 11; Python y node de e32, sin `pixi run` | `playwright test -c <temporal>` (gestión completa, puerto 8792) | 304 | 304 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-29 | 08b94c8, visor recompilado | local: Windows 11; Python y node de e32, sin `pixi run` | `playwright test -c <temporal> archivos-3d` (puerto 8792) | 19 | 19 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-29 | 31b7cf9 (con main/E35) | local: Windows 11; Python y node de e32, sin `pixi run` | `playwright test -c <temporal>` (gestión completa, puerto 8792) | 313 | 313 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-29 | 31b7cf9 | local: Windows 11; Python y node de e32, sin `pixi run` | `playwright test` (visor) | 508 | 507 | 1 | 0 | log local temporal (no versionado) | rojo: la prueba nueva a 360 px usaba el botón «Planta», oculto en angosto; error de la prueba |
| 2026-12-29 | 31b7cf9 + arreglo de la prueba | local: Windows 11; Python y node de e32, sin `pixi run` | `playwright test visor-datos` (visor) | 47 | 47 | 0 | 0 | log local temporal (no versionado) | verde; solo ese archivo |
| 2026-12-29 | 7f42e05 + B1 y B2 | local: Windows 11; Python y node de e32, sin `pixi run` | `playwright test` (visor) | 511 | 511 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-29 | 7f42e05 + B1 y B2 | local: Windows 11; Python y node de e32, sin `pixi run` | `playwright test -c <temporal>` (gestión completa, puerto 8792) | 313 | 313 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-29 | E46 L1 antes de su commit (ff57ba0) | local: Windows 11; Python de e41 y node_modules copiado, sin `pixi run` | `playwright test` (visor, tras `gen_visor_fx.py`) | 528 | 527 | 1 | 0 | log local temporal (no versionado) | diseño pendiente: `visor-datos.spec.ts` «ejes … a 640 × 400», la cabecera de 72 px deja la escena en 48 px con la hoja abierta |
| 2026-12-29 | ff57ba0 | local: Windows 11; Python de e41 y node_modules copiado, sin `pixi run` | `pytest -m e2e` | 12 | 2 | 0 | 10 | log local temporal (no versionado) | verde, 10 omitidas; local, contexto (no es gate) |
| 2026-12-29 | ff57ba0 | local: Windows 11; Python de e41 y node_modules copiado, sin `pixi run` | `playwright test -c <temporal>` (gestión completa, puerto 8791) | 313 | 313 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-29 | 0697012 | local: Windows 11; Python de e41 y node_modules copiado, sin `pixi run` | `playwright test` (visor, tras `gen_visor_fx.py`) | 543 | 543 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-29 | 0697012 | local: Windows 11; Python de e41 y node_modules copiado, sin `pixi run` | `pytest -m e2e` | 12 | 2 | 0 | 10 | log local temporal (no versionado) | verde, 10 omitidas; local, contexto (no es gate) |
| 2026-12-29 | 0697012 | local: Windows 11; Python de e41 y node_modules copiado, sin `pixi run` | `playwright test -c <temporal>` (gestión completa, puerto 8791) | 313 | 313 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2026-12-29 | 6ca49b4 | local: Windows 11; Python de e41 y node_modules copiado, sin `pixi run` | `playwright test` (visor, tras `gen_visor_fx.py`) | 544 | 544 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2027-01-01 | árbol del encargo 67 (hasta 5caabb0) | local: Windows 11 | `playwright test` (visor) | 650 | 649 | 1 | 0 | log local temporal (no versionado) | sin diagnóstico (probable entorno [E]): `visor-relieve.spec.ts:175` con otros procesos activos; solo, 8 de 8 |
| 2027-01-01 | 5caabb0 | local: Windows 11 | `playwright test -c` gestión (configuración temporal sin `pixi run`) | 313 | 313 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2027-01-02 | 047e2d2 | local: Windows 11, sin `pixi run` | `playwright test` (visor) | 667 | 666 | 1 | 0 | log local temporal (no versionado) | prueba nueva de pines apuntaba antes de recolocarse el pin; corregida (145 de 145 en `visor-notas` x5) |
| 2027-01-02 | 047e2d2 | local: Windows 11, sin `pixi run` | `playwright test -c` gestión (configuración temporal) | 313 | 313 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
| 2027-01-02 | 047e2d2 | local: Windows 11, sin `pixi run` | `playwright test -c playwright.viewer.config.ts` | 9 | 9 | 0 | 0 | log local temporal (no versionado) | verde; local, contexto (no es gate) |
Notas del registro:
- «Omitidas» = 0 porque el reporte de Playwright de cada job no muestra línea de omitidas; «Total» = pasadas + fallidas [H, derivado del log].
- Corridas de e2e-gestion en verde sobre commits de PR (gate, PR 25 a 30): 6 de 6, 56 pasadas cada una; en main (push) se vieron además 40aea3f, 806910a, fb795cc, b522725 y 93bf1ca en verde (el push de 950f648 seguía en curso al registrar: NV). No es una tasa de estabilidad (§6).
- Si `v2-corte.spec.ts:113` vuelve a fallar sin cambios de código, es candidata a cuarentena `@inestable` (§4). Eso requiere ficha y autorización del usuario; este registro no pone etiqueta ni cambia pruebas ni CI.
## 3. Sin reintentos silenciosos
- `retries: 0` (o ausente) en los configs de Playwright.
- Un «Re-run» en CI solo después de registrar la falla y clasificarla; la falla queda en la tabla.
- `--repeat-each` solo como diagnóstico local declarado.
- Sin `continue-on-error` en los jobs E2E (D-H2-2).

## 4. Cuarentena `@inestable`
- Etiqueta `@inestable` en el título de la prueba, con la fecha límite y la ficha o hallazgo que la abre.
- Plazo máximo: 7 días corridos o hasta el siguiente PR que toque el área, lo que ocurra primero. FIXTURE operativo: política pendiente (D-H2-3).
- Mientras haya alguna en cuarentena, el run principal usa `--grep-invert @inestable` y un paso aparte, informativo, la corre y la registra. Ese mecanismo se agrega a CI solo cuando exista la primera prueba en cuarentena, en un PR que la declare. Hoy no hay pruebas en cuarentena.
- Vencido el plazo, se corrige o se elimina con justificación; nunca se renueva en silencio.
- El cuerpo del PR lista todas las `@inestable` vigentes.

## 5. Gate
- Cuenta solo el run de los jobs sobre el `headRefOid` que se fusiona. Las corridas sobre commits anteriores son contexto, no gate.
- Evidencia mínima cuando una ficha cierra una inestabilidad (criterio aprobado por el usuario): 200 repeticiones locales + 3 corridas de CI en verde.
- `e2e-gestion` es bloqueante por protocolo: no se fusiona con rojo. Convertirlo en *required check* exige configurar la protección de ramas de GitHub (no configurada: NV).

## 6. Declaración explícita
Este protocolo no es garantía estadística:
- las fallas están correlacionadas por navegador, runner, imagen y carga;
- 0 fallas en n corridas no acota la tasa de falla futura, porque no hay independencia;
- solo describe lo observado.

## 7. Qué no afirmar
No afirmar «estable», «sin flakiness» ni «sin regresiones». Solo se afirma «n/n corridas registradas en verde sobre los commits X».
