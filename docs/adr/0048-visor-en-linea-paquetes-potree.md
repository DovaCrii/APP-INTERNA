# ADR 0048 — Visor en línea: paquetes publicados y nube en formato Potree 2 en el visor actual

- Estado: aceptado por el usuario el 2026-12-29
- Fecha: 2026-12-28
- Origen: ruta crítica «nubes y modelos en línea», ficha del encargo 42 (§4 a §7); decisiones D2 a D5 aprobadas por el usuario
- Relación: enmienda el ADR 0034 (D-T5) y el ADR 0040 §7; cita 0004 (marco espacial), 0010 (licencias), 0032 (marcos por levantamiento) y 0043 (aislamiento) sin cambiarlos; el ADR 0055 enmienda §1 y §3 para SOFOS Viewer

## Contexto
El primer hito pide que usuarios internos abran en línea nubes LAS, LAZ y E57 y modelos IFC, por proyecto y carpetas. El ADR 0034 dejaba la nube como COPC para una etapa 2 con spike. COPC exigiría escribir el lector; `3d-tiles-renderer` 0.5.5 ya trae `PotreePlugin`.

## Decisión
1. **Paquete del visor.** Lo que se ve es un paquete publicado, inmutable y descrito por `viewer-package-1`: SHA-256 del original y de cada archivo, herramienta, parámetros con fuente o FIXTURE y «qué no demuestra». El original no se sube en el hito 1.
2. **Nube: formato Potree 2 dentro del visor actual.** No se instala el visor Potree. Solo datos sin comprimir (`DEFAULT`); BROTLI se rechaza al publicar. COPC queda para archivo y SIG, y como alternativa si el ancho de banda no alcanza.
3. **Conversión en un PC de la oficina** (D2), con PotreeConverter 2.1.5. La publicación es un comando, todo o nada.
4. **Entrega por rangos.** El cliente exige HTTP 206 en `octree.bin`; un 200 es error. El lector de la biblioteca solo mira `res.ok`.
5. **E57** se lee escaneo por escaneo con pye57, aplicando la pose de cada uno, y se excluyen los puntos inválidos. Coordenadas esféricas: se rechazan.
6. **Paso de guardado fijo en el hito 1: 2^-17 m** (7,62939453125e-06). Es un parámetro del formato, no un valor de ingeniería. Ver «Guardado de la nube».
7. **Alcance** (D5): solo usuarios internos. Cada petición de datos revisa sesión, membresía y rol.
8. **Coordenadas:** unidad del paquete en metros, un origen por paquete en metros enteros, restas por nodo en float64 antes de float32. El paquete no lleva estado de georreferencia: es inmutable y el estado lo entrega el servidor. `geo-core` y `reglas.py` no cambian.

## Guardado de la nube (decisión P1, 2026-12-28: opción A)
PotreeConverter 2.1.5 trunca las coordenadas en vez de redondearlas. Con 0,001 m quedaban hasta 1 mm más abajo (medido en `spikes/nube_potree`). Con una potencia de dos y un desplazamiento en la misma grilla la aritmética es exacta.

1. Antes de convertir se redondea al más cercano a la grilla de 2^-17 m, con desplazamiento entero.
2. **Extensión máxima: 8.192 m por lado.** El convertidor usa `max(paso, lado / 2^30)`: por encima agranda el paso y vuelve el truncamiento. La nube que lo exceda se rechaza mostrando su extensión. Nunca se cambia el paso ni se borran puntos automáticamente.
3. Se rechaza un paso original de 2^-17 m o menor.
4. Después de convertir, los tres valores de `metadata.scale` deben ser exactamente 2^-17.
5. LAZ y octree se comparan con conteo y suma de huellas por punto, sin cargar la nube completa en memoria.
6. El paquete de una nube tiene exactamente `metadata.json`, `hierarchy.bin` y `octree.bin`; no incluye `log.txt`.
7. El manifiesto declara `paso_guardado_m`, el paso y desplazamiento originales (`null` en E57) y el error de guardado **medido**. En LAS y LAZ los enteros originales se recuperan al redondear.

**Criterios de precisión, separados:** guardado ≤ 0,01 mm y dibujo ≤ 0,01 mm (float32 en nodos de hasta 256 m por eje, como el ADR 0004). En nodos mayores el dibujo solo se informa. Peor caso sumado estimado: 0,0132 mm.

