Ficha de Opus 5.5 del 2026-12-14, revisión visual T8 de G-V1; ejecutada por Sonnet en T9.
Texto verbatim del último mensaje del planificador (sin la línea de ID de modelo).

# Ficha de correcciones T9 (G-V1, piloto «Detalle del levantamiento»). Opus 5.5, 2026-12-14, rama `encargo-13-gestion-visual` @ bcced3a

## 1. Objetivo y fuera de alcance
Corregir lo que muestran las 18 capturas y la lectura del código. Fuera de alcance: `tokens.css` (el original), el visor, `contracts/`, `reglas.py`, `geo-core` y `formato.py` en lo numérico (los formatos no cambian).

## 2. Hallazgos
**Lo que se ve en las capturas [H, visual]:**
- **V1.** A 1280 px las fichas de estado del cajetín se cortan a mitad de palabra: «Adv/erte/ncia», «FIXT/URE», «VIN/CUL/ADO» (`1280x800-light-resumen.png`). A 360 px también se corta la tabla Resumen: «Cor/recto», «Informaci/ón».
- **V2.** A 360 px y al 200 % la columna ID se lee letra por letra («F/X/-/P/1») y «Aju/ste» se corta (`360x800-dark-control.png`, `1280x800-200pct-control.png`). La palabra del estado queda ilegible, y eso incumple la regla «ícono y palabra».
- **V3.** A 1280 px el cajetín tiene 6 columnas: la segunda fila queda con 4 celdas y un hueco a la derecha. El wireframe de la ficha pedía 5×2.
- **V4.** El aside «Ficha técnica» repite Tipo y Marco vigente, y además usa «Registrado» con otro significado: en el cajetín es la fecha de la declaración y en el aside es `creado_en`. Ocupa 20rem que le faltan a la tabla de control.
- **V5.** El bloque «Qué no demuestra» (4 líneas grises) no tiene un rótulo visible, porque su h2 es `solo-lectores`.
- **V6.** En Control, el conteo «4 de 4» queda flotando al centro del encabezado. Hay tres errores de texto: «(1 puntos)», «fuente: FIXTURE: dato…» con dos puntos dobles y «Resultado: sin dato» en los puntos de Ajuste (no les falta un dato: la comparación no se les aplica). «Dentro de la tolerancia» aparece sin ícono ni palabra.
- **V7.** En las filas de tabla sin ficha de estado medí unos 21 px de paso (517→538 en la captura de control a 1280). La ficha pide 24 px en modo compacto.
- **V8.** En `forced-colors` todas las pestañas aparecen subrayadas. La activa se distingue solo por la negrita.
- **V9.** En `forced-colors`, «Abrir en el visor» se ve con texto y borde de tono rojizo, no gris (NV si es GrayText calculado).
- **V10.** A 360 px las pestañas ocupan unos 120 px en vertical.
- **V11.** En Georreferencia aparece el enum crudo «ASISTENTE_WEB» y «VINC-2-V3» no va en monoespaciada.

**Lo que está bien en las capturas [H, visual]:**
- La franja achurada de 6 px se ve a escala real en los dos temas.
- La franja nunca queda bajo el texto y se usa solo en Georreferencia, Procedencia y la ficha de Advertencia.
- Las E/N/EL van sin miles («1099,128», «−1899,126»).
- Los mm van con 1 decimal.
- La jerarquía cabecera, título, cajetín, pestañas y tabla es correcta, y la densidad es técnica, no plana.

**Lo que infiero del código:**
- [H] V1 y V2 tienen una sola causa: `body { overflow-wrap: anywhere }` (`gestion.css:71`), sumado a que `.estado` es un flex en línea sin `white-space` dentro de celdas de 12rem.
- [H] La causa de V7 es que `min-block-size` en `th/td` (`gestion.css:514`) no se aplica a las celdas de tabla.
- [E] V8: en `forced-colors`, Chrome fuerza los bordes `transparent` (`gestion.css:439`) a un color del sistema.
- [H] `gestion.css` no tiene literales de color: revisé el archivo entero y solo hay `var(--…)` y colores del sistema.
- [H] El cajetín tiene siempre 10 celdas (`presentacion.py:115-146`).

## 3. Puntos abiertos: decisión y razón
1. **«Procedencia» y los textos de Georreferencia.**
   - **Mantener «Procedencia».** Es el término del glosario («FIXTURE o sin marca FIXTURE», y en «No usar» figura «Origen del dato», `docs/ux/GLOSARIO_UI.md:124`).
   - Para `EPSG_VALIDADO`, **mantener «Georreferencia validada»** (`GLOSARIO_UI.md:105`, kernel/G1). Mi ficha G-V1 decía «EPSG validado» (`FICHA_GESTION_VISUAL.md:87`); el error es de la ficha y se enmienda en T9-9.
   - Para los otros 5 estados se mantiene la frase del kernel «Georreferencia NO validada» (`GLOSARIO_UI.md:99`). El enum se muestra como detalle en monoespaciada.
