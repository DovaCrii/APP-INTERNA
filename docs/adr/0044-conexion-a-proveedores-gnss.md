# ADR 0044 — Conexión a proveedores GNSS: el descargador vive en AeroGeo y la plataforma ingiere por manifiesto

- Estado: propuesto (decide el usuario; no es vigente hasta que lo acepte)
- Fecha: 2026-12-15
- Origen: ficha GNSS-P, fase G5 (Opus 5.5, 2026-12-15), bloque B5; ficha no versionada en `main`; NV
- Relación: cita ADR 0006 (almacén por SHA-256 de bytes y procedencia por proyecto), 0010 (licencias), 0032 (marcos por levantamiento), 0033 (rescate ampliado de Aero*) y 0034 (AeroGeo como motor externo, ingesta por manifiesto). Se apoya en `docs/topo/PROCESO_GNSS_AEROGEO.md` (documento de rescate, rama base `docs-gnss-aerogeo`; no está en `main` mientras esa rama no se integre)

## Contexto
Marcas: [H] verificado leyendo el archivo citado; [E] estimación; [S] suposición; NV no verificado.
- [H] AeroGeo (herramienta externa, MIT, sin `.git`) ya tiene el proceso GNSS fuera de línea: QC de RINEX, PPK, PPP, amarre, CRS, geoetiquetado. La plataforma lo ingiere como CANDIDATO por manifiesto y huella, sin importar código (ADR 0034; `worker/jej_worker/aerogeo_ingerir.py`).
- [H] La descarga de productos de proveedores (observaciones de estaciones de referencia, órbitas, relojes, sesgos, coordenadas de referencia) es la fase 8 de AeroGeo, paquete hermano `aerogeo_red`. Hoy está implementada con un descargador (`descargar.py`), un catálogo de proveedores como datos (`proveedores.toml`) y una auditoría encadenada (`auditoria.py`, archivo `descargas.jsonl`). Leído en modo solo lectura el 2026-12-15.
- [H] Solo se probó con un servidor local y datos sintéticos. No hay evidencia de una descarga real contra un proveedor público desde esta implementación.
- [H] El catálogo actual solo lista proveedores públicos; los tres patrones vienen de la configuración de un cliente de descarga heredado y su vigencia es NV. El descargador solo soporta `http` y `https`; `ftp` y la compresión `.Z` responden con error estable y quedan para un bloque posterior.
- [H] Cada línea de `descargas.jsonl` lleva: proveedor, tipo, URL pública, host, hora (UTC), estado HTTP, tamaño, SHA-256 del archivo bruto y del contenido, resultado (`importado`, `rechazado`, `sin_validador`), código de error estable, SHA-256 del catálogo usado y `prev_sha` (SHA-256 de la línea anterior).

## Decisión
1. **El descargador vive en AeroGeo; la plataforma solo INGIERE por manifiesto.** Coherente con ADR 0034 (motor externo, sin importar código) y ADR 0033 (no se porta código de Aero*). La plataforma no abre conexiones a proveedores GNSS ni ejecuta el descargador.
2. **Ingesta aditiva.** Un manifiesto de AeroGeo puede traer un bloque `descargas` (lista de líneas de auditoría). El adaptador las valida y las lleva al candidato como PROCEDENCIA. No hay tabla nueva, job nuevo ni escritura a la base en este ADR. El estado de georreferencia sigue `PENDIENTE_DECLARAR` (ADR 0032 R1); las coordenadas de referencia descargadas son candidatas y las confirma una persona.
3. **Identidad y procedencia (ADR 0006).** El archivo descargado se identifica por el SHA-256 de sus bytes (`sha256_bruto`); el SHA del contenido descomprimido (`sha256_contenido`) se informa aparte. La procedencia (proveedor, URL pública, hora, resultado) es por proyecto y de solo agregar, no un atributo del blob. Cuándo esa procedencia se guarda en la base de la plataforma queda para una ficha posterior; hoy vive en el candidato.
4. **Catálogo como datos versionado en AeroGeo**, no en `contracts/` ni en el código de la plataforma. La plataforma solo conserva `version_catalogo` (SHA-256 del catálogo usado), para saber con qué lista se descargó. El catálogo CRS curado sigue siendo de AeroGeo (D-T9).
5. **Reglas de la descarga (las cumple AeroGeo; la plataforma rechaza lo que las contradiga).**
   - Solo bajo orden explícita de una persona; nunca en segundo plano ni por sugerencia de un agente.
   - Lista cerrada de hosts por proveedor; redirecciones fuera de la lista se rechazan.
   - Cuarentena y validación de contenido antes de importar; sin lector de validación, el archivo queda en cuarentena como `sin_validador` y no se importa.
   - Auditoría encadenada por SHA-256 (`prev_sha`), de solo agregar. Límite honesto: una cadena no detecta la alteración de la última línea ni un recorte del final sin un SHA final guardado aparte.
   - Credenciales fuera del repositorio, de la base de datos y de los registros. Se entregan por un resolvedor inyectado; el almacén de credenciales del sistema operativo es el destino recomendado (NV: no evaluado aquí). Nunca viajan por `http` fuera del equipo local.
   - La URL auditada no lleva usuario, clave ni consulta. El adaptador de la plataforma rechaza con error estable cualquier registro que las traiga, y no repite el valor en el mensaje.
   - Nada de datos de cliente sale a internet. **Fuga residual declarada:** el pedido mismo revela la estación y la fecha consultadas al proveedor.
