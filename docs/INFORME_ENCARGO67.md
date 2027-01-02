# Informe del encargo 67: notas ancladas en SOFOS Viewer (v1)

Fecha: 2027-01-01. Rama local `encargo-67-notas-viewer` (desde `55b46c6`), sin push ni PR. Modelo ejecutor: `claude-sonnet-5-6`; revisión con el subagente `reviewer`. Ficha: material de trabajo fuera del repositorio; decisión en ADR 0057. La aprobación del contrato (D0) y de D1 a D3 llegó relevada por el coordinador de la sesión.

## Qué cambió
- Contrato nuevo `viewer-note-1` (idéntico al aprobado), con fixtures. No cambia ningún esquema existente.
- `Nota` y `EventoNota` (`visor/0009`), regla única de visibilidad, permisos, `rev` e idempotencia.
- API en SOFOS Viewer; la plataforma no tiene estas rutas.
- Visor: panel «Notas», pines, formulario, «Crear nota» en elemento y medida. Las medidas guardan las condiciones al tomar cada punto.
- Páginas: conteo en Detalle, notas propias en la revisión y aviso en Emitir.

## Coordenadas, unidades y precisión
X, Y, Z locales del paquete en metros, float64, sin redondeo; no son E/N/EL validados. A otra versión solo se trasladan por la diferencia de orígenes, y solo si ambas están declaradas en el sistema del proyecto. No se tocan `reglas.py` ni `geo-core/`.

## Correcciones de la revisión
Reenviar un borrador ya guardado lo envía; un texto sin guardar no se reemplaza sin confirmar; se rechazan enteros que no caben en float64; cambiar de herramienta no abre el panel; ante un 409 se muestra lo guardado y no se crea una segunda nota. Además, los pines no tapan la escena al medir o marcar.

## Desviaciones
- `test_contratos.py` (conteo 31 a 32) y `test_registro_libre.py` (clasificación de las dos rutas nuevas): pruebas existentes actualizadas.
- `viewer.css` no necesitó cambios.
- Nombres elegidos al implementar: eventos `COMPARTIDA` y `NO_COMPARTIDA`, auditoría `NOTA_DEJO_DE_COMPARTIRSE`.
- «Notas» de Detalle cuenta las creadas en esa versión.
- `e2e-viewer/notas.spec.ts` usa un paquete IFC sintético; no necesita `JEJ_VIEWER_PAQUETES`.

## Correcciones de diseño de Opus (C1 a C6)
- C1: los pines no reciben el puntero; el clic se resuelve por distancia (14 px; 22 px con puntero táctil, toque o hasta 40rem). Rueda y arrastre sobre un pin llegan al visor.
- C2: mensajes por caso (409, 404, 401), el comentario o motivo se conserva y los botones quedan deshabilitados durante el pedido.
- C3: antes de compartir se avisa que los revisores de la versión verán la nota, su historial y los comentarios, sin el nombre del autor. Se aplicó la opción A (el comportamiento del servidor). **Pendiente: confirmación del dueño.**
- C4: bajo 64rem, «Ver en la escena» y «Nueva nota en un punto» pliegan el panel y pasan el foco al lienzo; 8 px entre filas de botones.
- C5: singular y plural del aviso de borradores.
- Tras la revisión: la respuesta de una nota no toca el formulario de otra, el pin de la nota abierta no borra lo escrito y, si falla la recarga tras un 409, no se afirma qué quedó guardado.
- Observaciones sin aplicar: si el borrador se borró en otra pestaña, el 404 dice «La revisión se cerró o ya no tiene acceso» (texto fijado por la ficha; requiere que Opus defina otro).

## Límites
- Estabilidad del GlobalId entre dos exportaciones reales: NV.
- PostgreSQL, Linux, CI, teléfono físico y lector de pantalla: NV.

## Pruebas (2027-01-02, Windows 11, sin `pixi run`; entorno de e41)
- `ruff check`, `ruff format --check`, `lint_schemas` (0 hallazgos), `tsc --noEmit`, `gen_visor_fx.py` y `vite build` sin cambios en el árbol.
- `pytest -m "not e2e"`: 3269 pasadas, 51 omitidas. `pytest -m e2e`: 2 pasadas, 11 omitidas.
- `server/tests/viewer` con `config.settings.viewer_test`: 444 pasadas, 2 omitidas.
- Vitest: 914 pasadas.
- `e2e-gestion`: 313 pasadas, con una configuración temporal que levanta `dev_fx.py`.
- Playwright de SOFOS Viewer (`playwright.viewer.config.ts`): 9 de 9, con `carga`, `inicio-templo`, `notas` y `recorrido`, sobre una copia de los paquetes FIXTURE del patio. Antes hubo que dar a `notas.spec.ts` proyecto y cuentas propios.
- Playwright del visor completo (`047e2d2`): 666 pasadas, 1 fallida: la prueba nueva de pines apuntaba antes de que el pin se recolocara. Corregida solo la prueba; `visor-notas` repetido 5 veces: 145 de 145.
- `visor-relieve.spec.ts:175` con `--repeat-each=20`: la primera vez 19 de 20 (`expect(await lado()).toBeGreaterThan(1)`, recibido 1, línea 189); la traza de esa corrida no se conservó. Repetida: 20 de 20 en la rama y 20 de 20 en `55b46c6`. Causa: NV. No se subieron tiempos ni se agregaron reintentos.

Capturas a 1440, 768, 390 y 1280 px (datos FIXTURE, fuera del repositorio): `_continuidad/capturas_producto/notas/`.
