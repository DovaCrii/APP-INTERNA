# Ficha E24 — el visor consume marcos y vínculos (E24a diseño + E24b implementación)

> Registrada en el repositorio por Sonnet 5.5 (CLAUDE.md §0) en el Encargo 23, R0, copiando las fichas de Opus 5.5 sin cambiar su contenido. Aprobación: el usuario respondió «Aprobar todo» en la sesión principal (2026-12-22); la decisión llegó reenviada a la sesión que ejecuta y debe confirmarse en el chat de quien la ejecuta.

## Parte A. E24a, diseño

# Ficha de diseño E24a — el visor muestra la georreferencia por marco de levantamiento (Opus 5.5 · 2026-12-22 · diseño; implementa E24b con Sonnet)

## 1. Objetivo y fuera de alcance
- **Objetivo:** que el visor muestre el estado de georreferencia **del marco del levantamiento**: uno de los 6 estados del ADR 0032, derivado por el kernel y nunca recalculado en el cliente. Las coordenadas, la copia, la exportación y la comparación C1 obedecen la matriz de permisos.
- **Fuera de alcance:**
  - declarar o editar un marco: es el asistente web, G1-T11;
  - la vista del Mandante: el servidor recorta su paquete (ADR 0030 y 0042), y el visor no conoce roles;
  - las fotos de vuelo (E25);
  - cambios en `geo-core`.

## 2. Inventario de hoy [H] (`web-viewer/src/app/app.ts` en `origin/main`)
- **Barra de estado** (líneas 1783-1792), segmentos: `modo`, `coord` (con botón de copia), `snap`, `epsg`, `datum`, `georef-lugar`, `sel` y `modelo`. `georef-lugar` es la única región viva (`role=status`).
- **Coordenadas:** siempre `E · N · EL m` (línea 2028 aprox.), sin importar el estado. La copia es `E N EL (m)` con punto decimal y sin miles (línea 1781).
- **Insignia:**
  - «Georreferencia validada» en tono `ok`, o
  - «Georreferencia NO validada» en tono `aviso`, como botón que abre un popover no modal (`crearInsigniaGeorefAviso`, `abrirPopoverGeo`): título, EPSG y datum, frase, y los botones «Ver mensajes» y «Cerrar». Escape cierra y el foco vuelve a la insignia.
  - Sin modelo: «Georreferencia: —».
- **Fuente del estado:** solo `georeference/1` (`validacion.estado === "VALIDADO"`). No lee `marcos[]` ni `vinculos[]`.
- **Vocabulario aprobado** en gestión (`server/topografia/presentacion.py:20-25`, `docs/ux/GLOSARIO_UI.md` §Estados):
  - Sin declarar
  - Sin georreferencia
  - Local declarado
  - Vinculado
  - EPSG declarado
  - Georreferencia validada

  La frase literal del kernel es «Georreferencia NO validada» y va en todo estado salvo EPSG_VALIDADO. En gestión, solo EPSG_VALIDADO va sin franja de aviso.
- **Matriz** (`contracts/fixtures/georref/matriz_permisos.json`):

  | Permiso | En qué estados |
  |---|---|
  | `coordenadas_absolutas` = NO | PENDIENTE, SIN y LOCAL |
  | `coordenadas_absolutas` = SI_CON_AVISO | VINCULADO y EPSG_DECLARADO |
  | `coordenadas_absolutas` = SI | EPSG_VALIDADO |
  | `coordenadas_locales` = true | solo PENDIENTE, SIN y LOCAL |
  | `medir_distancias` = true | siempre |
  | `exportar_sig` = true | solo EPSG_VALIDADO |
  | `c1_requiere_mismo_marco_o_vinculo` = true | siempre |

