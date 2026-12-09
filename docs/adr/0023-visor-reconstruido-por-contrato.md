# ADR 0023 — Visor reconstruido por contrato (sin código original)

- Estado: aceptado (plan de Opus 5.5, ejecutado por Sonnet 5.5)
- Fecha: 2026-12-09
- Origen: plan de reconstrucción de Opus; `visor_3D_README.md`; `docs/visor/CONTRATO_FUNCIONAL.md`

## Contexto
El plan v2 y CLAUDE.md §3 piden portar el visor existente sin reescribirlo «precipitadamente». El código fuente del visor y del pipeline
no existe en este equipo (solo el README y modelos publicados en un artifact inaccesible). Sin original no hay equivalencia ni regresiones medibles.

## Decisión
- **Se rompe la regla de «no reescribir» por fuerza mayor**, de forma reversible: el README es la especificación y cada función tiene un estado de
  verificación (`CONTRATO_FUNCIONAL.md`). Los módulos se podrán reemplazar por la lógica original si se recupera.
- Pila: Vite 8.4.2 + TypeScript + three 0.187.0 + three-mesh-bvh 0.10.0, **UI en TS sin framework** (no se adelanta el spike S4 Svelte/React).
- Modelos sintéticos generados por el kernel desde un route-model (`jej_kernel.modelo`: escritor GLB propio con struct + numpy; trimesh solo como lector independiente en pruebas).
- Precisión: vértices fusionados en float32 relativos a un centro RTC calculado en float64; las traslaciones de nodo se leen en doble precisión.
- Identidad: `extras.jej_id` del nodo GLB (no su nombre).
- Pruebas: oráculos analíticos desde el route-model (float64), E2E con Playwright sobre el Chrome instalado y WebGL por software.

## Hallazgos de implementación
1. **GLTFLoader «sanea» los nombres de nodo** (quita `.`, espacios…): `FX-L1-N04.CODO` llegaba como `…N04CODO`. La identidad se lee de `extras.jej_id`.
2. **three-mesh-bvh reordena el buffer de índices** por defecto, lo que desfasaba `faceIndex` y los rangos por pieza (picking erróneo). Se usa `computeBoundsTree({ indirect: true })`.
3. `irADireccion` calculaba la distancia después de mover la cámara (colapsaba pos = target); la prueba de teclas 1/2/3/0 lo detectó.

## Suposiciones [S] decididas (ver contrato funcional)
Prioridad de snap (vértice > eje > cara) y radio de 12 px; significado de ⟂, Orto y plano «A»; «Iso SO», «Frontal» y «Lateral»; `3.5` como largo 3D hacia el cursor;
triple absoluto si |E| > 1e5 o prefijo `@`; selección agrupada por `grupo` explícito del manifiesto.

## Actualización (2026-12-09): D1 cerrada, el original NO es recuperable
El usuario confirmó que el visor original y sus modelos no se pueden recuperar (ni del artifact ni de otro origen).
Por lo tanto este visor reconstruido es la **línea base definitiva**, no un reemplazo temporal:
- `CONTRATO_FUNCIONAL.md` pasa a ser la especificación viva; el máximo estado posible es `VERIFICADA_AUTO` y las filas `AMBIGUA(S)` se resuelven con usuarios del visor antiguo, no con código.
- Los modelos reales L1–L4 deberán **regenerarse** desde sus fuentes de ingeniería (OpenPlant/DGN, DWG, IFC) por las rutas E1/E2 y el generador `jej_kernel.modelo`; se publican como versiones nuevas «reconstruidas», sin equivalencia con lo publicado antes.
- Se descarta el arnés comparativo contra el original.

## Consecuencias
Nada del visor puede llamarse «sin regresiones»: no hay original contra qué medir. La calidad se garantiza con el contrato funcional, los oráculos analíticos y las pruebas E2E.
