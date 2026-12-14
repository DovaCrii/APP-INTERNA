# Ficha Topo-0: sección Topografía, rescate de AeroGeo y flujo al visor
Autor: Opus 5.5 (planner), 2026-12-11. Resumen fiel guardado por Sonnet 5.5. Estado: **APROBADA por el usuario con las recomendaciones D-T0…D-T9 (2026-12-11)**. D-T7 (parámetros y tolerancias con fuente) y D-T8 (C-15) siguen dependiendo del usuario; mientras tanto FIXTURE. Construcción en cola tras fusión de v3 y mvp-base; T13/T14 bloqueadas (wireframe de Opus).

## Hallazgo principal
AeroGeo (`D:\I+D\AeroGeo`, MIT © Cristóbal Muñoz — DovaCrii) **no procesa nubes ni terreno**: es un motor GNSS (PPP/PPK), CRS y geoetiquetado de fotos de dron. No hay nada que rescatar para LAS/LAZ/COPC, MDT, curvas, perfiles ni volúmenes: eso se construye con PDAL/GDAL. Lo valioso: coordenadas de base y de control con marco y época, `crs/plano_local` (caso C), catálogo CRS curado, manifiestos `aerogeo/manifiesto@1`. No tiene `.git` (sin commit citable). El complemento QGIS es GPL v2 (descartar). Trae valores numéricos por omisión (choque con CLAUDE.md §3 si se porta). ADR 0028 L16 y ADR 0032 L23 piden integrarlo por manifiesto, no por código.

## Recomendación de integración
(a) AeroGeo como herramienta externa con adaptador en el worker que ingiere manifiestos y `plano_local@1` como candidatos (nunca sube el estado de georreferencia). Procedencia: versión + SHA-256 del árbol o wheel.

## Flujo
Subida (SHA inmutable) → cabecera y sugerencia (jej_topo) → declaración G1 por persona → worker (entorno `geo`, parámetros siempre declarados con fuente o FIXTURE): `topo_validar`, `topo_copc` (conserva escala de origen), `topo_mdt` (COG), `topo_curvas` (GeoJSON + DXF E2 BORRADOR), `topo_muestreo`, `aerogeo_ingerir` → kernel Python puro: volúmenes por prismas, QA de control (RMSE con puntos de COMPROBACIÓN, nunca de AJUSTE), perfil con terreno → publicación en `project-package/1` con roles nuevos; MDT al visor como GLB decimado (mm, Y arriba); curvas como polilíneas; nube COPC en etapa 2. Estados de job: EN_COLA, EN_PROCESO, TERMINADO, FALLIDO, OBSOLETO. El cliente nunca transforma CRS.

## Búsqueda complementaria (resumen)
PDAL (BSD) y GDAL (MIT) como motor; pdal_wrench GPL-3, ODM AGPL, CloudCompare GPL: solo como procesos separados (ADR 0010); copc.js MIT para etapa 2; WhiteboxTools MIT (legacy); LAStools herramientas cerradas: no usar. Normas: ASPRS Ed. 2 v2 (solo método de reporte RMSE), ISO 19157-1 (estructura del informe, sin umbrales), ISO 19111, COG OGC 21-026, COPC 1.0; Chile: IGM SIRGAS-Chile, Manual de Normas Técnicas de Mensura 2025, SHOA 3109 (tolerancias aplicables: NV). Potree, Entwine, CloudCompare (versión), licencia de COPC y readers.e57: NV.

## Decisiones pendientes (recomendación)
D-T0 rama `encargo-12-topo` desde `encargo-11-mvp-base` · D-T1 (a) AeroGeo externo con adaptador · D-T2 procedencia por versión + SHA del árbol · D-T3 PDAL+GDAL (wrench solo etapa 2) · D-T4 MDT como GLB decimado · D-T5 nube fuera del MVP, COPC en etapa 2 con spike · D-T6 contratos `topo-derivative-1`, `qa-control-1`, aditivos en `project-package-1` y `profile-view-1` · D-T7 parámetros y tolerancias los das tú con fuente (FIXTURE mientras) · D-T8 C-15 solo tú · D-T9 catálogo CRS solo dentro de AeroGeo.

## Tareas T1–T15 (resumen)
T1 ADR (número libre) · T2 sondeo del entorno `geo` (pdal, gdal, drivers) · T3 terreno sintético FIXTURE determinista · T4 `topo-derivative-1` (aprobación humana) · T5 job COPC · T6 job MDT→COG · T7 volúmenes (kernel) · T8 curvas · T9 `topo_qa` + `qa-control-1` (aprobación humana) · T10 adaptador AeroGeo · T11 roles aditivos del paquete (aprobación humana) · T12 `terreno` en `profile-view-1` (aprobación humana; depende de v3.1 fusionado) · T13 capas del visor y T14 UI Topografía (bloqueadas: fusión v3/v3.1, G1 T10 y wireframe de Opus) · T15 cierre. Cada una con criterio medible y controles negativos (parámetro sin fuente rechazado, marcos distintos NO_EVALUADO, AJUSTE usado como COMPROBACIÓN rechazado, +50 mm inyectados detectados).

## No afirmar
Que AeroGeo procesa nubes/terreno; que la plataforma valida EPSG o datum; exactitud absoluta; que un RMSE «cumple ASPRS» o norma chilena sin D-T7; licencias NV; las 8405 pruebas de AeroGeo; «sin regresiones».
