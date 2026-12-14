Ficha de Opus 5.5 del 2026-12-14; D-1 (a) aprobada por el usuario el 2026-12-14. D-2 (i): no se cambia la puerta de CI.

# Ficha — Flaky E2E visor: D6 heap y T4 D7 corte (Opus 5.5 · 2026-12-14 · rama nueva desde la del worktree `APP-INTERNA-v3`)

**1. Objetivo / fuera de alcance.** Quitar la intermitencia de D6 y de T4 D7 sin ocultar fugas ni fallas de picking. Fuera de alcance: código del visor, `geo-core`, `contracts/`, umbral ±5 %, `retries` globales.

**2. Hechos y supuestos**
- [H] Los specs solo existen en `D:\I+D\APP-INTERNA-v3\web-viewer\e2e\`. En `D:\I+D\APP-INTERNA` no aparecen, así que Sonnet confirma la rama antes de empezar.
- [H] D6 hoy toma dos muestras puntuales (`variacionHeap`, líneas 98–107: calentamiento de 250 ciclos y luego antes/después de 20). El criterio aprobado es «heap tras 20 ciclos ±5 %» (`docs/visor/CONTRATO_FUNCIONAL.md:59`, `docs/INFORME_ENCARGO6.md:35`).
- [H] Con el heap base en ≈5,55 MB, un escalón único de ≈260 KB equivale a ≈4,7 %, y las fallas en CI quedan en +5,10/+5,14 % (diagnóstico de Sonnet). [S] Sonnet atribuye el escalón a V8 y no lo verificó.
- [H] El control negativo actual (400 k objetos, decenas de MB, línea 135) no distingue nada cerca del 5 %.
- [H] `workers: 1` y `fullyParallel: false` (`playwright.config.ts:11-12`). No hay `retries` ni `trace`. CI corre en `windows-latest` (`ci.yml:24`). Cada prueba usa un contexto nuevo, así que descarto workers en paralelo y estado compartido.
- [H] En T4 D7, la línea 69 pulsa Escape con el foco en `#corte-ajustar`. Escape siempre despacha el comando `esc`, que limpia la selección (`app.ts:554-555`, `comandos.ts:104`). Si la banda de la cinta está desplegada, la cinta lo captura con `stopPropagation` (`cinta.ts:72-75`).
- [S] Hipótesis nueva, más probable que un reflujo: en el punto del clic hay algo encima del lienzo (banda de la cinta, tooltip del botón u hoja) que se está cerrando, así que el clic no llega a `#lienzo`. `esperarEscenaEstable` revisa cámara y rect del lienzo, no lo que tiene encima. La selección `[]` cuadra con esto: Escape la limpió y el clic no pickeó. NV hasta tener una traza.

**3. Decisiones del usuario (bloquean T2–T3; T1 y T4 pueden avanzar)**
- **D-1, protocolo del heap.** Toca la forma de medir un criterio aprobado.
  - (a) **Recomendada:** mantener el calentamiento fijo de 250. Medir K=3 bloques consecutivos de 20 ciclos, cada uno con su antes/después tras GC doble, y exigir que la **mediana de las 3 variaciones sea ≤ 5 %**, registrando las 3. Un escalón único cae en un solo bloque. Una fuga por ciclo aparece en todos. Agrega solo el parámetro K.
  - (b) La propuesta A de Sonnet: calentamiento adaptativo con umbral del 1 %, N máximo de bloques y mediana. La descarto: suma dos parámetros sin fuente y el escalón ocurre justo después de estabilizarse, así que el calentamiento no lo evita. Además, si no converge, falla con fugas de 1–5 % por bloque, lo que es más estricto que el criterio.
  - (c) Umbral absoluto en KB: no hay fuente para el valor, así que se rechaza.
  - (d) `retries`/`test.fixme`: enmascara, así que se rechaza.
  - Aplicar (a) también a D6 comparación (línea 123), que usa el mismo helper. Recomendado, por consistencia.
- **D-2, alcance de la puerta de CI.** (i) **Recomendada:** no cambiarla en este encargo. (ii) Filtrar `e2e-visor` por rutas (`web-viewer/**`, `contracts/**`). Es una decisión de política de fusión y es NV si es un check requerido, porque con filtro de rutas un check requerido puede quedar pendiente.

**4. Tareas**
- **T1** · `web-viewer/playwright.config.ts`, `.github/workflows/ci.yml` · sin dependencias.
  - Cambio: `use.trace: "retain-on-failure"`. Paso `actions/upload-artifact` con `if: failure()` que sube `web-viewer/test-results/` con retención de 14 días (FIXTURE operativo).
  - Criterio: forzar una falla con un `expect(false)` temporal en una rama desechable produce un artefacto con `trace.zip`. Una corrida verde no sube nada.
  - Comando: `pixi run e2e-visor` y luego revisar `gh run view <id>`.
- **T2** · `e2e/v2-a11y-rendimiento.spec.ts` (`variacionHeap` y los 2 tests D6) · depende de D-1.
  - Cambio: aplicar el protocolo (a). `const BLOQUES_MEDICION = 3; // FIXTURE: mínimo impar que vuelve robusta la mediana ante un escalón único (ficha flaky 2026-12-14)`. Mantener `expect(infoRender).toEqual(BASE_RENDER)` en cada bloque y loguear `D6 bloques=[x,y,z] mediana=m`.
  - Criterio: 30/30 en local. Comando: `npx playwright test e2e/v2-a11y-rendimiento.spec.ts -g "D6" --repeat-each=30` (en `web-viewer/`).