## 3. Principios
1. **El visor no deriva estados.** Muestra el `estado` del `survey-frame/1` que trae el paquete, que el servidor ya derivó y `armar.validar` ya comprobó. Si el documento no trae estado o trae uno que no está en el enum, se muestra «Sin declarar» y se registra un mensaje de error de datos.
2. **Una sola fuente de permisos:** la tabla del visor se genera desde `matriz_permisos.json` en `gen-visor-fx`. Nada se escribe a mano.
3. **Nunca solo color:** cada estado lleva texto, ícono y tono. El tono `ok` solo corresponde a EPSG_VALIDADO, como en gestión.
4. **Lo absoluto se gana:** sin permiso, el visor **no escribe** E/N/EL en ninguna superficie: barra, copia, tooltip, tabla de datos, medición o exportación.

## 4. Diseño por componente

### 4.1 Segmento «Marco» (nuevo, en la barra, antes de `epsg`)
- **Un marco:** texto `Marco: <nombre>` con fuente mono para el identificador. La procedencia (`id` y versión) va en el tooltip.
- **Varios marcos en el paquete:** botón `Marco: <nombre> ▾` (`aria-haspopup="listbox"`). Abre una lista con cada marco y su etiqueta de estado. Teclado: flechas, Enter y Escape; el foco vuelve al botón.
- **Marco activo por omisión:** el de la versión cargada (`versiones[].marco_id` si existe; si no, el primero de `marcos[]`, con un mensaje de aviso «el paquete no dice qué marco usa esta versión»).
- Cambiar de marco no recarga el modelo, solo cambia cómo se presentan las coordenadas.
- **Degradación (reglas 7e):** prioridad igual a `epsg`. Por debajo del ancho mínimo, el nombre se trunca con «…» y el tooltip lo completa. Nunca se oculta mientras haya más de un marco.

### 4.2 Insignia de estado (reemplaza la binaria de hoy)
| Estado | Texto de la insignia | Tono e ícono | ¿Botón con popover? |
|---|---|---|---|
| PENDIENTE_DECLARAR | Sin declarar | aviso | sí |
| SIN_GEOREFERENCIA | Sin georreferencia | aviso | sí |
| LOCAL_DECLARADO | Local declarado | aviso | sí |
| VINCULADO | Vinculado | aviso | sí |
| EPSG_DECLARADO | EPSG declarado | aviso | sí |
| EPSG_VALIDADO | Georreferencia validada | ok | sí (detalle, sin frase de aviso) |
| (sin modelo) | Georreferencia: — | neutro | no |

- **Lector de pantalla:** en los 5 estados de aviso, el `aria-label` lee «<etiqueta>. Georreferencia NO validada». Hoy solo EPSG_VALIDADO no es botón; se recomienda hacerlo botón también, para que el detalle esté siempre a un clic (D-G5).

### 4.3 Popover (mismo patrón accesible que hoy: diálogo no modal, Escape y devolución del foco)
Contenido, en este orden. Toda línea sin dato muestra `—`; nada se omite en silencio.
1. **Título:** la etiqueta del estado.
2. **Frase de aviso:** la literal del kernel «Georreferencia NO validada», salvo en EPSG_VALIDADO.
3. **Cajetín** en dos columnas, con etiquetas del glosario: Marco · Caso (A/B/C) · EPSG horizontal · Datum vertical · Unidad · Declaró · Declarado el (hora de Chile).
4. **Solo VINCULADO:**
   - una línea con el marco destino, el RMS en mm, los puntos de ajuste y de comprobación, y el máximo en mm;
   - la frase: «El vínculo es una similitud ajustada por mínimos cuadrados, no una transformación geodésica rigurosa».
5. **«Qué permite este estado»:** tres líneas generadas desde la matriz:
   - Coordenadas absolutas: No / Sí, sin validar / Sí
   - Exportar a SIG: No / Sí
   - Coordenadas al Mandante: No / Sí
6. **Botones:** «Ver mensajes» y «Cerrar».

