# Contrato funcional del visor reconstruido

El código original del visor Moly–CEN no existe en este equipo (solo `visor_3D_README.md`). Este documento convierte cada función del README en un contrato con un **estado de verificación**. Mientras no se recupere el original (decisión D1, `docs/INFORME_ENCARGO2.md`), **ninguna función puede declararse «sin regresiones»**: el máximo estado alcanzable es `VERIFICADA_AUTO`.

Estados: `ESPECIFICADA` → `AMBIGUA(S)` (hay una suposición [S]) → `RECONSTRUIDA` → `VERIFICADA_AUTO` (prueba automática con oráculo analítico) → `VERIFICADA_CONTRA_ORIGINAL` (ninguna todavía). `NO_IMPLEMENTADA` y `SIN_DATOS` (reconstruir exige datos que no existen).
Todo el modelo usado en las pruebas es **FIXTURE sintético** (línea FX-L1, 18 elementos); nada es un modelo real de L1–L4.
Las pruebas E2E están en `web-viewer/e2e/*.spec.ts` (Chrome real, WebGL por software); las unitarias, en `web-viewer/test/*.test.ts` y `server/tests/kernel/`. Protocolo de estabilidad y registro de corridas E2E (visor y gestión): `docs/PROTOCOLO_E2E.md`.

