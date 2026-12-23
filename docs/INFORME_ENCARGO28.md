# Informe — Encargo 28: sistema visual D (corte 1)

Modelo ejecutor: `claude-sonnet-5-6`. Planificación, correcciones y revisión de capturas: Opus. Rama local `encargo-28-local`; **sin push, PR ni fusión a `main`**. Ficha: `docs/ux/FICHA_E28_CONSOLIDADA.md`.

**Estado:** implementado en rama local con la variante A «chasis tinta» (elegida por el usuario el 2026-12-23), pendiente de su aprobación de las capturas finales. E27 ya está en `main` (PR 37, `949e07e`).

## Aprobaciones
U1 a U7 constan en las fichas de origen. K1 a K5 y la precisión del ADR 0040 están aprobadas según el coordinador; esta sesión no las recibió directamente del usuario.

## Qué se hizo
| Tarea | Commit | Resumen |
|---|---|---|
| Integración | `44c6898`, `728df1c` | E27 y `origin/main` en la rama local |
| T1 | `9e9fffb` | Ficha consolidada |
| T2 | `cad288f`, `c6b36df` | IBM Plex, licencias e íconos LD; «sin dato» en fecha ausente |
| T3 | `1b51945` | Tokens de la paleta D2, marca en 600 |
| T4 | `3ddb2ce` | Cabecera tinta, migas, menú de usuario y paneles |
| S1 a S3 | `3bddbdb`, `b7c8fff`, `abfb62c` | Catálogo de módulos, barra lateral, plegado, panel móvil y teclado |
| P1, P2 | `8b610c4`, `c5515c4` | Pendientes de E27 y ruta local en el LEEME de marca |
| T5 | `a04877a` | Línea de marco en el detalle del levantamiento |
| T6 | `d2f2425` | E2E del sistema visual y capturas |
| Correcciones | `c697e8f` | UX-8 con la cabecera D2, V1 a V6 y capturas |
| F1 | `e0b3e4e` | `scroll-padding` de la línea de marco y pruebas |
| Integración | `5e6a151` | `origin/main` con el PR 37 (`949e07e`); no cambió el árbol |
| Antes del push, T1 | `3032920` | La barra muestra al menos una fila en cada grupo de georreferencia |
| Antes del push, T2 | `f22bae5` | Redacción de tres documentos de `docs/ux` |

## Verificación
Sobre `5e6a151` (2026-12-23, local, Windows 11):

| Comando | Resultado | Pruebas | Observación |
|---|---|---|---|
| `pixi run sync-estaticos` | verde | — | |
| `pixi run lint` | verde | — | |
| `pixi run test` | verde | 1707 pytest pasan, 11 omitidas, 2 deseleccionadas; 802 Vitest (36 archivos) | |
| `pixi run e2e-gestion` | verde | 117 de 117 | incluye las 10 de F1 |
| `pixi run e2e-visor` | verde | 460 de 460 | 19,7 min |
| `pixi run e2e` | verde | 2 pasan, 7 omitidas | |
| `pixi run build-visor` | verde | — | árbol sin fixtures cambiados |

- Línea base al partir (`728df1c`, T0): `e2e-gestion` 67 y `e2e-visor` 459. No hay bajas de conteo. `pixi run bench` no se corrió (no se tocó el kernel).
- El equipo estaba compartido con otras sesiones que corrían `pytest`; no se repitió ninguna prueba por tiempo ni se subió ningún límite.

### Verificación tras T1 y T2
Sobre `f22bae5`:

| Comando | Resultado | Pruebas |
|---|---|---|
| `pixi run sync-estaticos`, `lint` | verde | — |
| `pixi run test` | verde | 1713 pytest pasan, 11 omitidas, 2 deseleccionadas; 802 Vitest |
| `pixi run e2e-gestion` | verde | 117 de 117 |
| `e2e-visor`, `e2e`, `build-visor` | no repetidos | T1 y T2 no tocan el visor ni el worker; valen los de `5e6a151` |

- **Control por mutación de T1:** con la selección anterior repuesta fallan 3 de 26 pruebas de `test_barra_lateral.py` (P1, P3 con el actual en «NO validada» y P4); con la corrección pasan las 26. P3 con el actual en «Validada» no la distingue, porque la selección anterior ya incluía al actual. Código restaurado antes del commit.
- Los SHA citados son de la rama local y no existen en el remoto.

## Archivos tocados (frente a `origin/main`, 61)
`server/core` (9: plantillas, `gestion.css`, `gestion.js`, `modulos.py`, `estados.py`), `server/topografia` (4), `server/tests` (8), `web-viewer/src/ui` (3), `web-viewer/e2e` (9), `web-viewer/e2e-gestion` (5), `web-viewer/test` (3), `web-viewer` (`package.json`, `package-lock.json`, `public/licencias`), `scripts/sync_estaticos.py`, `LICENSE-NOTICES` y `docs/`. La lista exacta sale de `git diff --name-only origin/main...HEAD`.

