# Informe Encargo 24 (E24b): marcos de levantamiento en el visor

Rama `encargo-24-visor-marcos` desde `origin/main` (`9fa6ac0`). Ficha: `docs/ux/FICHA_E24_VISOR_MARCOS.md`, Parte D. Implementa `claude-sonnet-5-6`. Sin push ni PR.

**Estado (vigente, §9): E24b-D y E24b-E aplicadas; M4 cerrado. Falta una corrida completa de `e2e-visor` sobre el último commit (no se corrió: había otro pytest activo).** §4 y las fallas que describe son la historia de la primera ronda. No se afirma «sin regresiones» (visor reconstruido, ADR 0023).

## 1. Decisiones del usuario (respondidas en el chat, «Aprobar los tres», y transmitidas por el coordinador)
- **U1 = A.** R2 se aplica a toda georreferencia solo cuando el paquete declara `marcos`. T8 queda cumplido con esta decisión registrada.
- **U2 = A.** Una georreferencia que no dice su marco, en un paquete con `marcos[]`, se trata como `PENDIENTE_DECLARAR` y avisa. **Cambia lo aprobado en E24a §4.1** (usar el primero de `marcos[]`).
- **T9.** Autorizada solo la tabla T9 de la Parte D.

## 2. Qué se hizo
- T8 y T2/T7: FIXTURE validado coherente con FX-MARCO-6 (diff aprobado en `contracts/fixtures/visor_fx/georef_fx_validada.json`, único cambio en `contracts/`), tabla de permisos generada y vínculo con paridad al kernel.
- T1: `armar_fx(variante=…)`, siete variantes de datos y R2 sobre las georreferencias de paquetes con marcos.
- T3 a T6: segmento «Marco» y selector, insignia y popover en los seis estados, coordenadas según permiso (barra, copia, medición, corte, propiedades, coloreo, boceto) y guardia de marcos en C1. No se creó ningún comando de exportación a SIG.
- T9: los cambios de la tabla.
- T10: `e2e/capturas-marcos.spec.ts`, 27 capturas en `web-viewer/capturas/marcos/` (sin versionar). **Pendiente la revisión de Opus.**

Precisiones de diseño fijadas por Opus: un marco sin vínculo con el del modelo aparece deshabilitado en el selector; donde E24a escribe «—» se usa «sin dato»; el selector reutiliza `abrirMenu` (`role=menu`) en vez de un listbox.

Ajuste propio: el popover limita su alto al espacio sobre la insignia (a 640×400 con raíz de 24 px el título quedaba fuera de la ventana).

## 3. Coordenadas, unidades y precisión
- ADR 0004 sin cambio: float64 en CPU; no se toca GPU ni RTC; `geo-core`, `reglas.py` y esquemas sin cambios. El cliente no transforma CRS; el vínculo es la similitud del ADR 0032.
- Efecto visible: los datos por defecto (marco FX-MARCO-1) pasan de E/N/EL a x/y/z locales en metros (D-G4).
- Lo interno (mediciones, boceto y vistas guardadas, ganchos `__jej`) sigue en el marco del modelo. Distancia 3D, horizontal y pendiente salen siempre de él.
- Paridad con el kernel ≤ 1e-9 m (vínculo, también con marco rotado y escalado).

## 4. Verificación y fallas abiertas
| Comando | Resultado | Pruebas | Observación |
|---|---|---|---|
| `pixi run lint` | verde | — | ruff, esquemas, tsc |
| `pixi run test` | verde | pytest 1614 (11 omitidas, 2 fuera de selección); Vitest 719 | línea previa de la rama: 1599 y 697 |
| `pixi run e2e` | verde | 2 (7 omitidas) | |
| `pixi run build-visor` | verde | — | no deja fixtures cambiados |
| `e2e-visor` completa | **roja** | 401 pasan, 27 fallan (428) | corrida antes de U2, T9 y el ajuste del popover |
| Especificaciones de la tabla T9, después de aplicarla | 118 pasan, 3 fallan | | las 3 están fuera de la tabla |
| Especificaciones nuevas (`marcos-estados`, `v2-comparar*`) | verde | 49 | |
| `a11y-v3` con `--timeout=600000` | verde | 5 | con 60 s exceden el tiempo en este equipo |

