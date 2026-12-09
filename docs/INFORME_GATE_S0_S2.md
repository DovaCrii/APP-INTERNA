# Informe del gate de spikes S0–S2 (2026-12-09)

Plan v2 §3 y §13 paso 0. Ejecutado por Sonnet 5.5 en un PC Windows 11 (20 CPU lógicos), código desechable en `spikes/`.

## Veredicto
| Spike | Resultado | Nota |
|---|---|---|
| S0 instalación | **PASA con salvedades** | 58 s; 10/10 imports; PDAL y GDAL(COG) funcionales. No fue un Windows limpio; entorno `geo` ~5,8 GB. Ver `spikes/s0/INFORME_S0.md` |
| S2 shell persistente | **PASA** | 20 saltos: escena nunca recargada, cambio de panel p50 10 ms / p95 20 ms / máx 27 ms (umbral 300 ms), memoria JS −13 % (±5 %). Cañería sintética; el navegador integrado pausa la animación, así que el consumo bajo render continuo no se midió |
| S1 servidor | **PARCIAL: funcional OK, presupuesto de latencia NO cumplido bajo BD grande** | Ver abajo |

**ADR 0002 no se firma como aceptado**: queda «propuesto, condicionado a S1b» (ver `0002-pila-servidor.md`).

## S1 en detalle
Pila: Django ASGI (uvicorn) + SQLite WAL (`IMMEDIATE`, `busy_timeout=5000`) + `django-tasks-db` con 2 `db_worker` + Caddy (`forward_auth` + `file_server`).
Carga: 30 usuarios (70 % lectura, 20 % alta, 10 % PATCH con If-Match), 30 conexiones SSE y 2 jobs pesados (numpy + escrituras en lote).

| Criterio del plan | Umbral | Medido | Estado |
|---|---|---|---|
| «database is locked» en 30 min | 0 | **0** (0 errores 5xx, 0 otros) | pasa |
| Aviso SSE | ≤ 1 s | p50 4,5 ms · p95 17,6 ms · máx 258 ms (320 130 eventos) | pasa |
| Rangos HTTP (COPC 1 GB) | ≥ 100 MB/s | ~389 MB/s (rango 200 MB) · ~379 MB/s (archivo completo) · 401 sin autorización · 206 con `Content-Range` | pasa |
| p95 de listas | ≤ 200 ms | **700 ms** (30 min con jobs) · 568 ms (3 min sin jobs, misma BD) | **no pasa** |

Todos los 142 jobs pesados terminaron en `SUCCESSFUL`.

### Diagnóstico de la latencia (hecho vs hipótesis)
- Prueba de humo de 30 s con BD vacía (antes de los jobs): lista p50 10 ms / p95 31 ms. Con BD limpia de nuevo al final: lista p50 8 ms / p95 57 ms, alta p95 33 ms, PATCH p95 36 ms → **cumple**.
- Tras los jobs la BD quedó en **456 MB con 17,3 millones de filas en `core_jobresult`** (los jobs escribían 50 filas por iteración sin límite) y 11 444 ítems. Con esa BD la latencia bajo concurrencia sube a p50 110–135 ms / p95 570–585 ms, **aunque no haya jobs corriendo** y **aunque se reinicie uvicorn**.
- En esa misma BD, una petición secuencial sin concurrencia tarda p50 3,9 ms / p95 6,4 ms. La degradación aparece solo con concurrencia.
- **Causa no demostrada.** Hipótesis (no probadas): tamaño/estado del archivo SQLite y su WAL bajo escrituras concurrentes; serialización del ORM asíncrono en un solo hilo; escáner antimalware sobre el archivo grande. El job de prueba era además irreal (17 M filas).
- El generador de carga y el servidor comparten máquina (y la sesión de desarrollo): las cifras son indicativas, no de capacidad.

### Qué NO se probó
Postgres; un servidor distinto del PC de desarrollo; más de 30 usuarios; escrituras reales de producción; TLS.

## Recomendación a Opus (decisión de arquitectura)
1. Definir el spike **S1b** (1 día): repetir la carga con BD de tamaño controlado (0, 100 k, 1 M, 5 M filas), con y sin jobs, SQLite vs PostgreSQL, y medir con `py-spy`/`EXPLAIN` dónde se va el tiempo (hilo único del ORM asíncrono vs BD).
2. Decidir si el umbral «SQLite hasta ~20 usuarios con escritura» del plan v2 se mantiene o se pasa a PostgreSQL desde el piloto.
3. Regla de diseño ya aplicable: los jobs no deben escribir filas masivas en la misma BD de la aplicación.

## Condición de cierre del encargo 1
El encargo 1 (fundaciones) no depende del servidor: el kernel y los tests corren sin red ni servidor. Se completó igualmente la capa Django (modelos, servicios, worker) con SQLite en memoria para tests.
