# ADR 0002 — Pila del servidor: Django ASGI + htmx + ninja + django-tasks-db (ACEPTADO con PostgreSQL + pool)

- Estado: **aceptado por el usuario el 2026-12-10**, con PostgreSQL y pool de conexiones (referencia: spike S1b). Condición cumplida: spike S1b (`docs/INFORME_SPIKE_S1B.md`; antecedente `docs/INFORME_GATE_S0_S2.md`).
- Fecha: 2026-12-09
- Origen: plan v2 §3 (bake-off) y gate de spikes

## Contexto
El bake-off (plan v2 §3) recomendó Django 6.x en ASGI con vistas htmx en un shell de proyecto persistente, `django-ninja`
para la API del visor y un worker del mismo código con `django-tasks-db`, SQLite (WAL) al inicio y PostgreSQL según umbrales.
El plan fijó que S0, S1 y S2 en verde firmaban este ADR.

## Evidencia
- S0 pasó (instalación con `pixi` en 58 s). S2 pasó (shell persistente, cambio de panel p95 20 ms).
- S1: 0 «database is locked», SSE p95 17,6 ms y rangos HTTP a ~389 MB/s **sí cumplen**; el p95 de lectura bajo concurrencia
  **no cumple** (570–700 ms) con una BD de 456 MB / 17 M filas, y **sí cumple** con BD limpia (p95 57 ms). Causa no demostrada.

## Decisión
Se mantiene la pila (Django ASGI + ninja + django-tasks-db) y PostgreSQL con pool de psycopg desde el piloto, según la recomendación de S1b (`docs/INFORME_SPIKE_S1B.md`: sin pool no pasa en ninguna celda; con pool pasa las 24 corridas). SQLite (WAL, IMMEDIATE) queda para pruebas y desarrollo local. El tamaño del pool no tiene valor por defecto: lo declara quien despliega (`JEJ_DB_POOL_MIN` / `JEJ_DB_POOL_MAX`, `server/config/settings/db.py`). En producción (`config/settings/prod.py`) la contraseña y `JEJ_DB_SSLMODE` (require, verify-ca o verify-full) son obligatorios.
Nota: S1b midió en un solo equipo y con un solo proceso uvicorn; el piloto debe repetir la verificación en el servidor destino.

## Consecuencias
No se escribe ninguna vista htmx ni API ninja en el encargo 1 (fuera de alcance). La capa Django entregada (modelos y servicios)
es independiente del motor de base de datos.
