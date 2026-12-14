# Ficha 7c: revisión de capturas del visor v3 (resumen fiel de la ficha de Opus)

Rama `encargo-10-visor-v3`. Un commit por tarea. Sin push. No tocar `contracts/`, `reglas.py` ni `geo-core`. Una sola corrida de Playwright a la vez. Si algo no está definido: detenerse y preguntar en el informe.

## Problema de proceso
`capturas.spec.ts` escribe por defecto en `capturas/antes`; las «antes» se sobrescribieron y «después» está obsoleta. La línea base previa se declara perdida; no se reconstruye.

## Prioridad 1
- **C-1 forced-colors:** pestaña activa invisible (`tipo/extra-forced-colors`). `estilos.css:221` (esp. 0,4,1) le gana a `:296-297`. Agregar en `@media (forced-colors)` `.pestanas button.pestana[aria-selected="true"]{background:Highlight;color:HighlightText}` con especificidad >= la de :221. Criterio: E2E con `forcedColors:"active"`; en los 3 docks y la cinta, color calculado != background-color de la pestaña activa. Negativo: sin la regla falla.
- **C-2 unidades:** `propiedades.ts:48` renombra la fila antes de `:62` (`/_m$/`), por eso falta «m» en vectores. Tomar la unidad del nombre original. Todo número en fila `_m` se muestra con 3 decimales fijos es-CL (300010 → «300.010,000»). Criterio: cada subfila E/N/EL muestra «m»; negativo: derivar unidad del nombre expandido falla el test. Test Vitest.
- **C-3 D-10:** `app.ts:1637-1648` y `e2e/barra-nivel.spec.ts`. El nivel de la barra sube mientras `#estado-sel` o `#estado-modelo` desborden (`scrollWidth>clientWidth`); los umbrales en rem quedan solo como mínimo. Criterio: con selección FX-L1-S02, el ID se ve completo a 1280×800 en compacta y cómoda y el modelo muestra al menos «v1 · 18 el.». Negativo: forzar nivel 0 a 1280 falla.
- **C-4 capturas:** `capturas.spec.ts` exige `CAPTURAS_FASE=antes|despues` (error si falta); `capturas-tipo.spec.ts` agrega estados «corte-pestana», «mensajes-panel» (con error 404 y filtro «Errores»), «georref-tras-pulsar» (aviso tras pulsar la insignia) y «hoja-200-con-seleccion». Regenerar «después» con estado actual (`$env:CAPTURAS_FASE='despues'`); declarar conteo real de archivos (hoy el informe dice 75, son 70).

## Prioridad 2
- **C-5** pestañas con <4 caracteres (640×400 dsf 2 y raíz 24 px): «Cerrar panel» pasa a botón de ícono (×) con aria-label y tooltip; ancho de hoja `min(max(ancho,26rem),90vw)`; las pestañas que no quepan con >=4 caracteres pasan al menú «⋯» del dock con nombre completo. Criterio: ninguna `.pestana-texto` visible con <4 caracteres antes de «…».
- **C-6 riel:** separación >= 8 px entre pestañas verticales; si no caben, desborde al menú «⋯». Criterio: rectángulos sin solape y dentro del riel a 640×400.
- **C-7 título del modelo:** con cabecera <56 rem se reduce a «FX-L1 v1» (la insignia FIXTURE ya informa). Criterio: a 640×400 se ve completo.
- **C-8 estado de error:** sin modelo, el segmento de georreferencia muestra «Georreferencia: sin dato» neutro sin aviso; ViewCube e Inicio ocultos o deshabilitados. Criterio: en error-carga no existe `#estado-georef.badge-aviso`; negativo: con respuesta 200 la insignia vuelve.
- **C-9 `#entrada-num`:** `<label>` visible de 12 px «Comando» delante del campo. Criterio: `labels.length==1` y visible.

## Prioridad 3
- **C-10 barra de estado:** sin separador al inicio de una línea envuelta; con prefijo oculto, «ninguna» pasa a «Sin selección». Criterio: el primer segmento de cada línea sin `border-left`.
- **C-11 diámetro Ø 110** (`app.ts:131`, `app.ts:1527` lista 63/90/110/160/200, `sketch/boceto.ts:108`): opción A (decidida): marcar valor y lista como FIXTURE en código (comentario) y en la UI «Ø (mm, FIXTURE)»; sin tocar `contracts/`.
- **C-12 enmiendas documentales** (`FICHA_VISOR_V3_CORRECCIONES.md` e `INFORME_ENCARGO7.md`): D-7 aceptada (2,375 rem; opcional `calc(var(--control-h) + 0.125rem)`); D-10 interpretación rechazada (el criterio aplica al valor, no al prefijo); D-11 a 360 px fuera de objetivo declarado; 75→70 archivos.

## Medición del lienzo (>= 80,0 %)
Prueba E2E en `shell.spec.ts`: modo lienzo, densidades compacta y cómoda, a 1280×800, 1920×1080 y 1024×768; valor = área(`#lienzo.getBoundingClientRect()`)/(innerWidth×innerHeight); cruzar `canvas.width/devicePixelRatio == rect.width` (±1 px); escribir los 6 valores con 1 decimal en `test-results/lienzo.json` y copiarlos al informe. Negativo: con el dock inferior abierto falla.

## Verificación
`pixi run lint`; `pixi run test`; `pixi run build-visor`; `pixi run e2e-visor` (una corrida); regenerar capturas (después y tipo) y listar rutas. Actualizar `docs/INFORME_ENCARGO7.md` (correcciones, desviaciones, conteos reales). Informe final breve con commits, conteos, desviaciones y lo no cerrado.

## No afirmar
«sin regresiones»; forced-colors completo; validación visual de D-4/D-12/D-16 sin captura.