La suite completa **no** se repitió después de los últimos cambios.

### Fallas fuera de la tabla T9 (no se cambió nada)
**A. Pruebas que esperan E/N/EL con los datos por defecto (hoy locales).** Propuesta: abrir con `&georef=validada`, sin tocar valores esperados.

| Archivo:línea | Antes (esperado) | Después (obtenido) | Cambio propuesto |
|---|---|---|---|
| `corte-panel.spec.ts:67` | `#corte-e_min_m` cumple `/^\d+,\d{3}$/` | `-10,000` | `abrir` de la línea 64 |
| `v2-corte.spec.ts:125` | mensaje contiene `E:` | `x: el mínimo (10)…` | `abrir` de la línea 114 |
| `v2-medicion.spec.ts:76` | textarea igual a `__jej.mediciones().texto` (modelo, E/N/EL) | textarea en x/y/z | `abrir` de la línea 69 |
| `v2-color.spec.ts:16` | «99.05 a 99.25 m n = 3» … «99.85 a 99.95 m n = 2» | «-0.95 a -0.75 m n = 3» … «-0.15 a -0.05 m n = 2» | `abrir` de la línea 13 |

**B. Diseño (vuelve a Opus): la barra de estado ocupa dos líneas a 1280×800.**

| Archivo:línea | Antes | Después |
|---|---|---|
| `shell.spec.ts:23` | alto de `#barra-estado` 28 | 48,375 |
| `ux.spec.ts:64` | alto del lienzo 644 | 623,625 |
| `v2-paneles.spec.ts:9` | lienzo 692×644 | menor alto |
| `v2-presentacion.spec.ts:38` | lienzo igual a la línea base | menor alto |
| `shell.spec.ts:273` (cómoda 1024×768) | área >= 80,0 % | 79,9 % |
| `mensajes.spec.ts:216` | consola sin errores | `ResizeObserver loop completed with undelivered notifications` [S: mismo origen] |

**C. Entorno.** `carga.spec.ts:30` (puerto 5184) y `a11y-v3.spec.ts:20` (tiempo).

## 5. Límites
- Barra de estado más larga: a 1280×800 puede ocupar dos líneas (fallas de §4). Es de diseño.
- Boceto y vistas guardadas se almacenan por línea, sin marco: con marcos distintos entre versiones pueden quedar mal ubicados (ya ocurre con georreferencias distintas).
- Las restricciones E/N/Z del boceto siguen los ejes del marco del modelo; con rotación distinta de 0 no coinciden con x/y locales.
- La C1 con vínculo es un FIXTURE: el GLB de v2 no se regenera en el marco 5 y «Ver B» no colorea.
- E2E corrido en el puerto 5184 con una configuración temporal (no versionada), porque otra sesión ocupaba el 5174. `carga.spec` fija 5174 y por eso falla solo en esa configuración.
- «Sin E ni N» no cubre el portapapeles de la barra en E2E; la coordenada copiada es la misma que se muestra.

## 6. Revisión de diseño (Opus 5.6), B2-bis y U3

Ejecutor: claude-sonnet-5-6. Reemplaza lo que §4 y §5 dicen sobre fallas abiertas, barra de dos líneas y suite completa.

| Punto | Estado |
|---|---|
| B1 barra en una línea | `e2e/barra-una-linea.spec.ts`: 1 línea y 28 px en datos por defecto y seis estados; con cursor la corrida completa midió 1 línea en los siete casos (la prueba admite 2 en estados absolutos); control negativo |
| B2 y B2-bis | El aviso agrupado (B2) no bastó. La sonda confirmó la causa: `escena.ts` → `nav.aplicar` → `alCambiarCamara` repintaba la barra dentro del `ResizeObserver` del lienzo (5 de 5 con error; 0 de 5 cortando la cadena). Ahora la barra se repinta en el frame siguiente: sonda 0 errores, `mensajes` «volver de raíz 24» 10 de 10. Sonda borrada; no se filtró el mensaje |
| B3 | Sufijo del marco destino en VINCULADO, con Vitest |
| M1 | «Cerrar» visible al abrir en los seis estados |
| M2 | Aplicado; sin prueba específica de que el resultado quede dentro del dock |
| M3 | Aplicado en la línea de comandos, con Vitest; el diálogo de ayuda (`app.ts`) sigue diciendo E N EL / dE dN dZ |
| M5 | Aplicado; no comprobado visualmente |
| B4 | 35 capturas en `web-viewer/capturas/marcos/`, generadas después de B2-bis. **Falta la revisión de Opus** |
| B5 | `pixi run e2e-visor` en el puerto 5174: 447 passed (18,4 min), incluidos `a11y-v3` y `carga.spec` con sus tiempos normales |

