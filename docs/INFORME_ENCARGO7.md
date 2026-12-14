# Informe del encargo 7 — Visor v3 (look & feel de ingeniería)

Estado: CERRADO, pendiente de la revisión de diseño de Opus (rama local `encargo-10-visor-v3`, worktree `D:\I+D\APP-INTERNA-v3`, sin push ni PR). Modelo ejecutor: `claude-sonnet-5-5`.
Ficha: `docs/ux/FICHA_VISOR_V3.md`. La tabla pedida antes de T6 queda al final de la sección «Tabla T-v3 → T-t».

## Resumen
Modelo ejecutor: `claude-sonnet-5-5`. Todas las tareas de la ficha (T1 a T15 y T-t0 a T-t10) implementadas, un commit local por tarea (T12 y T13 comparten commit; T-t9 y T-t10 también). Sin push ni PR. No se tocaron `contracts/`, `server/`, `worker/`, `scripts/`, `reglas.py`, `geo-core`, ADR existentes, `CLAUDE.md` ni `.claude/settings.json` (solo cambian `web-viewer/`, `docs/`, `knowledge/`, `.gitignore` y `pixi.toml`).
Efecto sobre coordenadas, unidades y precisión: ninguno en el código de escena (ADR 0004 intacto). Cambia el tamaño del lienzo.

## Conteos antes / después
| Comando | Antes (línea base T1) | Después | Observación |
|---|---|---|---|
| `pixi run lint` | verde | verde | |
| pytest (sin e2e) | 341 passed, 1 skipped | 341 passed, 1 skipped | El usuario mencionó 168 (cifra de ESTADO tras el encargo 9); lo medido en esta rama es 341 porque incluye H1/H1b. Discrepancia declarada |
| Vitest | 409 (15 archivos) | 623 (28 archivos) | +214 |
| Playwright (`e2e-visor`) | 111 | 200 | +89; algunos E2E v2 se adaptaron (ver desviaciones) |
| `pixi run build-visor` | verde | verde | |
| `git status` tras e2e-visor | limpio | limpio | fixtures deterministas |
| `npm audit` | | 0 vulnerabilidades | dependencias nuevas: íconos Tabler y `@fontsource/jetbrains-mono` (registradas en `docs/VERSIONES.md`) |
`pixi run e2e` (Django) no se ejecutó: el encargo no tocó `server/`, `worker/`, `contracts/` ni `scripts/` (comprobado con `git diff --stat` desde T1). `pixi run bench` no se pidió.

## Lienzo medido
1280×800, densidad compacta: **692×644** (v2: 760×692). Fracción del área de la ventana: defecto ≈43,5 %; un dock lateral cerrado ≈63,9 %; modo lienzo ≈80,5 % (la ficha preveía ≈85 %: no se alcanza, declarado; se interpretó «≥60 % / ≥80 %» como un dock cerrado ≥60 % y modo lienzo ≥80 % [S]).
Densidad: compacta = control 28, fila 24, banda 40; cómoda = 36/32/56; `pointer:coarse` = 44. Árbol a 1920×1080 en compacta: ≥25 filas visibles (medido sobre el Árbol, porque la tabla del dock inferior no las alberga).

## Resultado de T-t0 (rasgos OpenType reales de Inter latín 400/600)
Trae `calt ccmp dnom frac locl numr pnum tnum`. No trae `zero`, `ss02`, `cv05` ni `c2sc`: `slashed-zero` es inerte y no se afirma cero con barra; `tnum` funciona; el peso 500 cae a 400. Detalle en `docs/ux/ADDENDUM_TIPOGRAFIA_v3.md`.

## Pruebas nuevas relevantes
`estados`, `tooltip`, `cinta`, `docks`, `propiedades`, `tabla`, `barra-estado`, `atajos`, `densidad`, `legibilidad`, `daltonismo`, `a11y-v3` (E2E); `tipografia`, `contraste-roles`, `formato`, `truncar`, `tabla`, `densidad`, `daltonismo`, `glosario`, `atajos-doc`, `sin-innerhtml` (Vitest). Cada criterio medible lleva control negativo. Razones de contraste: jerarquía text > muted > subtle >= 4,5 en 7 superficies y ambos temas; PROHIBIDOS `accent-text` sobre `surface-2` (4,35) y `accent` sobre `surface-2` (2,98).
Paleta categórica: ΔE76 mínimo >= 10 (FIXTURE) en visión normal, protan y deutan simulados (Machado 2009); es una distancia de color simulada, no una afirmación de aptitud para daltónicos.
axe: 0 violaciones en cada pestaña, panel, tooltip, divisor y menú, en compacta y cómoda y ambos temas. Cero `innerHTML` en `src/` y cero literales de color fuera de `tokens.css` (se eliminó la excepción `HEREDADOS`; luces y ViewCube pasan a tokens).
Capturas «antes», «después» y «tipo» en `web-viewer/capturas/` (no versionadas).