2. **Ruta.** Se confirma `/proyectos/<codigo>/topografia/<id>/` y no hay que cambiar nada.
   - Está así en `server/config/urls.py:19` y `server/topografia/urls.py:8` (`name="levantamiento"`).
   - La ficha de navegación v2 no la leí (NV). Me apoyo en lo que me transmitieron: D-RUTA es igual.
   - Las migas siguen sin enlace mientras no exista la página del proyecto (ADR 0027 §7).
3. **1 decimal en mm: se mantiene.**
   - Es un criterio de presentación [S] (ADR 0035, Consecuencias). Los residuos son valores calculados, la copia es exacta y −0,04 se muestra como «0,0» sin signo, que es el caso de T2.
   - Las coordenadas en m con 3 decimales dan resolución de 1 mm; 0,1 mm en residuos no promete exactitud absoluta, y el texto «qué no demuestra» ya lo acota.
   - No se cambia sin una fuente que diga otra cosa.
4. **Borde doble en `forced-colors`.**
   - En la captura, la celda Georreferencia (x≈640) y la ficha de la tabla (x≈182) muestran un trazo grueso doble, distinto de los filetes de 1 px. A escala 1× la separación de 2 px apenas se distingue.
   - **Lo acepto como recurso**, pero la medición tiene que ser por imagen (T9-8).

## 4. Tareas T9 (un commit por tarea; PowerShell)

| # | P | Archivo / selector | Cambio exacto | Criterio medible | Comando |
|---|---|---|---|---|---|
| 1 | P0 | `gestion.css` `body` | Quitar `overflow-wrap:anywhere` de `body`. Dejarlo solo en `.mono` (ya lo tiene) y en `.prosa`. Agregar `th,td{overflow-wrap:normal}` | A 360 y 1280: `th.col-id` sin cortes dentro de palabra (`getClientRects` del nodo de texto = 1 línea para «FX-P1») | E2E (C) |
| 2 | P0 | `gestion.css` `.estado` | `display:inline-flex; flex-wrap:wrap; column-gap:var(--esp-2)`; `.estado>.ico,.estado .palabra,.estado .detalle{white-space:nowrap}`; `.texto` corta solo entre palabras | Cada `.estado .palabra` tiene `getClientRects().length===1` en las 8 capturas de las dos anchuras. Control negativo: volver a poner `anywhere` en `.estado` hace fallar | E2E (C) |
| 3 | P0 | `gestion.css` `.cajetin` + `@media` | ≥60rem: `repeat(5,minmax(0,1fr))`; <60rem: `repeat(2,minmax(0,1fr))`. Sacar `auto-fit`. A ≤40rem, las celdas con estado (clase nueva `celda--estado` en `_cajetin.html`) usan `grid-column:1/-1` | A 1280: 2 filas × 5, sin hueco (borde derecho de la celda 10 = borde derecho del cajetín ±1 px). A 360: Georreferencia y Procedencia a todo el ancho | E2E (C) |
| 4 | P1 | `levantamiento.html` aside `.ficha`; `gestion.css` `.cuerpo` | Eliminar el aside. Debajo del h1, línea `.meta` (`--fs-12`, `--text-muted`): «Subido por {persona} · {fecha}». `.cuerpo` a una sola columna. En el cajetín, la etiqueta «Registrado» pasa a «Declarado el» y se agrega al glosario | 0 etiquetas duplicadas entre cajetín y página. La tabla de control mide ≥1240 px a 1280 | `pixi run python -m pytest server/tests/django/test_vista_levantamiento.py -q` |
| 5 | P1 | `levantamiento.html` sección `h-qnd` | h2 visible «Qué no demuestra» como rótulo (`--fs-12`, `--text-muted`, igual que el `dt` del cajetín) | El texto «Qué no demuestra» es visible (no `solo-lectores`) | ídem |
| 6 | P1 | `gestion.css` `th,td` | `block-size:var(--h-fila)` (en tablas funciona como mínimo) | Paso de fila sin ficha de estado = `--h-fila` ±1 px en compacta; en cómoda, 32 px | E2E (C) |
| 7 | P1 | `presentacion.py:151` + `_control.html:28` | Ajuste → «No aplica» (agregarlo al glosario si no está). Comprobación → `{% estado "correcto"/"error" texto="Dentro/Fuera de la tolerancia" %}` | 0 «sin dato» en la columna Resultado de las filas de Ajuste. Con la tolerancia superada (fixture de prueba), aparece la ficha Error | pytest vista |
| 8 | P1 | `gestion.css` `@media (forced-colors)` | `.secciones a{border-block-end-color:Canvas}` y la activa `Highlight` | En la captura forced, solo la pestaña activa tiene subrayado. Borde doble: en una fila de píxeles a través de `.no-verificado` aparece el patrón oscuro-claro-oscuro (2/2/2 px ±1). Control negativo: con `solid` falla | E2E (C) |
| 9 | P1 | `presentacion.py:25`; `FICHA_GESTION_VISUAL.md:87` | Mantener «Georreferencia validada». La ficha se enmienda con una nota fechada que diga «EPSG validado → Georreferencia validada (glosario)»; el texto original queda intacto | Test: `ETIQUETA_GEORREF["EPSG_VALIDADO"]` = término de `GLOSARIO_UI.md` | pytest parciales |
| 10 | P2 | `_control.html:34-36` | RMS, comprobación y tolerancias pasan a `dl.lista-datos` (Magnitud · valor mm · fuente). Plural correcto («1 punto»). Sin «fuente: FIXTURE:» con dos puntos dobles: la fuente va en su propia columna | 0 coincidencias de `\(1 puntos\)` y de `fuente: [^)]*: ` en el HTML | pytest vista |
| 11 | P2 | `_control.html` header; `gestion.css` `.seccion>header` | Envolver conteo y Copiar en `.herramientas` alineado al final | El conteo queda a ≤`--esp-3` del botón | E2E (C) |
| 12 | P2 | `gestion.css` `@media (max-width:40rem) .secciones ul` | Quitar `flex-direction:column`: fila con `flex-wrap` y `padding-inline:var(--esp-3)` | Las pestañas ocupan ≤2 filas a 360 | E2E (C) |
| 13 | P2 | `_georreferencia.html`; `presentacion.py` | Canal → «asistente web», con el enum en `.mono .muted`. `VINC-…` y `U-nnnn` en `.mono` y sin corte (`white-space:nowrap`) | 0 enums en mayúsculas fuera de `.mono` | pytest vista |
| 14 | P2 | `.boton[aria-disabled]` en forced | Verificar que el color calculado es `GrayText`. Si no, ajustar el selector | `getComputedStyle().color` = GrayText del sistema | E2E (C) |

