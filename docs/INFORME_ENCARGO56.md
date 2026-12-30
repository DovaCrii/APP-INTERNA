# Informe del encargo 56 — SOFOS Viewer como aplicación independiente (línea de servidor)

Ejecutor: Sonnet 5.6 (`claude-sonnet-5-6`; S0 a S3 según el `Co-Authored-By` de sus commits) · Planificación: Opus 5.6 · Rama `encargo-56-viewer-independiente` · Sin push ni PR.

Cubre las tandas S0 a S5 y las reglas R1 y R2 de este árbol. No cubre V (visor), P (preparar) ni D (despliegue).

**Efecto sobre coordenadas, unidades y precisión: ninguno.** No se tocaron `contracts/`, `reglas.py`, `geo-core/` ni `web-viewer/`.

## Qué se entregó
| Tanda | Commits | Contenido |
|---|---|---|
| S0 | `3c0277e`, `4914ecc` | ADR 0054 y enmiendas 0040, 0043, 0048, 0050 y 0053 |
| S1 | `169c1f2` | Visor sin amarras con los demás módulos |
| S2 | `08a6de5` | Aplicación propia: ajustes, rutas, `visor.publicar`, `pixi run test-viewer` |
| S3 | `d27489c` | Emisiones a revisores, migración `visor/0003` y una sola regla de visibilidad |
| S4 | `22f0f0a` | Ver sin bajar (`VISOR_SIN_BAJAR`) y Revisor preseleccionado al invitar o agregar |
| R1 | `940a4e7` | Con una versión posterior emitida y no retirada, la anterior no se emite ni se reabre |
| R2 | `63fb395` | Ninguna ruta de datos del paquete se abre directo en el viewer |
| Revisión | commit de este informe | El 403 queda como `ACCESO_DENEGADO`; ADR 0054 §9 precisa el alcance de la medida |

Archivos por tanda: `git show --stat <commit>`.

## S5 — pantallas propias del viewer (2026-12-30)
Ejecutor: Sonnet 5.6. Maqueta aprobada por el usuario («Apruebo, solo visor»). La norma de botones compactos no se aplica aquí.

- Plantillas y estáticos en `server/viewer_ui/`, cargados solo por los ajustes del viewer (tapan a las de la plataforma del mismo nombre). La plataforma no cambia: `tests/django/test_plataforma_sin_viewer.py`.
- Pantallas: ingreso, código, invitación, contraseña, segundo factor, Inicio, Archivos 3D, detalle y ficha de retirada, emitir y compartir, confirmaciones, Personas y sus formularios, Accesos, 404 y 500.
- Rutas nuevas solo en `config/urls_viewer.py` y `visor/urls_viewer.py`. Ajeno 404; Revisor 403; cambios por POST con CSRF y por los servicios existentes, filtrados por proyecto (`tests/viewer/test_pantallas.py`).
- Proyecto cerrado en el viewer: no se carga, emite, comparte ni reabre; sí se cierra, retira y quita acceso. «Compartir» sin revisión abierta vuelve a Detalle.
- Imagen de ingreso sin modificar, con origen y autorización en `server/viewer_ui/static/ORIGEN.md`.

### Desviaciones de la maqueta y definiciones que faltan (para Opus)
1. **Retirada en la lista.** La maqueta la lista con «Detalle»; `test_retirada_no_la_ve_nadie` exige que el Publicador no la vea en la lista. Se conservó la prueba. La ficha se ve al retirar o por su dirección.
2. **Cerradas en Inicio.** La maqueta no las muestra; `test_cerrada_deja_de_verse_y_reabrir_la_devuelve` exige que el Publicador las vea. Se agregó el bloque «Cerradas (n)».
3. **Sin miniatura en áreas grandes:** rejilla, figura α β γ e ícono del tipo abajo a la izquierda. En lista y filas: rejilla, glifo de estado e ícono. No hay escena de ejemplo en el Inicio vacío.
4. Contraseña y segundo factor no estaban en la maqueta: usan la composición del ingreso.
5. El 403 y el error de CSRF siguen con la plantilla de la plataforma.
6. El emisor del segundo factor en la aplicación de autenticación sigue siendo «Levantamiento Digital» (`accounts/totp.py`).
7. «FIXTURE» y «Datos sintéticos» solo aparecen mientras el entorno no es PRODUCCION.
8. Para quien tiene roles mezclados, Inicio muestra todos los bloques con contenido bajo el destacado.
9. Un proyecto cerrado no lista «Por emitir» en Inicio. Mensaje nuevo: «El proyecto está cerrado.».

## S5b y S5c — respuesta del revisor y correcciones de diseño (2026-12-30)
Ejecutor: Sonnet 5.6 (`claude-sonnet-5-6`). Fichas de Opus 5.6 (material fuera del repositorio). Sobre §8 de S5b el usuario eligió la opción A: cada revisor ve solo su respuesta.

- **S5b.** Modelo `Respuesta` inmutable (migración `visor/0004`: desplegar exige migrar), regla `emisiones.responder`, página `<archivo>/<version>/revision/`, «Por revisar» hasta responder, «Respondidas», conteos para quien publica y respuestas en Detalle. ADR 0054, decisión 11. La plataforma recibe la tabla vacía; sus rutas no cambian.
- **S5c.** Vista sin miniatura y suelo, archivos retirados en la lista de quien publica, sin bloque «Cerradas» en Inicio, páginas 400, 403, CSRF y 500 propias, emisor del segundo factor «SOFOS Viewer» (`TOTP_EMISOR`) y ajustes menores. Reemplaza las definiciones 1, 2, 3, 5 y 6 de la lista de S5.
- Los saltos de línea se normalizan antes de medir, en el comentario y en el mensaje de emisión.