## Desviaciones y decisiones de interpretación (para revisión de Opus)
1. Los seis campos de la caja de sección se quedan en el dock Capas; la cinta Corte lleva solo comandos.
2. Los controles completos del boceto (incluido `#sel-snap`) se quedan en el inspector Boceto; en la cinta Snap es cíclico.
3. «Mensajes» del dock inferior queda oculto (D6): la ficha no define su contenido (pregunta de diseño abierta).
4. La línea de comandos `#entrada-num` va en la cabecera del dock inferior [S]; la ficha no precisa la ubicación.
5. «Mover a» no persiste la ubicación (solo memoria de sesión). Presets de Ancho [S]: 200/260/400 izquierdo y 260/320/440 derecho.
6. Solo D activa la pestaña Boceto de la cinta (M no activa Medir). Esc queda global; los atajos de una tecla solo valen con foco en el lienzo.
7. La pestaña se llama «Árbol» (v2: «Estructura»); Leyenda pasa al dock inferior.
8. Agrupación de miles desde 1.000 [S]; la copia técnica usa punto y no agrupa miles.
9. Contraste: se subieron las superficies de selección (`--sel-bg`, `--hover-bg`, `--pulsado-bg`) para cumplir la jerarquía; el enlace de fila seleccionada pasa a color de texto (`--primary` sobre `--sel-bg` daba 4,09).
10. UX-1 pasa a 692×644 y UX-6b a 260/320 por mandato de la ficha; UX-6 cambió de `box-shadow` a `border-bottom` de 3 px.
11. Barra de estado y título: pasan a envolver y ceder ancho (`flex-wrap`, elipsis con tooltip) para cumplir 1024 px sin ocultar E, N, EL, EPSG, datum ni la insignia; el plegado del dock inferior mide con variable en rem.
12. Paleta categórica: se mantuvo el matiz de Okabe-Ito pero se ajustó la luminancia a la ventana del 3:1 de ambos temas (el amarillo y el celeste originales no pasan); el octavo color es pizarra en lugar del negro. Los colores de datos no cambian con el tema.
13. Tooltip y menús emergentes se montan dentro de `<main>` (axe «region»).
14. Varios E2E v2 se acotaron a los docks o abren antes el dock inferior (cambia el lienzo); sin cambiar tolerancias.

## Límites
No se afirma: «sin regresiones», paridad con productos comerciales, FPS, accesibilidad completa, uso con lector de pantalla, iPad, WCAG AA global, APCA ni aptitud para daltónicos. Los umbrales ΔE76 >= 10 y los presets de ancho son FIXTURE o suposición pendientes de validación del usuario. El orden de F6 y la cinta se probaron con teclado en Chrome; no con otros navegadores.

## Correcciones de diseño D-1..D-16
Modelo ejecutor: `claude-sonnet-5-5`. Ficha: `docs/ux/FICHA_VISOR_V3_CORRECCIONES.md` (diseño de Opus). Un commit por tarea (más commits de corrección marcados «(corrección)»), sin push. No se tocaron `contracts/`, `server/`, `worker/`, `geo-core`, `reglas.py` ni `CLAUDE.md`. Efecto sobre coordenadas, unidades y precisión: ninguno (solo interfaz; ADR 0004 intacto).

### Estado por tarea
| Tarea | Estado | Qué se hizo |
|---|---|---|
| D-1 | hecha | Hoja de dock medida contra los bordes reales de cinta y dock inferior; «Cerrar panel», Esc y devolución del foco |
| D-2 | hecha | Vectores `*_m` en 3 subfilas E/N/EL, 3 decimales es-CL a la derecha, unidad «m» en su columna (U3 = B) |
| D-3 | hecha | Riel de 28 px con pestañas verticales; en modo «uno» el dock por defecto es el derecho |
| D-4 | hecha | Pestaña «Corte» con rejilla etiqueta/campo/unidad; Capas solo con capas |
| D-5 | hecha | `parsearEntrada` (U1 = C): coma o punto decimal, signo «−», rechaza agrupación de miles; ayuda «Boceto (D): 3,5 · −1 % · EL 99,9 · dE dN dZ»; el error entra en Mensajes. Enmienda UX-1 (U2 = A, lienzo 80,5 %) aplicada en ficha y ADR 0027 |
| D-6 | hecha | Estado de error de carga en el lienzo (detalle, Reintentar, Ver mensajes) y «Sin modelo» en la barra |
| D-7 | hecha | `--h-dock-inf-plegado` en cómoda (ver desviación 1) |
| D-8 | hecha | Pestañas en tira, h2 solo para lectores, subtítulos `.sec-titulo`, cabecera del inspector |
| D-9 | hecha | Medición en tres columnas, cifras tabulares a la derecha, formato técnico plegado |
| D-10 | hecha | Barra de estado adaptable (<72 rem y <48 rem) |
| D-11 | hecha | Menú «Preferencias» (<56 rem texto + ícono; <40 rem solo ícono) |
| D-12 | hecha | Pestaña «Mensajes (n)» con registro en memoria, filtro, copiar, limpiar y aria-live acotada |
| D-13 | hecha | Pestañas sin salto de línea con recorte y tooltip; filas de capa en rejilla |
| D-14 | hecha | Inspector Boceto como rejilla de parámetros; leyenda con n a la derecha y máx. 40 rem |
| D-15 | hecha | Casilla propia y filtro de búsqueda con el estilo de los controles |
| D-16 | hecha | `jej.layout/2` con `paneles`, migración desde /1, presets «Nombre · N px» |

### IDs de elemento cambiados
- Nuevos: `cerrar-izq`, `cerrar-der`, `mensajes`, `mensajes-vivo`, `carga-error`, `riel-izq`, `riel-der`, `corte`, `prop-tipo`, `prop-desc`, `med-vista-previa`, `boceto-ruta`, `preferencias` (menú `menu-preferencias`).
- Eliminados del inspector Boceto (sus comandos ya existían en la cinta): botones `data-bt` Ruta, Nota y plano-A/H/V, `#exportar-boceto`, `#limpiar-boceto`. Se conservan `#sel-snap`, `#sel-pend`, `#sel-diam`, `#nota-texto`, `#msg-boceto` y `data-bt` rest-*.
- Conservados con otro contenido: `#resultado-medicion` (ahora tabla de 3 columnas), `#med-texto` (dentro del `details`), `#densidad` y `#tema` (ocultos por CSS con la cabecera estrecha; el menú los acciona).
- El panel «Estructura» pasa a llamarse «Árbol» en su h2 (ya era «Árbol» en la pestaña).