| ID | README | Función | Estado | Prueba / nota |
|---|---|---|---|---|
| F-2.1-carga | §2.1 | Carga con barra de progreso | VERIFICADA_AUTO | `carga.spec` (A3: 0 errores de consola, 18 elementos) |
| F-2.1-cache | §2.1 | Caché de hasta 3 modelos | VERIFICADA_AUTO | `cache.spec` (A10), `cache.test.ts` (LRU) |
| F-2.1-versiones | §2.1 | Versiones por línea | RECONSTRUIDA | Botones v1–v4; v3/v4 son copias FIXTURE para probar el caché. Los datos reales de versiones no existen |
| F-2.1-fusion | §2.1 | Fusión por capa con rango de caras por pieza | VERIFICADA_AUTO | `visor-puro.test.ts` (fusionar/buscarRango), `picking.spec` |
| F-2.1-picking | §2.1 | Picking BVH: clic → pieza original | VERIFICADA_AUTO | `picking.spec` (A4: 6/6). BVH con `indirect: true` (sin reordenar índices) |
| F-2.1-terreno | §2.1 | TIN, curvas, ortofoto, planta 2D | SIN_DATOS | Solo hay un plano de terreno FIXTURE para probar «ignorar fondo» |
| F-2.1-sombras | §2.1 | Sombras e iluminación | AMBIGUA(S) | Solo luz hemisférica y direccional, sin sombras |
| F-2.2-raton | §2.2 | Rueda, central, Shift, doble clic | VERIFICADA_AUTO (parcial) | `nav.spec` (rueda, orbitar, Shift+arrastre). Sensibilidades [S] |
| F-2.2-viewcube | §2.2 | ViewCube (26 zonas) y home | VERIFICADA_AUTO (parcial) | `visor-puro.test.ts` (26 zonas), `nav.spec` (home) |
| F-2.2-atajos | §2.2 | Z, F, 1, 2, 3, 0, P, M, X, H, ? | VERIFICADA_AUTO | `nav.spec`, `capas.spec`. «Iso SO» = cámara en (−E, −N, +Z) [S]; Frontal = al sur mirando al norte [S]; Lateral = al este [S] |
| F-2.2-coordenadas | §2.2 | E/N/EL bajo el cursor | VERIFICADA_AUTO | `estado.spec` (±1 mm sobre un vértice). Con snap activo, como un CAD |
| F-2.2-medir | §2.2 | Medición 3D, horizontal, ΔE, ΔN, ΔZ y pendiente | VERIFICADA_AUTO | `medicion.spec` (A5 ±0,05 mm), `visor-puro.test.ts`. Pendiente = ΔZ/horizontal |
| F-2.3-info | §2.3 | Info de pieza (`meta.d`) y resaltado | VERIFICADA_AUTO | `picking.spec` (propiedades). El contenido de `d` es dato (aquí FIXTURE) |
| F-2.3-agrupada | §2.3 | Selección agrupada (válvula completa) | AMBIGUA(S) | El criterio original se desconoce: se reemplaza por un `grupo` explícito en el manifiesto. Venteo y pernería: SIN_DATOS |
| F-2.3-rayosx | §2.3 | Rayos X | VERIFICADA_AUTO | `capas.spec` (opacidad ≤ 0,3 en las 5 capas). Opacidad [S] |
| F-2.4-vistas | §2.4 | Vistas guardadas | VERIFICADA_AUTO (mecanismo) | `nav.spec` (A8: ±1 mm). Las vistas reales (`V`) no existen; las del FIXTURE vienen de `scene-config/1` en E/N/EL |
| F-2.5-capas | §2.5 | Capas por material | VERIFICADA_AUTO (mecanismo) | `capas.spec` (A9). Colores/etiquetas reales: SIN_DATOS |
| F-2.6-planos | §2.6 | Visor de planos 2D | NO_IMPLEMENTADA | Imágenes inexistentes |
| F-2.7-boceto-ruta | §2.7 | Boceto: Ruta con diámetro | VERIFICADA_AUTO | `boceto.spec` (A11), `boceto.test.ts` |
| F-2.7-boceto-nota | §2.7 | Boceto: Nota | RECONSTRUIDA | `boceto.test.ts` (modelo). Los campos de Nota no salen en §5 [S] |
| F-2.7-boceto-otros | §2.7 | Soporte, Flujo, Corte, Borrar pieza | NO_IMPLEMENTADA | Fuera de alcance |
| F-2.7-snap | §2.7 | Snap Auto/Eje/Superficie | AMBIGUA(S) | Prioridad vértice > eje > cara y radio de 12 px [S]. El eje sale del manifiesto en float64 |
| F-2.7-plano | §2.7 | Plano de trabajo A/H/V | AMBIGUA(S) | `visor-puro.test.ts`. H = a la cota del último punto; V = vertical que contiene el último tramo; A = superficie o, si no, H [S] |
| F-2.7-restricciones | §2.7 | E, N, Z, ⟂, Orto | AMBIGUA(S) | `visor-puro.test.ts`. ⟂ = perpendicular en planta al tramo anterior; Orto = eje dominante de la cuadrícula [S] |
| F-2.7-entrada | §2.7 | Entrada numérica (`3.5`, `-1%`, `EL 99.9`, `dE dN dZ`, `E N EL`) | VERIFICADA_AUTO | `visor-puro.test.ts` (19 válidas, 7 inválidas), `marcos.test.ts` y `coordenadas-locales.spec.ts` (regla local). `3.5` = largo 3D hacia el cursor [S]; triple con |E| > 1e5 o prefijo `@` = absoluto [S]. En coordenadas locales el absoluto exige `@` y una terna sin `@` con algún componente > 1e5 se rechaza (E24b-E, M4) |
| F-2.7-edicion | §2.7 | Backspace, Enter, Esc, lista, localStorage por línea | VERIFICADA_AUTO | `boceto.test.ts`, `boceto.spec` |
| F-2.7-pendiente | §2.7 | Pendiente predefinida | AMBIGUA(S) | Lista de valores del selector (0, ±0,5, −1, −2, +1 %) es de conveniencia, no un parámetro de ingeniería |
| F-5-formato | §5 | JSON del boceto | VERIFICADA_AUTO | Valida contra `contracts/schemas/sketch-1.schema.json` (README §5 literal + bloque `_jej`) |
| F-2.8-movil | §2.8 | Móvil/iPad | NO_IMPLEMENTADA | Solo `pixelRatio ≤ 1,5` |
| F-2.9-offline | §2.9 | HTML sin conexión | NO_IMPLEMENTADA | Se reemplaza por PWA en una etapa posterior |
| F-3.1-contrato | §3.1 | Contrato `{url, meta{m,d}}` y prefijos de nodo | VERIFICADA_AUTO | Manifiesto + `meta.json`; el nombre de nodo es una etiqueta (la identidad es `extras.jej_id`: GLTFLoader «sanea» los nombres) |
| F-3.2-coordenadas | §3.2 | GLB Y-up mm → escena Z-up → UTM m | VERIFICADA_AUTO | `geo.test.ts` (golden), `visor-puro.test.ts` (rotación X +π/2 ≡ `glbAEscena`), kernel A2 (±0,01 mm). **EPSG/datum sin declarar (C-15)**: la barra muestra «sin dato» |
| F-3.2-georef | §3.2 | Aviso de georreferencia | VERIFICADA_AUTO | `estado.spec` (A6) |
| F-3.2-estados-georef | §3.2 (ADR 0032) | Seis estados de georreferencia por levantamiento (PENDIENTE_DECLARAR, SIN_GEOREFERENCIA, LOCAL_DECLARADO, VINCULADO, EPSG_DECLARADO, EPSG_VALIDADO); sin estado absoluto el visor no muestra E/N/EL | RECONSTRUIDA | `marcos-estados.spec`, `marcos.test.ts`, `comparables.test.ts`. No pasa a VERIFICADA_AUTO mientras `e2e-visor` esté en rojo (`docs/INFORME_ENCARGO24.md`) |

## Funciones v2, ajenas al README original
Encargo «Visor v2» (rama `encargo-9-visor-v2`). **No existen en el README del visor original**: no tienen original contra el que verificarse, así que su techo es `VERIFICADA_AUTO` y no implican paridad con ningún producto comercial. Cada una se apaga sin dejar rastro: con todas apagadas, el lienzo mide 760×692 y `renderer.info` da 5 llamadas, 1582 triángulos y 5 geometrías en FX-L1 v1 (línea base medida sobre `main`; `v2-paneles.spec`). Efecto sobre coordenadas de todas: ninguno.

