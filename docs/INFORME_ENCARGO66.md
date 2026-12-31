# Informe del encargo 66: adenda 2 (unidad, organizar y centro del proyecto)

Fecha: 2026-12-31. Rama local `encargo-66-cargar-proyecto`, sin push ni PR. Modelo ejecutor: `claude-sonnet-5-6`; revisión con el subagente `reviewer`. Ficha: material de trabajo fuera del repositorio; decisión en la enmienda de ADR 0055.

Alcance de este informe: la fusión de `encargo-66-copia` (copia de originales, T12/T13) y las etapas A, B y C de la adenda 2. No incluye la adenda 3, T9 ni el parche de PotreeConverter.

## Qué cambió
- **A.** `Project.unidad_nubes` y su fuente (`projects/0002`, sin inventar unidad a proyectos anteriores); obligatorias en SOFOS Viewer al crear, también por comando. La carga web ya no las pide y rechaza que se envíen. Publicar una nube exige el factor del proyecto. La preparación contrasta la unidad del LAS/LAZ/E57. Fijar, corregir y renombrar el proyecto, con auditoría.
- **B.** La carga guarda su carpeta y archivo por identificador (`visor/0007`). Mover o renombrar archivos, crear y renombrar carpetas, con formularios sin JavaScript.
- **C.** Archivos 3D pasa a ser «Proyecto»: encabezado, resumen filtrable, cargas, un botón principal y «Más» por archivo. Quien solo mira ve lo emitido a él. Aviso al agregar un Revisor.

## Coordenadas, unidades y precisión
Fórmula, grilla 2^-17 m y tolerancia sin cambios. Cambia de dónde sale el factor y se agregan rechazos. Control: mismo LAS y factor, mismo conteo y huella con y sin el contraste (`server/tests/topo/test_unidad_declarada.py`, entorno `geo`). No se tocan `contracts/`, `reglas.py`, `geo-core/` ni `pixi.*`.

## Pruebas ejecutadas (local, Windows)
- `ruff check`, `ruff format --check`, `lint_schemas` (0 hallazgos).
- `pytest -m "not e2e" server`: 3184 pasadas, 49 omitidas, 2 deseleccionadas (antes de las correcciones menores de la revisión). Después: `server/tests/django -k visor`, 186 pasadas.
- `pytest -m e2e`: 2 pasadas, 11 omitidas.
- `server/tests/viewer` con `config.settings.viewer_test`: 346 pasadas, 2 omitidas.
- Entorno `geo`: `test_unidad_declarada.py`, 14 pasadas.
- Vitest: 893 pasadas. `tsc --noEmit` sin salida. Playwright del visor (`playwright.viewer.config.ts`): 8 pasadas, con `node_modules` prestado de otro árbol.

Capturas a 1280 y 360 px (datos FIXTURE, fuera del repositorio): `_continuidad/capturas_producto/centro/`. Sin desborde horizontal; «Más» mide 54x44 px en teléfono.

## No probado
PostgreSQL (bloqueos y concurrencia reales), Linux, CI, E57 (el entorno `geo` local no trae `pye57`), migración sobre una base real con proyectos sin unidad, `pixi run e2e-visor` y `e2e-gestion` (la interfaz de la plataforma no cambió), y el servidor de instalación.

## Desviaciones e interpretaciones
- «Nueva versión» de un archivo que ya no está en su lugar se rechaza al crear la carga (la ficha no lo decía).
- «Requiere atención» suma cargas fallidas, originales sin copiar y archivos no disponibles.
- «Nueva carpeta» ofrece elegir «Dentro de», por defecto el primer nivel.
- La ruta superior del visor 3D y los enlaces de regreso dicen «Proyecto».
- El aviso al Revisor sale solo al agregar, no al invitar.

## Revisión de diseño de la adenda 2 (P1 y P2 aplicados)
- P1-1: fijar la unidad se rechaza si alguna nube publicada o no disponible está en otra. P1-2: una versión nueva sin archivo de destino falla y no crea nada. Las pruebas de ambos fallan sobre `e1eb43b`.
- P1-3: el nombre de la unidad sale del factor en una sola función. P1-4: barra de avance dibujada entera. P1-5: el proyecto abre en «Todas» y el Revisor sin emisiones lee un texto propio.
- P2-1 a P2-10 aplicados. P2-1 compara por identificador de carpeta.
- Sin migraciones nuevas ni cambios en `contracts/`, `reglas.py` o `geo-core`.

### Verificación tras la revisión
- `ruff check` y `format --check` limpios; `lint_schemas` 0; `tsc` sin salida; Vitest 893.
- `pytest -m "not e2e"`: 3183 pasan, 47 omitidas y 3 fallas (informe sin citar en el índice, corregido; dos de estáticos porque se quitó `node_modules` durante la corrida). `server/tests/docs` y `server/tests/ui` repetidas: 494 pasan, 3 omitidas.
- Visor: `tests/viewer` 354 pasan, 2 omitidas; geo 14. Playwright: los 8 casos pasan, repartidos en tres tandas; ninguna tanda completa en verde con la máquina saturada.
- Capturas 1280 y 360 en `_continuidad/capturas_producto/centro/`.

## Prueba intermitente `recorrido.spec.ts` (`bloqueados=0`)
- Causa reproducida una vez: faltaba `3d-tiles-renderer` en el `node_modules` usado y el guion del visor no cargaba. La intermitencia vista en otras corridas no quedó determinada.
- En una traza con la CPU al máximo, el primer pedido de `octree.bin` no salió dentro de los 30 s por defecto. La prueba ahora usa el mismo plazo de apertura que el resto (90 s), informa los errores de la página y espera la ruta del detalle antes de leer la URL. Comprueba lo mismo.
- Con la máquina saturada también fallaron dos mediciones ajenas a este cambio (cuadros en reposo de `inicio-templo` y rejilla de `Responder`); en tandas posteriores pasaron.

## Pendiente para Opus
1. «Requiere atención»: Inicio cuenta solo archivos no disponibles; el centro del proyecto suma además cargas fallidas y originales sin copiar. No se cambió.
2. Posible interbloqueo entre emitir y publicar o mover: se usa `FOR NO KEY UPDATE` sobre el proyecto; sin probar en PostgreSQL.
3. Revisión de las capturas.
