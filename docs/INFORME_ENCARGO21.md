# Informe — Encargo 21: vuelo AeroGeo como candidato, fase 1 de servidor

Modelo ejecutor: `claude-sonnet-5-5`. Rama local `encargo-21-vuelo-aerogeo` (worktree `peaceful-dhawan-3e229c`, desde `origin/main` en `f12c1c8`, PR 32). Ficha: `docs/ux/FICHA_E21_VUELO_AEROGEO.md` (Opus 5.5, 2026-12-17). **Sin push ni PR.** No se tocó `web-viewer/`, `geo-core`, `reglas.py` ni `project-package/1`. No se leyó ningún archivo de credenciales.

## Decisiones del usuario
D-A1 a D-A4 aprobadas el 2026-12-17 («Aprobar las cuatro»): ADR 0045 y contrato `aerogeo-flight-1` (vale como aprobación de `contracts/`); `SIN_ENTREGA_PROYECTADA` aceptada; `vuelo.gpkg` y `fotos.geojson` solo por SHA; sin modelo Django. **D-A5** (2026-12-17, confirmada el 2026-12-21), surgida de T1: la «lista cerrada» de calidad no es cerrada en AeroGeo; se aceptan los 9 textos fijos, las 2 formas abiertas solo por patrón exacto, se rechaza lo demás, la celda vacía se rechaza con posición y se acepta sin posición, y cada foto lleva `calidad_listada` (true solo para los 9 fijos). El campo `calidad_listada` entra en el contrato aprobado en D-A1.

## Línea base y resultado

| Comando | Resultado | N.º de pruebas | Observación |
|---|---|---|---|
| `pixi run lint` | verde | `lint_schemas`: 0 hallazgos; ruff y formato limpios; `tsc` sin errores | |
| `pixi run test` (pytest) | verde | **1476 pasan**, 11 omitidas, 2 deseleccionadas (e2e) | pruebas nuevas: 120 pasan y 1 omitida en `test_aerogeo_vuelo.py` y `test_vuelo_marco.py` (la omitida es la del enlace simbólico si el SO no permite crearlo) |
| `pixi run test` (Vitest) | verde | **693** en 32 archivos | la primera corrida falló por entorno (`npm ci` interrumpido: «vitest no se reconoce»); repetida con `pixi run test-ts`, verde. No se cambió código del visor |
| `pixi run e2e` | verde | 2 pasan, 7 omitidas | |
| `pixi run build-visor` | verde | | |
| `pixi run e2e-visor` | verde | **389 pasan** (12,3 min) | `git status` limpio después (sin fixtures cambiados). La ficha no lo exige (no se toca el visor); la skill `verificar-cambios` sí, por tocar `contracts/` y `scripts/` |

Línea base de `knowledge/ESTADO.md`: 1321 pytest / 693 Vitest / 2 e2e Django (2026-12-15, Windows). Hoy 1476 pytest: el aumento es la suma del trabajo fusionado desde esa medida más las pruebas de este encargo; no se desglosó (NV). El conteo de esquemas pasó de 28 a 29 (`test_contratos.py`). Vitest sin baja.

## Qué se hizo
- **T1** `docs/topo/VUELO_AEROGEO_COLUMNAS.md`: 29 columnas de `fotos.csv` en orden de escritura y valores de calidad, cada uno con archivo y línea de AeroGeo (solo lectura de `D:\I+D\AeroGeo`). El reviewer comprobó 5 citas por contenido; la deriva de línea en `crs/referencia_altura.py` se corrigió.
- **T2** ADR 0045 (propuesto) con las reglas V1 a V9; índice con siguiente libre 0046. Las pruebas de `test_indice_adr.py` fijaban 0045 como libre: se actualizaron a 0046.
- **T3** `contracts/schemas/aerogeo-flight-1.schema.json` (`jej.aerogeo-flight/1`): `estado` fijo `CANDIDATO`, `estado_georreferencia` fijo `PENDIENTE_DECLARAR`, `que_no_demuestra` obligatorio, procedencia y `archivos[]` con SHA, E/N/H con sufijo `_m`. Las fixtures `valido.json` y `sin_proyectada.json` se generan con el worker y se commitearon junto con T5 (dependen de él).
- **T4** `scripts/datos_fx/aerogeo/generar_vuelo_fx.py` (determinista) y `vuelo_fx/`: EPSG sintéticos 990001 a 990003; 4 fotos, una sin posición. La prueba de EPSG de los fixtures de contrato (`test_contrato_survey_frame.py`) se amplió a esos tres códigos.
- **T5** `worker/jej_worker/aerogeo_vuelo.py` (`python -m jej_worker.aerogeo_vuelo`): importa de `aerogeo_ingerir` (`ErrorIngesta`, `sha256_bytes`, `_procedencia`, `_ruta_segura`, `_requerir`, constantes), sin copiar código; una prueba por AST lo comprueba. Lectura de `fotos.csv` por nombre de columna; todo o nada; 20 códigos de rechazo estables.
- **T6** `server/jej_topo/vuelo_marco.py`: `compatibilidad()` y `evaluar()` por igualdad declarada de EPSG; no transforma, no muta, no sube el estado.
- **T7** `server/tests/topo/test_aerogeo_vuelo.py` y `test_vuelo_marco.py`.
- **T8** este informe, `knowledge/ESTADO.md` y `knowledge/CONTINUIDAD.md`.

