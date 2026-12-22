# Ficha E23 — validador con semántica ECMA-262 para `pattern` (opción K)

> Registrada en el repositorio por Sonnet 5.5 (CLAUDE.md §0) en el Encargo 23, R0, copiando las fichas de Opus 5.5 sin cambiar su contenido. Aprobación: el usuario respondió «Aprobar todo» en la sesión principal (2026-12-22); la decisión llegó reenviada a la sesión que ejecuta y debe confirmarse en el chat de quien la ejecuta.

## Parte A. Ficha ejecutable

### Fichas ejecutables para Sonnet — E23 (validador ECMA) y E24b (el visor consume marcos) (Opus 5.5 · 2026-12-22)

## Decisiones del usuario que las habilitan
El usuario respondió «Aprobar todo» en la sesión principal (2026-12-22). Me lo reenvió esa sesión.
- **E24a:** D-G1 a D-G5.
- **ADR 0045:** aceptarlo (D-E5).
- **Encargo 23:** lanzarlo con la opción K (D-E4 y D-F1). D-F2 (mantener `/1`) y D-F3 (dejar el `(?!\n)` de `aerogeo-flight-1`) siguen la recomendación de la ficha E23.

**Sigue sin autorizar:**
- fusionar el PR 33 (el usuario lo confirma aparte);
- cualquier diff en `contracts/` sin que el usuario apruebe **el diff concreto** antes del commit;
- push o PR sin autorización en el chat de la sesión que lo ejecuta.

**Cómo se registran:** Sonnet escribe la ficha y el registro en el repositorio (CLAUDE.md §0). La primera sesión que ejecute confirma «Aprobar todo» con el usuario en su propio chat, porque la aprobación le llega reenviada.

## Orden y ramas
| Orden | Encargo | Rama base | ¿Necesita el PR 33 fusionado? | Por qué |
|---|---|---|---|---|
| 1 | E23, con R0 (registro de decisiones) como primera tarea | `main` **después** de fusionar el PR 33 | **Sí** | R0 marca como aceptado el ADR 0045, que solo existe en el PR 33; E23 también toca `ESTADO.md`, que el PR 33 modificó |
| 2 | E24b | `main` después de fusionar el PR de E23 | Sí (por orden: un PR a la vez y menos conflictos en ESTADO y CONTINUIDAD) | Técnicamente no usa código del PR 33. Puede **empezar en local** en paralelo a E23 desde `main` con el PR 33 fusionado, pero su PR se abre después del de E23 |

Si el usuario no fusiona el PR 33, ninguno de los dos parte. Lo que queda disponible sin esa fusión es la higiene y la Parte B del E22.

---

## E23 — validador con semántica ECMA-262 para `pattern` (opción K)
Rama sugerida: `encargo-23-patrones-ecma`. Ficha de referencia: `APP-INTERNA_ficha_E23_patrones.md`, que trae los hechos [H] y el anexo de los 39 patrones.

