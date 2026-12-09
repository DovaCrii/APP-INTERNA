# ADR 0002 — Pila del servidor: Django ASGI + htmx + ninja + django-tasks-db (PROPUESTO, condicionado a S1b)

- Estado: **propuesto**; no aceptado. Condición: spike S1b (ver `docs/INFORME_GATE_S0_S2.md`).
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

## Decisión pendiente
Mantener la pila y la regla «SQLite → PostgreSQL por umbral», o adelantar PostgreSQL, según S1b. Hasta entonces el encargo 1
usa SQLite solo en memoria para pruebas y SQLite en archivo solo en local.

## Consecuencias
No se escribe ninguna vista htmx ni API ninja en el encargo 1 (fuera de alcance). La capa Django entregada (modelos y servicios)
es independiente del motor de base de datos.