Descartadas: B (mantener el paso original, sesgo de hasta 1 mm por eje) y C (parchar y compilar el convertidor).

## Teselas IFC
- **Formato:** 3D Tiles 1.1 con GLB (`3DTILES_1_1_GLB`), entrada `tileset.json`, un nivel y `refine: ADD`. Se prohíben `region`, coordenadas geocéntricas, tilesets anidados y direcciones externas.
- **Coordenadas:** GLB Y-up en **metros**, con el origen de cada tesela en float64 dentro de `transform`. El GLB del modelo de línea sigue en **milímetros** (ADR 0004): son productos distintos y no se intercambian.
- **Agrupación:** hasta 256 m por eje. Un elemento no se divide; si mide más, va en su propia tesela y se informa `ifc.distancia_max_al_origen_m`.
- **Selección:** `_FEATURE_ID_0` por vértice (número del elemento en FLOAT, exacto hasta 16.777.216).
- **Apariencia:** color del IFC, sin texturas, Draco, meshopt ni KTX2 en esta versión.
- **Tablas** (contrato `viewer-ifc-elements-1`): `elementos.json` (número, GlobalId, clase, nombre) y `propiedades/<bloque>.json`, descargado al elegir.
- **Omitidos:** `GEOMETRIA_FALLIDA`, `SIN_TRIANGULOS`, `HUECO` o `ESPACIO`, con detalle opcional.
- **Tolerancia de triangulación (decisión del usuario, 2026-12-28, comunicada por el coordinador de la sesión): opción A.** `tolerancia_lineal` = 0,001 m y `tolerancia_angular` = 0,3490658503988659 rad (20°). Siguen siendo argumentos obligatorios sin valor por defecto. En los paquetes reales se declaran en `parametros` con esta `fuente`: «Decisión del usuario, 2026-12-28; 1 mm: valor de IfcOpenShell 0.8 (`src/ifcgeom/ConversionSettings.h`); 20°: rango de 12° a 20° de la guía de mallado de Open CASCADE». En pruebas, `FIXTURE`.
  - Referencias: <https://raw.githubusercontent.com/IfcOpenShell/IfcOpenShell/v0.8.0/src/ifcgeom/ConversionSettings.h> y <https://occt3d.com/dev/doc/overview/html/occt_user_guides__mesh.html> (citadas por la ficha de Opus; no se volvieron a abrir al registrar).

## Consecuencias
- Un formato y un contrato nuevos; 3 archivos por nube.
- Peso en la red: 20 bytes por punto (posición, color e intensidad) frente a 14 a 17 de LAZ, sin compresión posible con este lector.
- `PotreePlugin` 0.5.5 se exporta en tiempo de ejecución pero falta en su `index.d.ts`: T8 debe declarar el tipo.
- Licencias (ADR 0010): PotreeConverter BSD-2-Clause (binario externo, fuera del repo; incluye LASzip, Brotli y json con sus propias licencias), `3d-tiles-renderer` Apache-2.0, pye57 0.6.0 MIT, libE57Format BSL-1.0, Xerces-C Apache-2.0 (estas dos viajan dentro de la rueda de pye57).
- Reversible: sin paquetes publicados, solo fija dirección.

## Alternativas descartadas
- COPC en el visor: habría que escribir el lector y sumar wasm.
- 3D Tiles con octree propio: faltaría el generador.
- Visor Potree completo: duplicaría medición, corte, marcos e interfaz.
- PDAL `readers.e57` como única lectura: une los escaneos en una nube y entrega también los puntos inválidos (marcados en `Omit`).

## Qué NO se afirma
- Rendimiento con GPU real, en la red pública (Funnel) ni en p340.
- Comportamiento con archivos reales ni con los tamaños del piloto.
- Exactitud absoluta ni georreferencia.

## Enmienda 2026-12-30 (usuario; ADR 0054): emisión y ver sin bajar
Vale solo para la aplicación viewer; en la plataforma lo publicado se ve como hoy.
1. Publicar (cargar) lo hacen Coordinador y ADMIN y deja la versión «Por emitir»; la ven los revisores elegidos solo mientras está en revisión.
2. `octree.bin` se entrega solo con rango cerrado y no por apertura directa; los datos llevan `private, no-store`.
3. No es una barrera contra la copia: el navegador recibe los puntos y la geometría que muestra.
