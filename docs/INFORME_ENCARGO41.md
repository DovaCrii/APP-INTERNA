# Informe del encargo 41: auditoría y correcciones (E41, E41b y E41c)

Fecha: 2026-12-28. Modelo ejecutor: `claude-sonnet-5-6`. Revisión rutinaria: subagente `reviewer`. Rama `encargo-41-auditoria`, creada desde `encargo-34-robustez`. Sin push ni PR.

Fichas: `docs/ux/FICHA_E41_AUDITORIA.md`, la ficha E41b de correcciones visuales de Opus (V-01 a V-19) y la ficha E41c (C1 a C7), de la revisión final de Opus.

## E41: hecho

| Tarea | Resultado |
|---|---|
| T1 (A-01, A-02) | Registro `jej.seguridad` en JSON: ingresos, cierres, bloqueos y denegaciones |
| T2 (A-03) | `no-store` en lo servido con sesión; `/health/` exento |
| T3 (A-04) | Páginas 400 y 500 propias, sin consultas |
| T4 (A-05) | Sustitutos Unicode sueltos y NUL se rechazan en vez de dar 500 |
| T5 (A-06, D2) | Tope de 4.000 caracteres (`LARGO_COMENTARIO`) en los textos internos |
| T6 (A-07, A-08, A-10) | Listado sin consulta por entregable; emisión de corte sin consultas ni bloqueos repetidos |
| T7 (A-16, A-19) | Hover y pulsado del botón principal; `--border` en gestión; reglas repetidas fuera |
| T8 (A-17, A-18) | Error junto al campo al crear; `scope` en cabeceras; región de la tabla de versiones con nombre propio (corrige `landmark-unique`) |
| T9 (A-15, D6) | Acciones de CI fijadas por SHA, permisos mínimos y tiempo límite |
| T10 (A-21) | `DESIGN.md` y enlaces en `knowledge/INDEX.md` |

D1, D3, D4, D5 y D7 no se implementan en este encargo.

## E41b: hecho

| Tarea | Hallazgos | Resultado |
|---|---|---|
| T1 | V-01, V-13, V-14 | Línea base de los estados, códigos en títulos y encabezados numéricos |
| T2 | V-05, V-06, V-07 | Un mensaje, un recuadro; ícono del color del borde |
| T3 | V-02, V-03 | Levantamientos angostos, fechas sin cortar, incidencias sin columnas cortadas. V-04 en E41c C2 |
| T4 | V-08, V-09 | Curva con ancho máximo y leyendas separadas por ítem |
| T5 | V-10, V-11, V-12 | Inicio agrupado, sin separadores sueltos, rótulos del plano con contorno |
| T6 | V-15 a V-18 | Bandeja con columnas alineadas y detalles de Seguimiento |
| T7 | V-19 | Solo la parte de `landmark-unique` (en E41 T8). Migas con enlaces en E41c C3 |

## E41c: hecho

| Tarea | Resultado |
|---|---|
| C1 (A-11, ADR 0043 D1) | Entregable inexistente responde 404; la membresía y el permiso se comprueban antes de buscarlo |
| C2 (V-04) | Aviso «Si la tabla no cabe, deslícela hacia el lado.» sobre las tablas de Topografía hasta 40rem, con su fila en el glosario |
| C3 (V-19) | Migas del levantamiento con enlaces a Inicio y al proyecto |
| C4 | Una fila de glosario por concepto, con prueba que lo vigila |
| C5 (N1) | El error de un campo ocupa su celda; la grilla de «Nueva incidencia» queda alineada por abajo |
| C6 (N2) | Anillo de foco del botón principal separado 2 px |
| C7 (N3, N4) | La tabla de Tareas cabe a 768 px y los rótulos de la barra plegada dejan al menos 2 px por lado |
| R1 | Barra plegada: `letter-spacing: -0.025em` y la marca de sección queda junto al ícono, antes del rótulo |
| R2 (defecto de C2) | Sobre 40rem la tabla vuelve a quedar pegada al encabezado de su sección, sin margen ni borde |

