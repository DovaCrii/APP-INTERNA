# ADR 0042 — Presentación del Mandante y evidencia

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-14
- Origen: ficha O-5 «revisión en bloque de ADR» (Opus 5.5), decisiones del usuario D-A3 y D-42a (b); ficha O-1 del Bloque B de Seguimiento (`FICHA_SEGUIMIENTO_BLOQUE_B.md`). Fichas O-5, O-1 y O-2 (esta última citada en la Decisión 4) no versionadas en `main` (rama `docs-fichas-piloto-lan` o informe del planner); NV
- Relación: cita ADR 0018 (relojes), 0029 (incidencias), 0030 (visibilidad del Mandante), 0031 (fechas de avance), 0035 (capa visual) y 0040 (entrada y navegación) sin contradecirlos salvo por las enmiendas de la Decisión 4 (a 0035 §4) y de la Decisión 2 (a 0030 §1, solo en el HTML)

## Contexto
- [H] La API de Seguimiento entrega al Mandante ids de persona `U-nnnn` (derivados del pk), `version`, `route_sha256` y la versión de diseño (campo `design_version_numero` del contrato `issue/1`) (ADR 0030 §1; `server/seguimiento/api.py`).
- [H] El correlativo `INC-nnnnnn` revela cuántas incidencias internas existen en el proyecto, aunque el Mandante solo vea las compartidas.
- [H] No hay un modelo de evidencia: hoy «declarado» y «verificado» existen como acciones separadas (`seguimiento.declarar_avance`, `seguimiento.verificar_avance`, `server/accounts/roles.py`), pero ninguna pantalla distingue con palabras qué está solo declarado.
- [H] El ADR 0035 §4 reserva la franja achurada para «no verificado» con significado único (FIXTURE y georreferencia no validada).

## Decisión
1. **Seudónimo solo en la presentación HTML.** Para el Mandante, la referencia de una incidencia es opaca: `R-` + HMAC-SHA-256 (clave dedicada `JEJ_CLAVE_SEUDONIMO`, sin valor por defecto) sobre «proyecto + número», truncada a 10 caracteres hexadecimales [S: suposición de diseño; con 40 bits la colisión es improbable por proyecto, pero no imposible, y por eso está definida la salida fail-closed de abajo]. Las personas se muestran como «Equipo J.E.J.». El Mandante no ve `version`, SHA ni la versión de diseño ni el `INC-`.
   - Forma cruzada: `INC-…` pedido por el Mandante y `R-…` pedido por un interno dan 404.
   - Si la clave falta, la vista del Mandante responde 404 (falla cerrado).
   - Si dos incidencias de un proyecto colisionan en la misma referencia `R-`, la vista responde 404 y registra el hecho (falla cerrado).
2. **Límite explícito.** `/api/v1/` sigue entregando `U-nnnn`, `INC-`, `version` y SHA al Mandante hasta la etapa E-I; la brecha B17 sigue abierta en la API. La Decisión 1 enmienda el ADR 0030 §1 solo en el HTML. **Reemplazada por la enmienda 2026-12-24, punto 1.**
3. **Evidencia = verificación registrada por un Revisor distinto del declarante.** Textos fijos: «Declarado, sin evidencia» y «Declarado y verificado por revisor». No es respaldo documental ni prueba en terreno.
4. **Enmienda al ADR 0035 §4.** La franja achurada conserva su significado «no verificado» y se aplica a: FIXTURE, georreferencia no validada y declaración de avance sin verificar. No la llevan los estados RESUELTA o CERRADA ni la integridad de documentos (ficha O-2). Siempre va con ícono y palabra.

## Consecuencias
- Rotar `JEJ_CLAVE_SEUDONIMO` cambia todas las referencias `R-`; las anteriores dejan de resolver.
- Sin clave configurada, el Mandante no puede abrir ninguna incidencia por HTML (404).
- Sin cambios en `contracts/` ni en el kernel: la proyección es de presentación.
- Reversible mientras no existan datos reales de clientes.

## Alternativas descartadas
- Seudonimizar también la API ahora: toca `contracts/` y el kernel; se difiere a E-I.
- Dejar las referencias como están: el `INC-nnnnnn` filtra el volumen interno.
- Marcar «sin verificar» solo con ícono: el color y el ícono solos no bastan (ADR 0027 §10).
- Adjunto documental como evidencia: es otro modelo (almacén, ADR 0006) y no es lo que se decidió aquí.

## Qué NO se afirma
- Que el Mandante no pueda enumerar incidencias por la API.
- Avance verificado en terreno.
- Que la referencia `R-` sea irreversible para quien tenga la clave.

## Enmienda 2026-12-24 (usuario; ficha `docs/ux/FICHA_E33_VISTA_MANDANTE.md`)
1. Reemplaza la Decisión 2: la API de Seguimiento responde 403 al Mandante, sin distinguir si la incidencia existe o está compartida. `/notificaciones` no le entrega elementos de proyectos donde es Mandante. Los contratos no cambian.
2. En comentarios, el Mandante ve «Usted», «Mandante», «Equipo J.E.J.» o «Participante anterior». Nunca nombres ni ids.
3. Los roles internos pueden ver la referencia `R-` dentro del detalle interno. La ruta con `R-` les sigue respondiendo 404.
4. En incidencias se usan las palabras del estado. «Declarado y verificado por revisor» queda para el avance, porque una incidencia también puede verificarla un Coordinador o su autor.