### 4.4 Coordenadas (segmento `coord`, copia, tooltip, tabla de datos, medición)
| `coordenadas_absolutas` | Texto en la barra | Copia | Tabla de datos y medición |
|---|---|---|---|
| NO | `Local · x <v> · y <v> · z <v> m` (escena relativa al origen del marco, en m) | `x y z (m, local)` | Columnas «x local», «y local», «z local» |
| SI_CON_AVISO | `E <v> · N <v> · EL <v> m (sin validar)` | `E N EL (m, sin validar)` | E, N, EL con el encabezado «(sin validar)» |
| SI | `E <v> · N <v> · EL <v> m` | `E N EL (m)` (lo de hoy) | E, N, EL |

- **Formato:** D-NUM, igual que hoy (es-CL en la pantalla; en la copia, punto decimal y sin miles).
- **Distancias:** siempre se miden; la distancia no depende del estado.
- **Coordenadas locales:** salen de `escenaAProyectado` con el `Marco` identidad del levantamiento, es decir, en metros y relativas a su origen. **No hay función nueva en `geo-core`** [S]. Si hiciera falta una, se detiene la implementación (§0).

### 4.5 Segmentos `epsg` y `datum`
- **PENDIENTE:** `EPSG: —` y `Datum vertical: —`.
- **SIN y LOCAL:** `Sistema: local` (con el nombre del sistema local si se declaró) en lugar de EPSG; el datum queda con su dato o `—`.
- **Los demás:** como hoy.

### 4.6 Exportación a SIG y comparación C1
- **Exportar a SIG** (si hay botón en la cinta, NV cuál): deshabilitado con `aria-disabled` y el tooltip «Requiere georreferencia validada (estado actual: <etiqueta>)».
- **C1 entre dos versiones con marcos distintos sin vínculo:** el resultado es «No evaluado: marcos distintos» (ya existe NO_EVALUADO en C1 [S]). Nunca compara en silencio.
- **Mismo CRS en estados absolutos:** «Preliminar (solo interno)», según `comparacion_marcos_distintos_mismo_crs`.

### 4.7 Cambios de estado durante la sesión
Al cambiar de marco o de versión, si cambia el estado:
- se reemplaza la insignia, que es la región viva, y se anuncia una vez;
- si el estado **baja** (R3), se registra en Mensajes «La georreferencia bajó de <A> a <B>»;
- el popover abierto se cierra sin robar el foco (comportamiento de hoy).

### 4.8 Paquete sin `marcos[]` (paquetes anteriores al ADR 0032)
Ver D-G4. Recomendación: tratarlo como **PENDIENTE_DECLARAR**, que es lo que dice R1. Se mantiene la lectura de `georeference/1` solo para el cajetín (EPSG y datum), con la etiqueta «(de la georreferencia del modelo, no de un marco)».

## 5. Accesibilidad (criterios medibles)
- axe con 0 violaciones en los 6 estados, en tema claro y oscuro, a 1280×800 y 640×400 con la raíz en 24 px (reglas de v3).
- Contraste AA de las insignias, con los tokens existentes (ADR 0024); nada de colores nuevos.
- Todo operable con teclado: insignia, popover, selector de marco y copia.
- Los textos de coordenadas incluyen siempre la palabra «Local» o «(sin validar)» en el texto visible, no solo en el atributo ARIA.

## 6. Criterios de aceptación de E24b (se suman a la ficha E24)
1. **E2E por estado:** 6 paquetes fx, uno por estado, generados por `gen-visor-fx` con fixtures `survey-frame` válidos y EPSG sintéticos. Para cada uno:
   - texto de la insignia;
   - texto de la barra de coordenadas;
   - contenido de la copia al portapapeles;
   - las líneas de «Qué permite».