C1 a C4 resuelven las cuatro consultas que habían quedado abiertas (A-11, V-04, migas y glosario).

### Pruebas cambiadas (decididas por Opus)

- **C1.** `test_no_miembro_y_proyecto_inexistente_404_entregable_inexistente_403` pasa a `test_no_miembro_proyecto_y_entregable_inexistentes_404`: el código esperado cambia de 403 a 404. Motivo: ADR 0043 D1, lo inexistente no se distingue de lo ajeno. Se agregan dos pruebas: el coordinador recibe 404 en las tres rutas y el Mandante recibe el mismo 403 exista o no el entregable.
- **C3.** La cabecera tiene ahora enlaces, por la decisión de dar migas navegables:
  - `test_cabecera_con_marca_migas_y_menu_de_usuario` cambia «sin enlaces» por la lista exacta de dos enlaces.
  - La prueba del glosario excluye solo el enlace exacto del código del proyecto dentro de `nav.migas`, con control negativo.
  - Las pruebas de orden de tabulación de `levantamiento.spec.ts` esperan la secuencia exacta con esos enlaces.

## Desviaciones

- `/health/` queda fuera de `no-store`: la prueba vigente exige que no lleve `Cache-Control`.
- T1: los eventos de señales registran `estado: null`. El quinto fallo por API queda como bloqueado con estado 401.
- T4: se tocó además `server/portal/vistas.py` (el parámetro `next`).
- T5: aparece el texto «El texto admite hasta 4.000 caracteres.»; no se cambiaron plantillas ni se agregó `maxlength`, para no recortar en silencio. La revisión encontró que dejar de compartir con un motivo largo daba 500; corregido con prueba.
- E41b T3: a 768 px solo se exige sin recorte la lista de incidencias. La tabla de tareas de Avance se cortaba a 768 px (823 sobre 734); corregido en E41c C7.
- E41b T5: se ajustó una aserción que el propio encargo agregó en T7; ahora vigila que no vuelva el `flex-wrap` repetido y permite la separación por `gap`.
- E41c C2: la primera versión del aviso rompió la separación de 16 px bajo las tarjetas de Control (dos fallos E27 C1). Se corrigió en un commit propio: bajo las tarjetas, el aviso ocupa esa separación.
- E41c R2: el aviso de C2 quedaba entre el encabezado y la tabla y dejaba 8 px y un borde en ancho normal; lo confirmó el revisor. La tabla «Puntos de comprobación» no tiene fixture sembrada: su prueba arma en la página la misma estructura de la plantilla, no la dibuja el servidor.
- E41c C3: ocultar «Inicio» hasta 40rem es una regla común: afecta a todas las migas de 4 o más niveles, no solo a las del levantamiento.
- E41c C5: la alineación por abajo se aplica a todos los campos del formulario, con o sin error.
- El E2E de gestión se corrió con una configuración temporal fuera del repositorio. `playwright.gestion.config.ts` lanza `pixi run dev-fx` sin `--skip-deps`, que ejecuta `npm ci` y borra `node_modules`; no se cambió `pixi.toml`.

## Verificación

| Comando | Resultado | Referencia al iniciar la rama |
|---|---|---|
| `lint-py` | verde; `lint_schemas`: 0 hallazgos | verde |
| `lint-ts` | verde | verde |
| `test-py` | 2407 pasadas, 21 omitidas, 2 deseleccionadas | 2296 pasadas, 21 omitidas |
| `test-visor` (Vitest) | 813 pasadas | 809 |
| `e2e` | 2 pasadas, 7 omitidas | igual |
| E2E de gestión (configuración temporal) | 285 pasadas, después del último cambio de código | 249 |
| `build-visor` | verde; sin fixtures cambiados | - |

No ejecutados:

