# ADR 0029 — Seguimiento: incidencias y avance C3 (enmienda de ADR 0018 §C3)

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: `docs/ux/FICHA_SEGUIMIENTO_C4D.md` (decisiones aprobadas por el usuario); enmienda el apartado C3 de ADR 0018

## Contexto
ADR 0018 dejó C3 (plan frente a real) pendiente para la fase 4. La ficha de seguimiento C4D aprobó un modelo de
incidencias ligadas a elementos del trazado y un avance programado/real/verificado por corte. Todo valor de
ingeniería sale de una fuente o es FIXTURE (CLAUDE.md §3).

## Decisión
1. **Incidencias** (`issue/1`): ancladas a un `jej_id` y a la versión de diseño en que se crearon. Máquina de estados como
   datos (`jej_kernel/seguimiento.py`, `TRANSICIONES`): ABIERTA, EN_CURSO, RESUELTA, CERRADA, DESCARTADA. Quien resolvió
   no verifica (verificador ≠ declarante). El Mandante solo ve lo `COMPARTIDA_MANDANTE`, en lectura y comentando; lo demás responde 404.
2. **Concurrencia**: transición con UPDATE condicional (pk + versión + estado). Si no cambia exactamente una fila, 409
   `ConflictoVersion`; nunca IntegrityError. Historial inmutable y auditoría por cada transición.
3. **Ancla obsoleta**: advertencia calculada con C1 entre la versión del ancla y la vigente; nunca cambia el estado.
4. **Avance C3** (`progress-cut/1`): peso de tarea = `peso_valor` del CSV (en m, con fuente); avance de tarea = longitud 3D de
   los tramos completados sobre la vinculada, derivada del route-model. Programado LINEAL_DIAS solo si el proyecto declara
   `c3_distribucion_plan`; si no, NO_EVALUADO (no se asume método). El día de corte lo declara el proyecto (`c3_dia_corte`).
5. **Cortes**: emitidos y congelados (único por proyecto+línea+fecha, SHA del resultado); no se recalculan. Vista previa sin guardar.
   Cronograma CSV todo o nada, con gramática de `consulta_elementos` (`ids:` y `tramo:` por rango).
6. **Permisos**: matriz única `accounts/roles.py` (importar y emitir: Coordinador; declarar: Coordinador o Proyectista;
   verificar: Revisor). API `/api/v1/` con 401/403/404/409/422.

## Consecuencias
- Cambios en `contracts/`: `issue-1`, `progress-cut-1`, campos opcionales `c3_*` y la gramática de consulta (autorizados).
- La unidad de peso admitida es solo `m`; otras unidades se alertan (UNIDAD_NO_ADMITIDA) hasta tener fuente.
- Sin UI en este encargo: el Bloque B (visor) queda para después de v3.
- Límite: concurrencia verificada con una intercalación simulada en SQLite; falta repetirla con PostgreSQL real.

## Alternativas descartadas
- Recalcular cortes emitidos al cambiar el diseño: rompe la trazabilidad del reporte entregado.
- Programado con método por defecto: sería un valor de ingeniería sin fuente.
- Bloqueo pesimista de la incidencia: peor con varios usuarios; el UPDATE condicional basta.

## Notas
- **Cobertura de la prueba PostgreSQL (2026-12-14, ficha O-5):** [H] `server/tests/django/test_concurrencia_pg.py` cubre solo la publicación de diseño (`design.services.publicar`, defecto abierto de S1b). No cubre las transiciones de incidencias ni la concurrencia de Seguimiento; el límite de «Consecuencias» sigue vigente para ellas.
