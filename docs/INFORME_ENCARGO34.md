# Informe del encargo 34: robustez y verdad documental

Fecha: 2026-12-24. Rama `encargo-34-robustez`, sin push ni PR. Ejecutor: `claude-sonnet-5-6`. Ficha: `docs/ux/FICHA_E34_ROBUSTEZ.md`. Marcas: [H] verificado, NV no verificado.

## Qué cambió
| Tarea | Commit | Resultado |
|---|---|---|
| T1 incidencias | `ecbbe7e` | Números no finitos rechazados, contrato validado dentro de la transacción y compartir exige vista previa en API y pantalla |
| T2 entradas hostiles | `601fad6` | NUL da 422; identificadores enormes y nombres de usuario largos ya no dan 500 |
| T3 cronograma | `97a785b` | Largos validados por fila; versión calculada con el proyecto bloqueado |
| T4 carreras | `42cbcb9` | Bloqueo de línea al verificar y anular, reintentos acotados en el bloqueo de ingreso y nombre temporal único |
| T5 siembras | `acaab29` | Solo corren con `SIEMBRA_FX` |
| T6 producción | `9586eae` | Exige `JEJ_STATIC_ROOT` y `JEJ_ALMACEN_DIR`, registra los 500 y `asgi.py` exige ajustes explícitos |
| T7 documentos | `c753a35` | Estado, continuidad e índice |
| Nombre de la app (pedido aparte, aprobado por el usuario) | `31696a5` | «Plataforma J.E.J.» pasa a «Levantamiento Digital»; subtítulo del ingreso «J.E.J. Ingeniería» |

## Reproducción de los hallazgos [H]
- Reproducidos con una prueba antes de corregir: T1, T2, T3, T5, T6 y, de T4, la fila de intento de ingreso borrada y el reemplazo del archivo temporal.
- **No reproducidos**: verificar o anular avance en paralelo (hallazgo 12) y la primera carrera del hallazgo 13. Solo ocurren en PostgreSQL. La corrección sigue la ficha y sus pruebas `pg` quedan NV.

## Verificación local (Windows) [H]
| Comando | Resultado |
|---|---|
| `ruff check` y `ruff format --check`; `lint_schemas` | verde |
| `pytest server/tests -m "not e2e"` (con el cambio de nombre) | 2294 pasadas, 23 omitidas, 2 deseleccionadas |
| `test_entradas_hostiles.py` y `server/tests/docs` (tras endurecer las aserciones) | 108 pasadas |
| `pixi run e2e` | 2 pasadas, 7 omitidas |

Línea base previa al encargo: 2200 pasadas, 15 omitidas.

## No verificado
- **Vitest, lint de TypeScript y `e2e-gestion`: NV.** Requieren `npm ci` sin caché suficiente (ver incidente). El encargo no toca archivos de `web-viewer/`.
- Todas las pruebas `pg`, incluidas las nuevas: NV.
- Cabecera y pantalla de ingreso tras el cambio de nombre: sin captura.

## Incidente durante la verificación
`pixi run lint` y `pixi run test` ejecutan `npm ci`, que borra `node_modules` antes de instalar. Corrieron en modo sin red y fallaron (`ENOTCACHED`). El `node_modules` del worktree parecía ser un enlace al del repositorio principal, así que es probable que ese haya quedado vacío o incompleto. No se verificó (acceso denegado por permisos) ni se intentó reparar. Para recuperarlo: `npm ci` con red en `web-viewer/` del repositorio principal, con autorización del usuario.

## Desviaciones de la ficha
- T1: el control de compartir quedó en `servicios.compartir`, no dentro de `transicionar`, porque moverlo ahí rompía una prueba existente. Como va antes de la comprobación de versión, una versión vieja sobre una incidencia no compartible responde 422 y no 409.
- Texto visible nuevo: «No se pudo crear la incidencia con esos datos.» y «El texto tiene un carácter no permitido.».
- T2: el rechazo de NUL vive en un módulo nuevo, `server/core/entradas.py`; la auditoría de un nombre de usuario largo usa `IntentoLogin:<id>`.
- T6: se agregaron las dos variables al entorno de `test_seguridad_config.py`.

## Límites y pendientes
- Un nombre de usuario con un sustituto Unicode suelto sigue dando 500 en el ingreso (fuera de la ficha).
- `_deploy` en `test_seguridad_config.py` no lo llama ninguna prueba (preexistente).
- Siguen con el nombre antiguo, sin tocar: `CLAUDE.md`, `.claude/agents/planner.md`, `README.md` y los documentos históricos. El visor ya decía «Levantamiento Digital · LAB» (título «Visor J.E.J. ...»). Los títulos de las API dicen «APP-INTERNA» y «Equipo J.E.J.» nombra a las personas, no a la app.
- Coordenadas, unidades y precisión: sin efecto. Sin migraciones.