2. **Negativo de E/N/EL** en PENDIENTE, SIN y LOCAL: buscar `/\bE \d/` y `/\bN \d/` en `#barra-estado`, en la tabla de datos y en el portapapeles da 0 coincidencias.
3. **Negativo de exportación** en los 5 estados no validados: el botón está deshabilitado y no se genera ningún archivo.
4. **C1:** con dos versiones en marcos distintos y sin vínculo, el resultado es «No evaluado: marcos distintos»; con vínculo, la comparación se evalúa.
5. **Paridad de permisos:** la tabla del visor es idéntica a la del JSON exportado por el kernel (Vitest).
6. **Compatibilidad:** con `marcos[]` presente en estado EPSG_VALIDADO, las coordenadas de hoy quedan sin cambio numérico (dorado ≤ 1e-9 m). Lo que cambia en los E2E es solo el texto previsto en la tabla 4.4; Sonnet entrega la lista exacta de pruebas E2E cuyo texto esperado cambia, para que Opus la revise antes de actualizarlas.
7. **Fixture `georef_fx_validada.json`:** corregido para cumplir R2 (D-G2). Su prueba de excepción pasa a ser control negativo.
8. **Revisión de Opus** con capturas de los 6 estados × 2 temas.

## 7. Efecto sobre coordenadas, unidades y precisión
- **Números:** ninguno. Los marcos de ADR 0004 no cambian; solo se decide **qué** coordenada se muestra.
- **Coordenadas locales:** float64 en CPU, en metros relativos al origen del marco, sin transformación de CRS.
- **Vínculos:** la composición sigue la ficha E24, con paridad al kernel.

## 8. Decisiones del usuario (recomendación primero)
- **D-G1:** aprobar este diseño (E24a) como base de E24b.
- **D-G2:** corregir `georef_fx_validada.json` para que cumpla R2. Es un cambio en `contracts/fixtures` y requiere aprobación.
- **D-G3:** un marco activo con selector cuando hay varios (alternativa: superponer todos, que no se recomienda).
- **D-G4:** un paquete sin `marcos[]` se trata como PENDIENTE_DECLARAR (alternativa: conservar el comportamiento de hoy, con E/N/EL sin declaración). Esto cambia los textos esperados de los E2E del visor; la lista exacta la entrega E24b antes de tocarlos.
- **D-G5:** EPSG_VALIDADO también como botón con popover de detalle (hoy no lo es).


## Parte B. E24b, ficha ejecutable (NO implementada en el Encargo 23)

## E24b — el visor consume marcos y vínculos (implementa el diseño E24a)
Rama sugerida: `encargo-24-visor-marcos`. Fichas de referencia:
- `APP-INTERNA_ficha_E24a_diseno.md` (diseño aprobado: D-G1, D-G3, D-G4 y D-G5);
- `APP-INTERNA_ficha_E24-E25_visor.md` (tareas de E24b). El T1 de esa ficha queda **reemplazado** por la §4.8 de E24a, por D-G4.