### Desviaciones y decisiones de interpretación
1. D-7 (aceptada en 7c con 2,375 rem): la ficha indica `--h-dock-inf-plegado` = 2.25rem en cómoda, pero su propio criterio (cabecera >= botón + 2 px) exige 38 px con el control cómodo de 36 px. Se usó 2.375rem (3rem con `pointer:coarse`). Devolver a Opus.
2. D-10 (interpretación RECHAZADA en 7c; el criterio aplica al valor, no al prefijo; ver C-3): el criterio «<4 caracteres antes de la elipsis» se medía con un mínimo de segmento (selección 6,5 rem, modelo 6 rem).
3. D-11 (a 360 px fuera del objetivo declarado, 7c): a 360 px la cabecera desborda 11 px en horizontal; el criterio solo cubre 640×400 (cabecera = `--h-titulo`).
4. D-13/D-15: el texto de cada pestaña va en un `span.pestana-texto` (el `textContent` del botón no cambia); el visto de la casilla se dibuja con bordes CSS porque la máscara SVG en data-URI llevaba `http://` y A13 (build sin URL) la rechaza.
5. D-15: UX-4 (objetivo >= 24 px) mide la fila (`label`) de la casilla, no el cuadro de 16 px; se añadió el negativo de la casilla sola. Ninguna tolerancia se aflojó.
6. D-14: Restricción queda como botones dentro de la rejilla (la ficha la lista como parámetro sin fijar el control).
7. Los atajos de herramienta y plano de Boceto ahora repintan la cinta (antes solo el inspector).
8. v2-paneles y rieles esperaban tres pestañas a la derecha; se actualizaron a cuatro (Corte, de D-4). Control negativo de D-1 y de D-11: se fuerza la cabecera en 2 líneas por CSS inyectado (el observador de tamaño restablece atributos).
9. ADR 0027 y `FICHA_VISOR_V3.md` citaban `jej.layout/1`; se enmendaron a `/2` junto con la enmienda UX-1 (U2 = A).
10. D-2/D-5: decisiones del usuario U1 = C, U2 = A (80,5 %), U3 = B, U4 = mantener lienzo claro en tema oscuro (sin cambio de código). Los vectores se detectan por sufijo `_m` y largo 3; los escalares `_m` conservan su formato (enteros sin decimales). `parsearEntrada` mantiene su gramática; se añade el rechazo de más de un separador por número («1.234,5», «1,234.5», «1.234.567») y la normalización de «−».

### Conteos antes / después (desde la línea base de este encargo)
| Comando | Antes | Después |
|---|---|---|
| `pixi run lint` | verde | verde |
| pytest | 341 passed, 1 skipped | 341 passed, 1 skipped |
| Vitest | 623 | 657 |
| Playwright (`e2e-visor`) | 200 | 267 passed (7,3 min, una sola corrida) |
| `pixi run build-visor` | verde | verde |

### Capturas
Regeneradas tras D-2/D-5 con `CAPTURAS=1 npx playwright test --grep @capturas` (59 pruebas en verde): `web-viewer/capturas/{antes,despues,tipo}/` (70 archivos al momento de ese informe, no 75: error de conteo corregido en 7c; no versionadas), incluidas `tipo/extra-hoja-200-{light,dark}.png`. Pendientes de revisión de diseño por Opus. El área del lienzo en modo lienzo (U2 = A, 80,5 %) no se midió de nuevo; solo pasa el umbral >= 80 % de `shell.spec.ts`.

### Límites
No se afirma: «sin regresiones», WCAG AA global, contraste 1.4.11 de casillas nativas (solo de la casilla propia, medido por token), uso con lector de pantalla, ni que el estado de error, la densidad cómoda en oscuro o la pantalla de georreferencia estén validados antes de la revisión de las capturas por Opus.

## Tabla «T-v3 → T-t que la modifica» (entregada antes de T6)
Cada tarea de layout hereda los criterios de las tareas tipográficas posteriores; el orden de ejecución es T1–T6, T-t0–T-t5, T7–T13, T-t6, T-t7, T-t8, T14, T-t9, T15, T-t10.

| Tarea v3 | T-t que la modifica o la restringe | Qué cambia |
|---|---|---|
| T6 shell y divisores | T-t1, T-t3, T-t6 | alturas y anchos en rem; divisor activo con `forced-colors`; sin solapes ni recortes a 200 % y a 1024×768 |
| T7 cinta y tooltips | T-t0, T-t1, T-t2, T-t3, T-t5, T-t8 | rasgos OpenType medidos; escala de fuentes; matriz de contraste; activo con `border-bottom` y forced-colors; tooltip con texto truncado; etiquetas del glosario |
| T8 docks con pestañas | T-t1, T-t3, T-t6 | tamaños en rem; pestaña activa con borde de 3 px; legibilidad |
| T9 rejilla de propiedades | T-t1, T-t3, T-t4, T-t5, T-t6 | valor numérico `tabular-nums slashed-zero` con formato es-CL; «sin dato» literal; IDs en mono con truncado al medio y botón Copiar |
| T10 tabla de datos | T-t3, T-t4, T-t5, T-t6, T-t8 | cifras con las mismas decimales por columna y «−» U+2212; IDs truncados; estado vacío; etiquetas del glosario |
| T11 barra de estado y comandos | T-t3, T-t4, T-t5, T-t6 | E/N/EL en es-CL con copia sin miles; estados con ícono+palabra; a 1024 nunca se oculta E, N, EL, EPSG, datum ni la insignia |
| T12 atajos con foco en el lienzo | T-t8 | el glosario fija las etiquetas que muestran los atajos |
| T13 densidad | T-t1, T-t6 | la densidad cambia alturas, no tamaños de letra; raíz 150 % |
| T14 pruebas transversales (axe) | T-t3, T-t6, T-t7 | `forced-colors`, 200 %, coloreo con patrón y etiqueta |
| T15 capturas y documentos | T-t9, T-t10 | matriz de capturas tipográficas; ADR 0027 y addendum |

## Revisión 7c (correcciones tras la revisión de capturas)
Ficha: `docs/ux/FICHA_VISOR_V3_REVISION_7C.md`. Modelo ejecutor: `claude-sonnet-5-5`. Un commit por tarea, sin push. No se tocó `contracts/`, `reglas.py` ni `geo-core`. Efecto en coordenadas, unidades y precisión: ninguno (solo UI; C-2 cambia el formato de números `_m` a 3 decimales fijos, no su valor).

