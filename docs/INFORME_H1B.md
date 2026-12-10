# Informe del encargo H1b — «Continuidad de la fricción en la banda de transición»

Ejecutor: Sonnet 5.5 (`claude-sonnet-5-5`) · Ficha H1b (Opus 5.5) · Fecha: 2026-12-10 · Rama local `encargo-8-hid-agua` (sigue a H1). Sin push ni PR; un commit por tarea (T1 a T9; este informe es el cierre).
**Efecto sobre coordenadas, unidades y precisión: ninguno.** Solo cambia la ley de fricción en la banda de transición de régimen. No se tocaron `hydraulic-result-1`, `route-model-1`, `reglas.py`, `geo-core`, kernel, visor, `.claude/settings.json`, `CLAUDE.md` ni ADR existentes. Con aprobación humana registrada se tocó `contracts/` solo en `hid-common-1` (`dato_metodo`), `hydraulic-case-1` (`parametros.friccion_transicion`, aditivo) y los fixtures hidráulicos.

## Qué se entregó
- `friccion.py`: `_hermite` (pura), `f_transicion_hermite`, `f_colebrook_re_dfdre`; `metodo_transicion` obligatorio (sin valor por defecto) en `perdida_tuberia` y `advertencias_transicion`; ADVERTENCIA que nombra el método.
- `red.py`/`calculo.py`: lectura de `friccion_transicion`; si falta, NO_EVALUADO con `METODO_TRANSICION_NO_DECLARADO`; método con fuente y procedencia coherente con `es_fixture` (si no, `ProcedenciaIncoherente`). Diagnóstico `NO_CONVERGIDO_CERCA_LIMITE_REGIMEN` en `advertencias` (motivo existente; el esquema de resultado no cambia).
- Contratos: `dato_metodo`, `parametros.friccion_transicion`, 3 casos fixture con `HERMITE_CUBICA_RE` (FIXTURE), 3 negativos (método desconocido, sin fuente, sin procedencia). `lint_schemas`: 0 hallazgos.
- Pruebas nuevas: `test_h1b_convergencia.py` (13), más pruebas en `test_friccion.py`, `test_contratos_hid.py`, `test_red.py`, `test_motor_cli.py`, `test_oraculo_wntr.py`; helpers `red_sint` y `malla_banda`.
- `bench/run.py`: `hid_red_sint_1000_baja_demanda` (informativo; no se commiteó el JSON). ADR 0026 (propuesto).

## Verificación (este PC)
| Comando | Resultado |
|---|---|
| `pixi run lint` | ruff y format limpios; `lint_schemas`: 0 hallazgos; `tsc` ok |
| `pixi run test` | **336 pytest** (+1 omitido: oráculo WNTR/EPANET opcional), **151 Vitest** |
| `pixi run e2e` | 2 E2E de Django (+1 omitido) |
| `pixi run build-visor` | ok |
| `pixi run bench` | ok; baja demanda: converge en 8 iteraciones, residuo de continuidad ≈ 2e-13 m3/s, mediana ≈ 19 ms (informativo) |
| `git status` | limpio (se borró el JSON de `bench`) |

Conteos antes → después: pytest 290 → 336 (+46) más 1 omitido; Vitest 151 → 151. `e2e-visor` (46) no se re-ejecutó: no se toca el visor [S].

