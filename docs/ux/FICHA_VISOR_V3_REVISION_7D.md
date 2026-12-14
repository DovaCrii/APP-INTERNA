# Ficha 7d: revisión de capturas del visor v3 tras 7c (resumen fiel de la ficha de Opus)

Rama `encargo-10-visor-v3`. Un commit por tarea. Sin push. No tocar `contracts/`, `reglas.py` ni `geo-core`. Una sola corrida de Playwright a la vez. Si algo no está definido: detenerse y preguntar en el informe.

Decisiones: U5 = opción 1 (modo lienzo con banda de cinta plegada). U6 = rechazar (aprobada por el usuario tras el primer envío de la ficha; corrige la instrucción inicial «U6 NO se aplica»): `parsearEntrada` (y el panel Corte, R-6) rechaza un número con un solo punto seguido de exactamente 3 dígitos y sin coma («300.010», «1.234») con mensaje «Número ambiguo: use coma decimal (300,010) o escriba sin separador de miles». «299990.5», «3.5», «−1,5» siguen válidos; «1.234,5» y «1,234.5» siguen rechazados. Commit aparte «U6: rechazo de número ambiguo»; enmienda documental breve (U1 -> U1+U6) en ficha/ADR e informe.

## Bloqueantes

- **R-1 Lienzo:** en modo lienzo la banda de la cinta se pliega; queda visible solo la fila de pestañas con «Salir del modo lienzo (H)» al extremo derecho. Al pulsar una pestaña, o con F10/Alt, la banda se despliega superpuesta (`position:absolute`) sin cambiar el tamaño del lienzo; se cierra con Esc, clic fuera o al ejecutar un comando, devolviendo el foco a la pestaña. Dock inferior plegado (con Comando) y barra de estado se mantienen. Archivos: `src/ui/shell/cinta.ts`, `shell.ts`, `estilos.css`, `e2e/shell.spec.ts`. Salida de mediciones a `web-viewer/mediciones/lienzo.json` (no versionada; `.gitignore`) porque `test-results` se vacía en cada corrida. Criterio: 6 combinaciones (compacta/cómoda x 1280x800, 1920x1080, 1024x768) >= 80,0 %; rect de `#lienzo` idéntico (±0,5 px) con la banda desplegada y plegada; Esc cierra y devuelve foco. Negativo: con la banda forzada visible, cómoda 1280x800 queda < 80 %. ELIMINAR los 3 `test.fail` y `BAJO_80` (shell.spec.ts ~241, 264): vuelven a pruebas normales con >= 0,8.
- **R-2 Riel a 200 %:** en ambos rieles, a 640x400 efectivos y raíz 24 px: el rect del TEXTO (`Range.getBoundingClientRect`) queda dentro de su botón y del riel; >= 8 px entre textos; lo que no cabe pasa al «⋯» (app.ts ~688 mide botones, no texto). Si la pestaña activa queda dentro del «⋯», ese botón lleva la barra de activo de 3 px y `aria-label` «Más paneles (activo: X)». Negativo: medir solo botones reproduce el solape.
- **R-3 Insignia de georreferencia:** pasa a `<button aria-haspopup="dialog" aria-expanded>` que abre popover no modal anclado: título «Georreferencia NO validada»; línea «EPSG: <valor> · Datum vertical: <valor>» con valores del estado; texto «Las coordenadas E/N/EL se muestran tal como vienen en el modelo; no están validadas contra un sistema de referencia.»; botones «Ver mensajes» y «Cerrar». Abre con clic, Enter y Space; Esc cierra y devuelve foco; el total de Mensajes no cambia tras 3 clics (el aviso se registra una vez por carga); axe sin hallazgos serious; la captura `georref-tras-pulsar` muestra el popover. Archivos: app.ts ~1657-1681 y 1818-1827, mensajes.ts, capturas-tipo.spec.ts.
- **R-4 Contraste de «sin dato» en la cabecera:** `#barra-estado .sin-dato` >= 4,5:1 contra `--header` en claro y oscuro (medido en E2E); negativo: con `--text-muted` falla (estilos.css:160).
- **R-5 Contador de Mensajes** (mensajes.ts ~172): «Mensajes (n)» = total de entradas = filas con filtro «Todos»; con errores sin leer, la pestaña muestra ícono de error. Probar en reposo y error-carga (hoy dice (0) con 1 error en la tabla).
- **R-6 Panel Corte** (app.ts ~1052, ~1085, `src/corte/panel.ts`): mostrar «299990,000» (coma decimal, sin miles); al parsear usar la misma gramática que `parsearEntrada` (U1=C): «299990.5» -> 299990,500; «299.990,5» y (U6) «300.010» se rechazan con mensaje. Test Vitest con negativo.
- **R-7 Barra de estado** (app.ts `pintarBarraEstado`, `e2e/barra-nivel.spec.ts`): máximo 2 líneas a 100 %; si no cabe, se ocultan ENTEROS (`display:none`) primero el modelo y luego «Snap»; ningún segmento a medias; E/N/EL, EPSG, datum, georreferencia y FIXTURE nunca se ocultan. Criterio: todo `.seg` visible dentro del rect de la barra; `#estado-sel` sin truncar (scrollWidth <= clientWidth+1) en nav, medir y boceto a 1280x800 compacta; segmentos obligatorios visibles a 200 %.
- **R-8 T5 intermitente** (`v2-medicion.spec.ts`, L3D 10,178 vs 10,000): `esperarEscenaEstable(page)` en `e2e/util.ts` (matriz de cámara y rect del lienzo sin cambio durante 3 `requestAnimationFrame` seguidos), llamarla antes de cada `aPantalla`; en `dosPuntos` comprobar tras cada clic que el punto quedó enganchado al vértice esperado (|p − a_m| < 1e-6 m), si no fallar con diagnóstico (rect y cámara antes/después). Sin retries. Criterio: `npx playwright test e2e/v2-medicion.spec.ts --repeat-each=30` 30/30 con workers por defecto, y la suite completa en verde dos veces seguidas.
- **R-9 Documentos:** `docs/INFORME_ENCARGO7.md` sección «Revisión 7d» (ruta real del JSON, tabla del lienzo nueva, decisión sobre `test.fail`, conteos reales) y enmienda UX-1 en `docs/adr/0027-visor-v3-interfaz-de-ingenieria.md` (modo lienzo con banda plegada); actualizar `knowledge/ESTADO.md` si procede.

## No bloqueantes (si el tiempo lo permite)

- **R-10** Sin modelo, comandos con `requiereModelo` quedan `aria-disabled` con tooltip «No disponible: sin modelo cargado»; con respuesta 200 se rehabilitan.
- **R-11** Propiedades sin modelo muestra «Sin modelo cargado.».
- **R-12** Título reducido también con cabecera < 72 rem.

## Verificación

`pixi run lint`; `pixi run test`; `pixi run build-visor`; `pixi run e2e-visor` (una corrida, dos veces seguidas por R-8); regenerar capturas con `$env:CAPTURAS='1'; $env:CAPTURAS_FASE='despues'`; añadir captura de modo lienzo nueva a `capturas-tipo.spec.ts`; listar rutas y conteos reales. Informe final breve: commits, conteos, desviaciones, lo no cerrado.

## No afirmar

«sin regresiones»; forced-colors completo; validación visual sin captura revisada por Opus; que el visor esté cerrado.