| Tarea | Estado | Nota |
|---|---|---|
| C-1 forced-colors | hecha | Regla Highlight/HighlightText con especificidad >= la de `estilos.css:221`; E2E en 3 docks y cinta; negativo verificado a mano retirando la regla (la prueba falla). Forced-colors NO se afirma completo: solo la pestaña activa |
| C-2 unidades | hecha | Unidad desde el nombre original; toda fila `_m` con 3 decimales (un escalar `largo_m` = 12 ahora muestra «12,000»; la prueba E2E de T9 se actualizó) |
| C-3 D-10 | hecha | Nivel por desborde medido; si aun así desborda, la barra se envuelve (`data-envolver`). A 1280×800 el nivel es 1 (modelo «v1 · 18 el.»), ID completo |
| C-4 capturas | hecha | `CAPTURAS_FASE` obligatoria; 4 estados nuevos |
| C-5 pestañas | hecha | «Cerrar panel» en ícono; hoja `min(max(ancho,26rem),90vw)`; pestañas que no caben con 4 caracteres van al «⋯» del dock |
| C-6 riel | hecha | gap 8 px; desborde al «⋯» del riel (con raíz 24 px a 640×400 el riel mide ~82 px y solo cabe el «⋯») |
| C-7 título | hecha | «FX-L1 v1» con cabecera <56 rem; la marca cede con elipsis y tooltip |
| C-8 error | hecha | «Georreferencia: sin dato» neutro; `#viewcube` (con Inicio) oculto |
| C-9 comando | hecha | `<label>` «Comando» 12 px |
| C-10 barra | hecha | marca de inicio de línea; «Sin selección» con prefijo oculto |
| C-11 Ø | hecha | FIXTURE en código y UI |
| C-12 docs | hecha | Enmiendas D-7, D-10, D-11 y 75→70 |

### Medición del lienzo (modo lienzo, % del área de la ventana; `web-viewer/test-results/lienzo.json`)
| Densidad | 1280×800 | 1920×1080 | 1024×768 |
|---|---|---|---|
| compacta | 80,5 | 85,6 | 77,3 |
| cómoda | 76,6 | 82,7 | 73,3 |
Cruce `canvas.width/dpr == rect.width` (±1 px) cumplido en las 6. **NO se cumple >= 80,0 % en 3 de 6** (cómoda 1280×800, compacta y cómoda 1024×768). Esas tres pruebas están marcadas `test.fail` (fallo esperado) hasta que Opus decida el ajuste de diseño; no se tocó el layout para forzarlo. Negativo (dock inferior abierto < 80,0 %) cumplido.

### Desviaciones y puntos para Opus
1. Lienzo: 3 combinaciones bajo 80,0 % (arriba). Decisión de diseño pendiente.
2. C-3: la ficha no definía qué hacer si el segmento sigue desbordando en el nivel máximo; se añadió la envoltura de la barra (`min-width: max-content` en selección y modelo). Una segunda línea en la barra reduce el lienzo.
3. C-3: la prueba D-10 «ancho» pasó a 1920×1080 (a 1280 el nivel 0 ya no es el resultado). Dos pruebas T11 de la barra cambiaron a «Selección: Sin selección» a 1280 (efecto de C-3 + C-10).
4. C-5: las pruebas D-13 de pestañas se adaptaron (las pestañas ocultas pasan al menú; el negativo las muestra con `display`).
5. C-6: con raíz 24 px a 640×400 el riel puede quedar solo con el «⋯», incluso ocultando la pestaña activa.
6. C-7: añadió `.trunc` y tooltip a la marca (el auditor de recortes lo exigía); ese ajuste quedó en el commit de C-9.
7. C-8: «Inicio» se interpretó como el botón home del ViewCube.
8. C-4 «georref-tras-pulsar»: la ficha no define qué se ve tras pulsar; la captura es el estado inmediatamente posterior al clic.
9. D-7 opcional `calc(var(--control-h) + 0.125rem)`: no aplicado.
10. Intermitencia: `v2-medicion.spec.ts` «T5: texto técnico» falló en la corrida completa y en la primera repetición (L3D=10,178 en vez de 10,000) y luego pasó 3 de 3 y en cada commit de la rama; no se identificó la causa. Hay que tratarla como prueba posiblemente inestable (NV).

### Conteos 7c (una sola corrida de cada comando)
| Comando | Resultado |
|---|---|
| `pixi run lint` | verde |
| pytest | 341 passed, 1 skipped |
| Vitest | 661 passed (32 archivos) |
| `pixi run build-visor` | verde |
| `pixi run e2e-visor` | 302 passed, 1 failed (la intermitente de v2-medicion), 3 fallos esperados del lienzo contados aparte |
Capturas regeneradas con `CAPTURAS=1 CAPTURAS_FASE=despues` (79 pruebas verdes): `web-viewer/capturas/despues/` 11 archivos, `web-viewer/capturas/tipo/` 68 archivos (no versionadas). `capturas/antes/` (11 archivos) está sobrescrita y NO es línea base (declarada perdida; no se reconstruye). Total en disco: 90 archivos. Sin captura revisada por Opus: no se afirma validación visual de D-4, D-12 ni D-16, ni «sin regresiones».

## Revisión 7d (tras la revisión de capturas de 7c)
Ficha: `docs/ux/FICHA_VISOR_V3_REVISION_7D.md`. Modelo ejecutor: `claude-sonnet-5-5`. Un commit por tarea, sin push. No se tocó `contracts/`, `reglas.py` ni `geo-core`. Efecto en coordenadas, unidades y precisión: ninguno en la escena (solo UI); R-6 cambia el formato de entrada/visualización de la caja de sección (texto), no su valor.
Decisiones del usuario: U5 = 1 (modo lienzo con banda plegada); U6 = rechazar número ambiguo («300.010»), aprobada después del primer envío de la ficha (la instrucción inicial decía «no aplicar»); commit «U6: rechazo de número ambiguo» y enmienda U1 → U1+U6 en el ADR 0027 (puntos 14 y 15) y en la ficha de correcciones.