- **Cambio de rol** (decisión transmitida por el coordinador): al dejar de ser Revisor se borran sus destinatarios del proyecto (`accounts.servicios.asignar`, solo con `VISOR_EMISIONES`); «Accesos» lo avisa. Resuelve el pendiente de destinatarios. La página «Rol» (`personas/<id>/rol/`, sin enlace desde la lista) no muestra el aviso.

- **Atributos del visor.** La página entrega `data-marca-agua` a quien revisa y `data-miniatura` a quien publica; los lee el visor de la rama `e51` (commits `58f59ea` y `1dff231`), que no está en esta rama. `data-miniatura` exige además `VISOR_EMISIONES`: sin esa condición aparecería en la plataforma.

Interpretaciones y desviaciones:
- Carpeta inicial: la primera con archivos vigentes; si ninguna tiene, la primera con alguno (retirados).
- Una versión retirada responde 404 en la página de revisión, también al enviar (el texto escrito se pierde).
- En «Solo lectura» un envío devuelve 422 sin conservar lo escrito.
- T3 y T4 de S5b quedaron en un solo commit: Inicio enlaza la página nueva.
- Pruebas existentes cambiadas: solo las indicadas por las fichas (`test_inicio_por_rol`, dos aserciones de `test_emisiones.py` y la de retirada en `test_pantallas.py`).

Verificación de S5b y S5c (entorno `pixi` del árbol `e41`, sin `pixi run`): `ruff` sin hallazgos; `lint_schemas` 0; `pytest server/tests/viewer` 104 pasan; `pytest -m "not e2e"` 2846 pasan, 33 omitidas, 2 deseleccionadas (con todos los cambios); `pytest -m e2e` 2 pasan, 10 omitidas. La primera corrida de la batería cayó con `0xc06d007f` en una prueba de `trimesh` por ejecutar Python sin las DLL del entorno en `PATH`. No corrido: lint y Vitest de TypeScript, `build-visor`, `e2e-visor` (sin `node_modules`; `web-viewer/` no se tocó) y `e2e-gestion` (puerto 8791 vedado, aunque se tocaron plantillas).

Capturas `s5b_*` (1440 y 390; fuera del repositorio), con servidor temporal en 127.0.0.1:8853, ya apagado, y estáticos generados del árbol `e52`; son anteriores a las observaciones de la revisión, al cambio de rol y a los atributos del visor. Sin desborde horizontal a 360, 390, 1280 y 1440 en las pantallas capturadas.

## Desviaciones
- `VISOR_SIN_BAJAR` se activa en `config/settings/_viewer_comun.py` y no en `viewer.py`, para que valga también en producción y pruebas.
- Para dejar Revisor elegido cambió el orden del selector de roles.
- En S4 se adaptaron pruebas del viewer de S2 y S3: piden la nube por rango y esperan el nuevo orden de roles.
- El primer commit de R1 salió con una prueba nueva en rojo; se corrigió y se rehízo antes de continuar (commit local).

## Verificación
| Comando | Resultado |
|---|---|
| `ruff check` y `ruff format --check` sobre `server` | sin hallazgos |
| `python scripts/lint_schemas.py` | 0 hallazgos (antes del último cambio, que no toca esquemas) |
| `pytest server/tests/viewer --ds=config.settings.viewer_test` | 55 pasan |
| `pytest -m "not e2e"` | ver «Batería completa» |
| `pytest -m e2e` | ver «Batería completa» |

Se corrió con el entorno `pixi` del árbol `e41`, no con `pixi run`.

**Batería completa** (con el código de este informe). Desde Git Bash, `pytest -m "not e2e"`: 2834 pasan, 7 fallan y 33 omitidas; `pytest -m e2e`: 2 pasan y 10 omitidas. Las 7 fallas son de `server/tests/docs/test_hook_reviewer.py`; ese archivo, corrido desde PowerShell, da 35 de 35, así que dependen del shell (no se determinó el mecanismo). La revisión independiente informó 2841 pasan.

**No corrido:** lint y pruebas de TypeScript, `build-visor` y `e2e-visor` (el árbol no tiene `node_modules` y no se permitía `npm ci`); `e2e-gestion` (usa el puerto 8791); `bench`; CI; conteos contra la línea base de `knowledge/ESTADO.md`.

**Visor real (manual, en reemplazo de `e2e-visor`).** Con el código de R2, una nube y un IFC FIXTURE abrieron en un servidor local temporal; los datos salieron con 200 o 206 y la apertura directa de `octree.bin` dio 403 (esto último, comprobado con S4).

## Límites
- El visor de esa prueba era el compilado en el árbol `e52`, no uno compilado desde esta rama.
- El octree de la nube salió de un convertidor de prueba, no de PotreeConverter.
- En la última pasada la nube y el IFC se vieron vacíos hasta pulsar «Encuadrar». La causa no se determinó.
- Sin prueba con nginx real: solo se comprobó la cabecera `X-Accel-Redirect`.
- «Ver sin bajar» es disuasión, no barrera: un rango cerrado que cubra todo el archivo se entrega y quien tiene acceso puede imitar al visor.
- La marca de agua y «Usar como miniatura» son del frontend y no están en esta rama: aquí solo se comprobaron los atributos.
- S5: las miniaturas reales no se probaron en pantalla (los datos FIXTURE no traen); no se probó con lector de pantalla, con 360 ni 1280 px, ni con teclado el flujo completo de los tres roles; no hay E2E nuevo de navegador en el repositorio.
- S5: capturas fuera del repositorio, con un servidor temporal en 127.0.0.1:8847, ya apagado, y los estáticos generados del árbol `e52`.

## Pendiente
- Revisión de Opus de las capturas de S5b y S5c.