**(C)** = `cd web-viewer; npx playwright test -c playwright.gestion.config.ts` (se regenera la matriz de 18 capturas). Además, en cada tarea con CSS: `pixi run python -m pytest server/tests/ui/test_css_gestion.py -q` (0 literales de color, 0 `--fs` fuera de escala).

Fuera de prioridad: invertir la jerarquía de color de la ficha de estado (que la palabra lleve el color del nivel y el `.texto` vaya en `--text`). Se decide en la revisión T9, no ahora.

## 5. Coordenadas, unidades y precisión
Ningún efecto: no se toca `formato.py` ni el cálculo. Lo cubren el golden de la regla 8 (`test_topografia_servicios.py`) y `test_formato.py`.

## 6. Contratos
Ninguno. El glosario (`docs/ux`) no requiere aprobación de contratos.

## 7. Riesgos y controles negativos
- Si cambia el número de celdas del cajetín, se rompe la rejilla 5×2. Agregar un test: `len(celdas) % 5 == 0`, o con un número distinto usar relleno.
- Que `nowrap` provoque scroll horizontal de página. Control: `scrollWidth ≤ innerWidth` sigue en T7.

## 8 y 9. Verificación y cierre
`/verificar-cambios`, subagente `reviewer`, y después vuelvo a revisar las capturas (Opus) antes de T10.

## Qué NO afirmar
- Que la página «cumple WCAG» o que «funciona en alto contraste real»: solo hay emulación de Chrome.
- Que el borde doble se distingue a 1× en cualquier pantalla: solo lo que dé la medición de T9-8.
- «Sin regresiones», ni que los 21 px de fila son exactos: los medí a ojo sobre la captura.
- El contenido de la ficha de navegación v2: no la leí; D-RUTA lo tomo de lo que me informaron.
- Que 1 decimal en mm sea un criterio de ingeniería: es de presentación [S].
- Que las capturas usen datos reales: son FIXTURE.

Archivos revisados:
- `D:\I+D\APP-INTERNA-gestion\server\core\static\ui\gestion.css`
- `D:\I+D\APP-INTERNA-gestion\server\core\templates\core\_cajetin.html`
- `D:\I+D\APP-INTERNA-gestion\server\core\templates\core\_estado.html`
- `D:\I+D\APP-INTERNA-gestion\server\topografia\templates\topografia\levantamiento.html`
- `D:\I+D\APP-INTERNA-gestion\server\topografia\templates\topografia\_control.html`
- `D:\I+D\APP-INTERNA-gestion\server\topografia\presentacion.py`
- `D:\I+D\APP-INTERNA-gestion\docs\ux\GLOSARIO_UI.md`
- `D:\I+D\APP-INTERNA-gestion\docs\ux\FICHA_GESTION_VISUAL.md`
- Capturas en `D:\I+D\APP-INTERNA-gestion\web-viewer\capturas\gestion\`
