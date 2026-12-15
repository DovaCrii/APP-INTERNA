# ADR 0031 — Avance C3: fecha del hecho y fecha de registro (enmienda de ADR 0029 §4-5)

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: `docs/ux/FICHA_SEGUIMIENTO_11B.md` (hallazgo 8), aprobada por el usuario

## Contexto
ADR 0029 §5 congela los cortes emitidos, pero el avance se declaraba con una sola fecha. Una declaración con fecha
anterior a un corte ya emitido cambiaría en silencio lo que ese corte habría contado si se recalculara.

## Decisión
1. **Dos fechas**: la fecha del hecho (la declara el usuario) y la fecha de registro (la pone el servidor: `creado_en` de la declaración, `verificado_en` de la verificación). La de registro no se acepta del cliente.
2. **Registro tardío**: si la fecha del hecho es igual o anterior al último corte emitido de la línea, se exige motivo (422 sin él). El corte siguiente lo informa como alerta AVISO (`AVANCE_REGISTRADO_TRAS_CORTE`, `VERIFICACION_TRAS_CORTE`).
3. **Lo emitido no cambia**: el «real» de cada corte es lo que se sabía al emitirlo. Una declaración cuenta en un corte solo si su registro es anterior o igual a ese momento (`conocido_a`). La curva de un corte nuevo toma los puntos anteriores de los cortes ya emitidos, sin recalcularlos.
4. **Corrección = anulación**: `AnulacionAvance` inmutable (solo Coordinador, con motivo). El cálculo deja de contar la declaración desde la hora de anulación (alerta `AVANCE_ANULADO_TRAS_CORTE`); el dato correcto se declara aparte. No se edita ni se borra.
5. **Orden de cortes**: solo se emite un corte con fecha posterior al último emitido de la línea (409 si no).
6. **Auditoría**: `auditar_corte` recalcula un corte con `conocido_a` igual a su hora de emisión y compara; devuelve False si el resultado guardado fue alterado.

## Consecuencias
- Estas dos fechas no forman parte de los cuatro relojes de ADR 0018: son registro de aplicación, no procedencia de un dato de ingeniería.
- `registrado_en` no prueba cuándo ocurrió algo en terreno; solo cuándo lo supo el sistema.
- Los cortes emitidos antes de este cambio tienen curvas recalculadas con la lógica anterior; las verificaciones previas sin `verificado_en` hacen no confiable `auditar_corte` para cortes anteriores a la migración.
- No es inmutabilidad legal ni bitemporalidad completa. La concurrencia no se probó en PostgreSQL.

## Alternativas descartadas
- Bloquear toda fecha pasada: impide registrar lo que sí ocurrió.
- Recalcular los cortes con el dato nuevo: rompe lo ya entregado.
- Editar la declaración: pierde el rastro.
