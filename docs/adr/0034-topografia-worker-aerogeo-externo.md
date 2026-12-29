# ADR 0034 — Sección Topografía: procesamiento en el worker y AeroGeo como motor externo

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-14
- Origen: `docs/ux/FICHA_TOPO0_AEROGEO.md`, aprobada por el usuario con las recomendaciones D-T0 a D-T9 (2026-12-11)
- Relación: cita ADR 0004 (marco espacial), 0010 (licencias), 0028 (MVP Aero*), 0032 (marcos por levantamiento) y 0033 (rescate ampliado) sin contradecirlos

## Contexto
La sección Topografía necesita convertir nubes (LAS/LAZ), terrenos (MDT), curvas, perfiles y volúmenes. La revisión de `D:\I+D\AeroGeo` (sin `.git`, sin commit citable) muestra que AeroGeo es un motor GNSS (PPP/PPK), de CRS y de geoetiquetado de fotos de dron: **no procesa nubes ni terreno**. No hay nada que portar para COPC, MDT, curvas, perfiles ni volúmenes. El complemento QGIS de AeroGeo es GPL v2 y se descarta. AeroGeo trae valores numéricos por omisión, que chocan con la regla de CLAUDE.md §3 si se portan.

## Decisión
1. **Procesamiento en el worker.** Los jobs de Topografía (`topo_validar`, `topo_copc`, `topo_mdt`, `topo_curvas`, `topo_muestreo`, `aerogeo_ingerir`) corren en el worker, en el entorno pixi `geo`, con PDAL (BSD) y GDAL (MIT) como motores. Los parámetros se declaran siempre con fuente citada o marcados FIXTURE (D-T7); nunca hay valores por omisión.
2. **Cálculo en el kernel.** Volúmenes por prismas, QA de control y perfiles con terreno viven en el kernel Python puro (sin Django, sin PDAL/GDAL), sobre derivados ya generados.
3. **AeroGeo como herramienta externa** (D-T1). Un adaptador del worker ingiere sus manifiestos (`aerogeo/manifiesto@1`) y `plano_local@1` como **candidatos**, por manifiesto y huella, nunca por importación de código (ADR 0028, ADR 0032). Lo ingerido nunca sube el estado de georreferencia: sigue `PENDIENTE_DECLARAR` hasta que una persona declare (ADR 0032 R1). Procedencia: versión + SHA-256 del árbol o del wheel (D-T2). El catálogo CRS curado se queda dentro de AeroGeo (D-T9); la plataforma no valida EPSG ni datum.
4. **Marcos (ADR 0004 y 0032).** Todo derivado hereda el `marco_id` del levantamiento y los marcos espaciales no cambian: GLB Y-up mm, escena Z-up mm, proyectado E/N/EL m; float64 en CPU, float32 relativo a RTC en GPU. El cliente nunca transforma CRS. El MDT llega al visor como GLB decimado en mm (D-T4); la nube COPC queda para la etapa 2 con spike (D-T5).
5. **Contrato de derivado.** Cada derivado se describe con `topo-derivative/1`: SHA de origen, `marco_id`, parámetros con fuente o FIXTURE y estado fijo `DERIVADO` (nunca confirmado; solo una persona declara).
6. **Licencias (ADR 0010).** PDAL y GDAL como motor. `pdal_wrench` (GPL-3), ODM (AGPL) y CloudCompare (GPL) solo como procesos separados y fuera del MVP. LAStools (herramientas cerradas) no se usa. Licencias de COPC y de `readers.e57`: NV (no verificadas).
7. **Estados de job (conciliado con el código, 2026-12-14, D-34 a):** PENDIENTE, EN_CURSO, TERMINADO y FALLIDO, los de `DerivadoTopo.ESTADOS` (`server/topografia/models.py`). OBSOLETO queda pendiente: no existe en el código y se agrega cuando se defina qué lo vuelve obsoleto. (Redacción original, reemplazada: EN_COLA, EN_PROCESO, TERMINADO, FALLIDO, OBSOLETO.)

## Consecuencias
- Hasta que el usuario entregue parámetros y tolerancias con fuente (D-T7), todo valor numérico de ingeniería es FIXTURE. Que un RMSE «cumpla ASPRS» o una norma chilena no se afirma sin D-T7.
- El entorno `geo` es pesado (~5,8 GB en S0); la CI por defecto no lo usa. Las pruebas que lo necesitan se marcan aparte.
- La disponibilidad de drivers (`writers.copc`, `filters.smrf`, `writers.gdal`, COG) se sondea en T2 y se anota en `docs/VERSIONES.md`.
- No se afirma que AeroGeo procese nubes o terreno, ni exactitud absoluta.
- Reversible: sin jobs desplegados, el ADR solo fija dirección.

## Alternativas descartadas
- Portar código de AeroGeo: no contiene procesamiento de nubes; trae valores por omisión; y ADR 0028/0032 piden integración por manifiesto.
- Procesar en el kernel con librerías GIS: rompe el kernel Python puro.
- WhiteboxTools (MIT, legado) o `pdal_wrench` como motor principal: PDAL + GDAL cubren el MVP con licencias permisivas.

## Estado de implementación
Verificado el 2026-12-14 leyendo el código (ficha O-5). Hechos [H]; el ADR fija la dirección y esto es lo que existe.
1. **Los jobs `topo_validar` y `topo_muestreo` no existen.** Ningún archivo de `server/` ni de `worker/` los nombra. Sí existen como módulos del worker `topo_copc`, `topo_mdt`, `topo_curvas`, `topo_volumen`, `topo_qa` y `aerogeo_ingerir` (`worker/jej_worker/`), con pruebas en `server/tests/topo/`; `topo_volumen` y `topo_qa` no figuraban en la Decisión 1.
2. **Ningún job de Topografía está registrado como tarea.** `worker/jej_worker/tasks.py` solo define `qa_changeset` (`@task`, diseño); los módulos de Topografía no se encolan con `django.tasks`.
3. **Estados:** el código usa PENDIENTE, EN_CURSO, TERMINADO y FALLIDO (`DerivadoTopo.ESTADOS`), no EN_COLA, EN_PROCESO ni OBSOLETO. La Decisión 7 quedó conciliada arriba.
4. **Tipos y marco del derivado:** `DerivadoTopo.TIPOS` es COPC, MDT_COG, CURVAS, VOLUMEN y QA, y no coincide con el enum de `contracts/schemas/topo-derivative-1.schema.json` (COPC, MDT_COG, CURVAS, MUESTREO). Además `DerivadoTopo` no guarda `marco_id` (la Decisión 4 pide que todo derivado lo herede del levantamiento). Alinear tipos y marco es una tarea pendiente; tocar el contrato requiere aprobación humana.

## Enmienda 2026-12-28 (propuesta con el ADR 0048; no rige hasta que el usuario lo acepte)
1. **Decisión 4 (D-T5), nube:** para ver en el navegador se usa el formato Potree 2 dentro del visor actual, no COPC. COPC queda como formato de archivo y para SIG, y como alternativa si el ancho de banda no alcanza.
2. **Decisión 1, dónde se convierte:** en el hito 1 la conversión del paquete del visor se hace en un PC de la oficina y se publica con un comando; no es un job del servidor.
3. **Decisión 6, E57:** PDAL `readers.e57` usa libE57Format (BSL-1.0). Para leer escaneo por escaneo se usa pye57 (MIT).