## Criterios de la ficha
| Tarea | Resultado |
|---|---|
| T1 | `red_sint(n, semilla, q_min, q_max)`. Con el método antiguo, semillas 11, 12 y 13 con demandas 1e-4 a 5e-4 m3/s dan NO_CONVERGIDO en 100 iteraciones (tolerancia 1e-10 m3/s, FIXTURE declarada en la prueba). |
| T2 | Contratos y fixtures; negativos fallan con el texto esperado; el parámetro es aditivo (sin él el caso valida y el motor da NO_EVALUADO). |
| T3 | Continuidad de f en Re_lam ≤1e-12 relativo; en Re_turb vs `fluids` ≤1e-9; pendientes a ambos lados de cada límite con error ≤1e-6 (laminar analítica y Colebrook de `fluids` por diferencias centrales); dh>0 y h(Q) creciente en la grilla Re∈[2000,4000] × ε/D 1e-6 a 5e-2 (dh/(h/Q) ≥ 1 medido); derivada analítica vs diferencias finitas ≤1e-5; negativo: `COLEBROOK_SIN_INTERPOLAR` mantiene el salto (≥0,01). `test_friccion.py` (exigía Colebrook en la banda) quedó parametrizado por método. |
| T4 | Sin el parámetro: NO_EVALUADO con `METODO_TRANSICION_NO_DECLARADO`; los 3 fixtures siguen CALCULADO; dos corridas, mismo SHA. |
| T5 | Con `HERMITE_CUBICA_RE` las 3 semillas × (1e-4 a 5e-4) y (1e-3 a 2e-2) convergen con 1e-10 (7 u 8 iteraciones). Malla de 6 nodos y 8 tubos con ≥3 tubos en la banda vs Hardy Cross propio: caudales ≤1e-9, ΣΔH por lazo ≤1e-9 m. Negativo: el método antiguo sigue NO_CONVERGIDO con la misma red. |
| T6 | Motivo `NO_CONVERGIDO_CERCA_LIMITE_REGIMEN` con el conteo; no se emite si no hay tubos cerca (control negativo). |
| T7 | Prueba WNTR/EPANET con la malla en la banda, **escrita pero NO ejecutada** (WNTR no está instalado; no lo instalé). Cotas provisionales (5 %) marcadas NV; no se afirma igualdad. |
| T8 | Caso de bench con campo `convergido`. |
| T9 | `docs/adr/0026-friccion-transicion.md` (propuesto); hallazgo 1 del informe 5 anotado. |

## Resultado de convergencia medido (1000 tubos, `red_sint`)
- Hermite, tolerancia 1e-10: las 6 combinaciones (3 semillas × 2 rangos) convergen, 7 a 8 iteraciones.
- Informativo con 1e-12: las 6 convergen; 5 en 8 a 9 iteraciones y la semilla 12 con demandas 1e-3 a 2e-2 en 72 (cerca del tope de 100). No se agregó amortiguación.

## Desviaciones y puntos a revisar
1. **Coincidencia con EPANET (ficha: ≤1e-9 o reportar).** Reporto: la cúbica coincide con el polinomio del manual (escrito a mano en la prueba) a ≤1e-9 **solo** si Y2 se evalúa en Re = 4000 (constante) y se usan las constantes del manual; con Y2(Re) literal, como figura en la ficha, difiere hasta ≈5,5e-3. Con Swamee-Jain exacto la diferencia medida es ≤5e-6 (constantes 0,86859 y 0,00514215 redondeadas). Que EPANET use Y2 en 4000 lo deduje de que solo así el polinomio es la Hermite de sus extremos y de una lectura de memoria de `hydcoeffs.c` [NV]; conviene que el planificador lo confirme en la fuente.
2. El commit T3 incluye el cableado mínimo de `red.py`/`calculo.py` (lectura del parámetro) para no dejar la suite en rojo; sus pruebas específicas y los motivos van en T4 y T6.
3. Extra no pedido: `ProcedenciaIncoherente` si la procedencia de `friccion_transicion` no coincide con `es_fixture` del caso (coherente con las demás reglas de datos).
4. `bench`: el caso original `hid_red_sint_1000` sigue con `COLEBROOK_SIN_INTERPOLAR` para mantener la comparabilidad con H1; el nuevo usa Hermite.
5. Las advertencias de NO_CONVERGIDO se ubican en `advertencias` (no en `no_evaluado`), porque el estado es NO_CONVERGIDO y no «dato faltante».

## Límites (qué NO se afirma)
- No se afirma que la red converja siempre: solo las 6 combinaciones medidas y la malla de prueba.
- No se afirma igualdad con EPANET (usa Swamee-Jain en el extremo turbulento; WNTR no se ejecutó).
- La cúbica es una interpolación numérica; no representa la física de la transición y las ADVERTENCIAS lo dicen. No es «la de Dunlop».
- Los límites 2000/4000 y todos los valores de prueba son FIXTURE; C-15 sigue abierta; sin calibración.
- Las fuentes del ADR 0026 las verificó el planificador; el ejecutor no las re-leyó en línea. La CI no se ejecutó (sin push).