- `e2e-visor`: no se tocó código del visor (solo una prueba Vitest), y la tarea depende de `npm ci`.
- Pruebas `pg`: el entorno `s1b` no se puede instalar sin red. Además falta la prueba de dos emisiones simultáneas que pide E41 T6.
- CI (T9): requiere un PR.
- `bench`: no lo pide la ficha.

Capturas «después» (scratchpad, `capturas_despues`): las 258 del guion original, las adicionales del §8 de E41b y las páginas 400 y 500. Comparadas con las «antes»: sin violaciones de axe, sin desbordes de página y sin errores de consola nuevos; la única diferencia medida es que desaparece `landmark-unique`. Tras E41c se repitieron las de Topografía, creación, declaración y Avance, y las adicionales: sin violaciones de axe ni desbordes; los únicos mensajes de consola son los 422 esperados de los estados de error.

## Límites (NV)

- Estados en `forced-colors` de los recuadros nuevos, comportamiento táctil real y lector de pantalla. Las capturas táctiles son emulación.
- Los 404 por visibilidad del Mandante (`vistas_mandante.py`) y la notificación ajena en la API de seguimiento no quedan en el registro de seguridad.
- Un ingreso fallido hecho con sesión abierta registra el usuario de esa sesión.
- La auditoría `LOGIN_BLOQUEADO` sigue guardando el nombre escrito.
- Las capturas de R1 y R2 no tienen revisión visual de Opus.

## Efecto en coordenadas, unidades y precisión

Ninguno. No se tocan `contracts/`, `reglas.py`, `geo-core`, `tokens.css`, migraciones ni dependencias. En el plano de control solo se agrega contorno a los rótulos.

## Archivos tocados

66 archivos respecto de `encargo-34-robustez`:

- `.github/workflows`: `ci.yml`
- `.`: `DESIGN.md`
- `docs`: `INFORME_ENCARGO41.md`
- `docs/ux`: `FICHA_E41_AUDITORIA.md`, `GLOSARIO_UI.md`
- `knowledge`: `ESTADO.md`, `INDEX.md`
- `server/accounts`: `acceso.py`, `apps.py`, `senales.py`
- `server/config/settings`: `prod.py`
- `server/config`: `urls.py`
- `server/core`: `entradas.py`, `seguridad.py`
- `server/core/static/ui`: `gestion.css`
- `server/core/templates`: `400.html`, `500.html`
- `server/portal`: `acceso.py`, `formularios.py`, `vistas.py`
- `server/portal/templates/portal`: `_levantamientos.html`
- `server/registro`: `api.py`
- `server/seguimiento`: `api.py`, `cronograma.py`, `presentacion.py`, `servicios.py`, `vistas.py`, `vistas_mandante.py`
- `server/seguimiento/templates/seguimiento`: `_detalle.html`, `_error_crear.html`, `_tabla_incidencias.html`, `_tareas.html`, `actividad.html`, `avance.html`, `crear.html`, `declarar.html`
- `server/tests/django`: `test_entradas_hostiles.py`, `test_ingreso.py`, `test_navegacion_d.py`, `test_paginas_error.py`, `test_registro_api.py`, `test_registro_seguridad.py`, `test_seg_ui_actividad.py`, `test_seg_ui_avance.py`, `test_seg_ui_avance_post.py`, `test_seg_ui_bandeja.py`, `test_seg_ui_crear.py`, `test_seg_ui_entradas.py`, `test_seguimiento_cronograma.py`, `test_servicios_endurecidos.py`, `test_sesion.py`, `test_vista_levantamiento.py`, `urls_error.py`
- `server/tests/ui`: `test_css_gestion.py`, `test_parciales.py`
- `server/topografia/templates/topografia`: `_cadena.html`, `_control.html`, `_derivados.html`, `_georreferencia.html`, `_resumen.html`, `levantamiento.html`
- `web-viewer/e2e-gestion`: `ingreso-inicio.spec.ts`, `levantamiento.spec.ts`, `seguimiento.spec.ts`, `sistema-d.spec.ts`
- `web-viewer/test`: `contraste.test.ts`