| ID | Función | Estado | Evidencia y suposiciones |
|---|---|---|---|
| F-v2-pestanas | Pestañas ARIA (izq.: Capas, Vistas, Estructura; der.: Propiedades, Medición, Boceto, Leyenda) y DOM por `textContent` | VERIFICADA_AUTO | `v2-paneles.spec` (roles, tabindex itinerante, flechas/Inicio/Fin; negativo: `<img onerror>` en una propiedad queda como texto) |
| F-v2-estructura | Árbol capa → grupo → elemento por `jej_id`, búsqueda y sincronía con el picking | VERIFICADA_AUTO | `arbol.test.ts`, `v2-estructura.spec` (18 hojas; «zzz» da 0 filas; `jej_id` duplicado = error visible). La válvula V1 cuelga de dos capas [S: se muestra en cada capa de sus piezas] |
| F-v2-coloreo | Coloreo por atributo (color Uint8 por vértice) y leyenda con rango, unidad, conteo y «sin dato» | VERIFICADA_AUTO | `coloreo.test.ts` (oráculo a mano), `v2-color.spec` (píxeles idénticos al apagar). Clases numéricas por cuantiles de los datos visibles (5), sin cortes constantes [S: 5 clases] |
| F-v2-corte | Caja de sección E/N/EL (m) con picking, snap y medición filtrados | VERIFICADA_AUTO | `caja.test.ts` (marco rotado, ±1 mm por cara), `v2-corte.spec` (mín > máx rechazado con 0 planos; con el corte apagado picking 6/6 y medición ±0,05 mm) |
| F-v2-medicion-multiple | Mediciones M1..Mn con rótulo, borrado y copia en formato técnico | VERIFICADA_AUTO | `multiple.test.ts`, `v2-medicion.spec`. `medir()` no se modificó |
| F-v2-comparar-c1 | Comparación C1 v1↔v2 con color, símbolo (+ − Δ ↔ =), texto y tabla enlazada | VERIFICADA_AUTO | `c1.test.ts` (mutantes cruzados con el esquema `comparison-1`), `v2-comparar.spec`, `test_c1_visor_fx.py`. La tolerancia `c1_tol_pos_mm` = 10 mm es FIXTURE (`scripts/datos_fx/c1_tolerancia_fx.json`), **pendiente de validar por el usuario**. Cada comparación declara «qué NO demuestra» |
| F-v2-vistas-usuario | Vistas del usuario con miniatura 160×90 en `localStorage` | VERIFICADA_AUTO | `vistas-usuario.test.ts`, `v2-vistas.spec` (corrupto → lista vacía + aviso; cuota → mensaje y se conservan las previas). Persisten por navegador, no por usuario |
| F-v2-versiones | Línea de versiones con reloj de diseño y procedencia, o «sin dato» | VERIFICADA_AUTO | `versiones.test.ts`, `v2-versiones.spec`. v3 y v4 se declaran «copia FIXTURE» |
| F-v2-presentacion | Modo presentación (T): sin paneles, la insignia de georreferencia visible, Esc sale | VERIFICADA_AUTO | `v2-presentacion.spec` (en presentación las teclas de boceto, medir y paneles no actúan) |
| F-v2-a11y-rendimiento | axe con cada pestaña abierta en ambos temas; indicadores deterministas | VERIFICADA_AUTO | `v2-a11y-rendimiento.spec`: `renderer.info` igual a la base tras los ciclos; cambio de pestaña p95 ≤ 300 ms; heap: mediana de 3 bloques de 20 ciclos (tras calentamiento fijo y GC doble por medición) dentro de ±5 % (protocolo de la ficha `docs/ux/FICHA_FLAKY_E2E_VISOR.md`, 2026-12-14; límite declarado: un escalón espontáneo de V8 de ≈260 KB (≈4 %) puede caer en cualquier bloque; el protocolo no detecta fugas <5 % por bloque ni escalones >10 % repartidos entre dos bloques; la prueba que lo documentaba se eliminó por medir ruido de V8 y no código del visor; una fuga por ciclo sí se detecta; mediciones previas al protocolo: coloreo+corte +1,8 %, comparación +0,4 %; ver residuo en `docs/INFORME_ENCARGO6.md`). No hay umbral de fps: el WebGL de las pruebas es por software |

## Teclas que cambian de significado en modo boceto
`H` = plano horizontal (fuera del boceto, ocultar paneles) y `Z` = restricción de eje Z (fuera, zoom extensión); `T` = presentación (solo fuera del boceto); `A/V` plano, `E/N` restricción, `O` orto, `Q` perpendicular, `Tab` entrada numérica. Está documentado en la ayuda (`?`).

## Sobre `VERIFICADA_CONTRA_ORIGINAL`
Queda **fuera de alcance**: el usuario confirmó (2026-12-09) que el original no es recuperable. Este contrato es la especificación definitiva; las filas `AMBIGUA(S)` se cierran con una sesión corta con usuarios del visor antiguo.
