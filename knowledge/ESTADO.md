# Estado del proyecto (actualizado 2026-12-10, tras H1b)

## Confirmado [H]
- Encargo 1 (contratos, kernel, Django) cerrado: `docs/INFORME_ENCARGO1.md`. Encargo 2 (visor mínimo reconstruido) cerrado en la rama `encargo-2-visor-min`: `docs/INFORME_ENCARGO2.md`. Encargo 3 (tokens de diseño, tema claro/oscuro, marca, fuentes y a11y del visor) fusionado en `encargo-2-visor-min` mediante el PR #2: `docs/INFORME_ENCARGO3.md`, ADR 0024 (propuesto). `main` contiene los encargos 1 a 4 (PR #3 fusionado el 2026-12-10).
- Encargo 4 (higiene: CI con e2e/build-visor/e2e-visor, README, vitest 5.1.2 con 0 vulnerabilidades, h1 y landmarks, axe sin violaciones, tareas `cov-py`/`cov-ts`): `docs/INFORME_ENCARGO4.md`. El job `e2e-visor` de CI pasa (arreglo: depende de `npm-ci`) y ya no tiene `continue-on-error`.
- Spike S1b cerrado: `docs/INFORME_SPIKE_S1B.md`. PostgreSQL con pool cumple p95 ≤ 200 ms hasta 5 M filas; SQLite IMMEDIATE hasta 1 M. Defecto abierto: `publicar` con dos ChangeSets sobre la misma base da `IntegrityError` en vez de `BaseDesactualizada` en PostgreSQL (va al encargo de correcciones).
- Encargo «Visor v2» cerrado en la rama local `encargo-9-visor-v2` (sin push): pestañas ARIA, árbol de estructura, coloreo por atributo, caja de sección, mediciones múltiples, comparación C1 con color+símbolo+texto, vistas del usuario, línea de versiones y modo presentación: `docs/INFORME_ENCARGO6.md`; funciones registradas en `docs/visor/CONTRATO_FUNCIONAL.md` (máximo `VERIFICADA_AUTO`). Nueva línea base: 168 pytest, **409 Vitest**, 2 E2E de Django y **111 E2E de Playwright**.
- El visor original NO es recuperable; el actual es una reconstrucción por contrato (ADR 0023, `docs/visor/CONTRATO_FUNCIONAL.md`).
- Línea base de verificación al cerrar el encargo 3 (la skill `/verificar-cambios` la compara): lint verde; 163 pruebas Python (pytest sin e2e), **151 Vitest**, 2 E2E de Django y **46 E2E de Playwright**. (Encargo 2: 85 Vitest y 29 E2E.)
- Encargo H1 (motor hidráulico 1D de agua, rama local `encargo-8-hid-agua`, sin push ni PR): `server/jej_hidraulica` (Python puro) con línea individual y red ramificada o mallada (GGA, Darcy-Weisbach con Colebrook-White), 6 contratos nuevos (`hid-common`, `fluid`, `material`, `component-catalog`, `hydraulic-case`, `hydraulic-result`; 20 esquemas en total), CLI `python -m jej_hidraulica`, sufijos SI en `lint_schemas`: `docs/INFORME_ENCARGO5.md`. **H1 cerrado.** Validado solo contra los oráculos listados (fluids, Hagen-Poiseuille, Hardy Cross propio, EPANET opcional); sin calibración; C-15 abierta. El hallazgo de la discontinuidad de f en el límite laminar se atendió en H1b (siguiente punto).
- Encargo H1b (continuidad de la fricción en la banda de transición, misma rama local, sin push ni PR): `parametros.friccion_transicion` (`COLEBROOK_SIN_INTERPOLAR` | `HERMITE_CUBICA_RE`, con fuente; si falta, NO_EVALUADO), cúbica de Hermite en Re entre 64/Re y Colebrook, diagnóstico `NO_CONVERGIDO_CERCA_LIMITE_REGIMEN`, ADR 0026 (propuesto): `docs/INFORME_H1B.md`. Con Hermite convergen las 6 combinaciones medidas (3 semillas × 2 rangos de demanda, 1000 tubos, tolerancia 1e-10); el método antiguo sigue NO_CONVERGIDO con demanda baja. No se afirma convergencia general ni igualdad con EPANET; oráculo WNTR escrito y no ejecutado.
- Línea base de verificación tras H1b (la skill `/verificar-cambios` la compara): lint verde; **336 pruebas Python** (pytest sin e2e, +1 omitida: oráculo WNTR/EPANET opcional), **151 Vitest**, 2 E2E de Django; Playwright (46) no re-ejecutado. Antes de H1b: 290 / 151.
- Línea base de verificación tras H1 (la skill `/verificar-cambios` la compara): lint verde; **290 pruebas Python** (pytest sin e2e, +1 omitida: oráculo EPANET opcional), **151 Vitest**, 2 E2E de Django y 46 E2E de Playwright (no re-ejecutados; el encargo no toca el visor). Antes de H1: 163 / 151 / 2 / 46.
- Marcos y SHA canónico: ADR 0004 y 0005 (`jej.canonico/2`). QA: `jej.reglas/2` (`publicable = falla == 0 y no_evaluado == 0`).

