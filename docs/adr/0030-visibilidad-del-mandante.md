# ADR 0030 — Visibilidad del Mandante en incidencias (enmienda de ADR 0029 §1)

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: `docs/ux/FICHA_SEGUIMIENTO_11B.md` (hallazgo 6), aprobada por el usuario
- Enmienda (en la presentación HTML): ver ADR 0042 (seudónimo de la referencia y de las personas para el Mandante en el HTML; la API de §1 no cambia).

## Contexto
ADR 0029 §1 dice que el Mandante ve solo lo `COMPARTIDA_MANDANTE`, en lectura y comentando. Faltaba definir qué ve
de una incidencia compartida: el historial y los comentarios podían traer notas internas (p. ej. el motivo de un
rechazo) escritas antes de decidir compartir.

## Decisión
1. **Campos vigentes** que ve el Mandante: título, descripción, tipo, prioridad, estado, vence, ancla, personas, resolución o motivo vigentes y `relojes.ejecucion`. Los ids de persona siguen siendo `U-nnnn`.
2. **Historial**: solo los eventos ocurridos mientras la incidencia estuvo compartida (se decide por el orden de los eventos, no por su `ts`); nada anterior al primer COMPARTIR. Una función pura del kernel (`proyectar_para_mandante`) produce la vista y la valida contra `issue/1`.
3. **Comentarios**: cada uno tiene visibilidad `INTERNO` o `COMPARTIDO`, inmutable; por defecto `INTERNO` (falla cerrado). El Mandante siempre escribe `COMPARTIDO`. En una incidencia interna no se acepta `COMPARTIDO` (422).
4. **Dejar de compartir**: acción `DEJAR_DE_COMPARTIR` (solo Coordinador, desde COMPARTIDA, motivo obligatorio). Desde entonces el Mandante recibe 404 y no se le notifica. COMPARTIR solo desde INTERNA; repetirlo se deniega. Al volver a compartir ve los eventos de cada periodo compartido, no los internos.
5. **Confirmación**: COMPARTIR exige `confirmar: true` (si no, 422), tras un aviso que enumera lo que verá el Mandante.

## Consecuencias
- Cambio ADITIVO en `contracts/schemas/issue-1.schema.json`: `DEJAR_DE_COMPARTIR` en `evento.accion` (autorizado solo para eso).
- Lo que el Mandante ya vio no se puede retirar al dejar de compartir; esto no prueba que «nunca vio» lo anterior si alguien le copió datos por otro canal.
- Los comentarios previos al cambio se consideran `INTERNO`, salvo los escritos por Mandantes (`COMPARTIDO`).

## Alternativas descartadas
- Mostrar todo el historial: filtra notas internas.
- Filtrar el historial por fecha: el reloj puede desordenarse; se usa el orden de los eventos.
- Comentarios compartidos por defecto: falla abierto.

## Enmienda 2026-12-24 (usuario; ficha `docs/ux/FICHA_E33_VISTA_MANDANTE.md`)
En la pantalla del Mandante, los eventos compartidos muestran solo el hecho y la fecha, sin notas. La resolución y el motivo de descarte vigentes se muestran aparte. Si se aprueba la enmienda del ADR 0042, el Mandante deja de usar la API de Seguimiento.
