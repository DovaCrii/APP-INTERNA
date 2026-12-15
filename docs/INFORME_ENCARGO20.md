# Informe del encargo 20 — Descargas GNSS: ADR 0044 e ingesta de procedencia (bloque B5 / fase G5 de la ficha GNSS-P)

- Modelo ejecutor: Sonnet 5.5 (`claude-sonnet-5-5`). Planificó Opus 5.5 (ficha GNSS-P, 2026-12-15; ficha no versionada: NV).
- Rama: `encargo-20-gnss-descargas`, APILADA sobre `docs-gnss-aerogeo` (el ADR cita `docs/topo/PROCESO_GNSS_AEROGEO.md`, que solo existe en esa rama). Todo local: sin subir, sin PR. Integrar primero la rama base.

## Archivos tocados
- `docs/adr/0044-conexion-a-proveedores-gnss.md` (nuevo, PROPUESTO), `docs/adr/README.md` (fila 0044; «siguiente libre» 0045), `knowledge/ESTADO.md` (ADR propuestos vigentes: 0044), `knowledge/INDEX.md` (enlaces al ADR y a este informe).
- `worker/jej_worker/aerogeo_ingerir.py`: bloque aditivo `descargas` (clase `ErrorDescargas`, subclase de `ErrorIngesta`, con `codigo` estable).
- `server/tests/topo/test_aerogeo_ingerir.py` (pruebas aditivas) y `server/tests/docs/test_indice_adr.py` (ver desviación 1).
- Sin cambios en `CLAUDE.md`, `contracts/`, `reglas.py`, `geo-core`, `tasks.py` ni modelos/migraciones.

## Qué hace el bloque `descargas`
Cada registro (línea de `descargas.jsonl` de AeroGeo) se valida como PROCEDENCIA y se copia a `candidato["descargas"]` con `cadena = {registros, verificada}`. Rechazos con código estable: `descargas-no-es-lista`, `-registro-invalido`, `-campo-faltante`, `-campo-no-permitido`, `-campo-invalido`, `-url-no-publica` (usuario/clave, consulta o fragmento), `-esquema-no-admitido` (solo http/https), `-url-invalida`, `-sha-mal-formado`, `-resultado-desconocido`, `-hora-invalida`, `-cadena-rota`. El mensaje nunca repite el valor de la URL. Estado del candidato: sigue `PENDIENTE_DECLARAR`. Un manifiesto sin `descargas` produce la misma salida que antes (incluido `que_no_demuestra`).

## Pruebas (con controles negativos)
- `pixi run test-py`: 1280 pasadas antes, 1311 después (+31; 10 omitidas y 2 deseleccionadas sin cambio). `pixi run test` (Vitest): 693 pasadas. `pixi run lint`: verde.
- Positivas: 2 descargas encadenadas llevan procedencia y cadena verificada; 1 descarga (rechazo con SHA nulos) sin verificación de cadena; sin `descargas` igual que antes. Las 10 pruebas previas pasan sin cambios.
- Negativas (assertan el código estable): URL con `usuario:clave@`, solo usuario, `?token=`, fragmento, `ftp://`, `file://`; SHA mal formado en 4 campos x 3 variantes; resultado desconocido; campo faltante y campo extra; hora sin zona y código de error no estable; cadena alterada (registro modificado y `prev_sha` falso); `descargas` que no es lista; registro que no es objeto; SHA nulos en un `importado`.
- `server/tests/docs/test_indice_adr.py` sigue en verde sin debilitarlo.

## Efecto en coordenadas, unidades y precisión
Ninguno: no cambia marcos (ADR 0004) ni cálculos. Las coordenadas de referencia descargadas son candidatas y las confirma una persona. Sin valores numéricos de ingeniería por defecto.

## Límites
- El bloque valida forma, no autenticidad: la procedencia es lo que AeroGeo declara. En un extracto, la cadena no detecta la alteración de la última línea ni un recorte del final.
- AeroGeo escribe 64 ceros en `prev_sha` del primer registro de un archivo completo; aquí el primer registro solo debe ser 64 hex porque se admiten extractos (límite declarado).
- No hay persistencia en la base: la procedencia vive solo en el candidato (ficha posterior si se quiere guardar por proyecto, ADR 0006).
- NV: términos de uso de GEOCOM y CDDIS, licencia de convertToRinex, vigencia de patrones heredados, TLS por proveedor; descargas reales contra proveedores no probadas. Nombres cortos IGS desde la semana 2238: [E] con fuente citada en el ADR.
