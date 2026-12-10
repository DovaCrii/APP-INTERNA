# Informe del encargo 6 — «Visor v2: madurez visual y de UX inspirada en el mercado»

Ejecutor: `claude-sonnet-5-5` (Sonnet 5.5) · Ficha: aprobada (T0-T9, T11, T12; T10 excluida) · Fecha: 2026-12-10 · Rama local `encargo-9-visor-v2` (desde `main`), worktree `D:\I+D\APP-INTERNA-visor`. Sin push ni PR. (Número de informe 6 = siguiente libre; la rama se llama 9 por el orden de creación.)
**Efecto sobre coordenadas, unidades y precisión: ninguno.** No se tocó `contracts/`, `server/jej_kernel/reglas.py`, `web-viewer/src/geo-core/` (solo se importa), `.claude/settings.json`, `CLAUDE.md`, `spikes/` ni ADR existentes. La caja de sección convierte E/N/EL (m) a planos con `MarcoEscena` ya existente.

## Verificación final (en este PC, en el worktree)
| Comando | Antes (línea base) | Después |
|---|---|---|
| `pixi run lint` | verde | verde (tsc, ruff, ruff format, lint de esquemas) |
| `pixi run test` | 163 pytest · 151 Vitest | **168 pytest · 409 Vitest** |
| `pixi run e2e` | 2 | 2 |
| `pixi run e2e-visor` | 46 | **111** (los 46 existentes pasan; +65 nuevos) |
| `pixi run build-visor` | ok | ok (aviso de chunk > 500 kB, ya existía por three) |
| `pixi run gen-visor-fx` ×3 | — | salida idéntica en las 3 corridas (sha de `comparacion-v1-v2.json` b8430554…f5cf) |
Esto no es una afirmación de «sin regresiones»: el visor original no es recuperable (ADR 0023).

## Criterios por tarea
| Tarea | Resultado | Pruebas |
|---|---|---|
| T0 línea base | FX-L1 v1 en reposo: 5 llamadas, 1582 triángulos, 5 geometrías, 1 textura; lienzo 760×692 [H, medido sobre `main`] | `v2-paneles.spec` |
| T1 pestañas ARIA + `ui/dom.ts` | Izq.: Capas/Vistas/Estructura; der.: Propiedades/Medición/Boceto/Leyenda; tabindex itinerante; `pintarPropiedades` sin `innerHTML`. Negativo: `<img onerror>` queda como texto (con control de que `innerHTML` sí lo ejecutaría) | `v2-paneles.spec` |
| T2 estructura | Árbol capa→grupo→elemento, 18 hojas, búsqueda, sincronía 3D↔árbol, teclado. Negativos: «zzz» = 0 filas; `jej_id` duplicado = error visible | `arbol.test.ts` (10), `v2-estructura.spec` (5) |
| T3 coloreo + leyenda | Color Uint8 por vértice; leyenda con color+texto+rango con unidad+conteo+«sin dato»; tokens `--cat-1..8`; contraste ≥ 3:1 vs lienzo y superficies en ambos temas. Negativos: atributo inexistente = todo «sin dato»; apagar = mismos píxeles y mismos contadores | `coloreo.test.ts` (16), `contraste.test.ts` ampliado, `v2-color.spec` (6) |
| T4 caja de sección | `clippingPlanes`; entrada numérica E/N/EL en m; ajustar a selección; restablecer; picking/snap/medición filtrados (D7). Negativos: mín>máx rechazado con 0 planos; con el corte apagado picking 6/6 y medición ±0,05 mm | `caja.test.ts` (16), `v2-corte.spec` (6) |
| T5 medición múltiple | M1..Mn, rótulos en el lienzo, borrado, copia en formato técnico; `medir()` sin cambios; token `--escena-medicion` | `multiple.test.ts` (7), `v2-medicion.spec` (5) |
| T6 comparación C1 | Botón «Comparar A/B», encabezado con tolerancia y fuente, símbolos + − Δ ↔ =, conteos 1/1/3/1/21, tabla enlazada, «qué NO demuestra». Negativos: sin `que_no_demuestra`, tolerancia sin `fuente` o categoría desconocida se rechazan enteros | `c1.test.ts` (24, cruzado con ajv y el esquema), `v2-comparar.spec` (10), `test_c1_visor_fx.py` (5) |
| T7 vistas del usuario | Cámara en E/N/EL (m) sin redondear (vuelve dentro de ±1 mm), miniatura 160×90 PNG. Negativos: corrupto = lista vacía + aviso sin borrar; cuota = mensaje y se conservan las previas | `vistas-usuario.test.ts` (17), `v2-vistas.spec` (7) |
| T8 línea de versiones | Fecha del reloj de diseño + procedencia o «sin dato»; v3/v4 «copia FIXTURE»; `aria-current`. Negativos: sin reloj o valor no ISO = «sin dato» | `versiones.test.ts` (10), `v2-versiones.spec` (4) |
| T9 presentación | T entra, Esc sale, la insignia de georreferencia siempre visible; teclas de boceto/medir/paneles inactivas | `v2-presentacion.spec` (7) |
| T11 a11y + D6 + contrato | axe con cada pestaña abierta, claro y oscuro, funciones activas (coloreo, corte, comparación activa y rechazada, presentación): 0 violaciones. D6: ver abajo. Sección «Funciones v2, ajenas al README original» en `docs/visor/CONTRATO_FUNCIONAL.md` (máximo `VERIFICADA_AUTO`) | `v2-a11y-rendimiento.spec` (9 incl. controles negativos) |