| T | Archivos | Criterio medible | Verificación |
|---|---|---|---|
| T1 | `server/jej_paquete/visor_fx.py`, `armar.py` | Los paquetes fx traen `marcos[]` y `vinculos[]` con los fixtures existentes de `contracts/fixtures/georref/marco_*_fx.json` y `vinculo_fx.json`. `versiones[].marco_id` **solo si el contrato ya lo admite** (NV; si no lo admite, detenerse: sería un cambio de `project-package/1`). `gen-visor-fx` genera 6 variantes, una por estado (parámetro `?marco=` o carpetas fx; Sonnet propone y Opus aprueba antes de implementar). | `pixi run gen-visor-fx`, `pixi run test` |
| T2 | `web-viewer/src/app/permisos.ts` (nuevo, generado), `scripts/gen_visor_fx.py` o equivalente | Se genera desde `matriz_permisos.json`; Vitest de paridad contra un JSON exportado por `georref_estado.permisos` para los 6 estados | `pixi run test-visor` |
| T3 | `web-viewer/src/app/marcos.ts` (nuevo), `app.ts` | §4.1 de E24a: segmento «Marco» y selector accesible. §4.8: sin `marcos[]` → PENDIENTE_DECLARAR | Vitest y E2E |
| T4 | `app.ts` (insignia y popover) | §4.2 y §4.3 de E24a, con los textos exactos de la tabla. EPSG_VALIDADO también como botón (D-G5) | E2E y axe |
| T5 | `app.ts` (coordenadas, copia, tabla de datos, medición), `web-viewer/src/tabla/*` | §4.4 y §4.5 de E24a. Coordenadas locales con `escenaAProyectado` y el `Marco` existente, **sin tocar `geo-core`**. Si hace falta tocarlo, detenerse. | E2E negativo: 0 coincidencias de `/\bE \d/` y `/\bN \d/` en PENDIENTE, SIN y LOCAL (barra, tabla, portapapeles) |
| T6 | Exportación a SIG y C1 (`web-viewer/src/comparar/*`) | §4.6 de E24a. Exportación deshabilitada en 5 estados y sin generar archivo. C1 da «No evaluado: marcos distintos» sin vínculo, y evalúa con vínculo. | E2E |
| T7 | Composición del vínculo (fuera de `geo-core`, p. ej. `web-viewer/src/app/vinculo.ts`) | Paridad con el kernel ≤ 1e-9 m en float64 sobre `vinculo_fx.json` | Vitest |
| T8 **(aprobación humana del diff ANTES del commit)** | `contracts/fixtures/visor_fx/georef_fx_validada.json`; `server/jej_paquete/visor_fx.py` (quitar la nota de la excepción H2); `server/tests/kernel/test_georref_estado.py` | Diff propuesto abajo. La prueba de excepción pasa a: coherente **con** FX-MARCO-6 (EPSG_VALIDADO); incoherente **sin** marco (control negativo); incoherente con FX-MARCO-1 (control negativo). `armar.validar` aplica R2 también a este archivo. | `pixi run test` |
| T9 | E2E existentes del visor | Antes de cambiar cualquier texto esperado, Sonnet entrega la **lista exacta** de pruebas E2E afectadas, con el texto antes y después, y Opus la revisa. Solo cambian textos de la tabla 4.4 de E24a. La posición numérica no varía: dorado ≤ 1e-9 m en EPSG_VALIDADO. | `pixi run e2e-visor` |
| T10 | Capturas de los 6 estados × 2 temas, a 1280×800 y 640×400 con raíz 24 | Opus revisa el diseño (§0) y Sonnet aplica las correcciones | Revisión de Opus |
| T11 | `docs/INFORME_ENCARGO24.md`, ESTADO, CONTINUIDAD; `docs/visor/CONTRATO_FUNCIONAL.md` (función nueva, como máximo `VERIFICADA_AUTO`) | Formato habitual; nunca «sin regresiones» (ADR 0023) | `/verificar-cambios` completo (incluye `e2e-visor`) y el subagente `reviewer` |

### Diff propuesto para T8 (D-G2; requiere que el usuario apruebe este diff concreto antes del commit)
Respalda el fixture con el marco que ya existe, `FX-MARCO-6` (`contracts/fixtures/georref/marco_epsg_validado_fx.json`, EPSG sintético 987654, estado EPSG_VALIDADO). El origen, la rotación y el factor de escala no cambian, así que el visor dibuja igual.

