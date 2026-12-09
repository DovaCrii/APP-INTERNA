# ADR 0012 — Diseño paramétrico: el trazado es la fuente, el 3D es derivado

- Estado: aceptado (transcrito del plan v2 §5)
- Fecha: 2026-12-09

## Decisión
La fuente de verdad es el `route-model/1` (nodos, tramos, componentes por estación, soportes, parámetros de proyecto y reglas).
GLB, IFC4, BOM y planos son derivados regenerables. No se edita geometría directa de elementos con dueño paramétrico.
Cada cambio es un **ChangeSet** (operaciones semánticas + QA + revisión) que, al publicarse, crea una **DesignVersion** inmutable.

## Implementado en el encargo 1
Reglas R-PEND, R-COTA, R-VANO y R-CONT; operaciones MOVER_NODO, FIJAR_EL_NODO, AGREGAR/QUITAR_SOPORTE,
FIJAR_ATRIBUTO_COMPONENTE y REEMPLAZAR_MODELO; revisor ≠ autor; QA con FALLA bloquea publicar.
**No implementado:** regeneración de GLB/IFC (requiere el pipeline existente, ausente), PARTIR_TRAMO, rebase.

## Consecuencias
Los parámetros de ingeniería (pendientes, vanos, tolerancias) no tienen valores por defecto en el código: vienen de
`project-parameters/1` con unidad, fuente y procedencia (los de prueba son FIXTURE).