## Propuesto (no decidido)
- ADR 0002 (pila del servidor: Django ASGI + htmx + ninja + django-tasks-db), **condicionado al spike S1b** (SQLite frente a PostgreSQL): `docs/INFORME_GATE_S0_S2.md`.

- ADR 0024 (tokens y marca del visor; Svelte 5 no se adopta hasta el spike S4).
- ADR 0025 (motores hidráulicos: `server/jej_hidraulica` en Python puro, resultados derivados del trazado, catálogos con procedencia, OpenFOAM como proceso separado). Hoja de ruta: H1 1D agua → H2 bombas/NPSH → H4 reología → H10 informe → H3 integración (tras S1b y revisión integral) → H5 pulpas → H6 transitorio → H7/H8 CFD → H9 optimización. Arquitectura y contratos de H1 aprobados por el usuario; H1 implementado (ver arriba), el ADR sigue en estado propuesto.

## Decisiones por delegación (2026-12-10: «seguir con lo recomendado»)
El usuario delegó estas decisiones en la recomendación del asistente; quedan registradas como adoptadas y reversibles:
- **Tolerancia FIXTURE de la comparación C1** (`c1_tol_pos_mm` del visor v2): se acepta mientras esté marcada FIXTURE con fuente «FIXTURE»; se reemplaza por un valor con fuente real cuando exista. No es un valor de ingeniería.
- **Licencias:** betaSigmaSlurryFoam NO se usa (sin licencia declarada) hasta tener permiso escrito del autor; MFiX se verifica (nombre y términos de la licencia) dentro del spike H7, antes de usarlo; ninguno se versiona en el repo.
- **Variante de OpenFOAM para el spike H7:** openfoam.org v14 en WSL2 (GPLv3, proceso separado). Se reevalúa la variante ESI solo si se consigue licencia para betaSigmaSlurryFoam (que apunta a ESI).
- **`PARTIR_TRAMO`:** se recomienda aprobarlo como operación de `changeset/1`, pero no se toca el contrato todavía: Opus redacta su ficha después de la revisión integral (ola A) y el usuario aprueba el cambio concreto.

## Pendiente del usuario
- Validar la tolerancia FIXTURE `c1_tol_pos_mm` = 10 mm de la comparación C1 del visor v2 (`scripts/datos_fx/c1_tolerancia_fx.json`); la revisión de diseño del visor v2 por Opus sigue pendiente (se hará sobre v3).
- C-15: EPSG, datum vertical y si los orígenes de L1–L4 son UTM de cuadrícula o plano topográfico local. **No se puede decidir por recomendación** (es un dato del levantamiento): hasta tenerlo, la georreferencia sigue «NO validada» en el visor y los resultados lo declaran en `que_no_demuestra`.
- `PARTIR_TRAMO`: aprobación del cambio concreto de contrato (ver «Decisiones por delegación»); política de roles más allá de «revisor ≠ autor».
- Aceptar o ajustar el ADR 0002 a la luz del S1b (recomendación: PostgreSQL con pool desde el piloto).
- Revisión de diseño y desempeño (UX, rendimiento del visor y de los motores) cuando el producto esté más maduro, con carácter técnico y riguroso; el usuario pidió no hacerla todavía.
- Motor hidráulico: datos reales para calibrar (reometría, granulometría, curvas de bomba, presiones de planta); permiso del autor de betaSigmaSlurryFoam si se quiere usar.
- Parámetros reales de L2 con su fuente; insumos OpenPlant/DWG de L1–L4 (D2). **No se inventan:** todo valor de ingeniería sigue siendo FIXTURE marcado hasta que el usuario entregue la fuente.
- (Resuelto 2026-12-10) El «plan v2» se versionó con datos ficticios en `knowledge/archivo/PLAN_V2_2026-12-09.md`; las cifras de proyecto reales no están en el repo.

## No implementado
Ver «Límites y pendiente» en `docs/INFORME_ENCARGO2.md`, «Límites» en `docs/INFORME_ENCARGO3.md` y «Límites conocidos» en `docs/INFORME_ENCARGO1.md`. Pendiente de UX (ESPEC v01 P0/P1): plantillas Django, formato es-CL, atajos con foco en el lienzo, selector de color del lienzo, revisión manual con lectores de pantalla.
