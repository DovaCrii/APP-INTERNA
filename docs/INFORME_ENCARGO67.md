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

## Límites
- En «Elegir», un arrastre o la rueda que empiezan sobre un pin no mueven la cámara.
- Estabilidad del GlobalId entre dos exportaciones reales: NV.
- PostgreSQL, Linux, CI, teléfono físico y lector de pantalla: NV.

## Pruebas
- `ruff check`, `ruff format --check`, `lint_schemas` (0 hallazgos), `tsc --noEmit`, `vite build`, `makemigrations --check` (plataforma y viewer).
- `pytest -m "not e2e"`: 3268 pasadas, 1 fallida (índice de informes, sin este informe), 51 omitidas; tras agregarlo al índice, `server/tests/docs` 384 pasadas, 7 omitidas.
- `pytest -m e2e`: 2 pasadas, 11 omitidas.
- `server/tests/viewer` con `config.settings.viewer_test`: 442 pasadas, 2 omitidas.
- Vitest: 914 pasadas.
- Playwright del visor, completo: 649 de 650; falló `visor-relieve.spec.ts:175` con la máquina cargada y ese archivo solo pasó 8 de 8. La corrida empezó antes de las correcciones de la revisión; `visor-notas` se repitió después: 13 pasadas.
- `e2e-gestion`: 313 pasadas, con una configuración temporal que levanta `dev_fx.py` sin `pixi run`.
- `e2e-viewer notas.spec.ts`: 1 pasada, también con las correcciones de la revisión. `recorrido` y `carga` no se corrieron.

Capturas a 1440, 768, 390 y 1280 px (datos FIXTURE, fuera del repositorio): `_continuidad/capturas_producto/notas/`.
