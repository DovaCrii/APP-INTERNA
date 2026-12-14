# Informe del encargo 13 — G-V1, capa visual de gestión y pantalla piloto «Detalle del levantamiento»

Modelo ejecutor: `claude-sonnet-5-5` (Sonnet 5.5). Diseño y revisiones visuales: Opus 5.5 (`claude-opus-5-5`), fichas en `docs/ux/FICHA_GESTION_VISUAL.md`, `FICHA_GESTION_VISUAL_T9_CORRECCIONES.md` y `FICHA_GESTION_VISUAL_T10_REVISION.md`. Rama local `encargo-13-gestion-visual` (worktree `D:\I+D\APP-INTERNA-gestion`), sin push ni PR. ADR 0035 (PROPUESTO): `docs/adr/0035-capa-visual-gestion.md`. Pantalla piloto de solo lectura sobre datos FIXTURE sembrados por `sembrar_topo_fx`.

## Resumen

Capa visual Django para las pantallas de gestión (tokens del visor, fuentes latinas y sprite Tabler compartidos; `base.html` + `gestion.css` sin literales de color; parciales de estado, cajetín, vacío y error; glosario) y primera pantalla: detalle del levantamiento (pestañas Resumen, Georreferencia, Control, Derivados). Dos revisiones visuales de Opus (T8 → T9, 14 correcciones; segunda revisión → T10, 4 tareas P2). La segunda revisión concluyó «sin P0/P1»; el cierre de este informe es el de T10.

## Tareas y commits

| Tarea | Commit | Contenido |
|---|---|---|
| Ficha G-V1 (texto de Opus) | `b8b041b` | decisiones G1..G7 |
| T0 | `d22929a` | ADR 0035 (propuesto) |
| T1 | `cc5c99c` | estáticos compartidos por `scripts/sync_estaticos.py` |
| T2 | `b9cd4fb` | formato es-CL en Python (m=3, mm=1, copia técnica exacta) |
| T3 | `81e10db` | `base.html` y `gestion.css` (foco, forced-colors, movimiento reducido) |
| T4 | `248a4a1` | parciales de estado, cajetín, vacío y error; glosario |
| T5 | `af9089e` | comando `sembrar_topo_fx` (solo por servicios) |
| T6 | `cdd4e8f` | vista piloto de solo lectura |
| D-NUM | `ef8ac56`, `87a3e18` | E/N/EL sin separador de miles |
| T7 | `bcced3a` | E2E de gestión (Playwright), servidor FIXTURE `dev-fx` y login de prueba protegido |
| T8 | (revisión de Opus, sin commit) | 14 hallazgos V1–V11 y siguientes |
| T9-0 a T9-14 | `2810323` … `253a8a6` | ficha de correcciones y sus 14 tareas (sin corte dentro de palabra, estado inline-flex, cajetín 5×2, sin aside, filas de 24/32 px, Ajuste «No aplica», forced-colors, magnitudes en `dl`, pestañas en 2 filas, GrayText) |
| T10-0 | `e817c9f` | ficha de la segunda revisión guardada |
| T10-1 | `c63c729` | `td .mono, th .mono { overflow-wrap: normal; white-space: nowrap }` |
| T10-2 | `54cc5f5` | «Marco vigente» tras «Procedencia» en `celdas_cajetin` |
| T10-3 | `30ee463` | comentario/regex corregidos y caso `creado_por=None` → «sin dato» |
| T10-4 | `3116f3a` | E2E de GrayText contra sonda con control negativo sobre la hoja |
| T10-5 | `9909a9a` | ajustes menores del pase del `reviewer` |

## Conteos antes / después

Línea base de este cierre: HEAD `253a8a6` (fin de T9). La línea base de T0 de la rama no se registró (NV).

| Verificación | Antes (253a8a6) | Después |
|---|---|---|
| `pixi run lint` | verde | verde (exit 0) |
| `pixi run test-py` | 1230 pasan | **1232 pasan**, 8 omitidas, 2 deseleccionadas (e2e) |
| `pixi run test-visor` (Vitest) | 693 | **693** |
| E2E de gestión (Playwright, `playwright.gestion.config.ts`) | 52 | **56**; dos corridas seguidas en verde (37 s y 40 s) |
| Capturas `web-viewer/capturas/gestion/` | 18 | 18 regeneradas (no se versionan) |

Los 2 Python nuevos son `test_t10_2_control_negativo…` y `test_t10_3_sin_usuario_creador…`; los 4 E2E nuevos están en `web-viewer/e2e-gestion/correcciones-t10.spec.ts` (T10-1, T10-2 a 360 y a 1280, T10-4).

No se corrieron `bench`, `build-visor` ni `e2e-visor`: el encargo no toca `web-viewer/src` (el visor), `contracts/`, `reglas.py` ni `geo-core`.

## Criterios T10 y control negativo

| Tarea | Criterio medido | Control negativo |
|---|---|---|
| T10-1 | a 360, en las 4 pestañas, cada nodo de texto de `td .mono, th .mono` ocupa una línea (más de 8 nodos medidos); `scrollWidth ≤ innerWidth` en todas | inyectar `overflow-wrap: anywhere` con `white-space: normal` parte algún identificador del historial |
| T10-2 | 360: 6 filas y todas llegan al borde derecho; solo las celdas con estado van solas; 1280: 2 filas × 5 con el orden de etiquetas esperado; Python: 10 celdas, múltiplo de 5, orden de etiquetas | mover «Marco vigente» a la 3.ª posición en el DOM deja una celda sola sin estado |
| T10-3 | con `creado_por=None` la línea `.meta` dice «Subido por sin dato»; con usuario, «Subido por fx-coordinador» | quitar `if lev.creado_por else SIN_DATO` de `vistas.py:187` hace fallar la prueba (comprobado, archivo restaurado) |
| T10-4 | el color del botón deshabilitado en forced-colors iguala al de una sonda `GrayText` de la misma página | servir `gestion.css` sin `color: GrayText` (guardia `quitadas == 1`): el color deja de igualar a la sonda |

