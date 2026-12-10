# Estado del proyecto (actualizado 2026-12-10)

## Confirmado [H]
- Encargo 1 (contratos, kernel, Django) cerrado: `docs/INFORME_ENCARGO1.md`. Encargo 2 (visor mínimo reconstruido) cerrado en la rama `encargo-2-visor-min`: `docs/INFORME_ENCARGO2.md`.
- El visor original NO es recuperable; el actual es una reconstrucción por contrato (ADR 0023, `docs/visor/CONTRATO_FUNCIONAL.md`).
- Línea base de verificación al cerrar el encargo 2 (la skill `/verificar-cambios` la compara): lint verde; 163 pruebas Python (pytest sin e2e), 85 Vitest, 2 E2E de Django y 29 E2E de Playwright.
- Marcos y SHA canónico: ADR 0004 y 0005 (`jej.canonico/2`). QA: `jej.reglas/2` (`publicable = falla == 0 y no_evaluado == 0`).

## Propuesto (no decidido)
- ADR 0002 (pila del servidor: Django ASGI + htmx + ninja + django-tasks-db), **condicionado al spike S1b** (SQLite frente a PostgreSQL): `docs/INFORME_GATE_S0_S2.md`.

## Pendiente del usuario
- C-15: EPSG, datum vertical y si los orígenes de L1–L4 son UTM de cuadrícula o plano topográfico local.
- `PARTIR_TRAMO` (cambia el contrato `changeset/1`) y política de roles más allá de «revisor ≠ autor».
- Spike S1b.
- Parámetros reales de L2 con su fuente; insumos OpenPlant/DWG de L1–L4 (D2).
- Ubicación y versionado del «plan v2» (lo citan README y ADR, pero no está en el repositorio).

## No implementado
Ver «Límites y pendiente» en `docs/INFORME_ENCARGO2.md` y «Límites conocidos» en `docs/INFORME_ENCARGO1.md`.
