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
| `pytest -m "not e2e"` | 2581 pasadas, 7 fallan, 25 omitidas, 2 deseleccionadas |
| `pytest -m e2e` | 2 pasadas, 7 omitidas |
| `ruff check`, `ruff format --check`, `lint_schemas`, `makemigrations --check` | verde |
| Vitest; `tsc --noEmit` | 813 pasadas; verde |
| E2E de gestión (Playwright, configuración temporal) | 294 pasadas |

Las 7 fallas son de `server/tests/docs/test_hook_reviewer.py`. En `e41` (`56246ad`, sin estos cambios) el mismo archivo da 7 fallas y 28 pasadas: son previas y no dependen de esta rama. No se tocó `.claude`.

## No verificado
- Pruebas `pg` (concurrencia), incluida la de doble aceptación.
- `e2e-visor` y `build-visor`: no se tocó el visor.
- Lector de pantalla y accesibilidad más allá de axe.
- Visto bueno de Opus sobre las capturas nuevas y nueva revisión de las correcciones de seguridad.

## Desviaciones de la ficha
- Agregado: `cuenta restablecer --quitar-segundo-factor` (teléfono perdido) y `cuenta clasificar`.
- `proyecto cargar-parametros` **no reemplaza** un conjunto VIGENTE: el estado solo admite BORRADOR o VIGENTE y la regla de reemplazo no está definida. Para Opus.
- `linea importar` acepta `exchange/1` o `route-model/1`; para `exchange/1` usa el código de la línea como `linea.id`. La QA la corre el worker.
- `linea crear` usa `design.services.crear_linea` (nuevo, sin cambios de modelo) y audita `LINEA_CREADA`.
- Se ajustaron expectativas de pruebas existentes (matriz de rutas, resumen, barra lateral, navegación, API de registro, configuración) por rutas, enlaces y tipos nuevos.
- En `test.py` y `e2e.py` el segundo factor no es obligatorio; las pruebas que lo cubren lo activan.

## Límites
- El secreto TOTP se guarda sin cifrar y no hay códigos de recuperación.
- La espera de 300 s del código pendiente es FIXTURE, sin fuente.
- Desactivar recorre todas las sesiones vigentes (suficiente para el piloto).
- Invitar o agregar sigue revelando que un nombre de usuario no está libre o que la cuenta interna existe.
- El hook del reviewer (`reviewer-solo-lectura.ps1`, línea 25) evalúa `$(` dentro de comillas dobles, según la revisión; no verificado ni tocado.
- Coordenadas, unidades y precisión: sin efecto. `contracts/`, `reglas.py`, `geo-core` y la matriz de roles: sin cambios. Sin dependencias nuevas.

## Revisión de diseño de Opus (aplicada: secciones A, B y C)
| Punto | Aplicado |
|---|---|
| A1 | La contraseña actual tiene contador propio (`CAMBIO:<pk>`, auditado como `CLAVE_ACTUAL_BLOQUEADA`); no comparte con el ingreso. Cambiaron dos pruebas de `test_revision_seguridad.py` porque cambió la regla |
| A2, A3 | «Personas» a 360 px con etiquetas por celda; estados «Activa», «Falta segundo factor» y «Desactivada» sin la palabra del nivel (solo ahí) |
| A4 a A6 | Marca en ingreso, código e invitación; caja de formulario; «Cerrar sesión» al ancho del texto; 44 px en pantalla angosta o táctil |
| A7, A8 | Menú con «Segundo factor», oculto en sesión limitada; aviso visible al copiar y selección del texto si falla |
| B9 a B13 | Cambiar rol, Agregar con cuenta, segundo factor en tres pasos (obligado o voluntario), confirmaciones y textos |
| C | `cuentas-diseno.spec.ts` (44 px, filas, menú, portapapeles y capturas a 1280 y 360 px en claro y oscuro) |

Además: la prueba `pg` de doble aceptación pone la barrera después de comprobar que el usuario está libre (**NV**: no se ejecutó).

Notas:
- El parámetro `solo_texto` vive en `core/estados.py`; la plantilla del estado no cambió.
- El aviso de incidencias en «Quitar acceso» conserva la palabra «Advertencia».
- Los 44 px se midieron en botones y enlaces con forma de botón del contenido, no en la cabecera ni en enlaces de texto.
- Al añadir el segundo enlace, el menú de usuario falló la regla de tamaño de objetivo de axe; se corrigió con el alto mínimo por enlace.

### Correcciones del visto bueno de Opus
- Los roles se ofrecen como Topógrafo, Coordinador, Dirección, Especialista, Modelador y Revisor; «Invitar» y «Agregar con cuenta» parten en Topógrafo.
- «Segundo factor activo. La clave no se vuelve a mostrar.» aparece una sola vez, en la caja, con `role="status"`.
- «Quitar acceso» muestra nombre y usuario juntos y luego la frase, que pasa a empezar con «Dejará de ver…» para no repetir el nombre.

Pruebas confirmadas:

| Qué | Dónde |
|---|---|
| Aviso visible de «Copiar», éxito y error | `cuentas-diseno.spec.ts` (la de éxito se agregó en esta vuelta) |
| Menú en sesión normal y limitada | `cuentas-diseno.spec.ts` y `test_revision_seguridad.py::test_el_menu_no_ofrece_lo_que_la_sesion_limitada_no_puede_abrir` |
| Segundo factor obligatorio con «Cerrar sesión» | La misma prueba de `test_revision_seguridad.py` (la comprobación de la salida se agregó en esta vuelta). No hay E2E: el servidor de prueba no obliga el segundo factor |
| Orden de los roles | `test_personas.py` y `cuentas-diseno.spec.ts` |

## Pendiente de decisión del usuario
Código QR para activar el segundo factor (sección D): no se implementó; requiere una dependencia nueva y un ADR.

Capturas: `web-viewer/capturas/gestion/e35/` (no versionadas).

## Integración con `main` (2026-12-29, encargo 42 incluido)
Conflictos resueltos conservando ambos lados. La entrega de datos del visor responde 401 a una sesión limitada (prueba nueva).

| Comando | Resultado |
|---|---|
| `pytest -m "not e2e"` | 2749 pasadas, 1 falló (tabla de enlaces de ADMIN, corregida y repetida con las del visor: 47 pasadas), 28 omitidas |
| `lint_schemas` | 0 hallazgos |
| E2E de gestión (configuración temporal) | 306 pasadas |

Vitest, `e2e-visor` y las pruebas `pg` no se corrieron en este equipo tras integrar: las ejecuta la CI.