## Indicadores D6 (deterministas, WebGL por software: sin umbral de fps)
- `renderer.info` tras los ciclos de coloreo, comparación y corte: igual a la base (5/1582/5/1) [H].
- Cambio de pestaña de panel, 60 cambios: p95 ≈ 35 ms (límite 300 ms) [H].
- Heap tras 20 ciclos (medido con CDP tras GC y calentamiento): coloreo+corte +1,8 %; comparación +0,4 % (límite 5 %) [H]. Control negativo: una fuga sintética se detecta.

## Decisiones tomadas por mí (para revisión)
- **Técnica de coloreo**: atributo `color` Uint8 normalizado por vértice sobre la malla fusionada de cada capa. `fusion.ts` no entrega rangos de vértices, pero cada pieza usa vértices propios, así que se recorren los índices de su rango de triángulos: sin sobremallas ni geometrías nuevas. Al apagar se restauran el color de capa y `vertexColors`; el atributo `color` queda sin uso para reutilizar su buffer (three no libera el de un atributo borrado de una geometría viva).
- **Tolerancia C1 FIXTURE: `c1_tol_pos_mm` = 10,0 mm**, `fuente: "FIXTURE"`, en `scripts/datos_fx/c1_tolerancia_fx.json` (no es constante de código). **Es un valor sintético que el usuario debe validar**; la interfaz lo dice junto al encabezado. El generador de datos locales emite `comparacion-v1-v2.json` llamando a `jej_kernel` (D2; cambia `scripts/`, no `contracts/`).
- Las clases numéricas reutilizan los tokens `--cat-1..5`; cortes por cuantiles de los datos visibles (D5), 5 clases [S].
- La línea de versiones está en la pestaña Vistas; la caja de sección en la pestaña Capas.
- Todos los literales de color de overlays (`0xff8a00`, etc.) pasaron a tokens (`--escena-*`); `tokens.css` es el único archivo con literales de color, salvo los heredados `nav/viewcube.ts` y las luces de `scene/escena.ts` (blanco/gris de iluminación), documentados en la prueba de contraste.

## Desviaciones
- Se modificó un test existente: `e2e/nav.spec.ts` (una línea: abrir la pestaña «Vistas» antes del bucle de vistas guardadas, porque ahora están en una pestaña).
- Dos hallazgos de axe corregidos durante T11: el árbol tenía `aria-label` distinto del texto visible (se quitó) y la presentación dejaba la página sin `h1` (se conserva solo para lectores).
- En presentación la cabecera sale de la vista pero su `h1` sigue en el DOM (recortado).
- `web-viewer/src/models/glb.ts` usa `--cat-sin-dato` si una capa no declara color (antes `#888888`).
- `datos_locales/` del worktree resuelve a la carpeta del repositorio principal (gitignored): `gen-visor-fx` escribe ahí; no hay cambios versionados fuera del worktree.

## Límites
- Ninguna función v2 tiene original contra el que compararse; no se afirma paridad con productos comerciales.
- Residuo de memoria: la comparación C1 retiene ~4,6 KB por conmutación tras estabilizarse (medido; causa no identificada, NV). Dentro del criterio D6 en 20 conmutaciones (+0,4 %), pero conviene revisar si el uso real encadena cientos.
- Las vistas del usuario viven en `localStorage` del navegador (por navegador, no por usuario, sin sincronización).
- No se probó con lectores de pantalla; axe no sustituye la revisión manual. Falta revisión visual de diseño por Opus (CLAUDE.md §0): las capturas se revisaron solo por el implementador.
- La tolerancia C1 de 10 mm es FIXTURE sin validar. Sin incidencias ni BCF (D4). Capa hidráulica placeholder (T10) no implementada por decisión.
