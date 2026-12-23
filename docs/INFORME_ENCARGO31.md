# Encargo 31: ingreso, Inicio y Resumen mínimo (2026-12-23)

Ficha: `docs/ux/FICHA_E31_INGRESO_INICIO.md` (T0 a T8, K1 a K5 = A). Ejecutor: `claude-sonnet-5-6`. Rama local `encargo-31-ingreso-inicio`, sin push, PR ni fusión.

**Estado: implementado, con pruebas en rojo pendientes de decisión (§4 y §5). No está en verde.**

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

## 2. Qué hay
- `/` e `/ingresar/`, `/salir/` (solo POST), `/inicio/` y `/proyectos/<codigo>/`, con un control de acceso común (`server/portal/acceso.py`).
- Sesión de 12 h; `JEJ_ENTORNO` obligatorio en producción; `admin/` solo con DEBUG o `JEJ_ADMIN_DJANGO=1`.
- Inicio: proyectos, levantamientos recientes, cadena de etapas y plano de control SVG.
- T0: se redactaron en las fichas dos menciones a árboles de trabajo locales; no se hallaron rutas locales, nombres de usuario ni de clientes.

## 3. Verificación (local, Windows 11; no es medida de CI)
| Comando | Resultado | Observación |
|---|---|---|
| `pixi run lint` | verde | `lint_schemas`: 0 hallazgos |
| `pixi run test-py` | **4 fallan**, 1824 pasan, 11 omitidas, 2 deseleccionadas | línea base de la rama antes de E31: 1715 pasadas |
| `pixi run test-ts` | 809 pasan (36 archivos) | igual que la línea base |
| `pixi run e2e` | 2 pasan, 7 omitidas | sobre a2e314a |
| `pixi run e2e-gestion` | **6 fallan**, 161 pasan | línea base: 132 pasadas |
| `pixi run e2e-visor` | 461 pasan | sobre a2e314a |
| `pixi run build-visor` | verde | sin fixtures modificados |
| `makemigrations --check --dry-run` | verde | sin migraciones |
| `git diff --stat origin/main -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py` | vacío | sin cambios en zonas protegidas |

`pixi run test` termina en rojo por las 4 de Python y no llega a Vitest; por eso se corrió aparte.

Efecto en coordenadas, unidades y precisión: ninguno en datos guardados. El plano solo convierte E/N (m) a píxeles; los residuos se muestran en mm con el formato existente.

## 4. Pruebas en rojo fuera de la §7 (no se tocaron; piden autorización)
| Prueba | Causa | Cambio propuesto |
|---|---|---|
| `test_navegacion_d::test_el_403_no_muestra_nombre_ni_codigo_del_proyecto` (2 casos) | Mandante 404 y anónimo 302 (ADR 0040) | esperar 404 y 302 |
| `test_barra_lateral::test_403_del_mandante_no_entrega_datos_de_la_barra` | igual | esperar 404 |
| `test_barra_lateral::test_ruta_inexistente_no_genera_enlace_ni_error` | ahora existen Inicio y Resumen | esperar solo esas dos claves |
| `sistema-d.spec.ts` T6 (4 casos) | Mandante 404 | esperar 404 y su texto. Lo que sigue a esa aserción no se ejecuta hoy |
| `barra-lateral.spec.ts` S3 1280 | ahora hay una sección (Resumen), así que aparece «Plegar» y la barra parte plegada a 1024 | reescribir el caso; confirmar que el plegado por defecto es lo deseado |

## 5. Decisiones de diseño pendientes (Opus)
1. **«Entorno de prueba» a 360 px** rompe la fila única de la cabecera: falla `sistema-d.spec.ts` V1 360. La ficha y la maqueta no definen la vista angosta. Opciones: ocultarlo en la cabecera bajo 40 rem, moverlo al menú de usuario, o cambiar el criterio V1.
2. La página de CSRF no tiene enlace de salida y «recargar» reenvía el mismo formulario (observación de la revisión). Propuesta: enlace a `/ingresar/`.
3. El bloqueo dice «Espere 1 minutos» en el último minuto (texto literal de la ficha).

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
- Las capturas (`web-viewer/capturas/gestion/e31`, no versionadas) no tienen revisión de Opus; el ejecutor solo miró tres.
- El bloqueo de intentos no se probó con solicitudes concurrentes por este encargo.
- No se afirma cumplimiento de WCAG, seguridad general ni «sin regresiones».
