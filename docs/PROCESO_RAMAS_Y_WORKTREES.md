# Proceso de ramas y worktrees

Ficha E-H2 (2026-12-14). Este documento describe el procedimiento; no ordena retirar ningún worktree concreto. Cada caso lo ejecuta o autoriza el usuario.

## Regla de worktrees
- Un worktree por PR abierto, más el de fichas (`-fichas`, rama de fichas). La raíz `D:\I+D\APP-INTERNA` también es un worktree y no se elimina.
- Un solo agente por worktree.

## Sincronizar con `main`
- Rebase (o merge, si la rama ya es compartida) justo antes de abrir el PR y justo antes de fusionar.
- Después de sincronizar, CI vuelve a correr y vale la regla del gate de `docs/PROTOCOLO_E2E.md` §5.

## `ESTADO.md`
- Solo se edita en el commit de cierre del encargo. Si hay conflicto, se toma el de `main` y se reaplica la entrada del encargo.

## Retiro de un worktree
Cada caso lo ejecuta o autoriza el usuario. Nunca con `--force`; nunca `git branch -D` sin cumplir el paso 3.
1. `git -C <wt> status --porcelain --ignored`. Todo cambio sin commit (`ESTADO.md` incluido) se rescata antes (commit en rama `rescate/<fecha>` o parche fuera del repo) y se decide su destino. Lo ignorado de valor (`server/.local`, capturas) se revisa.
2. `git stash list` (el stash es compartido entre worktrees).
3. `gh pr list --state all --head <rama> --json number,state,mergeCommit,headRefOid`. Exigir `state=MERGED` y que `git rev-parse <rama>` sea igual a `headRefOid` (nada agregado después de la fusión). No basta `git cherry`: con fusión por squash todos los commits salen «no aplicados».
4. Contenido: `git diff --name-only $(git merge-base origin/main <rama>) <rama>` frente a `git show --stat <mergeCommit>`. Misma lista de archivos, y las diferencias restantes contra `origin/main` se explican por commits posteriores.
5. `git worktree remove <ruta>` sin `--force`.
6. `git branch -D <rama>` solo si 3 y 4 se cumplen (con squash, `-d` falla siempre).
7. Borrar la rama remota: decisión aparte del usuario.
