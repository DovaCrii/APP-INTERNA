# Informe del spike S1b (encargo 6, 2026-12-10)

Ejecutor: Sonnet 5.5 (`claude-sonnet-5-5`). Código desechable en `bench/s1b/` (no modifica `server/`, `contracts/`, `spikes/`).
Origen: recomendación de `docs/INFORME_GATE_S0_S2.md` (S1 dejó el p95 de lectura sin cumplir con BD grande y causa no demostrada).
Efecto en coordenadas, unidades y precisión: ninguno.

## Salvedad principal
**Generador de carga y servidor corren en la misma máquina** (Windows 11, 20 CPU lógicos, PC de desarrollo compartido con otros procesos Python ajenos al spike). Las cifras son indicativas y sirven para comparar celdas entre sí; no son capacidad de un servidor dedicado. PostgreSQL 19.0 local con configuración por defecto (`shared_buffers` 128 MB, `synchronous_commit on`, es decir más durable que SQLite WAL `synchronous=NORMAL`). Caddy y TLS no se usaron (uvicorn directo, 1 proceso, como el servidor de S1).

## Método
- App mínima = copia adaptada de `spikes/s1` (ítems, alta, PATCH con If-Match, SSE, jobs pesados numpy + `bulk_create` de 50 filas por iteración en la misma BD, `django-tasks-db` con 2 `db_worker`).
- `bench/s1b/load_test.py` = copia de `spikes/s1/load_test.py`; única diferencia: `--warmup` (5 s descartados), puerto por defecto y `--out`. Mezcla 70 % lista / 20 % alta / 10 % PATCH condicional, 30 usuarios, 30 SSE. La latencia de PATCH incluye, como en S1, el GET previo de `limit=200`.
- «Tamaño» = filas en `s1bcore_jobresult` (0, 100 k, 1 M, 5 M; todos se generaron) más 1000 ítems. Cada corrida parte de una copia de la misma plantilla (SQLite: archivo copiado; PostgreSQL: `CREATE DATABASE ... TEMPLATE`). SQLite 5 M = 121 MB; PostgreSQL 5 M = 422 MB.
- «Con jobs» = 2 `db_worker` + 2 jobs de 20 s cada 25 s (cadencia de `heavy_loop.py`); escriben ~0,8–1,0 M filas por corrida de 60 s, que se suman al tamaño inicial.
- 60 s medidos por corrida, **3 repeticiones** por celda (48 corridas), orden intercalado. Celda = mediana de los p95 de las 3 repeticiones [mín-máx]. PASA solo si **todas** las repeticiones cumplen p95 ≤ 200 ms en lista, alta y PATCH.
- SQLite = WAL, `transaction_mode=IMMEDIATE`, `busy_timeout=5000` (igual que `config.settings.base`). PostgreSQL = `django.db.backends.postgresql` **con pool de psycopg** (`OPTIONS.pool`, 4–20 conexiones).

