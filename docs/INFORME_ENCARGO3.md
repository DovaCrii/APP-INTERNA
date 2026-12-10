# Informe del encargo 3 — «Especificación UX/UI y tokens de marca en el visor»

Ejecutor: Sonnet 5.5 (`claude-sonnet-5-5`) · Ficha: Opus 5.5 · Fecha: 2026-12-10 · Rama `encargo-3-ux-visor` (desde `encargo-2-visor-min`). Sin push ni PR.
**Efecto sobre coordenadas, unidades y precisión: ninguno.** No se tocó `contracts/`, `server/jej_kernel/reglas.py` ni `web-viewer/src/geo-core/`; el lienzo mide 760×692 a 1280×800, igual que en T0.

## Verificación (todo en verde en este PC)
```powershell
pixi run lint ; pixi run test ; pixi run e2e-visor ; pixi run build-visor
```
| | Antes (T0) | Después |
|---|---|---|
| Vitest | 85 | **151** (+60 contraste, +6 tema) |
| Playwright (visor) | 29 | **46** (+14 `ux.spec`, +3 `a11y.spec`; `sin-cdn.spec` ampliado) |
| pytest (sin e2e) | 163 | 163 (sin cambios) |
| lint (tsc, ruff) | limpio | limpio |
| Lienzo a 1280×800 | 760×692 | 760×692 (±0 px) |