**U3 (autorizado por el usuario en chat, «Autorizar U3», transmitido por el coordinador):** en `corte-panel:64`, `v2-corte:114`, `v2-medicion:69` y `v2-color:13` cambió solo el `abrir` a `linea=FX-L1&v=1&georef=validada`; nuevo `e2e/coordenadas-locales.spec.ts` con cuatro gemelas.

**Verificación final:** `pixi run lint` verde; `pixi run test` 1614 pytest (11 omitidas, 2 fuera de selección) y 721 Vitest; `pixi run e2e` 2 pasadas, 7 omitidas; `pixi run build-visor` verde sin fixtures cambiados; `e2e-visor` 447 pasadas. Sonda, `mensajes` y capturas se corrieron en el puerto 5184 con una configuración temporal (borrada) para dejar libre el 5174.

**Límite M4:** en local, una terna cuyo primer valor supera 100000 se toma como punto absoluto LOCAL (`sketch/entrada-numerica.ts:50`): pegar E/N/EL deja el punto a cientos de km. Requiere ficha propia.

**Hallazgos del `reviewer` sin corregir (vuelven a Opus):** ningún cambio sin autorización; (media) no hay E2E que compruebe los valores mostrados o copiados en VINCULADO con el vértice conocido (T5); (baja) `vinculoValido` (`app/marcos.ts`) no exige parámetros finitos ni la forma de `puntos[]`, por lo que un vínculo mal formado daría NaN en vez de «Sin declarar»; (baja) `georef-popover.spec.ts` comprueba etiquetas y ya no los valores de EPSG y datum; (baja) el diálogo de ayuda citado en M3.

**Archivos tocados:** `git diff --stat origin/main...HEAD`. Principales: `web-viewer/src/app/{app,marcos,permisos,vinculo}.ts`, `src/comparar/marcos.ts`, `src/ui/estilos.css`, `scripts/gen_visor_fx.py`, `server/jej_paquete/armar.py`, pruebas en `server/tests/`, `web-viewer/{test,e2e}/`, y el fixture aprobado de `contracts/`.

## 7. Correcciones E24b-C (revisión de Opus: aprobado con correcciones)

Ejecutor: claude-sonnet-5-6. Cierra los hallazgos del `reviewer` citados en §6.

| Tarea | Estado |
|---|---|
| T1 E2E de VINCULADO | Barra, copia y medición contra `vinculo_kernel.json`; control negativo en EPSG_DECLARADO. Mutación temporal (`marcoDeVista` devuelve null): la prueba falla («248.641,745» esperado, «300.000,000» obtenido); revertida |
| T2 forma del vínculo | `vinculoValido` exige parámetros finitos, escala en (0,9; 1,1), uso de cada punto, RMS y máximos de comprobación; negativos y positivos en Vitest. No replica todo el esquema (mínimo de puntos, rangos de rotación y de RMS) |
| T3 comparación a la vista | Desplaza hasta `#cmp-marcos`; E2E a 1280×800 con contraprueba |
| T4 ayuda en local | «dx dy dz» y «@x y z» en la ayuda y en el mensaje del primer punto; popover con valores de EPSG y datum |
| T5 diagnóstico | **Confirmado; no se corrigió** (medidas abajo) |

**M5 (definición):** los identificadores de marco no se parten entre líneas en el popover (`.sin-corte`).

**T5, medidas a 640×400 con raíz de 24 px** (sonda temporal, borrada):

