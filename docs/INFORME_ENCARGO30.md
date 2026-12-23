# Encargo 30: pantallas de Seguimiento (2026-12-23)

Ficha: `docs/ux/FICHA_E30_DELTA.md` (T0 a T12). Ejecutor: `claude-sonnet-5-6`. Rama local `encargo-30-seguimiento-ui`, desde `encargo-31-ingreso-inicio` con `api-404-no-miembro` fusionada (3b5a40f, sin conflictos). Sin push, PR ni fusión a `main`.

**Estado: implementado, con las correcciones de diseño de Opus, y en verde en local. Sin medida de CI. Opus las revisó: apto con observaciones, corregidas en R1 a R9 (no piden otra ronda de Opus).**

## 1. Commits
| Tarea | Commit |
|---|---|
| T0 fichas y maqueta | 01b3ef8 |
| T1 consultas compartidas | 209d9f6 |
| T2 textos y siembra FIXTURE | c670c59 |
| T3 sección, lista y panel del Resumen | d3e3846 |
| T4 detalle, acciones y comentarios | 86887a4 |
| T5 nueva incidencia | 22433ee |
| T6 bandeja | d5bbb76 |
| T7 historia y comparación | 64ad842 |
| T8 avance | 24375f9 |
| T9 verificar y emitir corte de avance | b4679ac |
| T10 actividad | a132ecd |
| T11 aviso por versión nueva | 41326c4 |
| T12 recorrido y colores forzados | 6ea7726 |
| T12 correcciones de la revisión | 7a551f4 |
| Diseño B1 a B4 | 0eccf2e, 3cfbe17, 9740dd8, c93a0f3 |
| Diseño M1 a M5 | 9087d03, f969419, 314f5d8, 4b9e432, ad960a2 |
| Diseño M6 a M9 | bea2ebf, e7a96fa, 8995429, aa2ab46 |
| Diseño M10 a M13 | a0159e1, fd7c241, 222d8f9, 6722e1f |
| Textos §3.3 | dde979a |
| Tablas a 360 y capturas de estados | 39efe46 |
| Observaciones de la segunda revisión | 96ec983 |
| R1 a R9 (segunda revisión de Opus) y pruebas | 581447e, 922d0fb |

## 2. Qué hay
- Bajo `/proyectos/<codigo>/seguimiento/`: incidencias (lista, detalle, creación), bandeja, avance y actividad. Solo internos; el Mandante y el no miembro reciben 404.
- Las pantallas funcionan sin JavaScript. El único JavaScript nuevo evita el doble envío.
- `sembrar_seguimiento_fx`: 8 incidencias, cortes de avance al 11 y 18-12 y una versión de diseño 2 FIXTURE que cambia `spec_ref` de `FX-L1-S05` (la QA la aceptó).

## 3. Verificación (local, Windows 11, sobre 922d0fb; no es medida de CI)
| Comando | Resultado | Observación |
|---|---|---|
| `pixi run lint` | verde | |
| `pixi run test` | 2064 pytest pasan, 11 omitidas, 2 deseleccionadas; 809 Vitest | base de la rama: 1925 y 809 |
| `pixi run e2e` | 2 pasan, 7 omitidas | sobre 96ec983 |
| `pixi run e2e-gestion` | 230 pasan, sobre 581447e | base de la rama: 173; incluye las capturas de Topografía con la marca de sección nueva |
| `pixi run e2e-visor` | 461 pasan | sobre 6ea7726; las correcciones no tocan el visor |
| `pixi run build-visor` | verde | sobre 6ea7726 |
| `makemigrations --check --dry-run` | sin cambios | |
| `git diff --stat origin/main -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py web-viewer/src/ui/tokens.css` | vacío | |

Capturas (no versionadas): `web-viewer/capturas/gestion/e30/`, ambos temas, a 360 y 1280 px, más dos de colores forzados emulados. Las de «Emitir» habilitado (`*-emitir.png`) y lectura no comparable (`*-no-comparable.png`) se generaron con HTML de Django con la fecha y la lectura simuladas en una prueba temporal, porque la siembra y la fecha real no permiten alcanzar esos estados; no son parte de la batería.

Efecto en coordenadas, unidades y precisión: ninguno. Las pantallas no muestran E/N/EL.

## 4. Correcciones de diseño de Opus
- B1 a B4, M1 a M13 y los textos de §3.3 aplicados. Sin sombra en los paneles (§3.4): sin cambios.
- En la bandeja, el aviso de elemento cambiado conserva el texto completo con la versión; la lista lleva la marca corta. «Cambio no evaluado» usa la marca sin-dato en ambas.
- El identificador de elemento y el tipo van bajo el título; la columna «Elemento» se eliminó.

## 5. Desviaciones
- El control negativo de T1 de la ficha no se cumplió: al quitar el filtro del Mandante la batería seguía verde (la API tiene una segunda barrera). Se agregó `test_seg_consultas.py`, que sí falla sin el filtro.
- En varias tareas intermedias se corrió `lint-py` y pytest en vez de `pixi run lint` y `pixi run test` completos; las verificaciones finales sí. Entre las correcciones de diseño se corrió por commit la parte de pytest de seguimiento, hojas de estilo, glosario y rutas.
- Riel plegado: se ajustó el relleno porque «Seguimiento» se cortaba a 72 px.
- Se cambiaron pruebas propias del encargo que esperaban el texto o el marcado anterior (nota «desde el», «(ya no opera)», nota de reasignación).
- Bajo 40rem se redujo además el relleno de las celdas y se permitió partir los encabezados de las tablas de tareas y de la curva, que sobraban entre 2 y 37 px.

## 6. Abierto
- Para otra ficha: guarda de entorno en `sembrar_seguimiento_fx` y `sembrar_topo_fx`; byte NUL en la API con prueba en PostgreSQL; prueba con contraste alto real de Windows (NV: solo emulado).
- En el detalle de la incidencia el término «Vence» va seguido de «Vence hoy» o «Vencida hace…»: R2 solo pedía las tablas; el rótulo del detalle es decisión de diseño.
- La tabla de la curva desplegada a 360 px no tiene captura (NV).
- Entre 640 y 1167 px las tablas pueden desplazarse dentro de su región (aceptado en la corrección).
- Publicar (push, PR, fusión) requiere decisión del usuario.

## 7. Límites
No demuestra avance verificado en terreno, cumplimiento de WCAG, desempeño en proyectos grandes ni ausencia de regresiones. La tercera revisión rutinaria (`reviewer`, sobre 581447e) dio «apto con observaciones»: las pruebas que faltaban se agregaron en 922d0fb y el rótulo del detalle queda en el §6.
