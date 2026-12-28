# Informe del encargo 41: auditoría y correcciones (E41 y E41b)

Fecha: 2026-12-28. Modelo ejecutor: `claude-sonnet-5-6`. Revisión rutinaria: subagente `reviewer`. Rama `encargo-41-auditoria`, creada desde `encargo-34-robustez`. Sin push ni PR.

Fichas: `docs/ux/FICHA_E41_AUDITORIA.md` y la ficha E41b de correcciones visuales de Opus (V-01 a V-19).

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
| T3 | V-02, V-03 | Levantamientos angostos, fechas sin cortar, incidencias sin columnas cortadas. V-04 pendiente |
| T4 | V-08, V-09 | Curva con ancho máximo y leyendas separadas por ítem |
| T5 | V-10, V-11, V-12 | Inicio agrupado, sin separadores sueltos, rótulos del plano con contorno |
| T6 | V-15 a V-18 | Bandeja con columnas alineadas y detalles de Seguimiento |
| T7 | V-19 | Solo la parte de `landmark-unique` (en E41 T8). Migas con enlaces pendientes |

## Pendiente de consulta (no implementado)

1. **A-11.** La prueba vigente `test_no_miembro_y_proyecto_inexistente_404_entregable_inexistente_403` exige 403 para un entregable inexistente. La ficha manda consultar.
2. **V-04.** La frase «Deslice la tabla para ver más columnas.» usa «ver», término que el glosario prohíbe y que vigila `test_etiquetas_en_el_glosario_y_sin_terminos_no_usar`. Falta redacción nueva.
3. **E41b T7, migas con enlaces.** Contradice pruebas vigentes: `test_cabecera_con_marca_migas_y_menu_de_usuario` exige que no haya enlaces en la cabecera; la del glosario rechaza el código del proyecto como enlace; tres E2E de `levantamiento.spec.ts` fijan el orden de tabulación. El parche quedó en el scratchpad de la sesión (`e41b_t7_pendiente.patch`), fuera del repositorio.
4. **Glosario.** Hay términos repetidos cuyas filas difieren (Corte, Sin declarar, EPSG declarado, Georreferencia validada, En curso, Georreferencia, Puntos de control, Vínculo, entre otros). La ficha manda consultar; no se borró ninguna.

## Desviaciones

- `/health/` queda fuera de `no-store`: la prueba vigente exige que no lleve `Cache-Control`.
- T1: los eventos de señales registran `estado: null`. El quinto fallo por API queda como bloqueado con estado 401.
- T4: se tocó además `server/portal/vistas.py` (el parámetro `next`).
- T5: aparece el texto «El texto admite hasta 4.000 caracteres.»; no se cambiaron plantillas ni se agregó `maxlength`, para no recortar en silencio. La revisión encontró que dejar de compartir con un motivo largo daba 500; corregido con prueba.
- E41b T3: a 768 px solo se exige sin recorte la lista de incidencias. La tabla de tareas de Avance se corta a 768 px (823 sobre 734); es anterior y queda fuera de la ficha.
- E41b T5: se ajustó una aserción que el propio encargo agregó en T7; ahora vigila que no vuelva el `flex-wrap` repetido y permite la separación por `gap`.
- El E2E de gestión se corrió con una configuración temporal fuera del repositorio. `playwright.gestion.config.ts` lanza `pixi run dev-fx` sin `--skip-deps`, que ejecuta `npm ci` y borra `node_modules`; no se cambió `pixi.toml`.

## Verificación

| Comando | Resultado | Referencia al iniciar la rama |
|---|---|---|
| `lint-py` | verde; `lint_schemas`: 0 hallazgos | verde |
| `lint-ts` | verde | verde |
| `test-py` | 2400 pasadas, 21 omitidas, 2 deseleccionadas | 2296 pasadas, 21 omitidas |
| `test-visor` (Vitest) | 813 pasadas | 809 |
| `e2e` | 2 pasadas, 7 omitidas | igual |
| E2E de gestión (configuración temporal) | 265 pasadas, después del último cambio de código | 249 |
| `build-visor` | verde; sin fixtures cambiados | - |

No ejecutados:

- `e2e-visor`: no se tocó código del visor (solo una prueba Vitest), y la tarea depende de `npm ci`.
- Pruebas `pg`: el entorno `s1b` no se puede instalar sin red. Además falta la prueba de dos emisiones simultáneas que pide E41 T6.
- CI (T9): requiere un PR.
- `bench`: no lo pide la ficha.

Capturas «después» (scratchpad, `capturas_despues`): las 258 del guion original, las adicionales del §8 de E41b y las páginas 400 y 500. Comparadas con las «antes»: sin violaciones de axe, sin desbordes de página y sin errores de consola nuevos; la única diferencia medida es que desaparece `landmark-unique`.

## Límites (NV)

- Estados en `forced-colors` de los recuadros nuevos, comportamiento táctil real y lector de pantalla. Las capturas táctiles son emulación.
- Los 404 por visibilidad del Mandante (`vistas_mandante.py`) y la notificación ajena en la API de seguimiento no quedan en el registro de seguridad.
- Un ingreso fallido hecho con sesión abierta registra el usuario de esa sesión.
- La auditoría `LOGIN_BLOQUEADO` sigue guardando el nombre escrito.
- Falta la revisión visual de Opus de las capturas.

## Efecto en coordenadas, unidades y precisión

Ninguno. No se tocan `contracts/`, `reglas.py`, `geo-core`, `tokens.css`, migraciones ni dependencias. En el plano de control solo se agrega contorno a los rótulos.
