# Informe del encargo 2 — «Visor mínimo reconstruido sobre modelos sintéticos»

Ejecutor: Sonnet 5.5 (`claude-sonnet-5-5`) · Ficha: Opus 5.5 · Fecha: 2026-12-09 · Rama `encargo-2-visor-min`.
**El código original del visor y del pipeline no existe en este equipo** (el usuario lo confirmó): todo lo de este encargo es una reconstrucción por contrato desde `visor_3D_README.md`.
Todo modelo usado es **FIXTURE sintético** (línea FX-L1, 18 elementos); nada representa L1–L4 reales.

## Verificación (todo en verde en este PC)
```powershell
pixi run lint ; pixi run test ; pixi run e2e ; pixi run gen-visor-fx ; pixi run e2e-visor ; pixi run build-visor
```
- Python: lint limpio, pruebas del kernel y Django (incluye 13 del generador de modelo y 4 esquemas nuevos). TypeScript: 83 + pruebas Vitest. **Playwright: 29 pruebas** en Chrome real (WebGL SwiftShader), sin descargar navegadores (D8).

## Criterios de aceptación de la ficha
| ID | Resultado |
|---|---|
| A1 | 3 corridas del generador dan el mismo SHA de glb, meta, manifiesto y bom; manifiesto válido; 18 elementos (11 tubos, 2 codos, cuerpo y actuador de la válvula, 2 soportes, terreno) con `nodo_glb` únicos (`test_generar_modelo.py`) |
| A2 | trimesh 5.2.3 abre el GLB (18 geometrías con los nombres esperados); los extremos de eje de cada tubo caen a ±0,01 mm del route-model (descontado el recorte del codo `R·tan(φ/2)`), con un lector independiente del generador |
| A3 | `carga.spec`: 0 errores de consola, barra de carga a 100 %, 18 elementos; 0 peticiones fuera del origen |
| A4 | `picking.spec`: 6/6 (S02, S05, S10, S11, terreno y el actuador → grupo {actuador, cuerpo}); clic en el vacío no selecciona |
| A5 | `medicion.spec`: snap a vértices; L3d, Lh, ΔE, ΔN, ΔZ ±0,05 mm y pendiente ±0,01 % contra el oráculo analítico |
| A6 | `estado.spec`: «EPSG: sin dato», «Datum vertical: sin dato», insignia «Georreferencia NO validada» (desaparece con la georreferencia de control validada); E/N/EL sobre un vértice ±1 mm |
| A7 | `nav.spec`: teclas 1, 2, 3, 0 con dirección ±1e-6; P alterna proyección; Z encuadra todo; F encuadra la selección |
| A8 | `nav.spec`: cada vista del `scene-config` deja pos y mira a ±1 mm y la proyección correcta |
| A9 | `capas.spec`: al apagar «soporte» el picking no lo selecciona y los píxeles cambian; Rayos X baja la opacidad de las 5 capas |
| A10 | `cache.spec`: v1 desde caché sin petición de red; el 4.º modelo descarta el menos reciente (v2) y v2 vuelve a pedirse |
| A11 | `boceto.spec`: ruta de 3 puntos (snap al vértice + «10» + «-1%») valida `sketch-1` y coincide con el oráculo a ±0,1 mm; `piezas` y `snap` con el largo de `puntos`; Backspace, Esc y Enter con 1 punto |
| A12 | Vitest: 19 entradas válidas y 7 inválidas, restricciones, plano de trabajo, `medir`, presets de cámara, 26 zonas del ViewCube, fusión y `buscarRango`, caché LRU y rotación X +π/2 ≡ `glbAEscena` |
| A13 | `sin-cdn.spec`: el build de producción no referencia CDN ni usa `eval`/`new Function`; `tsc --noEmit` y ruff limpios |
| A14 | `docs/visor/CONTRATO_FUNCIONAL.md` lista todas las filas del README con su estado |

## Hallazgos (errores reales que las pruebas encontraron)
1. **GLTFLoader «sanea» los nombres de nodo** (quita los puntos): la identidad ahora sale de `extras.jej_id`.
2. **three-mesh-bvh reordena los índices** por defecto y desfasaba el picking y los rangos por pieza: se usa `{ indirect: true }`.
3. Un bug propio de `irADireccion` colapsaba la cámara (distancia calculada tras mover la cámara).
4. El oráculo «centro de S09» era inválido: ahí está la válvula, y el picking seleccionó correctamente el grupo; se cambió a S10.

## Decisiones tomadas
- D3 (three 0.187 + three-mesh-bvh 0.10), D4 (UI en TS sin framework) y D8 (Chrome instalado) según la recomendación de Opus; D5: se mantiene el texto literal `"coordenadas": "UTM [E, N, EL] en m"` y el estado real va en `_jej.estado_georreferencia`.
- Versiones v3 y v4 son copias FIXTURE de v1/v2, solo para probar el caché de 3 modelos.
- La barra de estado muestra el punto con snap (como un CAD), no la superficie cruda.

## Límites y pendiente
- **Sin original no hay equivalencia ni «sin regresiones»**: máximo estado `VERIFICADA_AUTO`.
- Sin datos: terreno/ortofoto reales, planos, vistas y capas reales, `geo_final.json`, parámetros reales y C-15 (EPSG/datum/UTM vs PTL).
- No implementado: gltfpack, IFC4, R-CHOQUE, boceto Soporte/Flujo/Corte/Borrar, visor de planos, móvil/PWA, sombras, partición en teselas para modelos > 262 m de radio, tokens/UX de `ESPEC_UX_UI_v01.md` (el visor usa un CSS mínimo).
- Las suposiciones [S] (snap, ⟂, Orto, plano A, «Iso SO», `3.5` como largo) deben confirmarse con alguien que use el visor actual.
- FPS no medidos (Chrome con WebGL por software no es representativo).
- **D1 cerrada: el original no es recuperable** (confirmado por el usuario). Este visor es la línea base; los modelos reales se regenerarán desde sus fuentes de ingeniería (E1/E2).
- Decisiones del usuario pendientes: D2 (insumos mínimos: fuentes OpenPlant/DWG de L1–L4, parámetros reales, C-15), PARTIR_TRAMO (T5) y spike S1b.
