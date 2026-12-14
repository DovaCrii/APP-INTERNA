# Ficha 7f: revisión del visor v3 tras 7e (resumen fiel de la ficha de Opus)

Rama `encargo-10-visor-v3` (HEAD de partida c179058). Un commit por tarea. Sin push. No tocar `contracts/`, `reglas.py` ni `geo-core`. Una sola corrida de Playwright a la vez. Si algo no está definido: detenerse y preguntar en el informe.

## Tareas

- **T1 Ícono junto al texto en la pestaña Mensajes con error.** Causa (`src/ui/estilos.css` 253-254): `::after{grid-column:1 / -1}` solo ocupa la columna 1 de una rejilla implícita y `grid-auto-flow:column` manda el ícono a la columna 1 y el texto a la 2, separados ~60 px; a 200 % la pestaña ensanchada corta el botón «Panel inferior» y reduce Comando a «Boce».
  Diseño fijado (no cambiar):
  ```
  .pestana-icono-error{grid-row:1;grid-column:1}
  button.pestana:has(> .pestana-icono-error) > .pestana-texto{grid-row:1;grid-column:2}
  button.pestana:has(> .pestana-icono-error)::after{grid-column:2}
  ```
  Las pestañas sin ícono no cambian.
  Criterio en los 6 estados `error-carga`: `0 <= texto.left − icono.right <= column-gap calculado + 1 px`; ancho de la pestaña con ícono − ancho sin ícono (misma etiqueta) `<= icono.width + column-gap + 1`; se mantienen los criterios de 7e (centro vertical del ícono, alto igual a «Tabla» ±1 px, texto sin corte, nombre accesible «Mensajes (1), con errores sin leer»).
  En la cabecera `#dock-inf-cab`, a 1280×800-200 y a 640×400 con raíz 24: `#dock-inf-alternar` y cada pestaña cumplen `scrollWidth <= clientWidth+1` y su rect queda dentro de `#dock-inf-cab`.
  Negativo: con `::after{grid-column:1 / -1}` la prueba falla.
  Archivos: `estilos.css`, `e2e/mensajes.spec.ts`. Si la cabecera sigue cortada tras el arreglo, DETENERSE y reportarlo, sin inventar degradación.
- **T2 Sufijo accesible.** En `src/app/app.ts` (`pintarBarraEstado`), en estado degradado el sufijo «· paneles ocultos» usa una clase `solo-lectores` (clip/1px, sin `display:none`) en lugar de `display:none`. Criterio en modo lienzo a 1280×800-200: `display` distinto de `none`; rect ≤ 1 px; el `textContent`/nombre accesible del segmento contiene «paneles ocultos»; visualmente solo «Navegación»; `.seg` cumple `scrollWidth <= clientWidth+1`. Negativo: volver a `display:none` falla (`e2e/barra-nivel.spec.ts`).
- **T3 Verificación y docs.** `pixi run lint`; `pixi run test`; `pixi run build-visor`; `pixi run e2e-visor` dos veces seguidas; regenerar capturas (`$env:CAPTURAS='1'; $env:CAPTURAS_FASE='despues'`); sección «Revisión 7f» en `docs/INFORME_ENCARGO7.md` con conteos reales y backlog v3.1.

## Backlog v3.1 (NO ejecutar; solo anotar en el informe)

U7 coordenadas sin miles; banda tapa ⌂/ViewCube; fondo oscuro del lienzo; marca corta; resaltado de selección; popover con flecha; E2E parametrizado con atajos de los 8 comandos sin botón; reutilizar helpers de T5 en `riel-separacion.spec.ts`; placeholder de Comando truncado a 200 %.

## No afirmar

«Sin regresiones», forced-colors completo, cierre del visor ni validación visual sin revisión de Opus.
