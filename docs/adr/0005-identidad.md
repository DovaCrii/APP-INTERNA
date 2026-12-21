# ADR 0005 — Identidad estable: `jej_id`, `deriva_de` y nombre de malla como etiqueta

- Estado: aceptado (transcrito del plan v2 §4 y ficha §2/§4)
- Fecha: 2026-12-09

## Contexto
Hoy la identidad de una pieza es el nombre del nodo GLB (`TUBO_hdpe_Cell_118`); el sufijo `Cell_n` probablemente
depende del orden de exportación (`visor_3D_README.md` §3.1). Eso no sirve para tareas, 4D ni incidencias.

## Decisión
- Todo nodo, tramo, componente y soporte del route-model tiene un `id` estable (patrón `^[A-Z0-9][A-Z0-9._-]{0,63}$`).
- Un tramo partido conservará los ids originales en `deriva_de` (la operación `PARTIR_TRAMO` queda solo en el esquema:
  su semántica es una decisión abierta devuelta a Opus).
- El nombre de la malla GLB es solo una etiqueta; el `ifc_guid` se derivará de forma determinista desde `jej_id` (no implementado aún).
- La forma canónica y el SHA-256 del route-model (`canonico.py`/`canonico.ts`, versión `jej.canonico/2`) permiten detectar
  cambios reales: se omiten `relojes`, se ordenan colecciones por id y se redondea por sufijo (_m 6, _mm 3, _pct 4, _deg 6)
  escalando y con medio-par explícito; la salida se arma con aritmética entera (sin exponentes ni ceros finales), un float
  entero se emite como entero y NaN/Inf se rechazan. Python y TS comparten 14 casos de referencia. La versión del algoritmo
  se guarda junto al SHA (`canonico_version`).
- Los vínculos con la herramienta de origen (handle DWG, ElementID DGN, GlobalId IFC) se guardan aparte (`ToolElementRef`).

## Consecuencias
Las tareas, incidencias y vínculos 4D se anclan a `jej_id`, no al nombre de malla. Los cambios de versión se pueden comparar (C1).

## Dialecto de expresiones regulares (enmienda, Encargo 23, 2026-12-22)
Los `pattern` de `contracts/schemas` siguen ECMA-262, el dialecto que declara JSON Schema 2020-12: sin el flag `m`, `$` es el fin absoluto del texto. El `re` de Python calza `$` también antes de un `\n` final. Por eso el validador de Python (`server/jej_kernel/contratos.py`) emula ECMA-262: antes de compilar, convierte en `\Z` cada `$` de ancla (fuera de una clase `[...]` y sin escapar). Los esquemas no cambian y el contrato sigue en `/1`. Efecto: un texto con `\n` final ya no cumple `sha256`, `id` ni los demás patrones anclados. Límites: solo se emula `$` y solo en `pattern` (`patternProperties` sigue con `re` de Python, más estricto, un uso en `project-parameters-1`); `[]` y `[^]` se tratan como en Python (ningún patrón los usa). Fuera de alcance: otras diferencias de dialecto (`\d`, `\w`, Unicode); los patrones usan clases explícitas. Pruebas: `server/tests/kernel/test_patrones_ecma.py`. Fuente: `docs/ux/FICHA_E23_PATRONES_ECMA.md`.
