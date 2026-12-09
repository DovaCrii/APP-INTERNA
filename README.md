# Plataforma J.E.J. · Levantamiento Digital LAB

Encargo 1 — "Fundaciones locales y contrato de diseño". Todo corre en una máquina Windows, sin servidor.
Rector: `CLAUDE.md`. Plan: plan v2 aprobado (2026-12-09).

## Instalar y probar
```powershell
pixi install
pixi run lint
pixi run test
pixi run e2e
pixi run bench
pixi run dev      # Django (ASGI) + worker, solo local
```

## Carpetas
- `contracts/` — esquemas JSON (origen único de formatos) y fixtures sintéticos.
- `server/jej_kernel/` — lógica de dominio en Python puro (sin Django).
- `server/{core,accounts,projects,design}/` — apps Django (persistencia y orquestación).
- `worker/jej_worker/` — tareas que llaman al kernel.
- `web-viewer/` — `geo-core` y QA rápida en TypeScript (sin three.js todavía).
- `bench/` — línea base de rendimiento. `docs/` — ADR, UX, plantilla de PR.
- `spikes/` — experimentos desechables S0–S2 (no modificar).

Todo valor numérico de ingeniería en `contracts/fixtures` es un FIXTURE sintético: no es un parámetro de proyecto.
Ver `docs/VERSIONES.md` para las versiones resueltas.