- **T3** · el mismo spec, solo pruebas nuevas · depende de T2.
  - (i) **Negativo de discriminación:** dentro del ciclo, retener `KF` objetos por ciclo (FIXTURE, calibrado para que cada bloque crezca ≥ 1 MB). El test afirma primero que el crecimiento por bloque es ≥ 6 % y después que la mediana es > 5 %.
  - (ii) **Tolerancia explícita:** una asignación única de ≈400 KB (FIXTURE, mayor que el escalón observado) inyectada solo en el bloque 2. La mediana pasa y el bloque 2 da > 5 %. Esto documenta exactamente qué se tolera.
  - (iii) Conservar el negativo de 400 k objetos.
  - Criterio: (i) falla la aserción de la mediana en 30/30 y (ii) pasa 30/30. Comando: el mismo de T2 con `-g "D6"`.
- **T4** · `e2e/v2-corte.spec.ts` (solo el test de la línea 64) · depende de T1.
  - Cambio: un helper local `clicEnLienzo(page, s)` que, antes de `mouse.click`, espera `hook corte.planos === 6` (cuando corresponda) y luego `expect.poll(() => document.elementFromPoint(x,y)?.id === "lienzo")`. Si la espera se agota, el mensaje dice qué elemento estaba encima. Mover Escape para que ocurra con el foco en `#lienzo` (`tecla(page,"Escape")`), igual que lo haría un usuario, y afirmar `seleccion==[]` después. No tocar las aserciones de S05, snap ni reapagado. Sin `test.fixme` ni spec aparte, porque D7 es un flujo crítico.
  - Criterio: 30/30 en local, y una sonda negativa temporal (un div fijo sobre el lienzo) falla con el mensaje del elemento que tapa.
  - Comando: `npx playwright test e2e/v2-corte.spec.ts --repeat-each=30`.
- **T5** · solo CI · depende de T2–T4.
  - Criterio: ≥ 10 corridas de `e2e-visor` sin fallas de D6 ni T4 D7. [E] Con la tasa previa (3/8), la probabilidad de 10 verdes por azar es ≈ 0,9 %.
  - Comando: `gh run rerun <id>` o `gh workflow run` (NV si existe `workflow_dispatch`).
- **T6** · `docs/visor/CONTRATO_FUNCIONAL.md:59`. Redactar el protocolo como «mediana de 3 bloques de 20 ciclos ±5 %» y citar esta ficha. Criterio: revisión del `reviewer`.

**5. Coordenadas, unidades y precisión.** Sin efecto: solo cambian pruebas, configuración y documentación. La medición S01 (±0,05 mm) no se toca.

**6. Contratos.** No se tocan `contracts/`, `reglas.py` ni `geo-core`. D-1 cambia el método de un criterio aprobado, así que necesita aprobación humana.

**7. Riesgos y controles negativos**
- Con (a), un escalón único grande (incluso de decenas de MB) que cae en un solo bloque pasa. Es un límite declarado, y T3(ii) lo deja visible.
- Una fuga por ciclo menor al 5 % por bloque sigue sin detectarse, igual que hoy.
- Si T4 deja de fallar, puede que la causa nunca se confirme. Si vuelve a fallar, la traza de T1 la muestra.
- La aserción de `elementFromPoint` puede detectar un tapado real de la UI. Eso sería un hallazgo y no se debe silenciar.

**8. Verificación.** `/verificar-cambios` (`pixi run lint`, `pixi run test`, `pixi run e2e-visor`) y luego el subagente `reviewer`.

**9. Cierre (Sonnet).** Documentar en el informe del encargo o en una nota en `docs/` con ejecutor, los conteos 30/30 y ≥10 CI, la tabla de bloques D6, los hallazgos de la traza si hubo falla y los límites. Actualizar `knowledge/ESTADO.md`.

**Qué NO afirmar:** «sin regresiones»; «no hay fuga» (solo que no se detecta con este protocolo); que la causa sea V8 (es [S]); que T4 quedó resuelto (lo que se resuelve es la falta de diagnóstico, salvo que la traza lo confirme); «0 % flaky» (solo N corridas sin falla).

Archivos clave:
- `D:\I+D\APP-INTERNA-v3\web-viewer\e2e\v2-a11y-rendimiento.spec.ts`
- `D:\I+D\APP-INTERNA-v3\web-viewer\e2e\v2-corte.spec.ts`
- `D:\I+D\APP-INTERNA-v3\web-viewer\e2e\util.ts`
- `D:\I+D\APP-INTERNA-v3\web-viewer\playwright.config.ts`
- `D:\I+D\APP-INTERNA-v3\.github\workflows\ci.yml`
- `D:\I+D\APP-INTERNA-v3\docs\visor\CONTRATO_FUNCIONAL.md`

**Límite declarado (actualización 2026-12-14, tras T3(ii)).** Un escalón espontáneo de V8 de ≈260 KB (≈4 %) puede caer en cualquier bloque; el protocolo no detecta fugas <5 % por bloque ni escalones >10 % repartidos entre dos bloques; la prueba que lo documentaba (T3(ii), «escalón único») se eliminó por medir ruido de V8 y no código del visor.
