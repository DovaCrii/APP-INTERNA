# Encargo 32: declarar avance en pantalla (2026-12-24)

Ficha: `docs/ux/FICHA_E32_DECLARAR_AVANCE.md` (T0 a T8), aprobada por el usuario el 2026-12-24 (D1 = A, D2 = A, D3 = A). Ejecutor: `claude-sonnet-5-6`. Rama local `encargo-32-declarar-avance`, desde `encargo-30-seguimiento-ui`. Sin push, PR ni fusión.

**Estado: implementado y en verde en local. Sin medida de CI. Falta la revisión de diseño de las capturas por Opus.**

## 1. Commits
| Tarea | Commit |
|---|---|
| T0 ficha | ed5249a |
| T1 declarar varios tramos y «sin cambio» | 04baa2d |
| T2 página | 1fca217 |
| T3 entradas | d69cacc |
| T4 recorrido y capturas | f8f8330 |
| T5 anular (D1) | c8e7b96 |
| T6 por verificar (D2) | 583b68a |
| T7 API 409 (D3) | c494ff0 |
| Pruebas reforzadas según la revisión rutinaria | el anterior a T8 |
| T8 cierre | este |

## 2. Qué hay
- `/proyectos/<codigo>/seguimiento/avance/declarar/`: varios tramos con fecha común, todo o nada. La usan Coordinador, Dirección, Especialista, Modelador y Topógrafo. Sin JavaScript.
- Entradas desde el encabezado de Avance y desde el panel del tramo.
- En el panel del tramo: «Declaraciones vigentes», con anulación (Coordinador o Dirección, con motivo).
- En Avance: «Declaraciones por verificar».
- La declaración que no cambia nada se rechaza en la pantalla y en la API (409). Antes la API respondía 201.
- `declarar_tramos` bloquea la línea, igual que `emitir_corte`.

## 3. Verificación (local, Windows 11; no es medida de CI)
| Comando | Resultado | Observación |
|---|---|---|
| `pixi run --frozen lint` | verde | |
| `pixi run --frozen test` | 2125 pytest pasan, 13 omitidas, 2 deseleccionadas; 809 Vitest | base de la rama: 2064 / 11 y 809 |
| `pixi run --frozen e2e` | 2 pasan, 7 omitidas | |
| `pixi run --frozen e2e-gestion` | 239 pasan (8,1 min) | una corrida anterior dio 238 y 1 fallo por tiempo (60 s) en «panel del tramo: anular», con la suite en 13,1 min; a solas tardó 7,1 s |
| `pixi run --frozen e2e-visor` | no ejecutado | los cambios no tocan el visor |
| `makemigrations --check --dry-run` | sin cambios | |
| `git diff --stat bb34848 -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py web-viewer/src/ui/tokens.css` | vacío | |

Control negativo de T1: al quitar el filtro de anuladas fallan 2 pruebas; se restauró.

El entorno pixi del árbol y `node_modules` se instalaron desde la caché local, con la red bloqueada.

Capturas (no versionadas): `web-viewer/capturas/gestion/e32/`, a 360 y 1280 px en ambos temas, y colores forzados emulados.

Efecto en coordenadas, unidades y precisión: ninguno.

## 4. Desviaciones y decisiones tomadas al implementar (para Opus)
- La ficha no define la pantalla de quien no puede anular: se muestra «Anular declaración» deshabilitado con «Solo un Coordinador o Dirección puede anular.», como en verificar y emitir.
- Textos que la ficha no fija: «Declarado completado el … por …» y «Declarado no completado el … por …»; el botón deshabilitado «Declarar avance de este tramo»; el encabezado «Última declaración»; el formato «tramo · fecha · persona» de la lista por verificar.
- `declarar_tramos` repite las validaciones de `declarar_avance` antes de «sin cambio», para que un dato inválido siga siendo 422 y no 409.
- Si el servicio rechaza un dato que la pantalla ya validó (corte o versión nuevos entre medio), se vuelve a validar para mostrar el texto de la ficha.
- Glosario: «Completado» figura en «No usar» del estado de un derivado; se dejó una nota en la sección nueva.

## 5. Observaciones de la revisión rutinaria que quedan abiertas
- Un 422 por línea sin versión vigente, o por versión sin tramos, no conserva lo enviado, porque el formulario no se dibuja. La ficha 4.5 pide conservarlo.
- La página de declarar no muestra la marca FIXTURE (la ficha no la define).

## 6. No demostrado (NV)
- Concurrencia en PostgreSQL: las dos pruebas nuevas (con y sin bloqueo) se omiten en Windows y no han corrido.
- Rendimiento con líneas de cientos de tramos.
- Cumplimiento de WCAG, lector de pantalla y contraste alto real de Windows.
- Avance comprobado en terreno: declarar no equivale a verificar.