| Tarea | Estado | Nota |
|---|---|---|
| R-1 lienzo | hecha | Banda plegada, F10/Alt/pestaña la despliega superpuesta; rect de `#lienzo` idéntico (±0,5 px); Esc devuelve el foco. **Se eliminaron los 3 `test.fail` y `BAJO_80`**: las 6 combinaciones son pruebas normales con >= 0,8 y pasan |
| R-2 riel 200 % | hecha | Mide el rect del texto (Range); botones con `flex:none`; «⋯» con barra de 3 px y `aria-label` «Más paneles (activo: X)». Las pruebas ocultan barra de estado/dock/cinta y fijan un alto de riel (a 640×400 con raíz 24 px el riel real mide ~82 px y solo cabe el «⋯») |
| R-3 georreferencia | hecha | Botón con popover no modal; el aviso se registra una vez por carga (se retiró el re-registro por clic); `role=status` pasó al contenedor `#estado-georef-lugar` |
| R-4 sin dato | hecha | `--on-header-muted`; el `.sin-dato` con clase solo existe en «Georreferencia: sin dato» (error de carga), ahí se mide; el negativo solo falla en claro |
| R-5 Mensajes | hecha | «Mensajes (n)» = total de entradas; ícono de error con errores sin leer |
| R-6 Corte | hecha | «299990,000»; parseo con `parsearNumero` (misma gramática que `parsearEntrada`) |
| R-7 barra | hecha, ver desviaciones | Ocultar enteros modelo y luego Snap |
| R-8 T5 | hecha | `esperarEscenaEstable` en `aPantalla` y comprobación de enganche en `dosPuntos`; `--repeat-each=30`: 150/150 |
| R-9 docs | hecha | Esta sección y la enmienda UX-1 |
| R-10 | NO hecha | La ficha habla de comandos con `requiereModelo`, pero esa propiedad no existe en el registro y no se define qué comandos la llevan; se devuelve a Opus |
| R-11, R-12 | hechas | Propiedades «Sin modelo cargado.»; título corto con cabecera < 72 rem. Ambas van en un solo commit (tocan el mismo archivo) |

### Medición del lienzo (modo lienzo, banda plegada, % del área; `web-viewer/mediciones/lienzo.json`, no versionada)
| Densidad | 1280×800 | 1920×1080 | 1024×768 |
|---|---|---|---|
| compacta | 83,1 | 89,2 | 82,2 |
| cómoda | 81,2 | 87,8 | 80,2 |
Las 6 >= 80,0 %. Cruce `canvas.width/dpr == rect.width` (±1 px) cumplido. Negativos: dock inferior abierto < 80,0 %; banda forzada visible (cómoda 1280×800) < 80,0 %. (Valores de la última corrida; con la barra de estado en una línea los porcentajes son algo mayores.)

### Desviaciones y puntos para Opus
1. R-7: el síntoma «Sin selecc…» truncado a 1280×800 no se reprodujo antes de cambiar nada (la prueba nueva pasaba). Se añadió el ocultado de segmentos y se incluyeron modo y tamaño de raíz en la clave de reevaluación de la barra, que sí podía dejarla obsoleta. Interpretación: «el modelo» que se oculta es el texto del modelo; la insignia FIXTURE nunca se oculta (la ficha la lista como obligatoria). A raíz 24 px en 640×400 la barra necesita 4 líneas aunque se oculte todo lo opcional: «máximo 2 líneas» solo se cumple a 100 %.
2. R-1: el botón «Salir del modo lienzo (H)» vive en una fila nueva `#cinta-fila` junto al tablist (un botón dentro de `role=tablist` no es válido).
3. R-3: el popover también se cierra al cambiar el estado de georreferencia; «Ver mensajes» abre la pestaña Mensajes.
4. R-5: las pruebas existentes que esperaban «Mensajes (1)» pasan a «(2)» (carga + advertencia).
5. R-6/U6: «0.125» y cualquier «x.yyy» con un punto se rechazan (literal de la regla).
6. R-10 no hecha (arriba). R-11 y R-12 comparten commit.

### Conteos 7d
| Comando | Resultado |
|---|---|
| `pixi run lint` | verde |
| pytest | 341 passed, 1 skipped |
| Vitest | 687 passed (32 archivos) |
| `pixi run build-visor` | verde |
| `pixi run e2e-visor` (2 corridas seguidas) | 331 passed; 331 passed |
| `v2-medicion.spec.ts --repeat-each=30` | 150 passed |
Capturas regeneradas con `CAPTURAS=1 CAPTURAS_FASE=despues` (91 pruebas verdes): `web-viewer/capturas/despues/` 11 archivos, `web-viewer/capturas/tipo/` 80 archivos (12 estados × 6 + 8 extras; incluye `modo-lienzo-*` y `modo-lienzo-banda-*`), no versionadas. Sin captura revisada por Opus: no se afirma validación visual, forced-colors completo ni «sin regresiones»; el visor no se declara cerrado.


## Revisión 7e (tras la revisión de capturas de 7d)
Ficha: `docs/ux/FICHA_VISOR_V3_REVISION_7E.md`. Modelo ejecutor: `claude-sonnet-5-5`. Un commit por tarea, sin push. No se tocó `contracts/`, `reglas.py` ni `geo-core`. Efecto en coordenadas, unidades y precisión: ninguno (solo UI y gramática de entrada de texto; U6 acotada solo deja de rechazar números sin ambigüedad).

