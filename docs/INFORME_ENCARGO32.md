# Encargo 32: declarar avance en pantalla (2026-12-24)

Ficha: `docs/ux/FICHA_E32_DECLARAR_AVANCE.md` (T0 a T8), aprobada por el usuario el 2026-12-24 (D1 = A, D2 = A, D3 = A). Ejecutor: `claude-sonnet-5-6`. Rama local `encargo-32-declarar-avance`, desde `encargo-30-seguimiento-ui`. Sin push, PR ni fusión.

**Estado: implementado y en verde en local. Sin medida de CI. Opus revisó el diseño (APTO con observaciones) y las correcciones están aplicadas; falta que mire las capturas nuevas.**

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
| Pruebas reforzadas según la revisión rutinaria | 699305c |
| T8 cierre | 64afe39 |
| Correcciones de diseño de Opus (C1 a C3, M1 a M4) | c35aec2 |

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
| `pixi run --frozen test` | 2135 pytest pasan, 13 omitidas, 2 deseleccionadas; 809 Vitest | base de la rama: 2064 / 11 y 809 |
| `pixi run --frozen e2e` | 2 pasan, 7 omitidas | |
| `pixi run --frozen e2e-gestion` | 242 pasan (7,8 min) | 241 del repo y 1 temporal para una captura. Antes del cambio de diseño, una corrida dio 238 y 1 fallo por tiempo (60 s) en «panel del tramo: anular», con la suite en 13,1 min; a solas tardó 7,1 s |
| `pixi run --frozen e2e-visor` | no ejecutado | los cambios no tocan el visor |
| `makemigrations --check --dry-run` | sin cambios | |
| `git diff --stat bb34848 -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py web-viewer/src/ui/tokens.css` | vacío | |

Control negativo de T1: al quitar el filtro de anuladas fallan 2 pruebas; se restauró.

El entorno pixi del árbol y `node_modules` se instalaron desde la caché local, con la red bloqueada.

Capturas (no versionadas): `web-viewer/capturas/gestion/e32/`, a 360 y 1280 px en ambos temas, y colores forzados emulados. La del 422 sin versión vigente se tomó con una prueba temporal (no versionada) que muestra la respuesta real de Django: la siembra del E2E no permite llegar a ese estado.

Efecto en coordenadas, unidades y precisión: ninguno.

## 4. Desviaciones y decisiones tomadas al implementar
Revisadas por Opus el 2026-12-24:
- «Anular declaración» deshabilitado con «Solo un Coordinador o Dirección puede anular.»: aceptada.
- Textos que la ficha no fijaba: aceptados sin cambios; sus términos están en el glosario.
- `declarar_tramos` valida antes de «sin cambio» y la pantalla revalida tras un rechazo del servicio: aceptadas.
- Nota del glosario sobre «Completado»: aceptada.

Correcciones aplicadas:
- C1: sin formulario (línea sin versión o versión sin tramos), el 422 muestra lo enviado en lectura.
- C2: marca FIXTURE según el cronograma vigente del proyecto.
- C3: el error de «qué declara», fecha y motivo queda junto a su campo.
- M1 a M4: migas, «Declarado hasta hoy» en la lista por verificar, error de anular asociado al motivo y glosario.

Revisión de capturas por Opus (2026-12-24): APTO. Acepta dos diferencias de C1: el motivo se muestra como texto en la lista y se agrega «No quedó registrado. Cópielo si lo necesita.».

## 5. Observaciones abiertas
- Las dos de la revisión rutinaria (422 sin formulario y marca FIXTURE) quedaron resueltas con C1 y C2.
- Sin observaciones de código abiertas; falta que Opus mire las capturas nuevas.

## 6. No demostrado (NV)
- Concurrencia en PostgreSQL: las dos pruebas nuevas (con y sin bloqueo) se omiten en Windows y no han corrido.
- Rendimiento con líneas de cientos de tramos.
- Cumplimiento de WCAG, lector de pantalla y contraste alto real de Windows.
- Avance comprobado en terreno: declarar no equivale a verificar.
