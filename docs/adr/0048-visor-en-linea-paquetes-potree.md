# ADR 0048 — Visor en línea: paquetes publicados y nube en formato Potree 2 en el visor actual

- Estado: propuesto (2026-12-28; decide el usuario)
- Fecha: 2026-12-28
- Origen: ruta crítica «nubes y modelos en línea», ficha del encargo 42 (§4 a §7); decisiones D2 a D5 aprobadas por el usuario
- Relación: enmienda el ADR 0034 (D-T5) y el ADR 0040 §7; cita 0004 (marco espacial), 0010 (licencias), 0032 (marcos por levantamiento) y 0043 (aislamiento) sin cambiarlos

## Contexto
El primer hito pide que usuarios internos abran en línea nubes LAS, LAZ y E57 y modelos IFC, por proyecto y carpetas. El ADR 0034 dejaba la nube como COPC para una etapa 2 con spike. COPC exigiría escribir el lector; `3d-tiles-renderer` 0.5.5 ya trae `PotreePlugin`.

## Decisión
1. **Paquete del visor.** Lo que se ve es un paquete publicado, inmutable y descrito por `viewer-package-1`: SHA-256 del original y de cada archivo, herramienta, parámetros con fuente o FIXTURE y «qué no demuestra». El original no se sube en el hito 1.
2. **Nube: formato Potree 2 dentro del visor actual.** No se instala el visor Potree. Solo datos sin comprimir (`DEFAULT`); BROTLI se rechaza al publicar. COPC queda para archivo y SIG, y como alternativa si el ancho de banda no alcanza.
3. **Conversión en un PC de la oficina** (D2), con PotreeConverter 2.1.5. La publicación es un comando, todo o nada.
4. **Entrega por rangos.** El cliente exige HTTP 206 en `octree.bin`; un 200 es error. El lector de la biblioteca solo mira `res.ok`.
5. **E57** se lee escaneo por escaneo con pye57, aplicando la pose de cada uno, y se excluyen los puntos inválidos. Coordenadas esféricas: se rechazan.
6. **Resolución de guardado** obligatoria, con fuente o FIXTURE, sin valor por defecto. Ver la decisión pendiente P1.
7. **Alcance** (D5): solo usuarios internos. Cada petición de datos revisa sesión, membresía y rol.
8. **Coordenadas:** unidad del paquete en metros, un origen float64 por paquete, restas por nodo en float64 antes de float32. Georreferencia `PENDIENTE_DECLARAR`. `geo-core` y `reglas.py` no cambian.

## Decisión pendiente (la toma quien planifica, antes de T3)
**P1. PotreeConverter 2.1.5 trunca las coordenadas en vez de redondearlas** (medido en el spike `spikes/nube_potree`). Con resolución 0,001 m, las coordenadas quedan hasta un paso (1 mm) más abajo y el criterio «punto conocido ≤ 0,01 mm» no se cumple. Opciones medidas o a la vista:
- A. Escribir el LAZ intermedio con paso binario de 2^-17 m (7,6 µm): conjunto idéntico al del LAZ intermedio, punto conocido a 0,0022 mm, mismos bytes por punto en Potree; alcance máximo teórico ±16 km por eje desde el desplazamiento (int32). El paso del original se recupera al redondear.
- B. Mantener el paso del original y declarar el sesgo de hasta un paso por eje; hay que cambiar el criterio de aceptación.
- C. Parchar y compilar el convertidor: nueva cadena de compilación que mantener.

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
