# Configuración de Claude Code en APP-INTERNA (2026-12-15)

Documental: no cambia `.claude/`. Marcas: [H] verificado leyendo el archivo; [E] estimación; [S] suposición; NV no verificado.

## 1. Inventario propio
- [H] `.claude/settings.json:3-4` modelo `opusplan`, esfuerzo `medium`; `:5-8` env fija `claude-opus-5-5` y `claude-sonnet-5-5`.
- [H] `settings.json:10-19` allow mínimo: `pixi run *` y `git status|diff|log *` (Bash y PowerShell).
- [H] `settings.json:20-32` deny: lectura de `.pixi`, `node_modules`, `dist*`, `test-results`, `playwright-report`, `datos_locales`, `spikes/**/{files,logs,.pixi}`; edición de `spikes/**`.
- [H] `settings.json:33-37` ask de edición sobre `contracts/**`, `server/jej_kernel/reglas.py`, `web-viewer/src/geo-core/**`.
- [H] `settings.json` no tiene `hooks` ni `statusLine` (archivo completo: 39 líneas).
- [H] `.claude/agents/planner.md:4-5` `tools: Read, Grep, Glob, WebFetch, WebSearch` y `disallowedTools` de edición y shell: solo lectura impuesta; `:6-7` Opus, esfuerzo medium; `:8-9` skill `ficha-encargo`.
- [H] `agents/reviewer.md:4-5` `tools: Read, Grep, Glob, Bash`, `disallowedTools: Edit, Write, NotebookEdit`: sin edición, pero Bash libre; la lista de comandos permitidos solo está en el texto (`:10`).
- [H] `agents/developer.md:1-7`: sin `tools`, sin `disallowedTools`, sin `maxTurns`; hereda todas las herramientas.
- [H] `.claude/rules/` con `paths:` en `ingenieria-datos.md:2-7`, `precision-espacial.md:2-12`, `pruebas.md:2-9`, `visor.md:2-6`.
- [H] `.claude/skills/` con `description` que dice cuándo usarla: `ficha-encargo`, `verificar-cambios`, `avanzar-por-bloques`, `continuidad-de-proceso` (`SKILL.md:2-3` de cada una).
- [H] `.gitignore:2` excluye `.claude/settings.local.json`.
- Desviaciones frente a lo informado por Opus: ninguna.

## 2. Brechas (según consulta de Opus 2026-12-15)
| Práctica | ¿La tenemos? | Recomendación | Motivo |
|---|---|---|---|
| CLAUDE.md corto + rules con paths | Sí | Mantener | Ya cargan por alcance |
| Skills con descripción-disparador | Sí | Mantener | Las cuatro lo cumplen |
| Subagentes con tools explícitos | Parcial | Adaptar con hook (aprobación humana) | Reviewer tiene Bash libre |
| statusLine con modelo y % de contexto | No | Adaptar (aprobación humana, D1) | Ver el modelo activo evita errores |
| Hook que bloquea comandos | No | Adaptar (B3, D2) | Impone lo que hoy solo dice el texto |
| Hooks asíncronos y sonidos | No | Descartar | Sin valor para el flujo |
| `Bash(*)/Edit(*)/Write(*)`, bypassPermissions, modo automático | No | Descartar | Relajan la seguridad |
| Habilitar todos los MCP del proyecto sin revisión | No | Descartar | Superficie sin revisar |
| Plan primero y fases | Sí | Mantener | Es `opusplan` |
| Worktrees | Sí | Mantener | `docs/PROCESO_RAMAS_Y_WORKTREES.md` |
| `isolation: worktree` | No | Descartar | Choca con retirar worktrees solo con autorización |
| `memory:` en subagentes | No | Descartar | Rompe la solo lectura del planner y duplica `knowledge/` |
| `maxTurns` en developer | No | Posponer (D5) | Sin evidencia de necesidad |
| Stop hook de verificación | No | Posponer (D6) | Ya existe `/verificar-cambios` |
| Compactar hacia 50 % y guardar estado | Parcial | Adaptar en `continuidad-de-proceso` | Hoy se guarda al cerrar bloque |
| Escaneo de secretos automatizado | Manual (grep) | Adoptar como script y tarea pixi (D3) | Repetible y sin olvidos |
| `.claude/commands/` | No | Descartar | Usamos skills |
| Un commit por archivo | No | Descartar | Contradice «subir por avance» |
| Revisión cruzada con otro proveedor | No | Descartar | Envía código a otra API sin política (CLAUDE.md §4) |
| `/sandbox` en Windows | NV | Spike de lectura (D7) | Soporte no confirmado |

## 3. Fuente externa
- Repo `https://github.com/shanraisshan/claude-code-best-practice`, licencia MIT, consultado el 2026-12-15 por Opus vía web [E: resumen de página, no leído directo]; SHA no fijado (NV).
- Contenido no confiable y cambiante a diario: nada se copia ni se ejecuta; no es «oficial» ni está validado.
- Documentación oficial citada por Opus: `https://code.claude.com/docs/en/sub-agents` (subagentes admiten hooks, `maxTurns`, `memory`, `isolation` y `permissionMode`; los hooks de agentes del proyecto solo corren con la carpeta de confianza).

## 4. Decisiones pendientes del usuario
- D1: statusLine personal en `settings.local.json` (recomendado).
- D2: hook de solo lectura para reviewer: implementado en rama config-hook-reviewer, pendiente de PR.
- D3: `pixi run secretos`: sí.
- D4: `isolation: worktree`: descartar.
- D5: `maxTurns` en developer: posponer.
- D6: Stop hook de verificación: posponer.
- D7: sandbox en Windows: spike de lectura.

## Qué NO se afirma
- Que el hook del reviewer se dispare dentro de Claude Code (NV: la definición se carga tras fusionar a main) ni su latencia; las pruebas solo cubren el script.
- Que el sandbox funcione en Windows.
- Cifras de latencia de hooks.
- Que el repo externo esté validado.
