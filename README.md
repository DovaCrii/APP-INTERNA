# Plataforma J.E.J. · Levantamiento Digital LAB

Plataforma web interna (ingeniería, BIM, geomática, 4D), software abierto, on-premise. Todo corre en una máquina Windows, sin servidor externo.
Rector: `CLAUDE.md`. Plan: plan v2 aprobado (2026-12-09). Estado vivo: `knowledge/ESTADO.md`.

## Encargos
- **Encargo 1** — contratos JSON, kernel Python puro y Django: `docs/INFORME_ENCARGO1.md`.
- **Encargo 2** — visor mínimo reconstruido por contrato (ADR 0023): `docs/INFORME_ENCARGO2.md`.
- **Encargo 3** — tokens de diseño, tema claro/oscuro, marca, fuentes y accesibilidad del visor: `docs/INFORME_ENCARGO3.md`.

## Instalar y probar (PowerShell, raíz del repo)
```powershell
pixi install
pixi run lint            # ruff + esquemas + tsc
pixi run test            # pytest (sin e2e) + Vitest
pixi run e2e             # E2E de Django (pytest -m e2e)
pixi run bench           # línea base de rendimiento (informativa)
pixi run migrate         # migraciones de Django
pixi run dev             # Django (ASGI) + worker, solo local
pixi run gen-visor-fx    # genera los fixtures del visor
pixi run test-visor      # Vitest del visor
pixi run build-visor     # build de producción del visor
pixi run e2e-visor       # Playwright (usa el Chrome instalado)
```
Verificar un cambio: skill `/verificar-cambios`.

## Carpetas
- `contracts/` — esquemas JSON (origen único de formatos) y fixtures sintéticos.
- `server/jej_kernel/` — lógica de dominio en Python puro (sin Django).
- `server/{core,accounts,projects,design}/` — apps Django (persistencia y orquestación).
- `worker/jej_worker/` — tareas que llaman al kernel.
- `web-viewer/` — visor Vite + TypeScript sin framework, con three 0.187.0 y three-mesh-bvh 0.10.0; incluye `geo-core` y QA rápida.
- `bench/` — línea base de rendimiento. `docs/` — ADR, UX, plantilla de PR.
- `spikes/` — experimentos desechables S0–S2 (no modificar).

Todo valor numérico de ingeniería en `contracts/fixtures` es un FIXTURE sintético: no es un parámetro de proyecto.
Ver `docs/VERSIONES.md` para las versiones resueltas.