| Tarea | Estado | Nota |
|---|---|---|
| T1 pestaña Mensajes | hecha | `button.pestana` pasa de flex-column a rejilla (ícono y texto en la fila 1; la etiqueta oculta en negrita en la fila 2 de alto 0); nombre accesible por `aria-label` «Mensajes (1), con errores sin leer». Medido en los 6 estados error-carga (2 temas × 3 configuraciones); negativo con flex-direction:column falla |
| T2 barra sin cortes | hecha | Degradación: texto del modelo, Snap, y «· paneles ocultos» del modo (`data-oculta-modo`); máximo 2 líneas (4 con raíz > 16 px) y sin `.seg` cortado. Aserción en las 80 capturas tipo y en las 2 pruebas de raíz 24 px (a 1280×800 y a 640×400) |
| T3 U6 acotada | hecha | `RE_AMBIGUO = /^[-+]?[1-9]\d{0,2}\.\d{3}$/`; casos de la ficha en Vitest y «299990.123» en el panel Corte; enmienda 16 en ADR 0027 y en la ficha de correcciones |
| T4 R-10 | hecha, ver desviaciones | `requiereModelo` en 31 de 50 comandos; golden Vitest; `e2e/sin-modelo.spec.ts` (5 pruebas) |
| T5 R-2 diseño real | hecha | `e2e/rieles.spec.ts`, 640×400 dsf 2 raíz 16, sin ocultar nada; helpers `medirTextosRiel`/`problemasTextosRiel` en `util.ts` |
| T6 docs | hecha | Esta sección y ADR 0027 punto 16 |

### Nota U6 (acotada)
Ambiguo solo si la parte entera puede ser un grupo de miles (1 a 3 dígitos, sin cero inicial). Rechaza «300.010», «1.234», «-1.234», «−1.234», «1 2 3.000», «@5 6 1.500» (y «1.234 2 3», por token). Acepta «0.125», «EL 2242.123», «299990.500», «1234.567», «299990.5», «3.5», «−1,5». «1.234,5» y «1,234.5» siguen rechazados. Reemplaza la desviación 5 de 7d.

### R-10: comandos que requieren modelo (31)
zoom-ext, enfocar, vista-planta, vista-frontal, vista-lateral, vista-iso, xray, guardar-vista, corte-alternar, corte-ajustar, corte-restablecer, corte-editar, medir, med-borrar, boceto, herr-ruta, herr-nota, plano-a, plano-h, plano-v, snap-ciclo, rest-e, rest-n, rest-z, rest-orto, rest-perp, bo-entrada, bo-deshacer, bo-cerrar, bo-limpiar, comparar. Exentos (19): proyeccion, presentacion, modo-lienzo, ayuda, restablecer-diseno, abrir-arbol, abrir-capas, abrir-vistas, abrir-propiedades, abrir-tabla, abrir-leyenda, med-copiar, bo-exportar, cmp-ver-a, cmp-ver-b, dock-izq, dock-inf, dock-der, esc. Los 50 ids existen tal cual en `comandos.ts`.

### Desviaciones y puntos para Opus
1. T4: la ficha pide «los 31 visibles en cinta», pero 8 de los 31 no tienen botón (sin `pestana`): rest-e, rest-n, rest-z, rest-orto, rest-perp, bo-entrada, bo-deshacer, bo-cerrar. El E2E comprueba los 23 con botón (cinta y «Más ▾» a 640×400); los 8 restantes solo están cubiertos por el golden y por su atajo. Los 15 exentos con botón no llevan el motivo «sin modelo»; 4 de ellos (med-copiar, bo-exportar, cmp-ver-a, cmp-ver-b) siguen aria-disabled por su motivo propio.
2. T4: el bloqueo del atajo se aplica solo cuando `requiereModelo` y no hay modelo (no a cualquier comando con otro motivo), para no cambiar el comportamiento existente. Motivo en el código: «no hay modelo cargado» (la cinta antepone «No disponible: »). «Ajustar a selección» del panel Corte hereda el motivo.
3. T2: el segmento «Navegación · paneles ocultos» se acorta ocultando solo el sufijo; el texto oculto deja de leerse a lectores de pantalla en ese estado. La degradación ahora también se dispara por segmentos cortados, no solo por exceso de líneas.
4. T1: se retiró el `<span>` solo-lectores «(con errores sin leer)» a favor de `aria-label`.
5. T5: pasó a la primera sin cambios de diseño; el riel real a 640×400 muestra Árbol/Capas/Vistas y Propiedades/Medición con texto (el resto en «⋯»).
6. Los helpers de T5 no se reutilizaron en `riel-separacion.spec.ts` (queda su copia local).

### Backlog v3.1 (no ejecutado)
U7 coordenadas E/N/EL sin miles en Propiedades (recomendada); banda que tapa ⌂/ViewCube; fondo oscuro del lienzo en tema oscuro; marca corta «LD · LAB» < 48 rem; resaltado de selección más visible; popover con flecha.

### Conteos 7e
| Comando | Resultado |
|---|---|
| `pixi run lint` | verde |
| pytest | 341 passed, 1 skipped |
| Vitest | 693 passed (32 archivos) |
| `pixi run build-visor` | verde |
| `pixi run e2e-visor` (2 corridas seguidas) | 353 passed; 353 passed |
Capturas regeneradas con `CAPTURAS=1 CAPTURAS_FASE=despues` (92 pruebas verdes): `web-viewer/capturas/despues/` 11 archivos y `web-viewer/capturas/tipo/` 81 archivos (12 estados × 6 + 9 extras), no versionadas; `capturas/antes/` (11) no es línea base. Sin captura revisada por Opus: no se afirma validación visual, forced-colors completo ni «sin regresiones»; el visor no se declara cerrado.

## Revisión 7f (tras la revisión de capturas de 7e)
Ficha: resumen fiel de la ficha 7f (`docs/ux/`), más las decisiones del coordinador durante la ronda (Opus). Modelo ejecutor: `claude-sonnet-5-5`. Un commit por tarea, sin push. No se tocó `contracts/`, `reglas.py` ni `geo-core`. Efecto en coordenadas, unidades y precisión: ninguno (solo UI: cabecera del dock inferior, pestañas, barra de estado).