| T | Archivos | Criterio medible | Verificación |
|---|---|---|---|
| R0 | `docs/adr/0045-vuelo-aerogeo-como-candidato.md` (Estado: «aceptado (2026-12-22, usuario; «Aprobar todo»)»), `docs/adr/README.md` (fila 0045 → aceptado), `knowledge/ESTADO.md` (ADR 0045 aceptado; D-E4, D-F1, D-G1 a D-G5 decididas), `knowledge/CONTINUIDAD.md`, `docs/ux/FICHA_E23_PATRONES_ECMA.md` (esta ficha, con su referencia) y `docs/ux/FICHA_E24_VISOR_MARCOS.md` (E24a y E24b juntas) | Los textos citan la fecha y las palabras del usuario. `test_indice_adr.py` en verde, sin «propuesto» para 0045. | `pytest server/tests/docs/test_indice_adr.py` |
| T1 | Ninguno (medición; resultado en el informe) | Script de solo lectura sobre `contracts/fixtures/**` y `scripts/datos_fx/**`: número de textos con `\n` final en campos con `pattern`. **Si hay más de 0, detenerse y avisar.** | Salida del script en el informe |
| T2 | `server/jej_kernel/contratos.py` | Ver el detalle bajo la tabla | `pixi run test` |
| T3 | `server/tests/kernel/test_patrones_ecma.py` (nuevo) | Las 7 pruebas de la §7 de la ficha E23: negativo con `\n` final en los 39 patrones (5 fijos y el resto generado desde los fixtures), positivos sin cambio, `$` dentro de una clase, alternancia vacía, paridad sin `\n`, `contains` sin anclas y el control con el validador sin extender, que debe fallar | `pixi run test` |
| T4 | Enmienda corta: una sección «Dialecto de expresiones regulares» en el ADR que rija el kernel de contratos. Si no hay ADR adecuado, en `docs/adr/0005-*.md` [S] | Dice: el dialecto es ECMA-262 (JSON Schema 2020-12) y el validador de Python lo emula convirtiendo los `$` de ancla en `\Z`. No crea un ADR nuevo. | `test_indice_adr.py` |
| T5 | `docs/INFORME_ENCARGO23.md`, `knowledge/ESTADO.md` | Informe con el formato habitual y la nueva línea base de pruebas | `/verificar-cambios` y el subagente `reviewer` |

**Detalle de T2.** Una función `_traducir_pattern(p) -> str` recorre el patrón y reemplaza por `\Z` todo `$` que esté fuera de una clase `[...]` y no esté escapado. Los escapes `\x` se copian tal cual, y un `]` justo después de `[` o de `[^` es literal. Después:
- `_pattern_ecma(validador, patron, instancia, esquema)` hace `re.search(_traducir_pattern(patron), instancia)`, solo para `str` y con caché `lru_cache`. Emite el mismo mensaje que jsonschema: `'%r does not match %r'`.
- `_Validador = validators.extend(Draft202012Validator, {"pattern": _pattern_ecma})`, con el mismo `format_checker`.
- `errores` y `errores_ref` usan `_Validador`.
- `scripts/lint_schemas.py` no cambia: `check_schema` es independiente.
- **No se toca ningún archivo de `contracts/`.**

**Efecto sobre coordenadas, unidades y precisión:** ninguno. Solo cambia la aceptación de textos con salto de línea final.

**Controles negativos:** el texto «a×64» con `\n` al final se rechaza en `sha256` de `common-1` y en un `id`. El control de la prueba confirma que, con el `Draft202012Validator` original, ese mismo caso pasa.

**Riesgo:** si T1 encuentra fixtures con `\n` final, el encargo se detiene y se pregunta. No se corrige ningún fixture sin aprobación.

## Parte B. Ficha de referencia (hechos [H] y anexo de los 39 patrones)

# Ficha — Encargo 23: anclas `$` de los patrones de los contratos (Opus 5.5 · 2026-12-21 · solo planificación; PROPUESTA, no autorizada: D-E4)

## 1. Objetivo y fuera de alcance
- **Objetivo:** que ningún contrato de `contracts/schemas` acepte un texto con salto de línea final donde el patrón exige terminar (`$`). Hoy lo aceptan todos los patrones anclados de `main`, incluidos `sha256` e `id` de `common-1`, que también usa `aerogeo-flight-1`.
- **Fuera de alcance:**
  - cambiar qué caracteres admite cada campo, salvo el salto final;
  - las diferencias de `\d`, `\w` o Unicode entre ECMA-262 y Python (los patrones usan clases explícitas [H]; si aparece otra, va a un encargo aparte);
  - el visor TS (ECMA ya trata `$` como fin absoluto);
  - AeroGeo.

