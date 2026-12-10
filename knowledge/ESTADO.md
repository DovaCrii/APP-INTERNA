# Estado del proyecto (actualizado 2026-12-10)

## Confirmado [H]
- Encargo 1 (contratos, kernel, Django) cerrado: `docs/INFORME_ENCARGO1.md`. Encargo 2 (visor mínimo reconstruido) cerrado en la rama `encargo-2-visor-min`: `docs/INFORME_ENCARGO2.md`. Encargo 3 (tokens de diseño, tema claro/oscuro, marca, fuentes y a11y del visor) fusionado en `encargo-2-visor-min` mediante el PR #2: `docs/INFORME_ENCARGO3.md`, ADR 0024 (propuesto). `main` contiene los encargos 1 a 4 (PR #3 fusionado el 2026-12-10).
- Encargo 4 (higiene: CI con e2e/build-visor/e2e-visor, README, vitest 5.1.2 con 0 vulnerabilidades, h1 y landmarks, axe sin violaciones, tareas `cov-py`/`cov-ts`): `docs/INFORME_ENCARGO4.md`. El job `e2e-visor` de CI pasa (arreglo: depende de `npm-ci`) y ya no tiene `continue-on-error`.
- Spike S1b cerrado: `docs/INFORME_SPIKE_S1B.md`. PostgreSQL con pool cumple p95 ≤ 200 ms hasta 5 M filas; SQLite IMMEDIATE hasta 1 M. Defecto abierto: `publicar` con dos ChangeSets sobre la misma base da `IntegrityError` en vez de `BaseDesactualizada` en PostgreSQL (va al encargo de correcciones).
- Encargo «Visor v2» cerrado en la rama local `encargo-9-visor-v2` (sin push): pestañas ARIA, árbol de estructura, coloreo por atributo, caja de sección, mediciones múltiples, comparación C1 con color+símbolo+texto, vistas del usuario, línea de versiones y modo presentación: `docs/INFORME_ENCARGO6.md`; funciones registradas en `docs/visor/CONTRATO_FUNCIONAL.md` (máximo `VERIFICADA_AUTO`). Nueva línea base: 168 pytest, **409 Vitest**, 2 E2E de Django y **111 E2E de Playwright**.
- El visor original NO es recuperable; el actual es una reconstrucción por contrato (ADR 0023, `docs/visor/CONTRATO_FUNCIONAL.md`).
- Línea base de verificación al cerrar el encargo 3 (la skill `/verificar-cambios` la compara): lint verde; 163 pruebas Python (pytest sin e2e), **151 Vitest**, 2 E2E de Django y **46 E2E de Playwright**. (Encargo 2: 85 Vitest y 29 E2E.)
- Marcos y SHA canónico: ADR 0004 y 0005 (`jej.canonico/2`). QA: `jej.reglas/2` (`publicable = falla == 0 y no_evaluado == 0`).

## Propuesto (no decidido)
- ADR 0002 (pila del servidor: Django ASGI + htmx + ninja + django-tasks-db), **condicionado al spike S1b** (SQLite frente a PostgreSQL): `docs/INFORME_GATE_S0_S2.md`.

- ADR 0024 (tokens y marca del visor; Svelte 5 no se adopta hasta el spike S4).
- ADR 0025 (motores hidráulicos: `server/jej_hidraulica` en Python puro, resultados derivados del trazado, catálogos con procedencia, OpenFOAM como proceso separado). Hoja de ruta: H1 1D agua → H2 bombas/NPSH → H4 reología → H10 informe → H3 integración (tras S1b y revisión integral) → H5 pulpas → H6 transitorio → H7/H8 CFD → H9 optimización. Arquitectura y contratos de H1 aprobados por el usuario.

## Pendiente del usuario
- Validar la tolerancia FIXTURE `c1_tol_pos_mm` = 10 mm de la comparación C1 del visor v2 (`scripts/datos_fx/c1_tolerancia_fx.json`); la revisión de diseño del visor v2 por Opus sigue pendiente.
- C-15: EPSG, datum vertical y si los orígenes de L1–L4 son UTM de cuadrícula o plano topográfico local.
- `PARTIR_TRAMO` (cambia el contrato `changeset/1`) y política de roles más allá de «revisor ≠ autor».
- Aceptar o ajustar el ADR 0002 a la luz del S1b (recomendación: PostgreSQL con pool desde el piloto).
- Revisión de diseño y desempeño (UX, rendimiento del visor y de los motores) cuando el producto esté más maduro, con carácter técnico y riguroso; el usuario pidió no hacerla todavía.
- Motor hidráulico: licencias de betaSigmaSlurryFoam (sin archivo de licencia) y de MFiX; variante de OpenFOAM (openfoam.org o ESI); datos reales para calibrar (reometría, granulometría, curvas de bomba, presiones de planta).
- Parámetros reales de L2 con su fuente; insumos OpenPlant/DWG de L1–L4 (D2).
- (Resuelto 2026-12-10) El «plan v2» se versionó con datos ficticios en `knowledge/archivo/PLAN_V2_2026-12-09.md`; las cifras de proyecto reales no están en el repo.

## No implementado
Ver «Límites y pendiente» en `docs/INFORME_ENCARGO2.md`, «Límites» en `docs/INFORME_ENCARGO3.md` y «Límites conocidos» en `docs/INFORME_ENCARGO1.md`. Pendiente de UX (ESPEC v01 P0/P1): plantillas Django, formato es-CL, atajos con foco en el lienzo, selector de color del lienzo, revisión manual con lectores de pantalla.
