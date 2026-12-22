# Continuidad del proceso (2026-12-21; base PR 32; Encargo 21 en rama local)

Registro vivo para retomar el trabajo; lo mantiene la skill `continuidad-de-proceso`. Estado del producto: `knowledge/ESTADO.md`. Marcas: [H] verificado, [E] estimación, NV no verificado. Al reanudar, contrasta con `git` y `gh` antes de confiar en esta tabla.

## Bloques (plan GNSS: conexión a proveedores y rescate de AeroGeo)
| Bloque | Estado | Dónde | Verificación |
|---|---|---|---|
| B1 documento de rescate del proceso GNSS | fusionado (PR 25, `fb795cc`) | `docs/topo/PROCESO_GNSS_AEROGEO.md` | [H] CI 4/4 verde sobre `6df9654` |
| B2 catálogo y plantillas de proveedores | hecho, revisado, **solo en disco** | AeroGeo `src/aerogeo_red/` (sin Git) | [H] 73 pruebas; reviewer apto |
| B3 descargador, cuarentena y auditoría | hecho, revisado, **solo en disco** | AeroGeo `src/aerogeo_red/` | [H] 247 pruebas; suite completa con 7 fallas previas ajenas |
| B5 ADR 0044 (propuesto) y bloque `descargas` | fusionado (PR 26, `806910a`) | `docs/adr/0044-*.md`, `worker/jej_worker/aerogeo_ingerir.py` | [H] CI 4/4 verde sobre `a35040d` |
| Skills `avanzar-por-bloques` y `continuidad-de-proceso` | fusionado (PR 27, `40aea3f`) | `.claude/skills/` | [H] run `49598110607` 4/4 verde sobre `5d3e955` |
| Continuidad y ESTADO al día | fusionado (PR 28, `b522725`) | `knowledge/` | [H] `gh pr list` |
| Inventario de config de Claude Code (B1 best-practice) | fusionado (PR 29, `93bf1ca`) | `docs/CLAUDE_CODE_CONFIG.md` | [H] run `49607142579` 4/4 verde sobre `ec3b5d1` (e2e-visor tras 1 reintento registrado) |
| Nota de contexto en la skill (B5 best-practice) | fusionado (PR 30, `950f648`) | `.claude/skills/continuidad-de-proceso/` | [H] 4/4 verde sobre `8b7f037` |
| B2 statusLine, B3 hook del reviewer, B4 script de secretos (best-practice) | **no implementados**; esperan D1, D2 y D3 del usuario (D4 a D7 con recomendación en el documento) | `docs/CLAUDE_CODE_CONFIG.md` | [H] `settings.json` sin `hooks` ni `statusLine` |
| Registro de fallas E2E | rama local, sin subir | `docs/PROTOCOLO_E2E.md` §2 (este PR) | [H] datos leídos con `gh` |
| Encargo 21: vuelo AeroGeo como candidato (T1 a T8) | fusionado (PR 33, `c9ce80b`); reviewer apto con observaciones, corregidas salvo un hueco conocido del esquema | `docs/INFORME_ENCARGO21.md`, `docs/ux/FICHA_E21_VUELO_AEROGEO.md`, ADR 0045 | [H] pytest 1476 / Vitest 693 en local; CI no corrido |
| B4 cadena T02 a RINEX de base (AeroGeo) | **en espera** | AeroGeo | depende de D-7 y D-9 |