| Estado | Cursor | `#barra-estado` | `#lienzo` alto | Vértice en pantalla | `#estado-coord` |
|---|---|---|---|---|---|
| VINCULADO | antes | 139,3 | 68,7 | (303,3; 177,9) | «sin dato», ancho 314,7 |
| VINCULADO | 1.er movimiento | 166,6 | 41,4 | (310,1; 166,8) | coordenada «(sin validar)», ancho 580,6 |
| VINCULADO | 2.º movimiento, sobre el punto original | 139,3 | 68,7 | (303,3; 177,9) | «sin dato» |
| EPSG_DECLARADO | antes | 126,6 | 81,4 | (300,4; 183,0) | «sin dato» |
| EPSG_DECLARADO | 1.er movimiento | 153,9 | 54,1 | (306,9; 172,0) | coordenada «(sin validar)» |
| EPSG_DECLARADO | 2.º movimiento | 126,6 | 81,4 | (300,4; 183,0) | «sin dato» |

Los valores a +300 ms son iguales a los inmediatos. La coordenada larga agrega 27,3 px a la barra, el lienzo se achica y el vértice se corre; el movimiento siguiente cae fuera de la geometría y la barra vuelve a su alto anterior. Es un defecto de la interfaz, no de la captura: no se tocó `conCursor`.

**Verificación:** `pixi run lint` verde; `pixi run test` 1614 pytest (11 omitidas, 2 fuera de selección) y 727 Vitest (731 tras agregar los cuatro negativos que pidió el `reviewer`); `pixi run build-visor` verde; `e2e-visor` 452 pasadas en el puerto 5174; 35 capturas regeneradas (`c1-no-evaluada.png` muestra ambos marcos). Sin cambios en `contracts/` ni `src/geo-core/` en esta ronda.

**Límites:** en el E2E de medición el valor esperado usa `aplicarVinculo` (su paridad con el kernel la fija `test/vinculo.test.ts`); el control negativo de EPSG_DECLARADO comprueba la copia, no la medición. M4 sigue abierto (ficha aparte, decisión del usuario).

## 8. E24b-D: la coordenada ya no mueve el lienzo

Ejecutor: claude-sonnet-5-6.

- **Cambio** (`app.ts`, `retenerAlto`): la barra puede crecer al aparecer una coordenada, pero no se achica solo porque desaparezca. El alto se libera al cambiar ancho, tamaño de raíz, selección, modelo, modo, marco, EPSG, datum, insignia o presentación; no se retiene en presentación ni con nivel fijado por prueba.
- **Pruebas:** `e2e/barra-estable.spec.ts` (VINCULADO y EPSG_DECLARADO a 640×400 raíz 24: lienzo estable en seis posiciones, liberación al seleccionar, sin errores de consola, control negativo). `capturas-marcos.spec.ts` vuelve a apuntar al vértice tras el crecimiento; `barra-cursor-VINCULADO-640x400-raiz24.png` muestra E, N, EL con «(sin validar)».
- **Verificación:** `pixi run lint` verde; `pixi run test` 1614 pytest y 731 Vitest; `pixi run build-visor` verde; 35 capturas; `e2e-visor` completa en el puerto 5174: **455 pasan, 1 falla** por tiempo, `a11y-v3.spec.ts:20` T14 (light, comoda), «Tearing down "context" exceeded the test timeout of 60000ms» (sin aserción fallida). Repetida sola pasa en 1,4 min (la segunda repetición la cortó el límite de mi comando, no la prueba). Equipo compartido con pruebas de AeroGeo [S: causa del tiempo]. No se cambió ningún umbral. El criterio «0 fallas» no quedó demostrado en una sola corrida. `barra-una-linea`, `barra-nivel`, `mensajes` y `v2-presentacion` pasaron.
- **Límites:** se mantiene el primer salto de 27,3 px; a 640×400 con raíz 24 el lienzo en VINCULADO queda en unos 41 px hasta que cambie selección, modo, marco o tamaño.
- **Para el corte 6:** mover el cursor no debe cambiar repetidamente el tamaño del lienzo.
- **Hallazgos del `reviewer` (apto con observaciones), sin corregir:** (media, por lectura, no reproducido) la clave usa el texto de `#estado-sel`, que cambia con el nivel («ninguna» / «Sin selección»); con ancho >= 72 rem, si la coordenada sube de nivel 0 a 1 y cambia el número de líneas, el alto podría liberarse y volver a oscilar; propuesta: usar la selección cruda y probar cerca de 72–80 rem. (bajas) `barra-estable` cubre solo el ancho angosto y no afirma que hubiera alto retenido antes de liberar; la segunda espera de `conCursor` puede cumplirse con el texto anterior.