6. **Validación en la plataforma (`aerogeo_ingerir`).** Cada registro de `descargas` exige todos los campos (lista cerrada, sin campos extra), esquema `http` o `https`, URL sin usuario ni consulta, SHA-256 de 64 hex en minúscula (los de un rechazo pueden ser nulos), resultado conocido, código de error estable o nulo, hora ISO 8601 con zona y, desde el segundo registro, `prev_sha` igual al SHA-256 del registro anterior. Un manifiesto sin `descargas` se ingiere igual que antes.

## Consecuencias
- Un solo lugar descarga y audita (AeroGeo); la plataforma no necesita red hacia proveedores ni credenciales de proveedor. Reversible: el bloque es aditivo y opcional.
- AeroGeo escribe 64 ceros en `prev_sha` del primer registro de un archivo completo; aquí el primer registro solo debe ser 64 hex porque se admiten extractos (límite declarado).
- La procedencia de descargas llega a la plataforma como texto declarado por AeroGeo: no autentica por sí sola. La verificación de la cadena sobre un extracto no prueba que no falten registros (límite declarado en el candidato).
- **Efecto en coordenadas, unidades y precisión: ninguno.** No cambia marcos ni cálculos (ADR 0004); las coordenadas de referencia descargadas son candidatas y las confirma una persona. No hay valores numéricos de ingeniería por defecto.
- El número de pruebas de AeroGeo y su estado de verificación en producción no se afirman aquí.

## Alternativas descartadas
- Portar el código de descarga al worker de la plataforma: copia código de AeroGeo (ADR 0033, 0034), duplica el mantenimiento y obliga a la plataforma a tener red y credenciales hacia proveedores.
- Un descargador propio en el worker, sin AeroGeo: rehace el catálogo, la cuarentena y la auditoría que ya existen, y rompe la separación de ADR 0034.
- Catálogo de proveedores en `contracts/`: lo vuelve parte del contrato de la plataforma, exige aprobación humana en cada cambio de URL y mezcla datos operativos con esquemas.

## Lo que NO está verificado (NV)
- Términos de uso de GEOCOM y de CDDIS (D-7): NV. AeroGeo anota que CDDIS exige inicio de sesión Earthdata; esos proveedores no están en el catálogo del piloto. Que el uso automatizado esté permitido: NV.
- Licencia de convertToRinex (D-9): NV.
- Vigencia de los patrones de URL heredados y del servicio de cada proveedor: NV. La del FTP de SIRGAS e IGN en particular: NV.
- Nombres cortos de productos IGS obsoletos desde la semana GPS 2238: [E] la guía oficial de IGS para la transición a nombres largos fecha el cambio el 2022-11-27 y dice que desde esa semana no se emiten nombres cortos para los productos finales, rápidos y ultrarrápidos (fuente: IGS, «Guideline for the transition of the IGS products to IGS20 and long filenames», v2.0, `https://files.igs.org/pub/resource/guidelines/Guideline_for_the_transition_of_the_IGS_products_to_IGS20_and_long_filenames_v2.0.pdf`; leí un resumen de búsqueda, no el PDF completo). Que los otros proveedores sigan el mismo criterio: NV.
- TLS por proveedor: NV (no se comprobó qué proveedores ofrecen https). El FTP y la compresión `.Z` no tienen soporte aún en el descargador.
- Almacén de credenciales del sistema operativo como destino: recomendado, no evaluado.
- Que una descarga real contra un proveedor público funcione: NV (solo servidor local y datos sintéticos).