## Controles negativos de la sección 7 (todos con prueba)
| # | Control | Prueba |
|---|---|---|
| 1 | esquema o herramienta distintos | `test_control_1_*`, `test_control_1b_*` |
| 2 | SHA distinto, todo o nada | `test_control_2_*` (4 archivos), `test_control_2b_*` |
| 3 | `epsg_proyectado` de una fila | `test_control_3_*` |
| 4 | `tipo_altura` o geoide mezclados | `test_control_4_*` |
| 5 | coma, miles, `-0.0000`, texto; vacía sin posición | `test_control_5_*`, `5b`, `5c` |
| 6 | calidad (D-A5) | `test_control_6_*` a `6f` |
| 7 | rutas con `..` o absolutas | `test_control_7_*` |
| 8 | columnas reordenadas o aditivas | `test_control_8_*`, `8b` |
| 9 | marco incompatible; estado sigue `PENDIENTE_DECLARAR` | `test_vuelo_marco.py` |
| 10 | sin entrega proyectada (D-A2) | `test_control_10_*`, `10b` |
| 11 | fixture con EPSG real | `test_control_11_*` (CSV, manifiesto y texto) |

Golden: la vuelta texto → float64 → texto con 4 decimales reproduce el CSV en las 9 celdas con valor del fixture (3 fotos con posición × E, N, H).

## Revisión (subagente `reviewer`)
Veredicto: apto con observaciones. Hallazgos y destino:
| Severidad | Hallazgo | Destino |
|---|---|---|
| Alta | T8 sin hacer | este informe y los dos documentos de `knowledge/` |
| Media | `epoca` de la fila no se contrastaba con el manifiesto | corregido, con prueba |
| Media | rutas repetidas en `archivos_salida` | corregido (`ruta-repetida`), con prueba |
| Media | ramas de rechazo sin prueba | 10 pruebas nuevas (cabeceras duplicadas, filas cortas, CSV vacío, no UTF-8, manifiesto ilegible o incompleto, SHA mal formado, referencia incompleta, entrega inválida, altura no reconocida, disparo no entero) |
| Baja | `$` sin `fullmatch` en `_SHA` y en la altura | corregido |
| Baja | enlace simbólico fuera de la carpeta y `--salida` existente | corregido (`resolve()` y rechazo de salida existente); la prueba del enlace se omite si el SO no permite crearlo |
| Baja | patrones `^…$` de `epoca_texto` y `disparo` en el esquema aceptan `\n` final | **cerrado en el Encargo 22, Parte A** (ver «Encargo 22, Parte A»); además `foto` y `ruta` |
| Baja | deriva de 1 a 2 líneas en citas de AeroGeo | corregida la de `referencia_altura.py`; las demás coinciden por contenido |

## Efecto sobre coordenadas, unidades y precisión
Ninguna transformación: E, N y H son los declarados por AeroGeo, en metros float64, con su EPSG y su `tipo_altura` como texto. Un `tipo_altura` por documento. Marcos (ADR 0004) sin cambios; no se produce escena ni GLB.

## Límites
- Ningún vuelo real se ingirió (no se probó con datos reales; la prueba local opcional con un vuelo de `D:\I+D\AeroGeo` no se hizo).
- Sin visor (fase 2: requiere G1-T10 y ficha de diseño de Opus) ni modelo Django.
- No se valida EPSG ni geometría: la compatibilidad es solo por igualdad declarada.
- Un texto de calidad nuevo de AeroGeo se rechaza hasta decidirlo; versiones de AeroGeo posteriores: NV.
- `lat`/`lon` no se copian al documento (la ficha pide E, N y H); con `SIN_ENTREGA_PROYECTADA` el documento solo trae la altura.
- Hueco residual, fuera de este contrato: los patrones de `common-1` (`sha256`, `id`) que `aerogeo-flight-1` referencia con `$ref` siguen aceptando un `\n` final en `origen.manifiesto_sha256`, `archivos[].sha256`, `procedencia.sha256` e `id` (medido; el worker valida estos campos por igualdad o con `fullmatch`). Corresponde al encargo de auditoría de patrones (D-E4), contrato por contrato.
- El ADR 0045 sigue «propuesto»; el contrato nuevo y el campo `calidad_listada` quedan sujetos a esa aceptación.

## Encargo 22, Parte A: endurecer los patrones de `aerogeo-flight-1` (dentro del PR 33)
Ficha: Opus 5.5, 2026-12-21 (`APP-INTERNA_ficha_E22.md`, secciones 4 y 8). Decisiones del usuario, 2026-12-21, reenviadas por la sesión principal: **D-E1** la corrección va dentro del PR 33 como commits nuevos, sin otro PR; **D-E2** el diff exacto de los 4 patrones queda aprobado (cambio en `contracts/`). El diff aplicado es textualmente el de la ficha (`ruta`, `epoca_texto`, `foto`, `disparo`: `(?!\n)` antes del `$` final y `\x00-\x1f` excluidos donde hay texto libre).
- **Worker:** `foto` con caracteres de control (`\x00-\x1f`) se rechaza con el código estable `texto-con-control` (antes un CSV entre comillas podía traer un `\n` interno).
- **Pruebas** (`test_aerogeo_vuelo.py`): 8 negativos del esquema (`epoca_texto` y `disparo` con `\n`, `foto` con `\n` interno o final, tabulación y nulo, `ruta` con `\n` final e interno); los dos fixtures siguen válidos y sin cambiar bytes; paridad (en 7 de los 8 casos el worker también rechaza, con código fijado por caso: `texto-con-control` en `foto`; `numero-invalido` en `disparo`; `archivo-ausente` en `ruta`, rechazo incidental porque el archivo no existe; `epoca_texto` no tiene paridad posible, el worker la calcula con formato y solo el esquema la restringe); 5 casos de `texto-con-control`; meta-prueba: todo `pattern` del contrato que termina en `$` termina en `(?!\n)$`.
- **Efecto sobre coordenadas, unidades y precisión:** ninguno; solo restringe texto.
- **Límite que queda:** los patrones de `common-1` referenciados (ver «Límites»). No se tocó `common-1`.

