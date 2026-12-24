# Encargo 31: ingreso, Inicio y Resumen mínimo (2026-12-23)

Ficha: `docs/ux/FICHA_E31_INGRESO_INICIO.md` (T0 a T8, K1 a K5 = A). Ejecutor: `claude-sonnet-5-6`. Rama local `encargo-31-ingreso-inicio`, sin push, PR ni fusión.

**Estado: implementado y en verde en local, con las correcciones de la revisión de Opus. Sin medida de CI.**

## 1. Commits
| Tarea | Commit |
|---|---|
| T0 fichas y ADR 0040 | d01c774 |
| T1 sesión, entorno, compuerta de admin | 40551c8 |
| T2 rutas y acceso común | 624830c |
| T3 ingreso y salida | 014bf15 |
| T4 apariencia y escena | 87e030d |
| T5 Inicio, tablas | cb55c91 |
| T6 cadena y plano | 677c560 |
| T7 Resumen | f94e92b |
| T8 cuentas FIXTURE, E2E y correcciones | a2e314a |
| Observaciones de la revisión | 4705256 |
| Informe inicial | b767b2f |
| C1 pruebas de acceso | 165e103 |
| C2 E2E del 404 y captura del 403 | 745d40f |
| C3 «Cerrar menú» y S3 | 3722dbf |
| C4 página actual en Resumen | 690d5ef |
| C5 paneles | d186edc |
| C6 «Entorno de prueba» angosto | 9b3302d |
| C7 salidas, CSRF y singular | d8ebd58 (incompleto) y 1839449 |

## 2. Qué hay
- `/` e `/ingresar/`, `/salir/` (solo POST), `/inicio/` y `/proyectos/<codigo>/`, con un control de acceso común (`server/portal/acceso.py`).
- Sesión de 12 h; `JEJ_ENTORNO` obligatorio en producción; `admin/` solo con DEBUG o `JEJ_ADMIN_DJANGO=1`.
- Inicio: proyectos, levantamientos recientes, cadena de etapas y plano de control SVG.
- T0: se redactaron en las fichas dos menciones a árboles de trabajo locales; no se hallaron rutas locales, nombres de usuario ni de clientes.

## 3. Verificación (local, Windows 11, sobre 1839449; no es medida de CI)
| Comando | Resultado | Observación |
|---|---|---|
| `pixi run lint` | verde | `lint_schemas`: 0 hallazgos |
| `pixi run test` | 1832 pytest pasan, 11 omitidas, 2 deseleccionadas; 809 Vitest | antes de E31: 1715 y 809 |
| `pixi run e2e` | verde | |
| `pixi run e2e-gestion` | 173 pasan | antes de E31: 132 |
| `pixi run e2e-visor` | 461 pasan | |
| `pixi run build-visor` | verde | árbol sin cambios después |
| `makemigrations --check --dry-run` | verde | sin migraciones |
| `git diff --stat origin/main -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py` | vacío | |

Efecto en coordenadas, unidades y precisión: ninguno en datos guardados. El plano solo convierte E/N (m) a píxeles; los residuos se muestran en mm con el formato existente.

## 4. Pruebas existentes cambiadas fuera de la §7 original
Aprobación del usuario comunicada al ejecutor por la sesión coordinadora; anotada en la ficha.

| Prueba | Cambio |
|---|---|
| `test_navegacion_d` | se separa: Mandante 404 y anónimo 302 sin datos del proyecto |
| `test_barra_lateral` | 404 del Mandante; con la URLconf real, Inicio y Resumen por rol y solo Inicio sin membresía |
| `test_rutas_protegidas` (403 interno) | agrega: sin barra ni migas |
| `sistema-d.spec.ts` T6 | 404 del Mandante, foto `404-mandante` |
| `barra-lateral.spec.ts` S3 | reescrita a 1024 px: Inicio sin plegar; levantamiento parte plegado |

## 5. Decisiones de la revisión de Opus, aplicadas
- Hasta 40rem, «Entorno de prueba» va en el menú de usuario; V1 queda sin cambios.
- CSRF: «Vuelva a abrir la página» y enlace «Ir a Ingresar»; «Ir a Inicio» en el 403.
- Bloqueo: «1 minuto» en singular, nunca 0.
- La barra parte plegada de 960 a 1279 px cuando hay secciones.
- **Desviación en C5:** los paneles llevan superficie y borde, **sin** `box-shadow: var(--elev-panel)`, porque `test_la_sombra_de_panel_solo_en_los_cuatro_paneles` (E28) limita la sombra a cuatro selectores. Falta que Opus decida si amplía esa lista.
- Observaciones de §5 de la revisión (corte 3): no se tocaron.

## 6. Interpretaciones que conviene revisar
- Georreferencia en tablas y cadena: etiqueta breve más «, NO validada», salvo `EPSG_VALIDADO`.
- Derivados: primero fallidos, luego «En curso», «Pendiente» y «Terminado»; detalle «n de m terminados».
- Plano: cuadrícula con paso 1-2-5 de al menos 35 px y rótulo línea por medio; flecha en la dirección real del residuo y largo fijo; sin puntos no hay panel.
- Resumen: título «código · nombre», «Estado» y «Su rol»; el bloque de levantamientos y el de secciones se omiten si están vacíos.
- Glosario: se quitó «Inicio» de «No usar» de «Resumen» y se agregaron los términos nuevos.

## 7. Desviaciones de la ficha
- La rama sale de la cabeza de E28 (PR 38, abierto), no de `main`.
- `topografia/urls.py` no necesitó cambios. T2 dejó una vista provisional de ingreso, reemplazada en T3, y quedó con las pruebas de E28 en rojo.
- Archivos fuera de las listas: `core/_estado_linea.html`, `portal/_levantamientos.html`, `core/templates/base.html` (precarga de fuentes, para cumplir CLS 0).
- Correcciones dentro de T8: «Mostrar» visible sin JavaScript; rótulo de la escena fuera de un landmark; regiones con nombre repetido; contraste de migas; filas táctiles de 36 px (la regla de 44 px quedaba anulada por orden de cascada, defecto previo que se hizo visible); CLS por intercambio de fuente.
- Una corrida de `e2e-gestion` se postergó porque otra sesión tenía ocupado el puerto 8791; no se cerró ese proceso.

## 8. No probado y límites
- CI (no hubo push), PostgreSQL, ajustes de producción, p340.
- Lector de pantalla, Firefox, Edge y WebKit; `forced-colors` y zoom al 200 % en las pantallas nuevas (solo se midió desborde a 360, 640, 1024 y 1280 px).
- El 403 no tiene ruta real: se capturó con una respuesta de prueba.
- Las capturas (`web-viewer/capturas/gestion/e31`, no versionadas; las de `404-mandante` en `capturas/gestion/e28`) esperan la segunda mirada de Opus; el ejecutor miró algunas.
- El bloqueo de intentos no se probó con solicitudes concurrentes por este encargo.
- No se afirma cumplimiento de WCAG, seguridad general ni «sin regresiones».