## Variante A «chasis tinta» (ADR 0046, enmienda 2026-12-23)
El usuario la eligió en el chat (lo transmite el coordinador; esta sesión no lo recibió directamente). Valores y correcciones de Opus. Solo gestión; el visor sigue en D2. Commit: `7203307`.

- Tokens `--gestion-*` en `tokens.css`; `gestion.css` sin literales y con `color` declarado en `.pie-marco`.
- Cierre (Opus): el cajetín vuelve a dos bordes con el contorno dibujado encima; anillo del activo en azul medio (3,42 contra el chasis y 3,43 contra el panel activo en claro [E]; la prueba exige ≥ 3 por ambos lados); en `forced-colors` los íconos de barra y línea toman `CanvasText`; la lista de Georreferencia queda unida a su franja.
- **Prueba trasladada (autorizada por Opus):** «categorías y comparación ≥ 3:1» pasó de `e2e-gestion/sistema-d.spec.ts` a `e2e/ux.spec.ts`, porque esos colores solo se usan en el visor. Mismos 14 tokens y mismo mínimo, sobre `--bg`, `--surface` y `--surface-2` del visor. Se agregó en `test_css_gestion.py` un resguardo para que gestión no los use.
- **Pruebas existentes cambiadas fuera de la ficha E28:** `test_contraste_de_la_barra_sobre_surface_3` pasa a `test_contraste_de_la_barra_sobre_su_chasis` (valores del bloque A). `correcciones-t9.spec.ts` T9-3 360 y `levantamiento.spec.ts` (Tab) fallaron con el primer bloque A y **no se cambió su criterio**: se corrigió el CSS; T9-3 suma un control negativo.
- Foco y hover (elemento activo, otro enlace de la barra y enlace de la línea de marco): texto mínimo 5,77 y anillo 7,26 en la primera medición, antes del anillo azul medio.
- Incompletos de `color-contrast`: todos por el degradado de la franja achurada; contra el fondo sólido el mínimo es 7,68 en claro y 8,82 en oscuro.
- Fila alterna: la paleta D2 cumple el mínimo de ΔL* 4 (4,7 y 4,3). Opus corrigió su texto; el umbral no se movió.
- Las tablas de contraste de más abajo que mencionan superficies oscuras o `--border-panel` corresponden a D2 y siguen valiendo para el visor.

## Verificación de la variante A
Sobre el árbol de `7203307` (2026-12-23, local, Windows 11):

| Comando | Resultado | Pruebas |
|---|---|---|
| `pixi run lint` | verde | — |
| `pixi run test` | verde | 1715 pytest pasan, 11 omitidas, 2 deseleccionadas; 809 Vitest |
| `pixi run e2e-gestion` | verde | 132 de 132 |
| `pixi run e2e-visor` | verde | 461 de 461 (20,3 min) |
| `pixi run e2e` | verde | 2 pasan, 7 omitidas |
| `pixi run build-visor` | verde | árbol sin fixtures cambiados |

Antes de las correcciones de cierre hubo una corrida de `e2e-gestion` con 125 de 128 (las tres fallas descritas arriba).

## F1 y descuento acotado de axe
- A 1024×800, en Resumen y sin desplazar, la línea de marco fija quedaba sobre el enlace «Ir a Derivados» y axe marcaba `target-size`. Al final del desplazamiento y a alto completo no había hallazgo.
- El margen de desplazamiento pasó de `--h-marco + --esp-3` a `--h-marco + 2rem` (cubre la línea en dos filas y el anillo de foco). El valor bajo 40rem no cambia. No cambia el aspecto.
- Las capturas 1024×800 usan `violacionesEnReposo()`: descuenta **solo** `target-size` de un objetivo que en ese momento cruza la línea fija. Al final del desplazamiento axe se exige sin descuento. Las demás pruebas usan `violaciones()` estricta.
- Pruebas nuevas: foco con Tab y Shift+Tab en 360×640, 700×640, 1024×800 y 1280×640 (Resumen y Control), y dos negativos (sin margen la línea tapa un foco; un objetivo chico fuera de la línea no se descuenta).

## Contrastes medidos
| Par | Medida |
|---|---|
| Texto en claro (mínimo) | 5,23 |
| `--text-muted` sobre panel / `--surface-3` | 10,58 / 7,47 |
| `--border-panel` sobre panel / `--bg` | 3,11 / 2,61 (C2: tablas y cajetín conservan `--border-strong`) |
| Categorías sobre superficies oscuras (mínimo) | 3,05 (`cat-3` sobre `--surface-2`) |
| `cat-1..8` / `cmp-*` sobre panel oscuro | 3,41 a 3,76 / 3,54 a 3,67 |
| `--focus-halo` oscuro sobre `--surface`, `-2`, `-3` | 1,07 / 1,19 / 1,39 (solo separa; el anillo `--focus` da 9,04 contra el halo) |
| Texto de ejemplo del campo «Comando» del visor, oscuro | 3,49 (color del navegador, medido con el campo **deshabilitado**, exento de 1.4.3) |

No se cambiaron por estas dos últimas mediciones. No se afirma cumplimiento WCAG global ni ausencia de regresiones.

