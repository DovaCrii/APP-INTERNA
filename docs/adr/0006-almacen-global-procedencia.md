# ADR 0006 — Almacén global de archivos con procedencia por proyecto

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-14
- Origen: ficha O-5 «revisión en bloque de ADR» (Opus 5.5), decisiones D-06 (a) y D-R1 (a); ficha O-4. Las fichas O-4, O-5, E-C T1 y E-D T2 citadas en este ADR: ficha no versionada en `main` (rama `docs-fichas-piloto-lan` o informe del planner); NV
- Relación: cita ADR 0005 (identidad y SHA canónico), 0018 (relojes y procedencia), 0030 (visibilidad del Mandante) y 0042 (presentación del Mandante). Reutiliza el número 0006 del título «Almacenamiento inmutable» del plan v2; no hay archivo anterior con ese número en ninguna rama

## Contexto
Verificado leyendo el código en esta rama ([H]; lo no leído se marca NV).
- [H] `SourceFile` es global: su clave primaria es el SHA-256 y guarda los metadatos de la **primera** subida (`tipo_verificado`, `nombre_original`, `ruta_relativa`, `subido_por`, `subido_en`) (`server/core/models.py`).
- [H] `Revision` ya guarda `nombre_original` y `subida_por` propios (`server/registro/models.py`), de modo que la procedencia por subida ya existe a medias, pero el tipo verificado de cada subida no se guarda.
- [H] La descarga toma el tipo de `SourceFile` (`abrir_para_descarga` devuelve `fuente.tipo_verificado`, `server/registro/servicios.py`): un archivo subido por otro proyecto con otro nombre o extensión se descarga con los metadatos de quien subió primero.
- [H] Al subir se escribe primero a disco (`guardar_subida`) y después se crea la fila de `SourceFile` (`subir_revision`, `server/registro/servicios.py`).
- [H] La clave en disco incluye la extensión: `fuentes/<sha[:2]>/<sha>.<ext>` (`clave_para`, `server/registro/almacen.py`). Los mismos bytes subidos con otra extensión generan una segunda copia física sin fila que la use (huérfana).
- [H] `Levantamiento.sha256` (Topografía) es un campo de texto sin relación con `SourceFile` (`server/topografia/models.py`).
- NV: el tiempo de respuesta de una subida de contenido ya existente frente a una nueva no se midió.

## Decisión
1. **Un blob por contenido.** La identidad es el SHA-256 de los bytes. Hay una copia física por SHA. Si ya existe, se verifica la existente (SHA de su contenido) y no se escribe otra. La clave en disco es la de la primera subida: `fuentes/<sha[:2]>/<sha>.<ext>`.
2. **Procedencia por proyecto.** Tabla de solo agregar con: proyecto, SHA, nombre original, extensión declarada, tipo verificado en esa subida, quién, cuándo y objeto de origen. Todo lo que un proyecto muestra o sirve sale de su propia procedencia. `SourceFile.nombre_original`, `subido_por` y `tipo_verificado` pasan a ser legado de «primer registro» y no se muestran.
3. **Sin oráculo de deduplicación.** Una subida de contenido ya existente da la misma respuesta y deja la misma auditoría visible que una subida nueva.
4. **Disco antes que base, y se tolera el huérfano.** La escritura a disco es atómica y va primero; después se escribe la base. Se tolera un blob huérfano, nunca una referencia a un archivo inexistente. Los huérfanos se listan en simulación (ficha E-D T2). Borrar requiere una decisión de retención del usuario.
5. **Descargas autorizadas por proyecto** (`registro.descargar`). La integridad se calcula sobre el mismo descriptor que se sirve; el nombre y el tipo de la descarga vienen de la procedencia del proyecto, no de `SourceFile`.
6. **Mandante:** 404 en Documentos (D-R1 a). Compartir documentos con el Mandante exige un ADR propio, análogo al 0030.
7. **Este SHA es de bytes**, no el `jej.canonico/2` del ADR 0005. `route_sha256` nunca es clave del almacén.
8. **Alcance:** registro de documentos. Topografía (`Levantamiento.sha256`) se resuelve en su propia ficha.

## Consecuencias
- Migración que puebla la procedencia desde `Revision` con origen `MIGRADO`. Límite declarado: el tipo verificado de las revisiones previas se toma del de `SourceFile`, no de cada subida.
- El respaldo usa un manifiesto de SHA (ficha E-C T1).
- Reversible mientras no existan datos reales: la tabla de procedencia es aditiva.
- La extensión de la clave en disco no se migra: las copias huérfanas por cambio de extensión se listan, no se borran.

## Alternativas descartadas
- Un blob por proyecto: duplica espacio y rompe la verificación única por contenido.
- Dejarlo como está: expone metadatos de un proyecto a otro y sirve el tipo equivocado.
- Migrar todas las claves a `<sha>` sin extensión: reescribe el almacén y no resuelve la procedencia.

## Qué NO se afirma
- Que el tiempo de respuesta no revele la deduplicación (NV).
- Cifrado en reposo.
- Política de retención ni borrado.
- Compatibilidad con almacenamiento S3.