**Corrección posterior (observación media del `reviewer`):** la clave que libera el alto usa ahora la selección cruda (`this.seleccion.join()`), no el texto de `#estado-sel`. **La oscilación que describía la observación no se pudo reproducir, así que no se agregó prueba** (sonda temporal, borrada, en VINCULADO y EPSG_DECLARADO): entre 1152 y 1296 px (72 a 81 rem) la barra nunca está en nivel 0, con o sin coordenada; el paso de nivel 0 a 1 ocurre recién cerca de 1680-1760 px, siempre en una línea de 28 px, sin cambio de alto. Verificado: lint verde, 731 Vitest, pytest 1614, `build-visor` verde y 120 pruebas dirigidas en 5184 (`barra-estable`, `barra-una-linea`, `barra-nivel`, `barra-estado`, `shell`, `mensajes`, `v2-presentacion`). Incidente: corté `pixi run test` por un límite de tiempo propio durante `npm ci`, lo que dejó `node_modules` incompleto en este worktree; se repuso con `pixi run npm-ci` y se repitieron las comprobaciones.

## 9. E24b-E: M4 cerrado (decisión del usuario: opción A)

Ejecutor: claude-sonnet-5-6.

- **Regla, solo en coordenadas locales** (PENDIENTE_DECLARAR, SIN_GEOREFERENCIA, LOCAL_DECLARADO): «@x y z» es absoluto local; una terna sin «@» con los tres valores <= 100000 en valor absoluto se rechaza como primer punto (mensaje de siempre) y después es incremento; con algún valor > 100000 se rechaza siempre, sin agregar puntos ni mover el cursor y conservando el texto. No se convierten E N EL.
- **Archivos:** `web-viewer/src/app/marcos.ts` (`faltaArroba`, ayuda local), `app.ts` (`aplicarEntradaNumerica`), `test/marcos.test.ts`, `e2e/coordenadas-locales.spec.ts`, `e2e/boceto.spec.ts:80,108` («300000 6000000 100» pasa a «@0 0 0», autorizado), `docs/visor/CONTRATO_FUNCIONAL.md`. Sin cambios en `entrada-numerica.ts`, `contracts/` ni `geo-core`.
- **Verificación:** `pixi run lint` verde; `pixi run test` 1614 pytest y 732 Vitest; `pixi run build-visor` verde; `coordenadas-locales` y `boceto` en 5184. Mutación temporal (`faltaArroba` siempre false): falla 1 prueba de Vitest y 1 e2e; revertida. `reviewer`: apto con observaciones.
- **`e2e-visor` completa: no corrida** sobre este estado, porque había pytest de otro proyecto activo. La última completa es la de §8 (455 pasan, 1 excede el tiempo), anterior a la corrección de la clave y a E24b-E.
- **Actualización 2026-12-22 (commit `4591c26`):** `e2e-visor` completa corrida después, con el equipo libre: 459 pasan de 459 (15,6 min). El árbol quedó sin cambios. Reemplaza el pendiente del punto anterior.
- **Efecto en coordenadas:** cambia qué entradas se aceptan en local; no cambian transformaciones, unidades ni precisión.
- **Límites:** «EL 2242» en local se toma como z = 2242 m; las ternas pequeñas sin «@» son incremento; los puntos lejanos ya guardados en el navegador no se corrigen; la prueba no afirma que el cursor del boceto no se mueva (se cumple por lectura).
- **Hallazgo fuera de ficha, requiere decisión aparte:** la copia entrega valores como `100.000` que la línea de comandos rechaza por ambiguos (`sketch/entrada-numerica.ts:33`).