## Criterios de la ficha
| ID | Resultado |
|---|---|
| T0 | Línea base medida antes de tocar nada: 85 Vitest, 29 E2E, lienzo 760×692. |
| T1 | `src/ui/tokens.css`: único archivo con literales de color; claro en `:root`, oscuro duplicado (`@media` + `[data-tema="oscuro"]`); `--on-primary`, `--on-header`, `--{error,aviso,ok,info}-{fg,bg}`, espaciado, radios, escala tipográfica, `--dur-*`, `--control-h`. Lo no especificado lleva `fuera de ESPEC v01: motivo`. `estilos.css` lo importa y tiene 0 literales de color. |
| T2 | `test/contraste.test.ts`: 60 pruebas (texto >= 4,5 y no texto >= 3, ambos temas) y controles negativos (negro/blanco 21, x/x 1, #58B7E6/#FFF, #2A9D8F/#FFF, #FFF/#58B7E6 < 4,5; bloques oscuros idénticos; estilos.css sin literales). Ningún par falló: no fue necesario ajustar tokens. |
| T3 | Botón activo con `--on-primary` y barra inferior interna de 3 px; `.badge-ok`/`.badge-aviso` con fondo propio; `#carga` opaca con `--header`; foco 2 px con halo; `[hidden]{display:none!important}`; objetivos >= 24 px (44 px con `pointer:coarse`); reduced-motion a 0 ms; grilla 220/300 y 40/40/28 intacta. `app.ts`: `alternarPaneles` usa `#app[data-paneles="ocultos"]` (se conserva `hidden` en los paneles), sin `gridTemplateColumns`; swatch con clase; `#estado-modo` agrega «· Rayos X» y «· paneles ocultos». |
| T4 | `public/marca/` con los dos íconos copiados byte a byte (SHA-256 iguales al origen; el blob de Git también) y `LEEME.md` (origen, hashes, fecha, reglas de `README_USO.md`). Favicon claro; cabecera con ícono oscuro 28×28 y «Levantamiento Digital · LAB». |
| T5 | `src/ui/tema.ts` (`siguienteTema`, `aplicarTema`, `leerTema`/`guardarTema`, `iniciarTema`), botón `#tema` «Tema: automático/claro/oscuro», persistencia en `localStorage["jej.tema"]`, valor inválido = auto. `test/tema.test.ts` con control negativo. |
| T6 | `src/ui/fuentes.ts`: Inter 400 y 600 y Space Grotesk 700 (solo latino) desde `@fontsource` 5.3.1 exactas; los CSS de los paquetes no tienen `http`. El build contiene 3 `.woff2` (más sus `.woff`) y ninguna URL externa salvo el espacio de nombres `http://www.w3.org/1999/xhtml` que ya traía three.js. Fila en `docs/VERSIONES.md`. |
| T7 | `e2e/ux.spec.ts`, 14 pruebas: tamaño del lienzo; contraste real en claro y oscuro (cabecera, cada span de la barra, `#estado-georef` con y sin georef validada, botón X activo, h2/p, `#ayuda`) con control negativo; objetivos >= 24 px; `pointer:coarse` (la emulación sí lo activó: botones >= 44 px verificados); reduced-motion; activo vs inactivo (box-shadow y `aria-pressed`); marca y favicon con 0 peticiones fuera del origen; tema persistente; foco visible con Tab. |
| T8 | `e2e/a11y.spec.ts`: axe (wcag2a/aa, 2.1, 2.2 AA y best-practice) en claro y oscuro, en reposo, con ayuda y con el boceto abierto, excluyendo `#lienzo` y `#viewcube`: 0 serious/critical; control negativo (botón sin nombre). |
| T9 | `docs/adr/0024-tokens-y-marca-visor.md` (PROPUESTO) y filas en `docs/VERSIONES.md`. |

## Hallazgos (defectos reales que las pruebas encontraron)
1. **Defectos previos reproducidos con el CSS del encargo 2** (comprobado una vez, restaurando temporalmente ese `estilos.css`): el botón activo en oscuro da 2,25:1 (blanco sobre #58B7E6) y «Georreferencia validada» sobre la cabecera da 1,94:1, y fallan `UX-2 (dark)` y `UX-2b (light)`. Con el CSS del commit T1 (sin T3) fallan además `UX-4` (controles < 24 px), `UX-5` (sin regla de reduced-motion), `UX-6` (sin box-shadow del botón activo) y `UX-9`. `UX-2 (dark)` pasa con el CSS de T1 porque T1 ya cambió #fff por `--on-primary`; el defecto del botón activo solo se ve contra el CSS del encargo 2.
2. **El lienzo no tenía foco visible por teclado**: `#lienzo{outline:none}` (por id) anulaba `canvas:focus-visible`. Lo detectó `UX-9`; se agregó `#lienzo:focus-visible` con contorno interior de 2 px.
3. **`label-content-name-mismatch` (WCAG 2.5.3, serious)** en 11 botones de la barra CAD: `aria-label` no contenía el texto visible. `app.ts` ahora usa `aria-label="${texto}: ${titulo}"`.
4. axe deja 2 hallazgos **moderate** sin corregir (fuera del criterio serious/critical): `page-has-heading-one` y `region`.
5. `npm audit` informa 6 vulnerabilidades (3 moderate, 1 high, 2 critical) en la cadena de **vitest 2 / vite-node / esbuild / tinypool** (devDependencies). Son anteriores al encargo (el mismo recuento sin las dependencias nuevas); no se actualizó nada. Conviene un encargo aparte (subir vitest).

## Decisiones D1–D4 (del usuario)
- D1=A: solo los 2 íconos SVG de `_marca` (el repo es público). D2=A: `@fontsource/inter` y `@fontsource/space-grotesk` 5.3.1 exactas (OFL-1.1), solo latino. D3=A: `@axe-core/playwright` 4.14.1 fijada (axe-core 4.14.1, MPL-2.0; verificada con `npm view`). D4=A: se cumplió según la ficha.

## Desviaciones respecto de la ficha
- Orden de commits: T5 (tema) antes que T4 (marca), como pedía la lista de commits; el botón `#tema` quedó en `index.html` en el commit del tema.
- Cambios no previstos: `aria-label` de la barra CAD (hallazgo 3), regla de foco del lienzo (hallazgo 2), y `pointer:coarse` sube las filas de la grilla a 48/56/32 px para que quepan botones de 44 px (la grilla 40/40/28 no cambia en puntero fino).
- `sin-cdn.spec.ts` se amplió (3 `.woff2`, CSS sin `http`). El build también emite los `.woff` que trae cada CSS de `@fontsource` y copia `public/marca/LEEME.md` a `dist`.
- Los SVG de marca llevan `xmlns="http://www.w3.org/2000/svg"` (espacio de nombres, no una petición).

## Límites
- Formato es-CL de números en pantalla, atajos de una letra solo con foco en el lienzo y desactivables (WCAG 2.1.4), tecla C y selector de color del lienzo: fuera de alcance.
- `role="status"` de `#estado-georef` se redibuja con `innerHTML` en cada movimiento del cursor: un lector de pantalla puede repetir el anuncio. Sin probar con NVDA/VoiceOver (la revisión manual de la ESPEC §7 sigue pendiente).
- `pointer:coarse`: la emulación de Playwright lo activó en este Chrome; el diseño táctil real (iPad) no se probó. Los controles dentro de `#ayuda`, el ViewCube y la escena 3D no se midieron con axe.
- No se adoptó Svelte 5 ni Bits UI (ADR 0024). Los entregables P0/P1 de la ESPEC (plantillas Django, sprite de íconos, riel, Ctrl+K, etc.) siguen pendientes.
- Contraste de la escena 3D, rótulos y overlays (WebGL) no medido. Sin FPS.