## Resultados de la matriz (ms)
| Motor | Jobs | Filas | Lista p50 | Lista p95 [mín-máx] | Alta p95 [mín-máx] | PATCH p50 | PATCH p95 [mín-máx] | 5xx/locked | Veredicto |
|---|---|---|---|---|---|---|---|---|---|
| PostgreSQL (pool) | sin | 0 | 5 | 11 [10-13] | 13 [12-16] | 12 | 22 [18-54] | 0 | PASA |
| PostgreSQL (pool) | sin | 100 k | 5 | 10 [9-15] | 12 [11-17] | 11 | 18 [17-18] | 0 | PASA |
| PostgreSQL (pool) | sin | 1 M | 5 | 11 [9-12] | 12 [11-17] | 11 | 18 [14-42] | 0 | PASA |
| PostgreSQL (pool) | sin | 5 M | 5 | 14 [9-18] | 12 [12-18] | 12 | 20 [18-32] | 0 | PASA |
| PostgreSQL (pool) | con | 0 | 9 | 18 [17-25] | 31 [30-35] | 23 | 42 [41-48] | 0 | PASA |
| PostgreSQL (pool) | con | 100 k | 9 | 17 [15-19] | 32 [29-32] | 21 | 48 [48-52] | 0 | PASA |
| PostgreSQL (pool) | con | 1 M | 9 | 23 [15-24] | 35 [26-53] | 25 | 83 [34-104] | 0 | PASA |
| PostgreSQL (pool) | con | 5 M | 9 | 18 [15-27] | 33 [25-36] | 22 | 43 [34-44] | 0 | PASA |
| SQLite WAL IMMEDIATE | sin | 0 | 7 | 22 [20-25] | 42 [29-52] | 19 | 39 [39-42] | 0 | PASA |
| SQLite WAL IMMEDIATE | sin | 100 k | 6 | 20 [18-24] | 27 [27-40] | 18 | 40 [40-41] | 0 | PASA |
| SQLite WAL IMMEDIATE | sin | 1 M | 7 | 31 [28-34] | 37 [37-40] | 24 | 53 [52-53] | 0 | PASA |
| SQLite WAL IMMEDIATE | sin | 5 M | 8 | **109 [93-114]** | 119 [96-123] | 24 | **144 [116-202]** | 0 | **NO PASA** (una repetición de PATCH en 202) |
| SQLite WAL IMMEDIATE | con | 0 | 14 | 33 [30-41] | 38 [35-60] | 32 | 55 [49-85] | 0 | PASA |
| SQLite WAL IMMEDIATE | con | 100 k | 14 | 32 [29-34] | 42 [37-42] | 31 | 60 [47-64] | 0 | PASA |
| SQLite WAL IMMEDIATE | con | 1 M | 15 | 44 [41-49] | 52 [51-57] | 34 | 73 [64-73] | 0 | PASA |
| SQLite WAL IMMEDIATE | con | 5 M | 15 | **137 [133-162]** | **136 [120-185]** | 34 | **201 [172-253]** | 0 | **NO PASA** |

Cero errores 5xx y cero «database is locked» en las 48 corridas (los 409 son conflictos legítimos del PATCH condicional). Latencia SSE p95 ≤ 6,5 ms en todas. Tabla completa con 409 y filas escritas por jobs: `python bench/s1b/resumen.py matriz`. Datos crudos: `bench/s1b/resultados/matriz.jsonl`.

### Contraste: PostgreSQL sin pool (solo 1 repetición, 8 corridas)
`CONN_MAX_AGE=600` en lugar de pool: p95 de lista 168–451 ms, PATCH 265–755 ms, con 5xx desde 5 M filas (hasta 26); **NO PASA en ninguna celda**. Datos: `resultados/pgnopool.jsonl`.

## Concurrencia de los servicios de design (T2b)
`bench/s1b/concurrencia.py`: transacciones reales (no `:memory:` ni la envoltura de pytest), dos hilos con barrera, 30 intentos por escenario y por modo. Modo «ventana» inyecta 50 ms antes de `_transicionar` (solo en el arnés) para que ambos actores hayan leído antes de que cualquiera escriba. Control negativo: SQLite sin `transaction_mode=IMMEDIATE`.

| Escenario (invariante) | SQLite IMMEDIATE | PostgreSQL | SQLite DEFERRED (control) |
|---|---|---|---|
| aprobar x aprobar, mismo ChangeSet: gana exactamente uno | 60/60; perdedor `ConflictoVersion` | 60/60; `ConflictoVersion` | invariante 60/60 pero el perdedor es `OperationalError` (database is locked) en 28 de 30 (natural) y 30 de 30 (ventana) |
| aprobar x rechazar | 60/60; `ConflictoVersion` | 60/60; `ConflictoVersion` | 60/60; casi todo `OperationalError` |
| publicar x publicar, mismo ChangeSet | 60/60; `ConflictoVersion` | 60/60; `ConflictoVersion` | 60/60; `OperationalError` |
| publicar dos ChangeSets distintos sobre la misma base: gana exactamente uno, 1 sola VIGENTE, números 1 y 2 | 60/60; `BaseDesactualizada` | **60/60 sin corrupción, pero el perdedor es `IntegrityError` en 20/30 (natural) y 19/30 (ventana)**; solo el resto da `BaseDesactualizada` | 60/60; `OperationalError` |
| crear x crear en la misma línea (ambos crean, cids distintos) | 60/60 | 60/60 | **falla 8/30 (natural) y 16/30 (ventana)**: `OperationalError` |