## 2. Hechos y supuestos
- [H] Auditoría de `origin/main` (`f12c1c8`) con un script propio: hay **40** `pattern` en 19 esquemas. **39** son `^…$` y 1 no tiene anclas: `survey-frame-1`, `allOf[5]/then/properties/que_no_demuestra/contains` = «Georreferencia NO validada», que busca un texto y queda bien así. La tabla completa está en el anexo.
- [H] Validación: un único punto en Python, `server/jej_kernel/contratos.py` (`Draft202012Validator`, líneas 48 y 61). `scripts/lint_schemas.py` solo usa `check_schema`. El visor (`web-viewer`) no valida esquemas: solo se mencionan en `package.json` y en `comparar/c1.ts` (NV si `c1.ts` valida).
- [H] JSON Schema 2020-12 declara ECMA-262 como dialecto de las expresiones regulares. En ECMA, `$` sin el flag `m` es el fin absoluto; en `re` de Python, `$` también calza antes de un `\n` final. **Los contratos están bien escritos para el estándar; el que se desvía es el validador de Python.**
- [H] Medido: traducir los `$` de ancla (fuera de clases de caracteres y sin escapar) a `\Z` reproduce la semántica ECMA.
  - Los 40 patrones compilan.
  - `^[0-9a-f]{64}$` con «a×64\n» pasa de aceptado a rechazado.
  - `^[0-9A-Za-z_$]{22}$` respeta el `$` dentro de la clase.
  - `^(|ids:…|tramo:…)$` rechaza «\n».
  - La `ruta` del encargo 22 sigue rechazando «a/..».
- [H] El encargo 22 (PR 33) ya puso `(?!\n)$` en los 4 patrones de `aerogeo-flight-1`. Con la opción K queda redundante pero inocuo.
- NV: si algún fixture de `contracts/fixtures` o de `scripts/datos_fx` trae un texto con `\n` final que hoy pasa. T1 lo mide antes de cambiar nada.

## 3. Decisiones del usuario
| ID | Decisión | Recomendación |
|---|---|---|
| D-F1 | Dónde se corrige | **K: en el validador.** `contratos.py` usa un `pattern` con semántica ECMA (`$` de ancla → `\Z`). Ningún esquema cambia y corrige los 39 de una vez y los futuros. Toca `server/jej_kernel/contratos.py` (no es `reglas.py`), pero cambia qué documentos son válidos en todos los contratos, así que se pide aprobación igual. **S: en los esquemas.** 39 diffs de una línea (anexo), contrato por contrato, cada uno con aprobación humana por estar en `contracts/`. |
| D-F2 | Versión de los contratos | Mantener `/1`: es un endurecimiento que se alinea con el estándar, y ningún documento legítimo trae `\n` final. Si T1 encuentra uno, detenerse y decidir. |
| D-F3 | Qué pasa con el `(?!\n)` de `aerogeo-flight-1` en la opción K | Dejarlo: es inocuo y deja explícita la intención. Una meta-prueba fija que la opción K lo vuelve redundante. |
| D-E4 | Lanzar el encargo | Sigue sin autorizarse. Esta ficha es solo una propuesta. |

## 4. Tareas (opción K, la recomendada)
| T | Archivos | Criterio medible | Verificación |
|---|---|---|---|
| T1 | Ninguno (medición) | Informe de cuántos textos de los fixtures o `datos_fx` terminan en `\n` en campos con `pattern`. Si hay más de 0, detenerse. | Script de lectura |
| T2 | `server/jej_kernel/contratos.py` | `_validador()` único creado con `jsonschema.validators.extend(Draft202012Validator, {"pattern": _pattern_ecma})`. `_pattern_ecma` traduce los `$` de ancla a `\Z`, con caché `lru_cache` por patrón, y conserva el mensaje de error de jsonschema. `errores` y `errores_ref` lo usan. | `pixi run test` |
| T3 | `server/tests/kernel/test_patrones_ecma.py` (nuevo) | Ver la sección 7 | `pixi run test` |
| T4 | `docs/adr/0046-…` **o** una nota en ADR 0005 | Registrar que el dialecto es ECMA-262 y que el validador de Python lo emula. Recomendación: una enmienda corta al ADR del kernel en lugar de un ADR nuevo [S]. | `test_indice_adr.py` |
| T5 | `docs/INFORME_ENCARGO23.md`, `knowledge/ESTADO.md` | Informe con el formato habitual | `/verificar-cambios` y el subagente `reviewer` |