```diff
-  "nombre": "FIXTURE marco sintético (control: marcado VALIDADO)",
+  "nombre": "FIXTURE georreferencia sintética respaldada por FX-MARCO-6 (EPSG_VALIDADO)",
   "tipo_coordenadas": {
-    "valor": "PENDIENTE",
-    "estado": "PENDIENTE"
+    "valor": "UTM_CUADRICULA",
+    "estado": "VALIDADO"
   },
   "crs_horizontal": {
-    "epsg": null,
-    "wkt": null,
-    "estado": "PENDIENTE",
-    "fuente": ""
+    "epsg": 987654,
+    "wkt": "FIXTURE: CRS sintético",
+    "estado": "VALIDADO",
+    "fuente": "FIXTURE: carta sintética"
   },
   "crs_vertical": {
-    "descripcion": "PENDIENTE",
+    "descripcion": "FIXTURE: datum vertical sintético",
     "epsg": null,
     "modelo_geoide": null,
-    "estado": "PENDIENTE",
-    "fuente": ""
+    "estado": "VALIDADO",
+    "fuente": "FIXTURE: carta sintética"
   },
   ...
   "validacion": {
     "estado": "VALIDADO",
-    "validador": "FIXTURE",
-    "fecha": "2026-12-09T00:00:00Z"
+    "validador": "U-0003",
+    "fecha": "2026-12-11T12:00:00Z"
   },
   ...
+  "estado_georreferencia": "EPSG_VALIDADO",
+  "marco_levantamiento_id": "FX-MARCO-6"
 }
```

`"UTM_CUADRICULA"` en `tipo_coordenadas` es [S]: es el valor del caso A con EPSG proyectado. Si el kernel exige otro valor para el caso A, Sonnet se detiene y avisa.

**Efectos de T8:**
- Cambia el SHA de `georef-validada.json` en el paquete fx, y `indice_sha256` se regenera con `gen-visor-fx`.
- El popover de EPSG_VALIDADO pasa a mostrar «EPSG horizontal: 987654» en vez de «—». Es un texto E2E que cambia y entra en la lista de T9.

**Efecto de E24b sobre coordenadas, unidades y precisión:**
- La aritmética no cambia (ADR 0004). Lo único nuevo es qué coordenada se muestra según el estado.
- Coordenadas locales en metros relativos al origen del marco, float64 en CPU.
- La composición del vínculo tiene paridad con el kernel ≤ 1e-9 m.
- El cliente nunca transforma CRS.

**Riesgos:**
- Muchos E2E con textos E/N/EL (magnitud NV): T9 obliga a revisar la lista antes de cambiar nada.
- `versiones[].marco_id` puede no existir en el contrato: T1 se detiene.
- `tipo_coordenadas` [S]: T8 se detiene si el kernel no lo acepta.

## Parte C. Ficha de referencia E24-E25 (tareas del visor)

# Fichas — E24 (G1-T10, el visor consume marcos) y E25 (fase 2 del encargo 21: capa «Fotos del vuelo») (Opus 5.5 · 2026-12-21 · solo planificación)

## Hechos de partida
- [H] Hoy el visor lee una sola georreferencia: `app.ts:314` carga `georef-validada.json` o `cfg.georeference`. Arma el `Marco` en `app.ts:376-377` (origen, rotación, factor de escala) y muestra el aviso «Georreferencia NO validada» si `validacion.estado` no es «VALIDADO» (`app.ts:421`, popover en la línea 1919). No conoce `marco_id`, `survey-frame/1` ni `frame-link/1`.
- [H] `project-package/1` ya trae las listas aditivas `marcos[]` y `vinculos[]` (ADR 0032), y `derivados_topo[]` y `qa_control[]` (ADR 0034). No trae vuelos.
- [H] El kernel ya deriva el estado (`georref_estado.derivar_estado`) y la matriz de permisos vive en `contracts/fixtures/georref/matriz_permisos.json` (ADR 0032 §3).
- [H] `MarcoEscena.proyectadoAWorld()` (`web-viewer/src/geo-core/marco-escena.ts`) ya convierte E/N/EL en m a world mm relativo al centro RTC. El ADR 0032 §5 compone el vínculo en un `Marco` nuevo **sin cambiar `geo-core`**.
- [H] El fixture `georef_fx_validada.json` (VALIDADO con `epsg` null) es una excepción a R2, fijada por prueba. G1-T10 la tiene que corregir (ESTADO, «Pendiente del usuario» H2).
- [S] Ni E24 ni E25 necesitan cambiar `geo-core`. Si en la implementación aparece la necesidad, se detiene y se pide aprobación.

