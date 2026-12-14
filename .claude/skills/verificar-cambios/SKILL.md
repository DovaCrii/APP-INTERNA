---
name: verificar-cambios
description: Verifica un cambio de APP-INTERNA con los comandos pixi reales (lint, pruebas, E2E y visor según lo tocado) y entrega una tabla de resultados. Úsala antes de declarar terminada una tarea, al cerrar un encargo o cuando pidan verificar, correr pruebas o dejar en verde.
allowed-tools: Bash(pixi run *) Bash(git status *) Bash(git diff *) PowerShell(pixi run *) PowerShell(git status *) PowerShell(git diff *)
---
1. `git status --short` y `git diff --stat $ARGUMENTS` (sin argumento: contra HEAD) para saber qué se tocó.
2. Siempre: `pixi run lint` y `pixi run test`.
3. Si se tocó `server/`, `worker/`, `contracts/` o `scripts/`: `pixi run e2e`.
3b. Si se tocó `server/**/templates/`, `server/**/static/`, `server/**/vistas.py`, `server/**/urls.py`, `web-viewer/e2e-gestion/`, `web-viewer/playwright.gestion.config.ts`, `scripts/dev_fx.py` o `scripts/sync_estaticos.py`: `pixi run e2e-gestion` (puerto 8791 libre; un solo Playwright a la vez). Registra la corrida según `docs/PROTOCOLO_E2E.md`.
4. Si se tocó `web-viewer/`, `contracts/`, `scripts/gen_visor_fx.py` o `server/jej_kernel/modelo/`: `pixi run e2e-visor` (regenera fixtures con gen-visor-fx) y `pixi run build-visor`; después, `git status` no debe mostrar fixtures cambiados (determinismo).
5. Solo si la ficha lo pide o se tocó código caliente del kernel: `pixi run bench` (informativo).
6. Entrega: tabla `comando | resultado | n.º de pruebas | observación` y compárala con la línea base de `knowledge/ESTADO.md`; una baja del conteo es un hallazgo.
7. Nunca declares verde si un comando falló o se omitió; lista los omitidos con el motivo. Si Playwright falla por falta de Chrome, repórtalo como entorno, no como código.
