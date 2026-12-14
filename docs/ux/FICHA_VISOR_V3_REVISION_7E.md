# Ficha 7e: revisión del visor v3 tras 7d (resumen fiel de la ficha de Opus)

Rama `encargo-10-visor-v3` (HEAD de partida 50a4213). Un commit por tarea. Sin push. No tocar `contracts/`, `reglas.py` ni `geo-core`. Una sola corrida de Playwright a la vez. Si algo no está definido: detenerse y preguntar en el informe.

## Tareas

- **T1 Pestaña Mensajes con ícono de error.** En error de carga el ícono queda encima del texto y «Mensajes (1)» sale cortado. Archivos: `src/ui/mensajes.ts` (~172), `src/ui/estilos.css`, `e2e/mensajes.spec.ts`. Criterio: ícono y texto en una sola línea (centro vertical del ícono dentro del rect del texto); alto de la pestaña = alto de «Tabla» ±1 px; texto sin cortar (`scrollHeight <= clientHeight+1`); nombre accesible «Mensajes (1), con errores sin leer». Negativo: con `flex-direction:column` la prueba falla. Verificar en los 6 estados `error-carga`.
- **T2 Ningún segmento de la barra cortado** (`src/app/app.ts` `pintarBarraEstado`, `e2e/barra-nivel.spec.ts`, `e2e/capturas-tipo.spec.ts`). Orden de degradación: 1) texto del modelo, 2) Snap, 3) el segmento de modo pasa de «Navegación · paneles ocultos» a «Navegación». FIXTURE, E/N/EL, EPSG, datum y georreferencia nunca se ocultan. Hasta 200 % (1280×800-200) máximo 2 líneas; con raíz 24 px a 640×400 hasta 4; en ningún caso un segmento a medias. Criterio: en los estados tipo, todo `.seg` visible cumple `scrollWidth <= clientWidth+1`; en modo lienzo a 1280×800-200 se lee «Sin selección» completo. Negativo: forzar `#estado-sel{max-width:40px}` hace fallar la prueba.
- **T3 U6 acotada.** En `src/sketch/entrada-numerica.ts:32` cambiar `RE_AMBIGUO` a `/^[-+]?[1-9]\d{0,2}\.\d{3}$/` (ambiguo solo si la parte entera puede ser grupo de miles). Rechaza «300.010», «1.234», «-1.234», «−1.234», «1 2 3.000», «@5 6 1.500». Acepta «0.125»→0,125, «EL 2242.123»→2242,123, «299990.500», «1234.567», «299990.5», «3.5», «−1,5». «1.234,5» y «1,234.5» siguen rechazados. El panel Corte acepta «299990.123». Actualizar `test/visor-puro.test.ts` (~45, 67). Commit «U6: acotar el rechazo de número ambiguo» y enmienda en ADR 0027/ficha.
- **T4 R-10 comandos que requieren modelo.** Campo `requiereModelo?: boolean` en `src/ui/shell/comandos.ts` y comprobación al inicio de `estadoComando` (`app.ts` ~1446-1469). Motivo único «No disponible: no hay modelo cargado», con prioridad sobre cualquier otro motivo. Atajo de teclado de comando no disponible: no hace nada y no lanza excepción. REQUIEREN (31): zoom-ext, enfocar, vista-planta, vista-frontal, vista-lateral, vista-iso, xray, guardar-vista, corte-alternar, corte-ajustar, corte-restablecer, corte-editar, medir, med-borrar, boceto, herr-ruta, herr-nota, plano-a, plano-h, plano-v, snap-ciclo, rest-e, rest-n, rest-z, rest-orto, rest-perp, bo-entrada, bo-deshacer, bo-cerrar, bo-limpiar, comparar. EXENTOS (19): proyeccion, presentacion, modo-lienzo, ayuda, restablecer-diseno, abrir-arbol, abrir-capas, abrir-vistas, abrir-propiedades, abrir-tabla, abrir-leyenda, med-copiar, bo-exportar, cmp-ver-a, cmp-ver-b, dock-izq, dock-inf, dock-der, esc. Vitest golden: la lista filtrada es exactamente esa (31). E2E con 404: los 31 visibles en cinta y «Más ▾» con `aria-disabled="true"` y el tooltip; los exentos visibles no; pulsar Z con foco en el lienzo no mueve la cámara; tras «Reintentar» con 200 ninguno queda deshabilitado. Negativo: quitar `requiereModelo` a zoom-ext falla el golden. Si algún id no existe tal cual en `comandos.ts` (50 comandos en 46-102), reportarlo sin inventar.
- **T5 R-2 con el diseño real.** `e2e/rieles.spec.ts` a 1280×800 con zoom 200 % (640×400 efectivos, raíz 16), SIN ocultar nada: el rect del texto queda dentro de su botón y del riel, ≥ 8 px entre textos.
- **T6 Docs.** `docs/INFORME_ENCARGO7.md` sección «Revisión 7e» (conteos reales, nota U6, lista R-10, desviaciones); ADR 0027 con U6 acotada.

## Backlog v3.1 (NO ejecutar; solo anotar en el informe)

U7 coordenadas E/N/EL sin miles en Propiedades (recomendada); banda tapa ⌂/ViewCube; fondo oscuro del lienzo en tema oscuro; marca corta «LD · LAB» < 48 rem; resaltado de selección más visible; popover con flecha.

## Verificación

`pixi run lint`; `pixi run test`; `pixi run build-visor`; `pixi run e2e-visor` dos veces seguidas; regenerar capturas (`$env:CAPTURAS='1'; $env:CAPTURAS_FASE='despues'`); listar rutas y conteos reales. Informe breve: commits, conteos, desviaciones, lo no cerrado.

## No afirmar

«Sin regresiones», forced-colors completo ni cierre del visor.
