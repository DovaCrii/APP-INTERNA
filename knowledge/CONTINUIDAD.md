# Continuidad del proceso (2026-12-30)

Registro vivo para retomar el trabajo; lo mantiene la skill `continuidad-de-proceso`. Estado del producto y línea base: `knowledge/ESTADO.md`. Marcas: [H] verificado, [E] estimación, NV no verificado. Al reanudar, contrasta con `git` y `gh` antes de confiar en este registro.

## Ahora
- `origin/main` en `d82d2c3` (merge del PR 52) [H: `git log` local, 2026-12-30]; PR abiertos y CI: NV.
- SOFOS Viewer: ramas locales `encargo-56-viewer-independiente`, `encargo-57-preparar-comando`, `encargo-58-despliegue-viewer`, reunidas en `encargo-59-viewer-integrado`, y sobre ella `encargo-60-seguridad-viewer` [H: `git branch --no-merged origin/main`, 2026-12-30]. Ninguna publicada desde esta sesión; publicarlas requiere autorización del usuario.
- Las secciones «Bloques» y «Ramas y worktrees» son el registro del plan GNSS y del 2026-12-24; no se revisaron (NV).

## Bloques (plan GNSS: conexión a proveedores y rescate de AeroGeo; registro del 2026-12-21)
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

## Ramas y worktrees
- Fusionados (PR 34 a 44): encargos 23, 24, 27, 28 y 30 a 33. El retiro de worktrees ya fusionados necesita autorización del usuario, uno por uno.
- Sin fusionar [H: `git branch --no-merged origin/main`, 2026-12-24]: `config-secretos`, `docs-fichas-piloto-lan`, `encargo-28-local`, `encargo-28-sistema-visual-d`, `encargo-29-mallas-3dtiles`, `encargo-8-hid-agua`, `encargo-9-visor-v2`. Que aparezcan aquí no dice si su contenido ya entró por otra rama (NV).
- Sin autorización y sin avanzar (cada uno aparte): negativo de `e2e-gestion`, PR de fichas, decisiones D1 a D11 de la ficha E-20, E-B, F-nav, O-1, O-2.
- Falla E2E registrada: `v2-corte.spec.ts:113` (run `49607142579`), «intermitente probable» [E], sin diagnóstico; `docs/PROTOCOLO_E2E.md`.
- Respaldo de AeroGeo (antes de B2): ZIP fuera del repositorio, sin B2 ni B3. AeroGeo no es repo Git.

## Pendiente del usuario
- D1, D2 y D3 de `docs/CLAUDE_CODE_CONFIG.md` (statusLine, hook del reviewer, script de secretos); revisar D4 a D7.
- D-6: rotar las credenciales de descarga (quedaron expuestas en una conversación). Se custodian fuera del repo; el archivo de configuración original no debe entrar a Git.
- D-7: confirmar por escrito que los términos de los proveedores con cuenta permiten descarga automatizada, y quién titula cada cuenta. D-9: licencia de `convertToRinex`.
- Aceptar o no el ADR 0044 (propuesto). El ADR 0045 quedó aceptado el 2026-12-22 («Aprobar todo», D-E5; confirmar en el chat de quien ejecuta). Confirmar la fecha de fin de los nombres cortos IGS (2022-11-27, [E]).
- Decidir: iniciar Git en AeroGeo o conservar el ZIP; ampliar o no la higiene pública con nombres de proveedores; si el catálogo de códigos de AeroGeo cubre `aerogeo_red`; si se arreglan las 7 fallas ajenas de AeroGeo.
- C-15 (EPSG, datum vertical, UTM contra plano local): solo el usuario.

## Próximo paso
Revisión de Opus de las capturas del viewer integrado (`docs/INFORME_ENCARGO60.md`) y decisión del usuario sobre publicar las ramas. Retomar el segundo factor del viewer (`JEJ_SEGUNDO_FACTOR=0` es temporal) antes de cargar datos reales. En el servidor quedan por probar `pg`, systemd y nginx (`docs/operacion/DESPLIEGUE_VIEWER.md`). Del registro del 2026-12-24, sin verificar si siguen abiertos (NV): A2 a A8 de la auditoría, C-15, ADR 0044, D1 a D7 de `docs/CLAUDE_CODE_CONFIG.md`, D-6, D-7, D-9, y Git o ZIP para AeroGeo.

## No afirmar
Precisión PPK/RTK/PPP validada (fase 4 de AeroGeo abierta); aptitud para entregables; C-15 resuelta; que los términos de GEOCOM o CDDIS permitan uso automatizado; que los patrones heredados de proveedores sigan vigentes; «sin regresiones» (visor reconstruido, ADR 0023); «E2E estable» (la falla de `v2-corte.spec.ts:113` sigue sin diagnóstico).
