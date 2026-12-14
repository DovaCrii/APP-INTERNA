# Ficha 7g: revisión del visor v3 tras 7f (resumen fiel de la ficha de Opus)

Rama `encargo-10-visor-v3` (HEAD de partida c137029). Un commit por tarea. Sin push. No tocar `contracts/`, `reglas.py` ni `geo-core`. Una sola corrida de Playwright a la vez. Principio: si una aserción contradice lo medido sin violar «nada cortado / acción Reintentar alcanzable», se ajusta y se documenta; solo se detiene si el objetivo no puede cumplirse.

## Defecto
A 640×400, dsf 2, raíz 24, la tarjeta de error de carga (`#carga-error`) queda cortada arriba y abajo: la insignia «Error» se pierde tras la cinta y «Reintentar» / «Ver mensajes» quedan cortados. Causa: `estilos.css` ~182, `#carga-error` centra con `align-items:center` sin overflow y la tarjeta no tiene `max-height`.

## Tareas
- **7g-T1 CSS** (`estilos.css` ~182-183): en `#carga-error` `align-items:safe center; overflow:auto;`; en `.carga-tarjeta` `max-height:100%` (opcional; si se usa, la tarjeta con su propio `overflow:auto`).
  Criterio: a 640×400 dsf 2 raíz 24, ambos temas, los rect de la insignia, `#carga-reintentar` y `#carga-ver-mensajes` quedan dentro del rect de `#carga-error` (±1 px) o se alcanzan con scroll y `scrollIntoView` los deja completamente visibles; a 1920×1080 la tarjeta sigue centrada (|centro tarjeta − centro `#carga-error`| ≤ 1 px).
- **7g-T2 prueba** (`e2e/capturas-tipo.spec.ts`, bloque «error-carga raíz 24» ~línea 206, o spec propio): aserción de T1 + caso de foco (Tab hasta «Reintentar» deja el botón visible con su rect dentro del área de `#carga-error`) + control negativo (con `align-items:center` y `overflow:visible` forzados la prueba falla).
- **7g-T3 verificación y docs**: `pixi run lint`; `pixi run test`; `pixi run build-visor`; `pixi run e2e-visor` dos veces seguidas; regenerar SOLO las 2 capturas `extra-error-carga-raiz-24px-light/dark` (`CAPTURAS=1`, `CAPTURAS_FASE=despues`, `--grep` acotado); sección «Revisión 7g» en `docs/INFORME_ENCARGO7.md` y `knowledge/ESTADO.md`; `git stash list` vacío y `git status` limpio al final.

## Backlog v3.1 (NO ejecutar; solo anotar con las prioridades de Opus)
- P1: coordenadas E/N/EL sin miles en Propiedades; fondo oscuro del lienzo en tema oscuro; resaltado de selección más visible.
- P2: banda que tapa ⌂/ViewCube; placeholder de Comando truncado a 200 %; marca corta «LD · LAB» < 48 rem; E2E con atajos de los 8 comandos sin botón; O1 (`pestanas.ts:81` evaluar siempre el predicado primero: `const d = desborda(); return d || pocos();`).
- P3: popover con flecha; helpers de T5 en `riel-separacion.spec.ts`; O3 (reflows de `desbordaCabInf`); O4 (tooltip redundante «Panel inferior»).

## No afirmar
«Sin regresiones», WCAG completo ni cierre del visor.
