# Adenda de tipografía del visor v3

Complementa `docs/ux/ESPEC_UX_UI_v01.md` y el ADR 0024 §5 (enmienda registrada en el ADR 0027, propuesto). Valores en `web-viewer/src/ui/tokens.css`; comprobaciones en `web-viewer/test/tipografia.test.ts` y `web-viewer/e2e/legibilidad.spec.ts`.

## Familias y pesos
| Uso | Familia | Peso | Origen |
|---|---|---|---|
| Interfaz | Inter (latín) | 400 y 600 | `@fontsource`, OFL-1.1, autoalojada |
| Marca (solo `.marca`) | Space Grotesk | 700 | `@fontsource`, OFL-1.1, autoalojada |
| Identificadores y SHA | JetBrains Mono (latín) | 400 | `@fontsource`, OFL-1.1, autoalojada |

Sin CDN. `font-synthesis: none` (no se fabrican negritas ni cursivas). Sin cursiva, versalitas ni pesos intermedios: un peso 500 cae a 400 (medido en T-t0), por eso no se usa.
Encabezados, `th`, `strong` y `b` van en 600; `em`, `i`, `cite`, `dfn`, `var` y `address` quedan en estilo normal.

## Escala (rem; se escala con la raíz del usuario)
`--fs-12` 0,75 · `--fs-13` 0,8125 · `--fs-14` 0,875 · `--fs-16` 1 · `--fs-20` 1,25 · `--fs-24` 1,5 · `--fs-32` 2. Mínimo absoluto 12 px; `test/tipografia.test.ts` exige tamaños en rem (>= 0,75 rem).
Los controles (`button`, `input`, `select`, `textarea`) heredan la fuente para crecer con la raíz.

## Rasgos OpenType medidos (T-t0)
Inter latín 400/600 autoalojada trae `calt ccmp dnom frac locl numr pnum tnum`. No trae `zero`, `ss02`, `cv05` ni `c2sc`.
- `tnum` funciona: se usa en toda columna numérica (`.mono`, rejilla de propiedades, conteo de tabla, barra de estado).
- `slashed-zero` es **inerte** con Inter (no hay rasgo `zero`); se deja declarado por si cambia la fuente, pero no se afirma que el cero sea distinguible de la «O» con Inter. Los identificadores (donde importa) usan JetBrains Mono.

## Números (es-CL)
Coma decimal; agrupación de miles desde 1.000 con punto; «−» (U+2212) para negativos; «sin dato» literal. Cifras tabulares y alineación a la derecha en columnas; la coma queda alineada en una columna con las mismas decimales (`e2e/legibilidad.spec.ts`, con control negativo).
La copia técnica conserva el punto decimal y no agrupa miles (`textoCopia`).

## Identificadores largos
`truncarMedio(texto, 8, 6)`: se muestran los 8 primeros y los 6 últimos caracteres; el texto completo queda en el DOM (`.solo-lectores`) y en el tooltip. Si cabe entero, se muestra entero.

## Límites
No se afirma legibilidad universal ni cumplimiento global de WCAG: se miden contraste por nodo (fórmula WCAG 2.x), tamaño mínimo, pesos, recortes y solapes en las configuraciones de `e2e/legibilidad.spec.ts`.
