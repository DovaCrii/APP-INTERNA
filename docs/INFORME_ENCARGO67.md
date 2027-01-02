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

## Correcciones de diseño de Opus (C1 a C5; C6: verificación y cierre)
- C1: los pines no reciben el puntero; el clic se resuelve por distancia (14 px; 22 px con puntero táctil, toque o hasta 40rem). Rueda y arrastre sobre un pin llegan al visor.
- C2: mensajes por caso (409, 404, 401), el comentario o motivo se conserva y los botones quedan deshabilitados durante el pedido.
- C3: antes de compartir se avisa que los revisores de la versión verán la nota, su historial y los comentarios, sin el nombre del autor. Se aplicó la opción A (el comportamiento del servidor). **Pendiente: confirmación del dueño.**
- C4: bajo 64rem, «Ver en la escena» y «Nueva nota en un punto» pliegan el panel y pasan el foco al lienzo; 8 px entre filas de botones.
- C5: singular y plural del aviso de borradores.
- Tras la revisión: la respuesta de una nota no toca el formulario de otra, el pin de la nota abierta no borra lo escrito y, si falla la recarga tras un 409, no se afirma qué quedó guardado.
- C6 (ficha original de correcciones): verificación y cierre, es decir, suite completa sobre el árbol final, prueba de relieve repetida, capturas, `/verificar-cambios` y subagente `reviewer`.

## Revisión de diseño y cierre (T1 a T4, O1 y O2)
- T1: con sistema declarado, la barra oculta «EPSG» y «Datum vertical» y recorta solo el nombre; el teléfono dice «Sistema declarado · EPSG y datum: pendientes»; Datos nombra el sistema y, si el archivo trae uno, dice que no se comparó.
- T2: el 404 al guardar un borrador que ya no está en la lista lo dice, sin afirmar que se borró; los demás 404 no cambian.
- T3: motivo nuevo «LECTURA» cuando el proceso cae por violación de memoria al leer un LAZ; el código de salida queda en el registro. Comprobación manual en Windows con nubes FIXTURE de 20.000 y 500.000 puntos dañadas a mitad: salida 3221225477 (`0xC0000005`) y «LECTURA». La página no se recorrió a mano (el texto del motivo lo cubre `test_cola.py`). Linux: NV.
- O1: los avisos vacíos no ocupan separación y la «×» va sin borde. O2: Datos dice «Elementos».
- Sin aplicar: O3 (campo en solo lectura durante el envío).
- O4, seguimiento sin implementar: un LAZ dañado que se lee sin error podría publicarse con puntos falsos, porque la huella compara contra la misma lectura [E]. En la comprobación manual, la nube de 100.000 puntos se leyó sin error y solo la detuvo el máximo por lado. Estudiar el contraste de conteo y caja con la cabecera.
- T1b (corregido, ficha de Opus): de 40,01 a 63,99rem, con sistema declarado, ceden «Marco» y «Unidad», el bloque «Sistema declarado: nombre» se recorta y el archivo de referencia lleva ancho máximo. Con nombre de 100 caracteres y punto elegido, a 641, 768, 1023, 1024 y 1280 px la advertencia no se monta y X, Y, Z se ven completas. Con `X 12.345,678 m` en los tres ejes tampoco hay recorte (a 641 px el nombre queda en 0 px de ancho). Control negativo: sin la regla de «Marco» y «Unidad», el caso de 768 px falla (`Expected: hidden`, `Received: visible`).
- T1b, caso vecino sin sistema declarado: se recortaban las coordenadas (293 px de desborde a 768 px). Se ocultan «EPSG» y «Datum vertical» en el mismo rango. A 1023 px caben; control negativo sin la regla: falla.
- **Para Opus (sin corregir, falta definición):** sin sistema declarado y con punto elegido en la vista conjunta, el desborde sigue en 45 px a 768 px, 113 px a 700 px y 172 px a 641 px (a 768 px se corta el nombre del archivo de referencia; X, Y, Z se ven con esos valores). Con `12.345,678 m` sube a 158 px a 768 px y se corta Z. Además, a 1024 px (fuera del rango) desborda 37 px, y 150 px con valores largos.

## Límites
- Estabilidad del GlobalId entre dos exportaciones reales: NV.
- PostgreSQL, Linux, CI, teléfono físico y lector de pantalla: NV.
- Barra inferior sin sistema declarado: coordenadas recortadas bajo 813 px aprox. [E] y desde 1024 px (ver «Revisión de diseño y cierre»). Medido solo en Chrome sobre Windows.

## Pruebas (2027-01-02, Windows 11, sin `pixi run`; entorno de e41)
- `ruff check`, `ruff format --check`, `lint_schemas` (0 hallazgos), `tsc --noEmit`, `gen_visor_fx.py` y `vite build` sin cambios en el árbol.
- `pytest -m "not e2e"`: 3269 pasadas, 51 omitidas. `pytest -m e2e`: 2 pasadas, 11 omitidas.
- `server/tests/viewer` con `config.settings.viewer_test`: 444 pasadas, 2 omitidas.
- Vitest: 914 pasadas.
- `e2e-gestion`: 313 pasadas, con una configuración temporal que levanta `dev_fx.py`.
- Playwright de SOFOS Viewer (`playwright.viewer.config.ts`): 9 de 9, con `carga`, `inicio-templo`, `notas` y `recorrido`, sobre una copia de los paquetes FIXTURE del patio. Antes hubo que dar a `notas.spec.ts` proyecto y cuentas propios.
- Playwright del visor completo (`047e2d2`): 666 pasadas, 1 fallida: la prueba nueva de pines apuntaba antes de que el pin se recolocara. Corregida solo la prueba; `visor-notas` repetido 5 veces: 145 de 145.
- `visor-relieve.spec.ts:175` con `--repeat-each=20`: la primera vez 19 de 20 (`expect(await lado()).toBeGreaterThan(1)`, recibido 1, línea 189); la traza de esa corrida no se conservó. Repetida: 20 de 20 en la rama y 20 de 20 en `55b46c6`. Causa: NV. No se subieron tiempos ni se agregaron reintentos.

### Verificación final tras T1 a T4 (2027-01-02, mismo entorno)
- `ruff check`, formato, `lint_schemas`, `gen_visor_fx.py`, `tsc` y `vite build`: sin hallazgos.
- `pytest -m "not e2e"` 3286 pasadas y 51 omitidas; `tests/viewer` 453 y 2 omitidas; topo en `geo` 494 y 7 omitidas; `-m e2e` 2 y 11 omitidas; Vitest 914.
- Playwright del visor completo 676 de 676; `visor-relieve.spec.ts:175` 20 de 20; gestión 313 (configuración temporal); SOFOS Viewer 15 de 15.
- `reviewer` sobre el diff de la tanda: apto con observaciones; se agregaron las pruebas que faltaban (404 con el borrador presente y aviso de CRS).
- Capturas regeneradas: `notas/` completas y `detalles/` 01, más Datos a 360 px con sistema (`360_10`).

Capturas a 1440, 768, 390 y 1280 px (datos FIXTURE, fuera del repositorio): `_continuidad/capturas_producto/notas/`.
