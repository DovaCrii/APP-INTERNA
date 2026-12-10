# Contrato funcional del visor reconstruido

El código original del visor Moly–CEN no existe en este equipo (solo `visor_3D_README.md`). Este documento convierte cada función del README en un contrato con un **estado de verificación**. Mientras no se recupere el original (decisión D1, `docs/INFORME_ENCARGO2.md`), **ninguna función puede declararse «sin regresiones»**: el máximo estado alcanzable es `VERIFICADA_AUTO`.

Estados: `ESPECIFICADA` → `AMBIGUA(S)` (hay una suposición [S]) → `RECONSTRUIDA` → `VERIFICADA_AUTO` (prueba automática con oráculo analítico) → `VERIFICADA_CONTRA_ORIGINAL` (ninguna todavía). `NO_IMPLEMENTADA` y `SIN_DATOS` (reconstruir exige datos que no existen).
Todo el modelo usado en las pruebas es **FIXTURE sintético** (línea FX-L1, 18 elementos); nada es un modelo real de L1–L4.
Las pruebas E2E están en `web-viewer/e2e/*.spec.ts` (Chrome real, WebGL por software); las unitarias, en `web-viewer/test/*.test.ts` y `server/tests/kernel/`.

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
| F-2.7-entrada | §2.7 | Entrada numérica (`3.5`, `-1%`, `EL 99.9`, `dE dN dZ`, `E N EL`) | VERIFICADA_AUTO | `visor-puro.test.ts` (19 válidas, 7 inválidas). `3.5` = largo 3D hacia el cursor [S]; triple con |E| > 1e5 o prefijo `@` = absoluto [S] |
| F-2.7-edicion | §2.7 | Backspace, Enter, Esc, lista, localStorage por línea | VERIFICADA_AUTO | `boceto.test.ts`, `boceto.spec` |
| F-2.7-pendiente | §2.7 | Pendiente predefinida | AMBIGUA(S) | Lista de valores del selector (0, ±0,5, −1, −2, +1 %) es de conveniencia, no un parámetro de ingeniería |
| F-5-formato | §5 | JSON del boceto | VERIFICADA_AUTO | Valida contra `contracts/schemas/sketch-1.schema.json` (README §5 literal + bloque `_jej`) |
| F-2.8-movil | §2.8 | Móvil/iPad | NO_IMPLEMENTADA | Solo `pixelRatio ≤ 1,5` |
| F-2.9-offline | §2.9 | HTML sin conexión | NO_IMPLEMENTADA | Se reemplaza por PWA en una etapa posterior |
| F-3.1-contrato | §3.1 | Contrato `{url, meta{m,d}}` y prefijos de nodo | VERIFICADA_AUTO | Manifiesto + `meta.json`; el nombre de nodo es una etiqueta (la identidad es `extras.jej_id`: GLTFLoader «sanea» los nombres) |
| F-3.2-coordenadas | §3.2 | GLB Y-up mm → escena Z-up → UTM m | VERIFICADA_AUTO | `geo.test.ts` (golden), `visor-puro.test.ts` (rotación X +π/2 ≡ `glbAEscena`), kernel A2 (±0,01 mm). **EPSG/datum sin declarar (C-15)**: la barra muestra «sin dato» |
| F-3.2-georef | §3.2 | Aviso de georreferencia | VERIFICADA_AUTO | `estado.spec` (A6) |

## Teclas que cambian de significado en modo boceto
`H` = plano horizontal (fuera del boceto, ocultar paneles) y `Z` = restricción de eje Z (fuera, zoom extensión); `A/V` plano, `E/N` restricción, `O` orto, `Q` perpendicular, `Tab` entrada numérica. Está documentado en la ayuda (`?`).

## Sobre `VERIFICADA_CONTRA_ORIGINAL`
Queda **fuera de alcance**: el usuario confirmó (2026-12-09) que el original no es recuperable. Este contrato es la especificación definitiva; las filas `AMBIGUA(S)` se cierran con una sesión corta con usuarios del visor antiguo.