| Tarea | Commit | Estado | Nota |
|---|---|---|---|
| T1 ícono junto al texto en «Mensajes» | `8a5d1c1` | hecha | ver 7f-T1 |
| T1b-1 `Pestanas` con predicado externo | `84e3572` | hecha | `opciones.desborda`; candidatas = no activas desde el final, las de error al final; guarda `ajustando` intacta. Prueba en Playwright (Chrome real), no Vitest: `e2e/pestanas-desborde.spec.ts` (5 pruebas) |
| T1b-2 cabecera compacta y cableado | `0162f69` | hecha, ver desviaciones | `docks.ts` (`desborda` por dock), `app.ts` (`desbordaCabInf`, `desbordaCabInfCompactando`, `ajustarCabInf`, ResizeObserver con clave), `estilos.css` (`data-compacto`); la regla de la línea 94 no se tocó |
| T1b-3 pruebas | `7703cd7` | hecha | reactivado el bloque de T1 a raíz 24 (sin `fixme`), `medirCabecera` ampliada, casos (a)-(d), N1, N2 |
| 7f-T2 sufijo solo-lectores | `2bf99da` | hecha | stash aplicado sin conflicto; 2 pruebas nuevas en `barra-nivel.spec.ts` (positiva y negativa) |
| T3 verificación y docs | este commit | hecha | conteos abajo |

### Orden de degradación de la cabecera del dock inferior (normativo)
1. «Panel inferior» pasa a solo ícono (`#dock-inf-cab[data-compacto]`; el nombre accesible queda fijo en `aria-label` y hay tooltip).
2. Las pestañas no activas pasan al «⋯» (grupo «Más pestañas») empezando por el final; las que llevan `.pestana-icono-error` son las últimas candidatas.
3. La pestaña activa y el campo Comando (etiqueta visible, `min-width: 8rem`) nunca se degradan.
Principios que prevalecen sobre cualquier aserción: (1) nada cortado ni fuera de `#dock-inf-cab`; (2) activa y Comando no se degradan; (3) `#entrada-num` >= 4 rem; (4) orden ícono -> pestañas por el final.
**Límite:** por debajo de «pestaña activa + Comando + ⋯ + ícono» no se garantiza nada.

### Medición y decisiones (historia)
- A 640×400 dsf 2 raíz 24 con error de carga, con solo el criterio geométrico, la medición dejó Tabla, Leyenda y Mensajes visibles y solo Resultados en el «⋯» (la ficha estimaba, como NV, Leyenda oculta). Decisión del coordinador: criterio ajustado a lo medido.
- Esa configuración dejaba `#entrada-num` en 3,98 rem. El criterio de 4 rem prevaleció sobre la holgura medida (decisión del coordinador): `desbordaCabInf` cuenta como desborde que `#entrada-num` mida < 4 rem. Resultado a raíz 24: `data-compacto`; Tabla y Mensajes visibles; Leyenda y Resultados en el «⋯».
- A raíz 16 en 640×400 con error de carga, sin compactar cabe todo, pero `#entrada-num` mide 62,4 px = 3,90 rem; con la regla de 4 rem la cabecera también se compacta a raíz 16 (decisión A1 del coordinador). N2a y (c) pasan a «puede haber `data-compacto`, pero 0 pestañas ocultas y `#entrada-num` >= 4 rem». A 1024×768 (N2b) no hay compactación ni pestañas ocultas.

### Desviaciones y puntos para Opus
1. T1b-1: la ficha pedía un Vitest con jsdom; jsdom no está en la pila ni se agrega sin ADR (decisión del coordinador): la prueba corre en Playwright importando la clase real desde el servidor de desarrollo.
2. T1b-2: `ajustar()` también corre por el ResizeObserver propio de `Pestanas`, antes que `ajustarCabInf`. Para garantizar el orden 1 -> 2, el predicado que recibe `Pestanas` (`desbordaCabInfCompactando`) compacta primero y reevalúa; con todas las pestañas visibles (inicio de una pasada) reinicia `data-compacto`. Aceptado por el coordinador.
3. T1b-2: el aviso «ResizeObserver loop completed with undelivered notifications» (Vite lo registra como error no capturado) aparecía con mi cambio y NO en la base `84e3572` (comprobación única: `mensajes.spec.ts` en una copia de la base, 33 pasadas, 1 omitida, 0 avisos; con el cambio, 2 avisos). Corrección: el ResizeObserver de `Pestanas` difiere `ajustar()` a un frame (y une avisos). Tras ello, 0 avisos en `mensajes.spec.ts` y en las dos corridas completas. Afecta también a los docks laterales (solo el momento del ajuste: un frame después).
4. 7f-T2: el stash añadía una segunda regla `.solo-lectores` en `estilos.css`; ya existía una equivalente (v2), así que se quitó la duplicada. La prueba de 7e «Navegación» usaba `innerText` y ahora usa el texto visible (excluye `.solo-lectores`), porque el sufijo permanece en el árbol de accesibilidad (`textContent` y `ariaSnapshot` contienen «paneles ocultos»; visualmente solo «Navegación»; rect <= 1 px; `.seg` sin corte). Negativo: con `display:none` la prueba lo detecta.
5. Incidente de proceso: un `git stash` + `git stash apply stash@{1}` erróneo mezcló brevemente el stash de 7f-T2 con mi árbol de trabajo; se revirtió y se restauró sin pérdida (el stash de 7f-T2 se aplicó después en su turno y está consumido).
6. Una captura nueva (no una prueba de la ficha): `extra-error-carga-raiz-24px-{light,dark}.png` en `capturas-tipo.spec.ts`.

### Backlog v3.1 (no ejecutado)
U7 coordenadas E/N/EL sin miles en Propiedades; banda que tapa ⌂/ViewCube; fondo oscuro del lienzo en tema oscuro; marca corta «LD · LAB» < 48 rem; resaltado de selección más visible; popover con flecha; E2E con atajos de los 8 comandos sin botón (rest-e, rest-n, rest-z, rest-orto, rest-perp, bo-entrada, bo-deshacer, bo-cerrar); helpers de T5 en `riel-separacion.spec.ts`; placeholder de Comando truncado a 200 %.