Lectura:
- [H] Con SQLite en modo IMMEDIATE (el de `config.settings.base`) y con PostgreSQL, las transiciones del servicio se comportan como se espera: exactamente un ganador, estado final y auditoría consistentes. El UPDATE condicional (pk + versión + estado) cubre la carrera aunque `select_for_update` no haga nada en SQLite.
- [H] Sin IMMEDIATE (control), la lógica sigue sin dar dos ganadores, pero los perdedores salen como error de BD no controlado y `crear_changeset` falla de verdad (la numeración por `select_for_update` no sirve en SQLite). IMMEDIATE es imprescindible y debe mantenerse en cualquier configuración SQLite; los tests actuales (`:memory:`, sin IMMEDIATE ni hilos) **no** cubren esto.
- **Hallazgo real (no corregido, solo reportado):** en PostgreSQL, `publicar` de dos ChangeSets distintos con la misma base protege la integridad (las restricciones únicas `version_numero_unico` y `una_vigente_por_linea` deshacen la transacción perdedora), pero el perdedor recibe `IntegrityError` en vez de `BaseDesactualizada`. En una API eso sería un 500 en lugar de un 409. Causa [H]: la lectura de la versión vigente en `publicar` no se serializa entre transacciones READ COMMITTED. Arreglo probable (decisión de Opus, toca `server/design/services.py`): `select_for_update` sobre `Line` al inicio de `publicar`, o capturar `IntegrityError` y traducirlo. No se tocó `server/`.

## Perfil y causa del fallo (T3)
Caso que falla: SQLite, 5 M filas, con y sin jobs (PostgreSQL con pool no falla en ningún caso).
- **EXPLAIN** (`resultados/explain.txt`): [H] la consulta de lista (`ORDER BY id DESC LIMIT 50`) y el PATCH usan clave primaria en ambos motores; en PostgreSQL 0,05 ms y 1,15 ms de ejecución con 5 M filas en la otra tabla. La consulta no es la causa.
- **py-spy** (`resultados/pyspy_resumen.txt`, 45 s con `--idle --threads`): [H] fuera de los hilos ociosos del executor y del bucle de eventos, el tiempo activo está en `DatabaseWrapper.get_new_connection` (`sqlite3.connect`, base.py:205), `register` de funciones y `_close`; la ejecución SQL en sí es marginal (131 de ~4000 muestras activas). Es decir, cada petición abre y cierra una conexión SQLite: Django abre una conexión por petición en vistas async/ASGI (cada petición corre en su propio hilo).
- **Dependencia del tamaño** [H en microbenchmark, `bench/s1b/microbench_ancla.py`]: 30 hilos haciendo conectar-consultar-cerrar, 20 % con escritura: p95 5,3 ms (1 M) y 5,4 ms (5 M) **con una conexión ancla permanente**; 27–30 ms (1 M) y 81–83 ms (5 M) **sin ancla**. Con el servidor real, añadir la conexión ancla (`S1B_ANCLA=1`, 3 repeticiones, 5 M filas, sin jobs) baja la lista de 109 a 11 ms y el PATCH de 144 a 21 ms (PASA). Mecanismo [S]: el cierre de la última conexión provoca checkpoint y borrado del WAL, y la apertura siguiente recupera el WAL; ese costo crece con el tamaño del archivo (no demostrado a nivel de llamada del sistema; el antivirus de Windows sobre el archivo grande, hipótesis de S1, tampoco se descartó).
- **Con jobs** [H para el resultado, S para la causa]: la ancla no basta (lista p95 135 ms, PATCH 222 ms, 3 repeticiones; `resultados/sqlite_ancla.jsonl`). El perfil sigue dominado por `sqlite3.connect`; [S] la contención de escritura de los 2 workers sobre el mismo archivo (un solo escritor, WAL con muchos commits pequeños) lo explica. No se profundizó.
- PostgreSQL sin pool: [H] 200 sesiones nuevas para 200 peticiones (medido en `pg_stat_database.sessions`); en Windows cada conexión nueva cuesta ~50 ms. Con pool: 3 sesiones nuevas y p50 2,4 ms. Es el mismo problema de conexión por petición bajo ASGI.