## Ramas y PR
- Encargo 24 (E24b), rama local `encargo-24-visor-marcos` (desde `9fa6ac0`, worktree `APP-INTERNA-wt/e24b`), sin push: T1 a T10 hechos; `e2e-visor` en rojo por casos fuera de la tabla T9. Próximo paso: Opus decide la barra de estado de dos líneas y el usuario autoriza los cambios de prueba de `docs/INFORME_ENCARGO24.md` §4; luego suite completa, revisión de capturas y `reviewer`.
- Rama local sin subir: `encargo-23-patrones-ecma` (desde `c9ce80b`; validador ECMA y registro de decisiones). Subir y abrir PR solo con autorización del usuario.
- `main` en `c9ce80b` desde el PR 33 (antes `950f648`) [H: `git rev-parse origin/main` tras fetch]. Sin PR abiertos [H: `gh pr list --state open` vacío].
- Rama local sin subir: `docs-continuidad-e2e` (base `950f648`; worktree `APP-INTERNA-wt/continuidad-e2e`; solo `docs/PROTOCOLO_E2E.md` y este archivo). Subir y abrir PR solo con autorización del usuario.
- Falla E2E registrada: run `49607142579` (PR 29), `v2-corte.spec.ts:113`, clasificación PROVISIONAL «intermitente probable [E], no probada»; el reintento pasó. Si repite sin cambios de código: candidata a `@inestable` (ficha y autorización). Run `49603551544`: `verificar` falló en setup-pixi (infraestructura).
- Fusionadas con su worktree sin retirar [H: `git branch --merged origin/main`]: `encargo-20-gnss-descargas` (`APP-INTERNA-higiene`), `docs-skill-bloques`, `docs-continuidad-estado`, `docs-claude-config`, `docs-continuidad-contexto`, y las de `-wt/`: `adr`, `v3`, `mvp`, `topo`, `topo-ui`, `gestion`, `perfil`, `hard`, `flaky`. El retiro necesita autorización del usuario, uno por uno.
- No fusionadas [H]: `encargo-8-hid-agua` (raíz), `encargo-9-visor-v2` (`-wt/visor`), `docs-fichas-piloto-lan` (`-wt/fichas`; respaldo en bundle).
- Respaldo de AeroGeo (antes de B2): ZIP en `D:\I+D\_respaldos_git\`, sin B2 ni B3. AeroGeo no es repo Git.
- Sin autorización y sin avanzar (cada uno aparte): negativo de `e2e-gestion`, PR de fichas, retiro de worktrees, decisiones D1 a D11 de la ficha E-20, E-B, F-nav, O-1, O-2.

## Pendiente del usuario
- D1, D2 y D3 de `docs/CLAUDE_CODE_CONFIG.md` (statusLine, hook del reviewer, script de secretos); revisar D4 a D7.
- D-6: rotar las credenciales de descarga (quedaron expuestas en una conversación). Se custodian fuera del repo; el archivo de configuración original no debe entrar a Git.
- D-7: confirmar por escrito que los términos de los proveedores con cuenta permiten descarga automatizada, y quién titula cada cuenta. D-9: licencia de `convertToRinex`.
- Aceptar o no el ADR 0044 (propuesto). El ADR 0045 quedó aceptado el 2026-12-22 («Aprobar todo», D-E5; confirmar en el chat de quien ejecuta). Confirmar la fecha de fin de los nombres cortos IGS (2022-11-27, [E]).
- Decidir: iniciar Git en AeroGeo o conservar el ZIP; ampliar o no la higiene pública con nombres de proveedores; si el catálogo de códigos de AeroGeo cubre `aerogeo_red`; si se arreglan las 7 fallas ajenas de AeroGeo.
- C-15 (EPSG, datum vertical, UTM contra plano local): solo el usuario.

## Próximo paso
Encargo 21 está fusionado (PR 33, `c9ce80b`) y el ADR 0045 aceptado (2026-12-22). Encargo 23 (validador ECMA, opción K) en rama local `encargo-23-patrones-ecma`, sin push ni PR; después E24b (`docs/ux/FICHA_E24_VISOR_MARCOS.md`, rama `encargo-24-visor-marcos`, su PR se abre tras el de E23). Fase 2 (capa «Fotos del vuelo» en el visor) espera G1-T10 y una ficha de diseño de Opus; prueba local opcional con un vuelo real fuera del repositorio. Lo anterior:
Revisar `git diff origin/main` de `docs-continuidad-e2e` y, si el usuario autoriza, subir la rama y abrir su PR; después, que el usuario responda D1 a D3.

## No afirmar
Precisión PPK/RTK/PPP validada (fase 4 de AeroGeo abierta); aptitud para entregables; C-15 resuelta; que los términos de GEOCOM o CDDIS permitan uso automatizado; que los patrones heredados de proveedores sigan vigentes; «sin regresiones» (visor reconstruido, ADR 0023); «E2E estable» (la falla de `v2-corte.spec.ts:113` sigue sin diagnóstico).