---

## E24 — G1-T10: el visor consume marcos y vínculos

### 1. Objetivo y fuera de alcance
- **Objetivo:** el visor muestra el estado de georreferencia **derivado** del marco de cada levantamiento. Aplica la matriz de permisos: E/N/EL absolutos solo en VINCULADO, EPSG_DECLARADO y EPSG_VALIDADO, con aviso salvo el último. Compone el vínculo cuando existe.
- **Fuera de alcance:** el asistente web de declaración (T11, que pide wireframe), las fotos (E25) y cambios en `geo-core`.

### 2. Lo que se puede planificar ya y lo que no
| Parte | ¿Lista para implementar? | Falta |
|---|---|---|
| Carga de `marcos[]` y `vinculos[]` desde el paquete; elegir el marco activo | Sí, en tareas de abajo | — |
| Puerta de permisos por estado (formateo de E/N/EL, medición y exportación) | Sí: la matriz ya existe | — |
| Corregir la excepción R2 del fixture `georef_fx_validada.json` | Sí | Aprobación humana: el fixture vive en `contracts/fixtures/visor_fx` (D-G2) |
| **Diseño de la insignia, el popover y la barra de estado con 6 estados** | **No** | Ficha de diseño de Opus (§0): estados, textos y accesibilidad. Se redacta como E24a antes de E24b. |

### 3. Decisiones del usuario
- **D-G1:** el orden E24a (diseño, Opus) y luego E24b (implementación, Sonnet). Recomendación: sí.
- **D-G2:** aprobar el cambio de `georef_fx_validada.json` para que cumpla R2 (estado derivado coherente). Recomendación: aprobar.
- **D-G3:** con varios levantamientos en el paquete, el marco activo es el de la versión cargada, con un selector si hay más de uno. La alternativa es mostrar todos con aviso. Recomendación: un marco activo; lo detalla E24a.

### 4. Tareas E24b (Sonnet, tras aprobar E24a)
| T | Archivos | Criterio medible | Verificación |
|---|---|---|---|
| T1 | `web-viewer/src/app/marcos.ts` (nuevo) y `app.ts` | Lee `marcos[]` y `vinculos[]` y valida la forma mínima. Sin `marcos[]`, el comportamiento actual queda **idéntico**: control dorado con las capturas y el E2E existentes. | `pixi run test-visor`, `pixi run e2e-visor` |
| T2 | `web-viewer/src/app/permisos.ts` (nuevo) | La tabla de permisos se genera desde `matriz_permisos.json` en `gen-visor-fx`, no se escribe a mano. Prueba: los 6 estados × 4 acciones dan lo mismo que el kernel. | Vitest de paridad contra un JSON exportado por el kernel |
| T3 | `app.ts` (formateo de coordenadas, medición, exportación) | En PENDIENTE_DECLARAR, SIN_GEORREFERENCIA y LOCAL_DECLARADO no aparecen E/N/EL absolutos en ninguna superficie (barra, tooltip, tabla, exportación). Medir distancias sigue funcionando. | E2E negativo por estado |
| T4 | Composición del vínculo (fuera de `geo-core`) | `k' = kH·kL`, `θ' = θH + θL`, `origen' = H(origen L)`, `H0' = H0L + Δh`, con paridad numérica contra el kernel ≤ 1e-9 m en float64 sobre los fixtures `frame-link` | Vitest |
| T5 | Insignia y popover según E24a | Criterios de E24a | E2E y axe |
| T6 | `contracts/fixtures/visor_fx/georef_fx_validada.json` (D-G2) | Se quita la excepción R2 y su prueba de excepción pasa a ser control negativo | `pixi run test` |
| T7 | Informe y ESTADO | — | `/verificar-cambios` y el subagente `reviewer` |

