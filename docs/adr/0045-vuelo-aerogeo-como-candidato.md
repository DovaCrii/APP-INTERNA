# ADR 0045 — Vuelo AeroGeo como candidato: la plataforma ingiere la salida `vuelo-ppk` por manifiesto y SHA-256

- Estado: aceptado (2026-12-22, usuario; «Aprobar todo», decisión D-E5, reenviada por la sesión principal y registrada en el Encargo 23, R0). Dirección y contrato `aerogeo-flight-1` aprobados el 2026-12-17 (D-A1). «Aceptado» es decidido, no implementado: la fase 2 (visor) sigue pendiente de G1-T10 y de una ficha de diseño
- Fecha: 2026-12-17
- Origen: ficha Encargo 21 (`docs/ux/FICHA_E21_VUELO_AEROGEO.md`, Opus 5.5, 2026-12-17); decisión del usuario del 2026-12-17: el visor web de APP-INTERNA consume las salidas de AeroGeo mediante un ADR; APP-INTERNA no se construye sobre AeroGeo
- Relación: cita ADR 0004 (marcos espaciales), 0032 (marcos por levantamiento), 0034 (AeroGeo como motor externo) y 0044 (ingesta por manifiesto, bloque `descargas`). Columnas y valores de AeroGeo: `docs/topo/VUELO_AEROGEO_COLUMNAS.md`

## Contexto
Marcas: [H] verificado leyendo el archivo citado; [S] suposición; NV no verificado.
- [H] ADR 0034: AeroGeo es una herramienta externa; se integra por manifiesto y huella, nunca por código. Lo ingerido no sube el estado de georreferencia.
- [H] ADR 0032: comparar por coordenadas exige el mismo marco o el mismo CRS horizontal y vertical; la plataforma no valida EPSG.
- [H] `worker/jej_worker/aerogeo_ingerir.py` ingiere `manifiesto@1` y `plano_local@1`, pero no las fotos ni el vuelo.
- [H] La salida `vuelo-ppk` de AeroGeo trae `manifiesto.json`, `hallazgos.json`, `calidad.md`, `vuelo.gpkg`, `fotos.csv` y `fotos.geojson`; las posiciones por foto están en `fotos.csv`.

## Decisión
- **V1.** Se ingiere solo por manifiesto y SHA-256 de cada archivo listado; nunca se importa código de AeroGeo. Todo o nada: un archivo con SHA distinto rechaza la ingesta completa.
- **V2.** Estado fijo `CANDIDATO` y georreferencia `PENDIENTE_DECLARAR` (ADR 0032 R1).
- **V3.** No se reproyecta ni se convierte la altura: E, N y H se copian en metros float64, con su EPSG y su `tipo_altura` como texto declarado. Un documento lleva un solo `tipo_altura` y un solo `modelo_geoide`; una fila distinta se rechaza.
- **V4.** La compatibilidad con el marco de un levantamiento se decide solo por igualdad declarada de EPSG horizontal y vertical (ADR 0032 R4): `COMPATIBLE`, `INCOMPATIBLE` o `NO_VERIFICABLE`. Sin igualdad no hay coordenadas absolutas en la plataforma. Comparar no sube el estado.
- **V5.** El visor (fase 2) recibe las posiciones ya en proyectado E/N/EL m del marco y las lleva a la escena con el `MarcoEscena` existente (`web-viewer/src/geo-core/marco-escena.ts`), sin cambiar `geo-core`. La fase 2 requiere G1-T10 y una ficha de diseño de Opus.
- **V6.** Ningún dato real en el repositorio; los fixtures usan solo EPSG sintéticos 9900xx.
- **V7 (D-A2).** Una salida sin `referencia.entrega_proyectada` se acepta como candidato sin E/N, con estado `SIN_ENTREGA_PROYECTADA`; compatibilidad con marco: `NO_VERIFICABLE`.
- **V8 (D-A3).** `vuelo.gpkg` y `fotos.geojson` se registran solo por SHA, sin leerlos; la fuente de E, N y H es `fotos.csv`, leído por nombre de columna.
- **V9 (D-A4).** Sin modelo Django en la fase 1; el resultado es el documento `jej.aerogeo-flight/1` (`contracts/schemas/aerogeo-flight-1.schema.json`).

## Consecuencias
- Reversible y aditivo: no cambia `geo-core`, `reglas.py` ni `project-package/1`. La fase 2 sumará un campo aditivo al paquete, con aprobación aparte.
- **Efecto en coordenadas, unidades y precisión:** sin transformación; metros con sufijo `_m`; float64 en CPU; la vuelta texto → float64 → texto con 4 decimales reproduce el CSV. Marcos (ADR 0004) sin cambios; la fase 1 no produce escena ni GLB.
- AeroGeo sin `.git`: la versión citable es el SHA del árbol. Cambios aditivos de AeroGeo se toleran por nombre de columna; uno rompiente (`@2`) se rechaza.

## Alternativas descartadas
- Leer `vuelo.gpkg` con GDAL: agrega dependencia y una segunda fuente de las mismas posiciones.
- Reproyectar a un marco de la plataforma: la plataforma no valida EPSG ni transforma (ADR 0032).
- Modelo Django ligado al levantamiento: prematuro sin visor (fase 2).

## Lo que NO está verificado (NV)
- Que un vuelo real de AeroGeo se ingiera: no se probó contra datos reales en esta fase.
- La lista de calidad de AeroGeo no es cerrada: decisión D-A5 (usuario, 2026-12-17/21): 9 textos fijos aceptados, 2 formas abiertas solo por patrón exacto, todo lo demás rechazado; `calidad_listada` distingue los fijos. Que AeroGeo no agregue textos nuevos en versiones futuras: NV (un texto nuevo se rechaza hasta decidirlo).
