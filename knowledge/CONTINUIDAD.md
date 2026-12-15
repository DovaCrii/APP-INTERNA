# Continuidad del proceso (2026-12-15)

Registro vivo para retomar el trabajo; lo mantiene la skill `continuidad-de-proceso`. Estado del producto: `knowledge/ESTADO.md`. Marcas: [H] verificado, [E] estimación, NV no verificado. Al reanudar, contrasta con `git` y `gh` antes de confiar en esta tabla.

## Bloques (plan GNSS: conexión a proveedores y rescate de AeroGeo)
| Bloque | Estado | Dónde | Verificación |
|---|---|---|---|
| B1 documento de rescate del proceso GNSS | fusionado (PR 25, `fb795cc`) | `docs/topo/PROCESO_GNSS_AEROGEO.md` | [H] CI 4/4 verde sobre `6df9654` |
| B2 catálogo y plantillas de proveedores | hecho, revisado, **solo en disco** | AeroGeo `src/aerogeo_red/` (sin Git) | [H] 73 pruebas; reviewer apto |
| B3 descargador, cuarentena y auditoría | hecho, revisado, **solo en disco** | AeroGeo `src/aerogeo_red/` | [H] 247 pruebas; suite completa con 7 fallas previas ajenas |
| B5 ADR 0044 (propuesto) y bloque `descargas` | fusionado (PR 26, `806910a`) | `docs/adr/0044-*.md`, `worker/jej_worker/aerogeo_ingerir.py` | [H] CI 4/4 verde sobre `a35040d` |
| B4 cadena T02 a RINEX de base | **en espera** | AeroGeo | depende de D-7 y D-9 |
| B6 cierre (informe, estado) | `docs/INFORME_ENCARGO20.md` hecho; actualizar `ESTADO.md` pendiente | APP-INTERNA | NV |

## Ramas y PR
- `main` en `806910a`. Sin PR abiertos de este plan.
- Local sin subir: `docs-skill-bloques` (skills `avanzar-por-bloques` y `continuidad-de-proceso`, este archivo).
- Respaldo de AeroGeo (antes de B2): ZIP en `D:\I+D\_respaldos_git\` (no incluye B2 ni B3). AeroGeo no es repo Git.
- Sin autorización y sin avanzar (cada uno aparte): negativo de `e2e-gestion`, PR de fichas (rama `docs-fichas-piloto-lan`, respaldo en bundle), retiro de worktrees y de la raíz, decisiones D1 a D11 de la ficha E-20, E-B, F-nav, O-1, O-2.

## Pendiente del usuario
- D-6: rotar las credenciales de descarga (quedaron expuestas en una conversación). Se custodian fuera del repo; el archivo de configuración original no debe entrar a Git.
- D-7: confirmar por escrito que los términos de los proveedores con cuenta permiten descarga automatizada, y quién titula cada cuenta. D-9: licencia de `convertToRinex`.
- Aceptar o no el ADR 0044 (propuesto). Confirmar la fecha de fin de los nombres cortos IGS (semana GPS 2238, [E]).
- Decidir: iniciar Git en AeroGeo o conservar el ZIP; ampliar o no la higiene pública con nombres de proveedores; si el catálogo de códigos de AeroGeo cubre `aerogeo_red`; si se arreglan las 7 fallas ajenas de AeroGeo.
- C-15 (EPSG, datum vertical, UTM contra plano local): solo el usuario.

## Próximo paso
Con tu autorización: subir y abrir PR de `docs-skill-bloques`. Después, B4 solo cuando D-7 y D-9 estén resueltas; mientras tanto, ficha de Opus para el módulo siguiente.

## No afirmar
Precisión PPK/RTK/PPP validada (fase 4 de AeroGeo abierta); aptitud para entregables; C-15 resuelta; que los términos de GEOCOM o CDDIS permitan uso automatizado; que los patrones heredados de proveedores sigan vigentes; «sin regresiones» (visor reconstruido, ADR 0023).