## Respuesta a la hipótesis de S1
- S1 atribuyó la degradación a la BD grande (17 M filas). [H] Se reproduce con SQLite a 5 M filas (121 MB), y no con PostgreSQL (hasta 422 MB). Pero la causa inmediata no es el tamaño de datos sino el patrón de conexión por petición, cuyo costo con SQLite crece con el tamaño del archivo.
- [H] PostgreSQL con pool pasa el umbral en las 24 corridas, incluso con jobs que escriben ~0,8 M filas por minuto en la misma BD.

## Recomendación para el ADR 0002 (decide Opus)
1. [H] La regla «SQLite hasta ~20 usuarios con escritura, PostgreSQL por umbral» **no se sostiene tal cual** con jobs que escriban en la BD de la aplicación: SQLite pasa hasta 1 M filas y falla desde 5 M filas (121 MB) con ASGI y 30 usuarios. Recomendación: **PostgreSQL desde el piloto** (instalación conda `postgresql` 19.0 + `psycopg` funcionó en este equipo; pool incluido), manteniendo SQLite IMMEDIATE solo para pruebas y desarrollo local.
2. Registrar como requisito de la pila: **pool de conexiones** (`OPTIONS.pool` de psycopg) o servidor con conexiones persistentes; `CONN_MAX_AGE` no sirve bajo ASGI + vistas async.
3. Mantener la regla de diseño ya prevista: los jobs no escriben filas masivas en la BD de la aplicación (aquí lo hicieron a ~16 000 filas/s y solo SQLite lo pagó).
4. Si se aceptara SQLite, exigir `transaction_mode=IMMEDIATE` y una conexión permanente por proceso, y aun así no pasa con jobs a 5 M filas.
5. Pedir un arreglo a `publicar` (carrera de dos ChangeSets sobre la misma base en PostgreSQL → `IntegrityError` en vez de `BaseDesactualizada`) y añadir al CI al menos una prueba de concurrencia con hilos sobre el motor elegido.

## Límites
- Misma máquina para generador y servidor; PC compartido; 60 s por corrida (S1 usó 3 y 30 min); 3 repeticiones (p95 con ~300 muestras de PATCH por corrida); 30 usuarios.
- «Tamaño» solo en la tabla de jobs; los ítems son ~1000 (más los creados). No se midió una tabla de ítems de millones de filas.
- PostgreSQL con configuración por defecto, sin ajuste; no se midió otro servidor ni red.
- Caché de archivos del SO caliente (la plantilla se copia justo antes de cada corrida).
- El microbenchmark de la conexión ancla es sintético; la confirmación en servidor está en `resultados/sqlite_ancla.jsonl` (solo SQLite, 5 M, 3 repeticiones, con y sin jobs).
- Un solo proceso uvicorn; varios procesos web cambiarían la ecuación de SSE (bus en memoria) y de conexiones.

## Reproducir
Los datos crudos (ench/s1b/resultados/: jsonl, volcados de py-spy, EXPLAIN, resúmenes) quedan **locales e ignorados por git** (regla de .claude/rules/pruebas.md: no commitear resultados de bench salvo que la ficha lo pida); esta tabla es el registro versionado. Se regeneran con los comandos siguientes.

`pixi install -e s1b` · `pixi run -e s1b python bench/s1b/poblar.py` · `pixi run -e s1b python bench/s1b/matriz.py --reps 3 --segundos 60 --etiqueta matriz` · `pixi run -e s1b python bench/s1b/concurrencia.py sqlite_immediate|pg|sqlite_deferred 30` · `pixi run -e s1b python bench/s1b/resumen.py matriz`. Los datos y el PostgreSQL local viven en `bench/s1b/.datos/` (ignorado por git).