Si se elige la opción S, T2 se reemplaza por los 39 cambios del anexo, sin tocar `contratos.py`. Se aplica la misma batería de pruebas y una meta-prueba: todo `pattern` que termina en `$` termina en `(?!\n)$`.

## 5. Efecto sobre coordenadas, unidades y precisión
Ninguno. Solo cambia la aceptación de textos con salto final. Los números, los marcos (ADR 0004) y el SHA canónico (ADR 0005) no cambian; `sha256` sigue siendo de 64 hexadecimales.

## 6. Contratos tocados
- **Opción K:** ningún archivo de `contracts/`. Cambia la semántica de validación de todos los contratos, así que requiere tu aprobación explícita (D-F1).
- **Opción S:** 19 archivos de `contracts/schemas`, con aprobación humana.

## 7. Pruebas y controles negativos
1. **Negativo:** en cada uno de los 39 patrones, un ejemplo válido con `"\n"` al final se rechaza. Fijar los 5 representativos (`sha256`, `id`, `ifc_guid` con `$` en la clase, `consulta_elementos` vacío, `$defs/ruta` del paquete). El resto se cubre por generación: tomar un valor válido de cada fixture y agregarle `\n`.
2. **Positivo:** todos los fixtures existentes siguen válidos y la línea base de pytest no cambia, salvo las pruebas nuevas.
3. **Clase:** `^[0-9A-Za-z_$]{22}$` sigue aceptando un `$` literal dentro del GUID.
4. **Alternancia vacía:** `consulta_elementos = ""` sigue válido; `"\n"` se rechaza.
5. **Paridad:** el resultado de `_pattern_ecma` coincide con el patrón original en todo caso sin `\n` final (muestra con los fixtures).
6. **Sin anclas:** el `contains` de `survey-frame-1` no cambia de comportamiento.
7. **Control de la prueba:** con el validador sin extender, la prueba 1 falla. Se demuestra parametrizando el validador.

## 8. Riesgos
- Un productor interno que escriba hoy un `\n` final: T1 lo detecta antes.
- Un traductor de `$` incompleto (escapes dentro de clases): la prueba 3 y la compilación de los 40 lo cubren.

## 9. Dependencias
- No depende de fusionar el PR 33, pero conviene después: si va antes, el PR 33 necesita rebase de `contratos.py` (NV si choca).
- No depende de G1-T10.

