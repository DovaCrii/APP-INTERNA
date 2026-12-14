# Informe del encargo 17 — E-H2, higiene de CI, protocolo E2E y proceso (Parte A) y cierre

Modelo ejecutor: `claude-sonnet-5-5` (Sonnet 5.5; verificado al inicio de la sesión de cierre). Diseño: Opus 5.5, ficha `docs/ux/FICHA_E-H2_CI_GESTION_PROTOCOLO_ERRATAS.md` (en el worktree de fichas). Parte A: rama `encargo-17-higiene-ci`, PR 20 fusionado en `main` (`4341d88`; cabeza de la rama medida: `8ad5454`). Cierre (T11 e informe): rama `encargo-18-cierre-higiene`, solo documentación, sin push ni PR. La Parte B (erratas, TB1 y TB2) pertenece al PR de fichas y no está en este informe.
**Efecto sobre coordenadas, unidades y precisión: ninguno.** No se tocaron `contracts/`, `reglas.py`, `geo-core`, kernel ni código de producto. Con D-H2-1 (a) se tocaron `.claude/skills/verificar-cambios/SKILL.md` (paso 3b) y dos líneas de `CLAUDE.md`.

## Archivos tocados por la Parte A (PR 20)
`.github/workflows/ci.yml` (job `e2e-gestion` con subida de trazas solo si falla) · `web-viewer/playwright.gestion.config.ts` (`trace: "retain-on-failure"`) · `docs/PROTOCOLO_E2E.md` (nuevo) · `docs/PR_TEMPLATE.md` · `docs/adr/README.md` (0034 a 0036 propuestos; tabla única de reservados con 0006 y 0037 a 0042) · `docs/PROCESO_RAMAS_Y_WORKTREES.md` (nuevo) · `docs/visor/CONTRATO_FUNCIONAL.md` (enlace al protocolo) · `knowledge/INDEX.md` · `knowledge/LECCIONES.md` · `.claude/skills/verificar-cambios/SKILL.md` · `CLAUDE.md`.
Cierre (esta rama): `knowledge/ESTADO.md` (T11), `knowledge/INDEX.md` y este informe.

## Corridas de CI registradas (`docs/PROTOCOLO_E2E.md` §2)
**Es UNA corrida y NO es garantía estadística:** no hay independencia entre jobs ni repetición; solo describe lo observado.
| Fecha | Commit | Entorno | Comando | Total | Pasadas | Falladas | Omitidas | Run / job | Clasificación |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-14 | `8ad5454` | CI `verificar`, windows-2025-vs2026 20261207.648 | `pixi run lint`, `test`, `e2e`, `build-visor` | pytest 1268+10 omitidas; Vitest 693 (32 archivos); E2E Django 2+7 omitidas | 1268 / 693 / 2 | 0 | 10 / 0 / 7 | 49372849586 / 151950063728 | verde (gate); 2 min 6 s |
| 2026-12-14 | `8ad5454` | CI `e2e-gestion`, windows-2025-vs2026 20261207.648 | `pixi run e2e-gestion` | 56 | 56 | 0 | 0 | 49372849586 / 151950064019 | verde (gate); 2 min 35 s |
| 2026-12-14 | `8ad5454` | CI `e2e-visor`, windows-2025-vs2026 20261207.648 | `pixi run e2e-visor` | 389 | 389 | 0 | 0 | 49372849586 / 151950064144 | verde (gate); 20 min 18 s |
| 2026-12-14 | `8ad5454` | CI `linux-pg`, ubuntu-26.04 20261111.635 | `pixi run -e s1b test-py`, `e2e`, `migrate`, `makemigrations --check` | pytest 1269+9 omitidas; E2E Django 2+7 omitidas | 1269 / 2 | 0 | 9 / 7 | 49372849586 / 151950063516 | verde (gate); 1 min 19 s; sin cambios de migraciones |
Las duraciones son las de GitHub Actions (`startedAt` a `completedAt` por job). Corridas rojas del PR 20: no se consultaron en este cierre (NV); no hay registro propio de ellas.