**Efecto en coordenadas:** el marco espacial no cambia (ADR 0004). Hay una composición nueva solo para vínculos, con paridad al kernel. Ningún valor por omisión. El cliente nunca transforma CRS.

---

## E25 — Fase 2 del encargo 21: capa «Fotos del vuelo»

### 1. Objetivo
Mostrar en el visor los centros de foto de un candidato `jej.aerogeo-flight/1` como puntos en 3D. Solo cuando la compatibilidad vuelo-marco es `COMPATIBLE` y el estado del marco permite E/N/EL absolutos. En cualquier otro caso, la capa aparece deshabilitada con el motivo.

### 2. Qué depende de qué
| Necesita | Por qué | Estado |
|---|---|---|
| Fusionar el PR 33 | El contrato `aerogeo-flight-1`, el worker y `vuelo_marco.py` viven ahí | Pendiente del usuario |
| Aceptar el ADR 0045 (D-E5) | Construir el visor sobre un ADR solo propuesto contradice el proceso | Pendiente del usuario |
| E24 (G1-T10) | Sin marco activo y sin permisos por estado no hay dónde ubicar las fotos | Por hacer |
| Cambio aditivo en `project-package/1`: `vuelos_aerogeo[]` (ruta al candidato) | El visor solo lee el paquete | Aprobación humana (D-H1) |
| Ficha de diseño de Opus (E25a) | Símbolo, color por calidad con `calidad_listada`, leyenda, estado deshabilitado, accesibilidad | Por hacer |

### 3. Lo que se puede planificar ya
- **El contrato aditivo, propuesto para D-H1:**
  ```diff
  +    "vuelos_aerogeo": {
  +      "type": "array", "description": "Aditivo (ADR 0045, E25): rutas de jej.aerogeo-flight/1 (rol VUELO_AEROGEO_CANDIDATO). Un candidato nunca es una declaración.",
  +      "items": { "$ref": "#/$defs/ruta" }
  +    },
  ```
- **Armado (`server/jej_paquete/armar.py`):** si `compatibilidad(...) != COMPATIBLE`, el vuelo entra igual, pero el paquete registra el motivo. El visor no recalcula la compatibilidad, la lee.
- **Paso de coordenadas:** las fotos llegan en E/N/H en m del CRS declarado. Solo con `COMPATIBLE` coinciden con el proyectado del marco. Se usa `MarcoEscena.proyectadoAWorld()`, sin `geo-core` nuevo. La altura se usa tal cual: si el `tipo_altura` del vuelo difiere del datum vertical del marco, eso ya es `INCOMPATIBLE`.
- **Rendimiento:** un `THREE.Points` con atributos float32 relativos al RTC (ADR 0004). El tamaño de un vuelo real (cientos a pocos miles de fotos) es [E]; benchmark en `bench/` antes de cerrar.
- **Pruebas negativas previstas:**
  - candidato `INCOMPATIBLE`, `NO_VERIFICABLE` o `SIN_ENTREGA_PROYECTADA`: 0 puntos dibujados y motivo visible;
  - foto sin E/N: no se dibuja ni se inventa;
  - `calidad_listada = false`: nunca usa el color de «fija»;
  - estado del marco sin permiso de absolutos: la capa queda deshabilitada.

### 4. Decisiones del usuario
- **D-H1:** aprobar `vuelos_aerogeo[]` en `project-package/1`. Recomendación: aprobar cuando E24 esté fusionado.
- **D-H2:** qué muestra al hacer clic en una foto: nombre, calidad y E/N/H (según permisos). La miniatura de la foto queda fuera: requiere transportar imágenes del cliente. Recomendación: sin miniatura en E25.

**Efecto en coordenadas:** ninguna transformación de CRS; solo proyectado → escena con la función existente; float64 en CPU y float32 relativo a RTC en GPU.