### Conteos 7f
| Comando | Resultado |
|---|---|
| `pixi run lint` | verde (ruff y tsc) |
| pytest | 341 passed, 1 skipped |
| Vitest (`pixi run test` y `test-visor`) | 693 passed (32 archivos) |
| `pixi run build-visor` | verde |
| `pixi run e2e-visor` (2 corridas seguidas) | 381 passed; 381 passed |
Capturas regeneradas con `CAPTURAS=1 CAPTURAS_FASE=despues` (94 pruebas verdes): `web-viewer/capturas/despues/` 11 archivos y `web-viewer/capturas/tipo/` 83 archivos, incluidas `extra-error-carga-raiz-24px-light.png` y `extra-error-carga-raiz-24px-dark.png`; no versionadas. Sin captura revisada por Opus: no se afirma validación visual, forced-colors completo ni «sin regresiones»; el visor no se declara cerrado.

## Revisión 7g (tras la revisión de capturas de 7f)

Ficha: `docs/ux/FICHA_VISOR_V3_REVISION_7G.md` (commit `f03593b`). Defecto: a 640×400, dsf 2, raíz 24, la tarjeta `#carga-error` quedaba cortada arriba y abajo (insignia «Error» tras la cinta; «Reintentar» y «Ver mensajes» cortados).

| Tarea | Commit | Estado | Nota |
|---|---|---|---|
| T1 CSS | `04214b3` | hecha | `#carga-error`: `align-items: safe center; overflow: auto`; `.carga-tarjeta`: `max-height: 100%; overflow: auto; flex: 0 1 auto` |
| T2 pruebas | `3127a8c` | hecha | en `e2e/error-carga.spec.ts` (7 pruebas nuevas; el bloque de `capturas-tipo.spec.ts` es `@capturas` y no corre en el e2e normal) |
| T3 verificación y docs | este commit | hecha | conteos abajo |

### Pruebas nuevas (`e2e/error-carga.spec.ts`)
- 640×400, dsf 2, raíz 24, claro y oscuro: insignia, `#carga-reintentar` y `#carga-ver-mensajes` quedan dentro de `#carga-error` (±1 px) y dentro del área visible de la tarjeta tras `scrollIntoView`.
- Foco: Tab hasta «Reintentar» lo deja visible dentro del área, sin `scrollIntoView` manual.
- Negativo: con `align-items:center` y `overflow:visible` forzados (y tarjeta sin `max-height`) la medición detecta el corte.
- 1920×1080: |centro tarjeta − centro `#carga-error`| <= 1 px.

### Resultado visible y límite
En la captura (`extra-error-carga-raiz-24px-light.png`) la insignia y el título quedan visibles; el detalle y los botones quedan bajo el pliegue de la tarjeta y se alcanzan con scroll interno (o con Tab, que los trae a la vista). No hay degradación adicional (por ejemplo, ocultar el detalle): sería una decisión de diseño para Opus. Sin revisión visual de Opus de esta captura.

### Desviaciones
1. Las aserciones de T2 van en `error-carga.spec.ts` (spec propio, permitido por la ficha) porque el bloque de `capturas-tipo.spec.ts` solo corre con `CAPTURAS=1`.
2. Una primera corrida doble de `e2e-visor` fue detenida por el coordinador a mitad; se repitieron las dos corridas completas, una a la vez.

### Backlog v3.1 (no ejecutado; prioridades de Opus)
- **P1:** coordenadas E/N/EL sin miles en Propiedades; fondo oscuro del lienzo en tema oscuro; resaltado de selección más visible.
- **P2:** banda que tapa ⌂/ViewCube; placeholder de Comando truncado a 200 %; marca corta «LD · LAB» < 48 rem; E2E con atajos de los 8 comandos sin botón; O1 (`pestanas.ts:81` evaluar siempre el predicado primero: `const d = desborda(); return d || pocos();`).
- **P3:** popover con flecha; helpers de T5 en `riel-separacion.spec.ts`; O3 (reflows de `desbordaCabInf`); O4 (tooltip redundante «Panel inferior»).

### Conteos 7g
| Comando | Resultado |
|---|---|
| `pixi run lint` | verde (tsc) |
| pytest (`pixi run test`) | 341 passed, 1 skipped, 2 deselected |
| Vitest | 693 passed (32 archivos) |
| `pixi run build-visor` | verde |
| `pixi run e2e-visor` (2 corridas seguidas) | 388 passed; 388 passed |
Capturas regeneradas (solo 2, 2 pruebas verdes): `D:\I+D\APP-INTERNA-v3\web-viewer\capturas\tipo\extra-error-carga-raiz-24px-light.png` y `...-dark.png`; no versionadas. No se afirma «sin regresiones», WCAG completo ni cierre del visor.

## Cierre v3

Revisado por Opus el 2026-12-14; se acepta D-6 con botones bajo el pliegue a 640×400, raíz 24. El cierre queda condicionado al E2E independiente del coordinador (en curso al escribir esta sección) y a la fusión de la rama; no se afirma «sin regresiones» ni accesibilidad completa.

### Backlog v3.1: degradación P2 del error de carga (definida por Opus; no ejecutada)
- En `estilos.css`: `#carga-error { container-type: size }` y
  `@container (max-height: 14rem) { .carga-tarjeta { padding: var(--esp-2); gap: var(--esp-2) } .carga-detalle { display: none } }`.
- En el DOM (`app.ts`), los botones van justo tras el título y antes del detalle.
- Criterio: a 1280×800, dsf 1, raíz 16, la tarjeta completa con los dos botones queda dentro de `#carga-error` (±1 px) sin scroll.
- Negativo: a 1920×1080 `#carga-detalle` sigue visible con el texto exacto `FX-L1 v1 · HTTP 404 · scene-config-v1.json`.

### Pendientes no bloqueantes
- Prueba de foco también para «Ver mensajes» (hoy solo «Reintentar»).
- Verificación manual en Chrome con ventana: 1280×800, zoom 200 %, raíz 24, forzando 404 de `scene-config-v1.json`. Si no aparece una barra de scroll visible, la mejora P2 sube a P1.