## Criterios T0 a T11
| T | Estado | Evidencia o motivo |
|---|---|---|
| T0 | hecho | `ci.yml` de main tiene `linux-pg` y `e2e-visor-test-results`; `ESTADO.md` conserva «AeroBim y despliegue» [H, por inspección]. |
| T1 | hecho | `trace: "retain-on-failure"` en la config de gestión (`playwright.gestion.config.ts:18`); 56 pasadas en CI. El negativo local no se repitió en este cierre (NV). |
| T2 | **PENDIENTE (negativo)** | El job existe y quedó verde en CI. El negativo en CI exige una rama desechable con PR borrador y un commit que rompa una aserción; el usuario aún debe autorizarlo. |
| T3 | **PENDIENTE** | Hay 1 corrida verde registrada de las ≥3 pedidas. Hasta tener ≥3 verdes registradas, `e2e-gestion` es bloqueante por protocolo pero **su estabilidad NO está demostrada**. |
| T4 | hecho | `docs/PROTOCOLO_E2E.md`: «no es garantía estadística» (1 coincidencia) y enlace desde `CONTRATO_FUNCIONAL.md`. |
| T5 | hecho | `PR_TEMPLATE.md`: 3 coincidencias de las secciones nuevas; 11 encabezados `##`. |
| T6 | hecho | `adr/README.md` con 0034 a 0036 propuestos y reservados 0006 y 0042 en tabla única. |
| T7 | hecho | `PROCESO_RAMAS_Y_WORKTREES.md` y lección en `LECCIONES.md`. |
| T8 | hecho | Cada `INFORME_*`, `ux/FICHA_*`, `HOJA_DE_RUTA_*`, `PROTOCOLO_E2E.md` y `PROCESO_RAMAS_Y_WORKTREES.md` presente aparece en `INDEX.md` (0 faltantes, comprobado con este informe ya incluido). |
| T9 | hecho | Paso 3b en la skill `verificar-cambios`. |
| T10 | hecho | `CLAUDE.md`: 0 coincidencias de «en PR.»; menciona 0034. |
| T11 | hecho | `ESTADO.md`: 1 sección «Línea base vigente»; 0 coincidencias de «la skill .* la compara»; `:11` corregido (PR 9 a 20 fusionados, verificado con `gh pr list --state merged`); conteos copiados de los logs de los 4 jobs, run 49372849586. |

## Decisiones D-H2-1 a D-H2-5 (aprobadas por el usuario el 2026-12-14)
- D-H2-1 (a): se tocó `.claude/` (paso 3b) y las dos líneas de `CLAUDE.md`.
- D-H2-2 (a): `e2e-gestion` sin `continue-on-error` ni reintentos; bloqueante por protocolo. No es *required check*: la protección de ramas no está configurada (NV).
- D-H2-3 (a): cuarentena `@inestable` de 7 días corridos o el siguiente PR del área; rotulada «FIXTURE operativo: política pendiente».
- D-H2-4: erratas E1, E3 y E6 con las resoluciones recomendadas; se aplican en la Parte B (PR de fichas), no aquí.
- D-H2-5 (a): protocolo en `docs/PROTOCOLO_E2E.md`.

## Hallazgos
1. Windows y linux-pg difieren en Python en 1 prueba (1268 pasadas y 10 omitidas frente a 1269 y 9). Las 2 pruebas `pg` se omiten en Windows (`skipif` por motor), lo que explicaría 2, no 1; la omisión restante es NV (los logs no listan motivos de omisión) y podría deberse a opcionales distintos de cada entorno pixi (default y `s1b`).
2. El run del PR 20 se midió sobre `8ad5454`; `main` es `4341d88` (merge). Los conteos del código son los de la rama; el árbol de código es el mismo salvo el merge [S].
3. La cabecera de la línea base pide un `<sha2>` del commit de cierre; ese SHA no puede conocerse antes de crearlo, por lo que la cabecera lo describe como «SHA al fusionar».
4. Las entradas históricas de `ESTADO.md` conservan sus conteos antiguos (ya no se comparan con la skill).

## Límites y qué no afirmar
- No afirmar «estable», «sin flakiness» ni «sin regresiones». Solo: 1/1 corrida registrada en verde sobre `8ad5454` para los 4 jobs.
- `e2e-gestion`: bloqueante por protocolo; estabilidad no demostrada; T3 (≥3 corridas) y el negativo de T2 pendientes.
- Los conteos de `ESTADO.md` son de CI (Windows y ubuntu), no de este PC. La CI no mide WCAG ni validez de ingeniería.
- Falta configurar la protección de ramas de GitHub si se quiere *required check* (decisión del usuario).