## Desviaciones e interpretaciones
- La rama `encargo-28-sistema-visual-d` ya existía con documentos; se usó como indica §3, con la rama local `encargo-28-local`.
- El archivo OFL contiene las licencias de ambos paquetes IBM Plex.
- **Tres escenarios de prueba del visor cambiaron en T2** (`barra-nivel.spec.ts:292`, `mensajes.spec.ts:175` y `:190`): con Plex, más angosta, a 640×400 la degradación ya no llegaba al paso esperado. Ahora esas pruebas buscan el ancho (`angostarHasta`) con el mismo criterio. Además, `mensajes.spec.ts` agrega una prueba a 640 con raíz 24 que exige que las pestañas ocultas sean un prefijo, con su negativo. Corrección de Opus.
- UX-8 (`ux.spec.ts`) cambia sus dos colores de cabecera a D2 y fija el tema tras recargar; no estaba en §6, aprobado por Opus y agregado allí.
- En el glosario, el término «no usar» de «Proyecto» es «Faena» (no «Obra», que chocaba con «local de obra»). Aceptado por Opus. Se agregaron el mapa de nombres de rol, 9 íconos Tabler y términos.
- El glosario prohíbe «Inicio», que el corte 2 necesitará: se resuelve en ese corte.
- Barra: Personas queda sin ruta; `visor.ver` no existe en la matriz; Dirección global sin membresía solo tiene Inicio; el conteo de grupo incluye el levantamiento actual archivado; tope de seis filas. «Administración» no está en el catálogo.
- Capturas de página completa agrandando la ventana; las del visor salen de un spec temporal no versionado.

## Pendientes para revisión visual (Opus y usuario)
1. Cabecera tinta y logo, en ambos temas.
2. Barra desplegada y panel a 360 px.
3. Línea de marco en Resumen y Control (a 360 usa 3 o 4 líneas).
4. Variante A: barra, franja, cabecera de tabla, cajetín, Georreferencia, elemento activo con foco y `forced-colors`.
5. Cajetín en dos columnas entre 960 y 1168 px (C4).
6. Franja de sección (V5), visor recoloreado y categorías sobre panel oscuro.
7. `--focus-halo` oscuro y `forced-colors` (aspecto NV).
8. Barra plegada de 72 px: solo probada con secciones inyectadas; se revisa en el corte 2.

## Para el corte 3 y encargos siguientes
- A 1024×800, la columna «Resultado» de Control queda cortada y obliga a desplazar la tabla (el resultado global sí se ve en la tarjeta superior). Mostrarlo al usuario.
- A 360 px, «Siguiente paso» queda cortado en Resumen.
- Medir el texto de ejemplo de «Comando» con el campo **habilitado**; si da lo mismo, no cumple 4,5 (parece heredado, [E]). Próximo encargo del visor.
- A 360 px la cabecera del visor queda cortada (fuera de E28).
- A 1024 px la tabla de Control corta «Correcto» y a 360 px «Siguiente paso»; se desplazan sin indicarlo (anterior a A).
- Sin JS, botones ocultos como «Copiar» y los de tema podrían mostrarse por el `display` del botón (preexistente, NV).
- El repositorio público conserva rutas de unidad local anteriores a este encargo en `CLAUDE.md`, `.claude/agents/reviewer.md` y varios documentos (informes, ADR 0017 y 0034, `PROCEDENCIA.md`, `docs/topo/*`, `docs/ux/*`). Limpiarlas es un encargo aparte.

## Efecto sobre coordenadas, unidades y precisión
- [x] No toca coordenadas, unidades ni precisión. Sin migraciones. La línea de marco solo **muestra** datos ya guardados (en Control de un vinculado, los del marco destino).
- `git diff --stat origin/main -- contracts server/jej_kernel web-viewer/src/geo-core`: vacío.

## Límites
- Verificación local en un equipo compartido con otras sesiones; no es una medida de CI.

Revisión del subagente `reviewer` (`claude-sonnet-5-6`, solo lectura): apto con observaciones, sin bloqueantes ni fugas de datos a roles sin permiso. Las observaciones de este informe y de `ESTADO.md` se aplicaron; las demás quedan abiertas abajo.

## Observaciones abiertas de la revisión
- **Resuelta (T1):** el grupo de georreferencia que quedaba sin filas.
- **Resuelta en los archivos vigentes (T2):** redacción previa a la publicación. El historial de la rama local y lo ya publicado en `main` no cambian con esto; cómo subir (rama nueva de un solo commit) lo decide el usuario.
- El negativo «alterar un solo bloque oscuro» de `contraste.test.ts` no pasa por un detector; la igualdad real la cubre otra prueba.
- El ancho uniforme de cifras se mide en Sans 400 y 600, no en 500 (la ficha pide cada peso).
- Las capturas simuladas no tienen aserciones (no son evidencia) y la prueba de categorías no tiene negativo.

## Reversión
`git revert` de F1, correcciones y T6 a T2, y luego `pixi run sync-estaticos`. Ese rango incluye P1 y P2: revertir P2 repone la ruta local en el LEEME de marca.