## Anexo — opción S: los 39 diffs exactos (patrón actual → propuesto)
| # | Contrato | Ruta JSON | Patrón actual | Patrón propuesto (opción S) |
|---|---|---|---|---|
| 1 | `common-1.schema.json` | `/$defs/id` | `^[A-Z0-9][A-Z0-9._-]{0,63}$` | `^[A-Z0-9][A-Z0-9._-]{0,63}(?!\n)$` |
| 2 | `common-1.schema.json` | `/$defs/sha256` | `^[0-9a-f]{64}$` | `^[0-9a-f]{64}(?!\n)$` |
| 3 | `drawing-view-1.schema.json` | `/properties/generador/properties/version` | `^[0-9]+\.[0-9]+\.[0-9]+$` | `^[0-9]+\.[0-9]+\.[0-9]+(?!\n)$` |
| 4 | `exchange-1.schema.json` | `/properties/linea/properties/codigo` | `^[A-Z0-9-]{1,32}$` | `^[A-Z0-9-]{1,32}(?!\n)$` |
| 5 | `exchange-1.schema.json` | `/properties/tramos/items/properties/spec_ref` | `^[A-Z0-9._-]+@[0-9]+$` | `^[A-Z0-9._-]+@[0-9]+(?!\n)$` |
| 6 | `frame-link-1.schema.json` | `/properties/confirmacion/properties/persona` | `^U-[0-9]{4,}$` | `^U-[0-9]{4,}(?!\n)$` |
| 7 | `hid-common-1.schema.json` | `/$defs/motivo/properties/codigo` | `^[A-Z0-9_]+$` | `^[A-Z0-9_]+(?!\n)$` |
| 8 | `hydraulic-result-1.schema.json` | `/properties/motor` | `^[a-z0-9_.]+@[0-9][0-9A-Za-z.+-]*$` | `^[a-z0-9_.]+@[0-9][0-9A-Za-z.+-]*(?!\n)$` |
| 9 | `issue-1.schema.json` | `/properties/id` | `^INC-[0-9]{6}$` | `^INC-[0-9]{6}(?!\n)$` |
| 10 | `issue-1.schema.json` | `/$defs/persona` | `^U-[0-9]{4,}$` | `^U-[0-9]{4,}(?!\n)$` |
| 11 | `layer-map-1.schema.json` | `/properties/capas/items/properties/nombre` | `^[A-Z0-9_-]{1,64}$` | `^[A-Z0-9_-]{1,64}(?!\n)$` |
| 12 | `layer-map-1.schema.json` | `/properties/capas/items/properties/linea_codigo` | `^[A-Z0-9-]{1,32}$` | `^[A-Z0-9-]{1,32}(?!\n)$` |
| 13 | `layer-map-1.schema.json` | `/properties/bloques/items/properties/nombre` | `^[A-Z0-9_-]{1,64}$` | `^[A-Z0-9_-]{1,64}(?!\n)$` |
| 14 | `material-1.schema.json` | `/$defs/tuberia/properties/spec_ref` | `^[A-Z0-9._-]+@[0-9]+$` | `^[A-Z0-9._-]+@[0-9]+(?!\n)$` |
| 15 | `model-manifest-1.schema.json` | `/properties/modelo/properties/linea_codigo` | `^[A-Z0-9-]{1,32}$` | `^[A-Z0-9-]{1,32}(?!\n)$` |
| 16 | `model-manifest-1.schema.json` | `/properties/elementos/items/properties/ifc_guid` | `^[0-9A-Za-z_$]{22}$` | `^[0-9A-Za-z_$]{22}(?!\n)$` |
| 17 | `profile-view-1.schema.json` | `/properties/linea/properties/codigo` | `^[A-Z0-9-]{1,32}$` | `^[A-Z0-9-]{1,32}(?!\n)$` |
| 18 | `progress-cut-1.schema.json` | `/$defs/tarea/properties/id_externo` | `^[A-Za-z0-9._-]{1,64}$` | `^[A-Za-z0-9._-]{1,64}(?!\n)$` |
| 19 | `progress-cut-1.schema.json` | `/$defs/tarea/properties/wbs` | `^[0-9]+(\.[0-9]+)*$` | `^[0-9]+(\.[0-9]+)*(?!\n)$` |
| 20 | `progress-cut-1.schema.json` | `/$defs/alerta/properties/codigo` | `^[A-Z][A-Z0-9_]+$` | `^[A-Z][A-Z0-9_]+(?!\n)$` |
| 21 | `project-package-1.schema.json` | `/properties/proyecto` | `^[A-Z0-9-]{1,32}$` | `^[A-Z0-9-]{1,32}(?!\n)$` |
| 22 | `project-package-1.schema.json` | `/properties/linea` | `^[A-Z0-9-]{1,32}$` | `^[A-Z0-9-]{1,32}(?!\n)$` |
| 23 | `project-package-1.schema.json` | `/properties/comparaciones/items/properties/a` | `^v[0-9]+$` | `^v[0-9]+(?!\n)$` |
| 24 | `project-package-1.schema.json` | `/properties/comparaciones/items/properties/b` | `^v[0-9]+$` | `^v[0-9]+(?!\n)$` |
| 25 | `project-package-1.schema.json` | `/properties/comparaciones/items/properties/archivo` | `^comparacion-v[0-9]+-v[0-9]+\.json$` | `^comparacion-v[0-9]+-v[0-9]+\.json(?!\n)$` |
| 26 | `project-package-1.schema.json` | `/$defs/ruta` | `^[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*$` | `^[A-Za-z0-9_][A-Za-z0-9_.-]*(/[A-Za-z0-9_][A-Za-z0-9_.-]*)*(?!\n)$` |
| 27 | `project-package-1.schema.json` | `/$defs/ruta_escena` | `^scene-config-v[0-9]+\.json$` | `^scene-config-v[0-9]+\.json(?!\n)$` |
| 28 | `route-model-1.schema.json` | `/properties/linea/properties/codigo` | `^[A-Z0-9-]{1,32}$` | `^[A-Z0-9-]{1,32}(?!\n)$` |
| 29 | `route-model-1.schema.json` | `/$defs/tramo/properties/spec_ref` | `^[A-Z0-9._-]+@[0-9]+$` | `^[A-Z0-9._-]+@[0-9]+(?!\n)$` |
| 30 | `scene-config-1.schema.json` | `/properties/linea` | `^[A-Z0-9-]{1,32}$` | `^[A-Z0-9-]{1,32}(?!\n)$` |
| 31 | `scene-config-1.schema.json` | `/properties/capas/items/properties/k` | `^[a-z0-9_]{1,32}$` | `^[a-z0-9_]{1,32}(?!\n)$` |
| 32 | `scene-config-1.schema.json` | `/properties/capas/items/properties/color` | `^#[0-9A-Fa-f]{6}$` | `^#[0-9A-Fa-f]{6}(?!\n)$` |
| 33 | `scene-config-1.schema.json` | `/properties/vistas/items/properties/k` | `^[a-z0-9_]{1,32}$` | `^[a-z0-9_]{1,32}(?!\n)$` |
| 34 | `schedule-csv-1.schema.json` | `/properties/id_externo` | `^[A-Za-z0-9._-]{1,64}$` | `^[A-Za-z0-9._-]{1,64}(?!\n)$` |
| 35 | `schedule-csv-1.schema.json` | `/properties/wbs` | `^[0-9]+(\.[0-9]+)*$` | `^[0-9]+(\.[0-9]+)*(?!\n)$` |
| 36 | `schedule-csv-1.schema.json` | `/properties/predecesoras/items` | `^[A-Za-z0-9._-]{1,64}$` | `^[A-Za-z0-9._-]{1,64}(?!\n)$` |
| 37 | `schedule-csv-1.schema.json` | `/properties/consulta_elementos` | `^(\|ids:[A-Za-z0-9._-]{1,64}(\\|[A-Za-z0-9._-]{1,64})*\|tramo:[A-Za-z0-9._-]*[0-9]+\.\.[A-Za-z0-9._-]*[0-9]+)$` | `^(\|ids:[A-Za-z0-9._-]{1,64}(\\|[A-Za-z0-9._-]{1,64})*\|tramo:[A-Za-z0-9._-]*[0-9]+\.\.[A-Za-z0-9._-]*[0-9]+)(?!\n)$` |
| 38 | `survey-frame-1.schema.json` | `/properties/declaracion/properties/persona` | `^U-[0-9]{4,}$` | `^U-[0-9]{4,}(?!\n)$` |
| 39 | `survey-frame-1.schema.json` | `/properties/validacion/properties/validador` | `^U-[0-9]{4,}$` | `^U-[0-9]{4,}(?!\n)$` |

Nota de lectura: los patrones del anexo van como expresión regular, sin el escape de JSON. En el archivo `.schema.json`, cada `\` se escribe `\\`. En la tabla, `\|` es el escape de Markdown de `|`. Regla de la opción S: reemplazar el `$` final por `(?!\n)$`.
