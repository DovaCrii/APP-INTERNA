# Encargo 30: pantallas de Seguimiento (2026-12-23)

Ficha: `docs/ux/FICHA_E30_DELTA.md` (T0 a T12). Ejecutor: `claude-sonnet-5-6`. Rama local `encargo-30-seguimiento-ui`, desde `encargo-31-ingreso-inicio` con `api-404-no-miembro` fusionada (3b5a40f, sin conflictos). Sin push, PR ni fusión a `main`.

**Estado: implementado y en verde en local. Sin medida de CI. Falta la revisión de capturas por Opus.**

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

## 2. Qué hay
- Bajo `/proyectos/<codigo>/seguimiento/`: incidencias (lista, detalle, creación), bandeja, avance y actividad. Solo internos; el Mandante y el no miembro reciben 404.
- Las pantallas funcionan sin JavaScript. El único JavaScript nuevo evita el doble envío.
- `sembrar_seguimiento_fx`: 8 incidencias, cortes de avance al 11 y 18-12 y una versión de diseño 2 FIXTURE que cambia `spec_ref` de `FX-L1-S05` (la QA la aceptó).

## 3. Verificación (local, Windows 11; no es medida de CI)
| Comando | Resultado | Observación |
|---|---|---|
| `pixi run lint` | verde | sobre 7a551f4 |
| `pixi run test` | 2039 pytest pasan, 11 omitidas, 2 deseleccionadas; 809 Vitest | base de la rama: 1925 y 809 |
| `pixi run e2e` | 2 pasan, 7 omitidas | sobre 7a551f4 |
| `pixi run e2e-gestion` | 216 pasan | base de la rama: 173 |
| `pixi run e2e-visor` | 461 pasan | sobre 6ea7726 (las correcciones no tocan el visor) |
| `pixi run build-visor` | verde | árbol sin fixtures cambiados |
| `makemigrations --check --dry-run` | sin cambios | |
| `git diff --stat origin/main -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py web-viewer/src/ui/tokens.css` | vacío | |

Capturas (no versionadas): `web-viewer/capturas/gestion/e30/`, ambos temas y colores forzados, a 360 y 1280 px.

Efecto en coordenadas, unidades y precisión: ninguno. Las pantallas no muestran E/N/EL; el aviso por versión usa la tolerancia `c1_tol_pos_mm` del proyecto y el C1 existente.

## 4. Desviaciones
- El control negativo de T1 de la ficha no se cumplió: al quitar el filtro del Mandante la batería seguía verde (la API tiene una segunda barrera). Se agregó `test_seg_consultas.py`, que sí falla sin el filtro.
- En varias tareas intermedias se corrió `lint-py` y pytest en vez de `pixi run lint` y `pixi run test` completos; la verificación final sí los corrió completos.
- Riel plegado: se ajustó el relleno porque «Seguimiento» se cortaba a 72 px.
- La lista no tiene columna «Tipo», para seguir las columnas de la maqueta.
- Textos y decisiones de presentación que la ficha no define, agregados en las correcciones: «Cambio no evaluado», «(ya no opera)» en Reasignar, «Texto que no se guardó» (campo de solo lectura tras un 409) y la nota de reasignación redactada con nombres y fechas.

## 5. Abierto (para Opus o el usuario)
- Comparación de cortes: el total «pp desde» puede restar conjuntos de tareas distintos si una está sin evaluar en uno de los cortes, y sus tramos no aparecen en el esquema como «no comparable».
- `sembrar_seguimiento_fx` no tiene guarda de entorno (`sembrar_topo_fx` tampoco; `sembrar_acceso_fx` sí).
- A 1280 px, con el panel lateral, las tablas de incidencias y de tareas cortan columnas y se desplazan dentro de su región; a 360 px también.
- Sombra de los paneles nuevos: sin decidir.
- La API (anterior a este encargo) no filtra el byte NUL en texto; las pantallas sí. No se probó sobre PostgreSQL (NV).

## 6. Límites
No demuestra avance verificado en terreno, cumplimiento de WCAG, desempeño en proyectos grandes ni ausencia de regresiones.