## Desviaciones y decisiones de interpretación

1. **T10-4 ya estaba hecho en su parte principal.** La ficha dice que el test compara con un RGB fijo, pero `correcciones-t9.spec.ts` (T9-14) ya comparaba con una sonda `<span style="color:GrayText">`. Se mantuvo y se agregó un test nuevo cuyo control negativo es el que pidió Opus (hoja servida sin `color: GrayText`, vía `page.route`); no se editó la hoja para probarlo.
2. **T10-1: medida por nodo de texto, no por `getClientRects()` del elemento.** Un `<span>` inline partido en líneas da varios rectángulos, pero los `.mono` flex o de bloque no; se usó el mismo método por nodo de texto de T9-1/T9-2. No chocó con `scrollWidth ≤ innerWidth`.
3. **T10-2: el criterio «borde derecho ±1 px» se midió sobre la última celda de cada fila**, y el control negativo se hace moviendo el DOM (no CSS). El control negativo de Python reordena la salida a mano (el reviewer lo marcó casi tautológico; la cobertura real la da el E2E).
4. **T10-5 no estaba en la ficha:** tres ajustes menores del pase del `reviewer` (constante `ETIQUETAS_CAJETIN` antes del test, aserción sin redundancia, `persona_partes` calculada una vez). Sin cambio de comportamiento.
5. **Sin cambios:** V13 (fila FX-C1 más alta a 360, aceptada por Opus), tono rojizo de GrayText en forced-colors (artefacto de la paleta emulada; NV el RGB real).

## Decisiones vigentes

- **G-V1:** G1=c con enmienda D-NUM (lectura con miles y decimales fijos salvo coordenadas E/N/EL); G2 m=3, mm=1 [S]; G3=a (rama desde `topo-ui` tras fusionar el PR 12); G4 detalle del levantamiento; G5 cajetín con franja achurada; G6 Blue Marble mantenida; G7 403 para Mandante y CLIENTE_OBSERVADOR.
- **D-NUM (2026-12-14, usuario):** E/N/EL sin separador de miles, coma decimal, 3 decimales en m, signo menos U+2212 en la lectura; la copia técnica conserva el valor exacto con punto.
- **T9:** se mantiene «Georreferencia validada» como etiqueta (T9-9, nota fechada en la ficha G-V1); GrayText en el botón deshabilitado sin cambio de CSS (T9-14).
- **T10:** (a) reordenar el DOM y no `grid-auto-flow: dense`, para que el orden visual y el de lectura coincidan; (b) el tono rojizo de GrayText no se corrige; (c) «Subido por: sin dato» no aparece en el seed (se registra con el usuario creador), la premisa era falsa y no se siembra nada; (d) sin P0 ni P1.

## Coordenadas, unidades y precisión

Sin efecto sobre marcos espaciales ni precisión. No se tocó `formato.py` (parte numérica), `contracts/`, `reglas.py`, `geo-core`, `tokens.css` original ni el visor. Valores de ingeniería: solo FIXTURE marcados (por ejemplo, la tolerancia `0.0` con fuente «FIXTURE: prueba» en una prueba).

## Revisión del `reviewer` (diff `bcced3a..HEAD`)

Veredicto: apto con observaciones, sin P0 ni P1; 6 hallazgos menores. Aplicados en T10-5: constante antes del test, aserción redundante, doble `persona_partes`. Sin aplicar: control negativo de Python de T10-2 casi tautológico (cubierto por el E2E), `_tramos_de_texto` sin recuperación ante etiquetas sin cerrar (hoy las plantillas cierran), `.rotulo` de «Qué no demuestra» en 12 px (decisión de diseño de T9-5, queda para Opus), fila «Ficha técnica» retirada en `GLOSARIO_UI.md` conservada por compatibilidad con el test del glosario. El `reviewer` no ejecutó pruebas; la parte ejecutada es la de la tabla de conteos.

## Límites y qué NO afirmar

- No se afirma cumplimiento de WCAG ni «funciona en alto contraste real»: solo se probó la emulación `forcedColors: active` de Chrome, axe (serious y critical), contraste por nodo y recorrido con Tab.
- No se afirma «sin regresiones»: el diff `bcced3a..HEAD` lo leyó solo el `reviewer`; Opus leyó el estado de los archivos, no el diff.
- El RGB real de GrayText y su tono en Windows con alto contraste real son NV.
- Medidas de Opus «a ojo» (paso de fila 24 px, tabla 1248 px) no se re-midieron en esta etapa salvo las que ya cubren las pruebas T9 (24/32 px, ≥ 1240 px).
- No se probó lector de pantalla, Firefox ni Safari; solo Chrome instalado.
- Las capturas y los datos son FIXTURE; ningún dato de cliente ni del piloto.
- La rama no se fusionó: orden previsto PR 13, topo y topo-ui, luego esta rama; los conflictos (p. ej. `knowledge/ESTADO.md`) se resuelven al fusionar.
