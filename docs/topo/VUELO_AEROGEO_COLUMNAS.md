# Vuelo AeroGeo: columnas de `fotos.csv` y valores de calidad (T1, Encargo 21)

Documento **descriptivo**, extraído en solo lectura de `D:\I+D\AeroGeo` el 2026-12-17 (AeroGeo no entrega versión citable; la identidad citable es el SHA-256 del árbol, ADR 0034). No es una especificación de APP-INTERNA: si AeroGeo cambia, este documento se revisa. Marcas: [H] leído en el código; NV no verificado. No se copió código de AeroGeo.

## 1. Columnas de `fotos.csv` (orden de escritura)

Cabecera = `COLUMNAS_FOTOS_CSV` = `(*COLUMNAS_CSV, "codigo_motivo", *COLUMNAS_DE_REFERENCIA_CSV, *COLUMNAS_DE_ALTURA_CSV)`; con entrega proyectada se agregan al final `COLUMNAS_PROYECTADAS`.

| # | Columna | Contenido | Cita |
|---|---|---|---|
| 1 | `foto` | nombre del archivo de la foto | `src/aerogeo/imagenes/sync.py:1060` |
| 2 | `disparo` | número del disparo (entero) | `sync.py:1061` |
| 3 | `lat` | grados, 9 decimales; vacía sin posición | `sync.py:1062`; `salidas/escribir.py:137` |
| 4 | `lon` | grados, 9 decimales; vacía sin posición | `sync.py:1063`; `escribir.py:137` |
| 5 | `altura_m` | metros, 4 decimales | `sync.py:1064`; `escribir.py:137` |
| 6 | `referencia_de_altura` | texto canónico de la referencia de altura | `sync.py:1065` |
| 7 | `sdn_m` | desviación N, m, 4 decimales | `sync.py:1066`; `escribir.py:138` |
| 8 | `sde_m` | desviación E, m | `sync.py:1067` |
| 9 | `sdu_m` | desviación U, m | `sync.py:1068` |
| 10 | `calidad` | texto de calidad (sección 3) | `sync.py:1069` |
| 11 | `t_gps_s` | segundos GPS, 6 decimales | `sync.py:1070`; `escribir.py:139` |
| 12-14 | `desfase_antena_n_mm`, `_e_mm`, `_v_mm` | milímetros, 1 decimal | `sync.py:1071-1073` |
| 15 | `desfase_aplicado` | `si` / `no` | `sync.py:1074`; `escribir.py:140` |
| 16-18 | `gimbal_guinada_deg`, `gimbal_cabeceo_deg`, `gimbal_alabeo_deg` | grados, 2 decimales; vacías si no hay de dónde leerlas | `sync.py:1077-1079` |
| 19 | `motivo` | texto; vacío si hay posición | `sync.py:1080` |
| 20 | `codigo_motivo` | `antes_de_la_trayectoria`, `despues_de_la_trayectoria`, `en_hueco` o vacío | `escribir.py:82`; `sync.py:150-152` |
| 21-24 | `marco`, `realizacion`, `epoca`, `epsg_geografico` | constantes por archivo | `escribir.py:73`; valores en `escribir.py:113-115` |
| 25-26 | `tipo_altura`, `modelo_geoide` | por foto; `modelo_geoide` vacío si no aplica o no se declaró | `escribir.py:74-77`, `escribir.py:143` |
| 27-29 | `este_m`, `norte_m`, `epsg_proyectado` | **solo con** `referencia.entrega_proyectada`; siempre las últimas | `salidas/manifiesto.py:201`; `escribir.py:119-121`, `escribir.py:144` |

Reglas de formato [H]:
- E y N: 4 decimales, punto, sin separador de miles, nunca `-0.0000`; vacíos sin valor (`escribir.py:124-126`; `informe.py:63-82`, función `numero`).
- Una foto sin posición no trae `este_m` ni `norte_m` (`escribir.py:161-164`).
- `epsg_proyectado` es constante e igual al `epsg` declarado (`escribir.py:159-160`).
- El orden de las 29 columnas es una convención de AeroGeo; un lector por nombre no depende de él (`escribir.py:70-72`). APP-INTERNA lee por nombre.
- `tipo_altura` ∈ {`elipsoidal`, `ortométrica`, `no declarada`} (`crs/referencia_altura.py:14-15, 26-27, 54-68`).

## 2. Qué no está en este documento
- NV: el contenido de `vuelo.gpkg` y de `fotos.geojson` (D-A3: solo SHA).
- NV: la lista de valores de `referencia_de_altura` más allá de los citados en `crs/referencia_altura.py`; el contrato de APP-INTERNA copia `tipo_altura` y `modelo_geoide`, no interpreta `referencia_de_altura`.

## 3. Valores de `calidad`

La celda es `FotoSincronizada.calidad` (`sync.py:164-172`): primero `calidad_texto` si existe; si `q == 1` y `fija is False`, el texto fijo de la fila 8; si no, `CALIDADES[q]` o `"código <q>"`; vacía si `q` es nulo.

| Valor | Origen | Cita |
|---|---|---|
| `no informada` | `CALIDADES[0]`; también `calidad_de_la_bandera(None)` | `src/aerogeo/trayectorias/pos.py:62`; `imagenes/ficha.py:72-73` |
| `fija` | `CALIDADES[1]`; `CALIDAD_RTK[50]` | `pos.py:63`; `ficha.py:60` |
| `flotante` | `CALIDADES[2]`; `CALIDAD_RTK[34]` | `pos.py:64`; `ficha.py:60` |
| `SBAS` | `CALIDADES[3]` | `pos.py:65` |
| `DGPS` | `CALIDADES[4]` | `pos.py:66` |
| `simple` | `CALIDADES[5]`; `CALIDAD_RTK[16]` | `pos.py:67`; `ficha.py:60` |
| `PPP` | `CALIDADES[6]` | `pos.py:68` |
| `fija con razón bajo el umbral` | `Q=1` con razón bajo `pos2-arthres` | `sync.py:106`, `sync.py:169-171` |
| `sin solución` | `CALIDAD_RTK[0]` (bandera DJI 0) | `ficha.py:60` |

**Formas abiertas (no son lista cerrada) [H]:**
- `no reconocida (código <n>)`: bandera DJI que el fabricante no publica (`ficha.py:75`).
- `código <q>`: `q` fuera de `CALIDADES` (`sync.py:172`).
- Celda vacía: `q` nulo (`sync.py:172`).

La ficha E21 suponía una lista cerrada; el código de AeroGeo tiene 9 textos fijos y 2 formas paramétricas. Tratamiento decidido por el usuario (D-A5, 2026-12-17/21): los 9 fijos se aceptan (`calidad_listada` = true); las 2 formas, solo por patrón exacto (`calidad_listada` = false); cualquier otro texto se rechaza; la celda vacía se rechaza con posición y se acepta sin posición.
