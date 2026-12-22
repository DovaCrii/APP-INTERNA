# Informe — Encargo 23: `pattern` con semántica ECMA-262 en el validador de contratos (opción K)

Modelo ejecutor: `claude-sonnet-5-5`. Rama local `encargo-23-patrones-ecma` desde `origin/main` en `c9ce80b` (PR 33 fusionado); **sin push ni PR**. Ficha: `docs/ux/FICHA_E23_PATRONES_ECMA.md` (Opus 5.5, 2026-12-22).

## Decisiones del usuario
«Aprobar todo» (2026-12-22, reenviado por la sesión principal; la sesión que ejecuta no lo recibió directamente: confirmar en el chat al revisar): ADR 0045 aceptado (D-E5), opción K (D-E4, D-F1), D-F2 mantener `/1`, D-F3 dejar el `(?!\n)` de `aerogeo-flight-1`, D-G1 a D-G5.

## Qué se hizo
- **R0** registro: ADR 0045 «aceptado», índice de ADR, `knowledge/ESTADO.md`, `knowledge/CONTINUIDAD.md`, fichas en `docs/ux/FICHA_E23_PATRONES_ECMA.md` y `docs/ux/FICHA_E24_VISOR_MARCOS.md` (E24a + E24b, copiadas sin cambios; E24b no se implementó).
- **T1** medición de solo lectura (`contracts/fixtures/**` y `scripts/datos_fx/**`, 79 archivos, 4302 textos JSON): **0** con `\n` final. Los CSV de `datos_fx/aerogeo` no pasan por `pattern`. Hay 44 `pattern` en los esquemas actuales (la ficha contó 40 antes del Encargo 22): 43 anclados con `$` y 1 sin anclas.
- **T2** `server/jej_kernel/contratos.py`: `_traducir_pattern` (`$` de ancla a `\Z`, fuera de clases y sin escapar), `_compilar` con `lru_cache`, `_pattern_ecma` con el mismo mensaje de jsonschema, `_Validador = validators.extend(Draft202012Validator, …)` usado por `errores` y `errores_ref`. `scripts/lint_schemas.py` y `contracts/` sin cambios.
- **T3** `server/tests/kernel/test_patrones_ecma.py` (105 pruebas): negativo con `\n` final en los 43 anclados (muestras tomadas de los fixtures; solo `hydraulic-result-1 motor` usa una muestra fija) y 5 casos fijos sobre contratos reales (`sha256`, `id`, `ifc_guid`, `consulta_elementos`, `ruta`); positivos; `$` en clase y casos del traductor (escape, `[]`, `[^]`); alternancia vacía; paridad sin `\n` final contra el validador sin extender; sin anclas; mensaje de error; control del validador sin extender.
- **T4** enmienda «Dialecto de expresiones regulares» en `docs/adr/0005-identidad.md` [S: no hay ADR específico del kernel de contratos]; no se creó ADR nuevo.

## Línea base y resultado
| Comando | Resultado | Observación |
|---|---|---|
| `pixi run lint` | verde | ruff, formato y `tsc` limpios; `lint_schemas` sin hallazgos |
| `pixi run test` | verde | pytest **1597 pasan**, 11 omitidas, 2 deseleccionadas; Vitest **693** (32 archivos). Pruebas nuevas: 105; previas 1492 por diferencia [E] |
| `pytest server/tests/docs/test_indice_adr.py` | verde | 12 pasan, 0045 sin «propuesto» |
| `e2e`, `e2e-visor` | no corridos | no se toca el visor ni el worker; el cambio es solo del validador de Python |

## Controles negativos
- Con `_Validador = Draft202012Validator` (sin extender), **42 de las 102 pruebas de la primera versión fallaban** (los 39 patrones sin la protección de E22 y los casos fijos); restaurado después (`git diff` limpio sobre el cambio final).
- `test_control_validador_sin_extender_acepta_salto_final` documenta el hueco original: el validador de Python acepta «a×64\n» en `sha256`.

## Efecto sobre coordenadas, unidades y precisión (formato `docs/PR_TEMPLATE.md`)
- [x] No toca coordenadas, unidades ni precisión. Solo cambia la aceptación de textos con `\n` final en campos con `pattern`. Marcos (ADR 0004) y SHA canónico (ADR 0005) intactos.
- Contratos: ningún archivo de `contracts/`, `reglas.py` ni `geo-core` tocado. Cambia qué documentos son válidos (endurecimiento alineado con ECMA-262); contratos se mantienen en `/1` (D-F2).

## Desvíos y límites
- La fecha de aceptación (2026-12-22) sigue la ficha; la fecha del sistema es 2026-12-21.
- La aprobación «Aprobar todo» llegó reenviada, no directamente al chat de esta sesión.
- Solo se emula `$`; otras diferencias ECMA/Python (`\d`, `\w`, Unicode, `\Z` dentro de patrones) no se cubren (fuera de alcance; los patrones usan clases explícitas).
- El `(?!\n)$` de `aerogeo-flight-1` queda redundante pero inocuo (D-F3).
- Visor TS no valida esquemas: no se revisó más allá de lo que dice la ficha (NV si `comparar/c1.ts` valida).

## Revisión (subagente `reviewer`, Sonnet 5.5)
Apto con observaciones, sin bloqueantes. Aplicadas: control reproducible desde la suite (los 39 patrones sin protección aceptan `\n` con el validador sin extender), muestras ordenadas, aserciones de inventario como cota mínima, casos del traductor con `$` en grupo, lookahead y escapado, estado del Encargo 21 en ESTADO, ramas en CONTINUIDAD, límites (`patternProperties`, `[]`) en la enmienda del ADR 0005. Pendiente: la confirmación directa de «Aprobar todo» por el usuario antes de subir.
