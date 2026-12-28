# Informe del encargo 35: cuentas, membresías, invitaciones y revisión de seguridad

Fecha: 2026-12-28. Rama `encargo-35-cuentas` (desde `56246ad`), sin push ni PR. Ejecutor: `claude-sonnet-5-6`. Ficha: E35 y E35-ext (aprobadas; no versionadas en el repositorio). Marcas: [H] verificado, NV no verificado.

## Qué cambió
| Parte | Resultado |
|---|---|
| Base (T0 a T4, T6 a T8) | Tipo de cuenta, servicios de cuentas y membresías, clave temporal, segundo factor TOTP, revocación, comandos `cuenta` y `membresia`, sin `clasificacion_max` |
| 35-ext (X0 a X5) | Invitaciones de un solo uso, sección «Personas», `/invitacion/` |
| T5 | Comandos `proyecto crear, cerrar, cargar-parametros` y `linea crear, importar, aprobar, publicar` |
| T9 | E2E de cambio de clave, segundo factor e ingreso con código (`cuenta.spec.ts`) y de invitaciones (`personas.spec.ts`), a 1280 y 360 px |

Migraciones nuevas: `accounts` 0003 a 0006. La 0005 elimina `clasificacion_max` (decisión U5): respalde antes de migrar; al revertir, los valores vuelven como `INTERNA`.

## Revisión de seguridad y correcciones
La revisión (subagente, estática) dio NO APTO. Cada corrección tiene prueba que fallaba antes y control negativo, salvo lo indicado.

| Hallazgo | Corrección |
|---|---|
| El código de invitación pasaba a `next` con sesión limitada | `/invitacion/` queda fuera de la restricción |
| El secreto TOTP pendiente sobrevivía a `restablecer` | Se borra al restablecer y al cambiar la clave; el activado se conserva |
| Contraseña actual sin límite de intentos | Usa el contador del ingreso, audita el bloqueo y responde 429 |
| Las invitaciones de una cuenta comprometida seguían vivas | Se anulan al restablecer, desactivar, revocar o degradar a quien invitó, y al cerrar el proyecto |
| `INGRESO_SUPERUSUARIO` de `prod` sin prueba | Prueba que carga `prod` (falla al borrar la línea) |
| Cuentas antiguas sin tipo | `cuenta clasificar <usuario> --tipo`; solo las que no tienen tipo |
| Reactivar revivía sesiones | Desactivar borra las sesiones guardadas |
| Mensajes que permitían enumerar | Un texto para «no disponible» al invitar y otro para «no se puede agregar» |
| La sesión no rotaba al activar el segundo factor | `cycle_key()` |
| Doble aceptación sin control negativo | Control `pg` con barrera y sin bloqueo (**NV**: no se ejecutó) |
| Sin pruebas CSRF | Caso parametrizado sobre las 10 rutas nuevas (la protección ya existía) |

## Condición para el encargo 36 (abierta)
El código de la invitación viaja en la query (`/invitacion/?t=…`). **No se puede publicar sin que el registro de accesos de nginx y uvicorn omita la query** (formato sin `$args` y `--no-access-log` o equivalente), con una prueba de que el código no aparece en los registros.

## Verificación local (Windows) [H]
`e35` no tiene `.pixi`: se usó el intérprete del árbol `e41` y no se ejecutó `pixi run`.

| Comando | Resultado |
|---|---|
| `pytest -m "not e2e"` | 2568 pasadas, 7 fallan, 25 omitidas, 2 deseleccionadas |
| `pytest -m e2e` | 2 pasadas, 7 omitidas |
| `ruff check`, `ruff format --check`, `lint_schemas`, `makemigrations --check` | verde |
| Vitest; `tsc --noEmit` | 813 pasadas; verde |
| E2E de gestión (Playwright, configuración temporal) | 289 pasadas |

Las 7 fallas son de `server/tests/docs/test_hook_reviewer.py`. En `e41` (`56246ad`, sin estos cambios) el mismo archivo da 7 fallas y 28 pasadas: son previas y no dependen de esta rama. No se tocó `.claude`.

## No verificado
- Pruebas `pg` (concurrencia), incluida la de doble aceptación.
- `e2e-visor` y `build-visor`: no se tocó el visor.
- Lector de pantalla y accesibilidad más allá de axe.
- Revisión de capturas por Opus y nueva revisión de las correcciones.

## Desviaciones de la ficha
- Agregado: `cuenta restablecer --quitar-segundo-factor` (teléfono perdido) y `cuenta clasificar`.
- `proyecto cargar-parametros` **no reemplaza** un conjunto VIGENTE: el estado solo admite BORRADOR o VIGENTE y la regla de reemplazo no está definida. Para Opus.
- `linea importar` acepta `exchange/1` o `route-model/1`; para `exchange/1` usa el código de la línea como `linea.id`. La QA la corre el worker.
- `linea crear` no escribe auditoría (la ficha pide usar `design.services`, que no tiene alta de líneas). Para Opus.
- El contador de fallos de la contraseña actual es el del ingreso: agotarlo también bloquea el ingreso de esa cuenta durante el plazo.
- Se ajustaron expectativas de pruebas existentes (matriz de rutas, resumen, barra lateral, navegación, API de registro, configuración) por rutas, enlaces y tipos nuevos.
- En `test.py` y `e2e.py` el segundo factor no es obligatorio; las pruebas que lo cubren lo activan.

## Límites
- El secreto TOTP se guarda sin cifrar y no hay códigos de recuperación.
- La espera de 300 s del código pendiente es FIXTURE, sin fuente.
- Desactivar recorre todas las sesiones vigentes (suficiente para el piloto).
- Invitar o agregar sigue revelando que un nombre de usuario no está libre o que la cuenta interna existe.
- El hook del reviewer (`reviewer-solo-lectura.ps1`, línea 25) evalúa `$(` dentro de comillas dobles, según la revisión; no verificado ni tocado.
- Coordenadas, unidades y precisión: sin efecto. `contracts/`, `reglas.py`, `geo-core` y la matriz de roles: sin cambios. Sin dependencias nuevas.

## Para Opus (diseño no definido en las fichas)
- Sin enlace de menú para activar el segundo factor de forma voluntaria.
- En 360 px las filas de «Personas» se apilan sin etiquetas.
- «Cambiar rol», «Agregar con cuenta» y las pantallas de cuenta no estaban en la maqueta.
- «Cerrar sesión» de las pantallas obligatorias ocupa todo el ancho.

Capturas: `web-viewer/capturas/gestion/e35/` (no versionadas).
