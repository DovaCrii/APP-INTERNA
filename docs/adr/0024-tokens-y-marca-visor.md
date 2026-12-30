# ADR 0024 — Tokens de diseño y marca del visor

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: ficha del encargo 3 (Opus 5.5); `docs/ux/ESPEC_UX_UI_v01.md` §2, §6, §7 y §9; ADR 0023

> Nota 2026-12-29: en el visor en línea, el ADR 0050 reemplaza el §4 (selector de tema) y el §5 (familias) y suma al §6 los logos SOFOS. Para el visor de diseño esta ADR no cambia por el 0050. Decidido, no implementado.

## Contexto
El visor reconstruido (ADR 0023) usaba un CSS mínimo con colores repartidos en `estilos.css`. La ESPEC UX/UI v01 define un sistema de diseño mínimo (colores con contrastes calculados,
tipografía, espaciado, movimiento, densidad y objetivos táctiles) y pide un único `tokens.css` compartido, sin Tailwind ni librería visual. Antes del encargo 3 había defectos medibles:
botón activo en oscuro con texto blanco sobre #58B7E6 (2,25:1), insignia «Georreferencia validada» sobre la cabecera (1,94:1), lienzo sin foco visible por teclado y sin selector de tema.

## Decisión
1. `web-viewer/src/ui/tokens.css` es la **fuente única de los valores de diseño del visor** y el único archivo con literales de color. Tema claro en `:root`; el oscuro se declara dos veces
   idéntico (`@media (prefers-color-scheme: dark)` con `:root:not([data-tema="claro"])`, y `:root[data-tema="oscuro"]`) para que el selector manual mande sobre el sistema. Los valores de la ESPEC no se modifican;
   lo no especificado va marcado `fuera de ESPEC v01: motivo`.
2. `estilos.css` solo usa `var(--…)` (0 literales de color, comprobado en `test/contraste.test.ts`).
3. El contraste se verifica en dos niveles: unitario sobre los tokens (fórmula WCAG 2.2, texto >= 4,5 y no texto >= 3, ambos temas) y real en el navegador (`e2e/ux.spec.ts`, `getComputedStyle` con fondo efectivo), más axe (`e2e/a11y.spec.ts`).
4. Tema: `auto → claro → oscuro`, persistido en `localStorage["jej.tema"]` (valor inválido = auto); el lienzo 3D tiene su propio color (`--lienzo`).
5. Fuentes autoalojadas vía `@fontsource` (OFL-1.1) como devDependencies fijadas: Inter 400 y 600 y Space Grotesk 700, solo subconjunto latino, con pila de sistema de respaldo. Sin CDN.
6. Marca: solo `LD_icono_claro.svg` y `LD_icono_oscuro.svg`, copiados byte a byte a `web-viewer/public/marca/` (el repo es público; nada más del kit), con `LEEME.md` (origen, SHA-256, reglas).
7. **Svelte 5 + Bits UI no se adopta**: la ESPEC lo plantea para la isla de UI, pero la decisión de framework sigue en el spike S4. La UI continúa en TypeScript sin framework y `tokens.css` queda listo para compartirse.

## Consecuencias
- Cambiar un color es editar un token y pasar `pixi run test` (el contraste falla si se rompe un par).
- Efecto sobre coordenadas, unidades y precisión: **ninguno** (el lienzo conserva 760×692 a 1280×800; no se tocó `geo-core`, `contracts/` ni `reglas.py`).
- Crece el build en ~140 kB de fuentes (woff2 y woff; sin URL externa). Los tokens y el CSS comparten origen con Django/htmx cuando se adopte la plantilla P0 de la ESPEC §9 (pendiente).
- Quedan pendientes los entregables P0/P1 de la ESPEC (plantillas Django, sprite de íconos, atajos con foco en el lienzo, formato es-CL, selector de color del lienzo).

## Alternativas descartadas
- Tailwind u otra librería visual: la ESPEC pide CSS variables sin librería.
- Fuentes desde Google Fonts u otro CDN: viola «sin CDN» y la CSP.
- Copiar el kit de marca completo: el repositorio es público.
- Adoptar Svelte 5 ahora: adelanta el spike S4 (ADR 0023 mantiene TS sin framework).
