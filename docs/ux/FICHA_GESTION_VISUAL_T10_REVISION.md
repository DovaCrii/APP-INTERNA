Ficha de Opus 5.5 del 2026-12-14, segunda revisión visual (T10) de G-V1; ejecutada por Sonnet
Fuente: transcripción del agente a6f344c814b3c956c (último mensaje, sin la línea de ID de modelo).

# Revisión T10 de G-V1 («Detalle del levantamiento»). Opus 5.5, 2026-12-14, `encargo-13-gestion-visual` @ 253a8a6

**Resultado: no queda nada P0 ni P1.** Hay 2 correcciones P2 cortas que conviene meter en T10, más un ajuste de test. Con eso, la rama queda lista para PR una vez fusionados PR 13, topo y topo-ui, en ese orden.

**Qué revisé:**
- Abrí 11 capturas: resumen, control, georreferencia y derivados a 1280; resumen, control y georreferencia a 360; la de 200 % (control) y la de forced-colors (resumen).
- No pude ejecutar `git diff bcced3a..HEAD` porque no tengo shell. Leí el estado actual de `gestion.css`, `_cajetin.html`, `levantamiento.html`, `_control.html`, `_georreferencia.html` y `presentacion.py`, sin compararlo con bcced3a.

## 1. Estado de V1–V11 (las capturas valen como evidencia; lo que saco del código lo marco como código)

| V | Estado | Evidencia |
|---|---|---|
| V1 | CORREGIDO | Captura: «Advertencia», «FIXTURE» y «Correcto» completos a 1280 y 360 (`*-resumen.png`). Código: `.estado` usa inline-flex y wrap, con nowrap en ícono, palabra y detalle (`gestion.css:341-379`) |
| V2 | CORREGIDO | Captura: «FX-P1» y «Ajuste» en una línea a 360 (`360x800-dark-control.png`) y al 200 %. Código: `th,td{overflow-wrap:normal}` en `:542` y nowrap en `.col-id` en `:577-580` |
| V3 | CORREGIDO | Captura: 5×2 sin hueco a 1280. Código: `:633-636` |
| V4 | CORREGIDO | Captura: sin aside; línea `.meta` bajo el h1; «Declarado el»; la tabla de control va de x≈16 a x≈1264 (≈1248 px, medido a ojo) |
| V5 | CORREGIDO | Captura: rótulo «Qué no demuestra» visible. Código: `levantamiento.html:32` |
| V6 | CORREGIDO | Captura (`1280x800-light-control.png`): «4 de 4» junto a Copiar; Ajuste muestra «No aplica»; ficha «Correcto Dentro de la tolerancia»; «1 punto de comprobación»; la fuente va en su propia columna, sin dos puntos dobles |
| V7 | CORREGIDO [E] | Captura: las filas FX-P1 a P3 tienen un paso de ≈24 px (y 550→574→598). Medí a ojo, no por script |
| V8 | CORREGIDO | Captura forced: solo «Resumen» lleva subrayado. Se ve el borde doble en Georreferencia, Procedencia y la ficha de la tabla |
| V9 | NO cambió (ver b) | Captura: el texto y el borde siguen rojizos. Código: `GrayText` en `:693-697` |
| V10 | CORREGIDO | Captura: las pestañas ocupan 2 filas (≈60 px) a 360 |
| V11 | CORREGIDO | Captura: «asistente web» con `ASISTENTE_WEB` en mono atenuada; `VINC-2-V3` y `U-0001` en mono |

**Hallazgos nuevos [H, visual]:**
- **V12.** A 360, en «Historial del marco», los identificadores en mono se parten dentro del token: «MARCO-/V3», «LOCAL_DECLA/RADO», «PENDIENTE_D/ECLARAR» (`360x800-light-georreferencia.png`).
  - Causa (código): `.mono{overflow-wrap:anywhere}` (`gestion.css:109`) le gana al `normal` que hereda de `td`.
- **V13.** A 360 y al 200 %, la fila FX-C1 crece a unos 90 px CSS porque la ficha de Resultado se parte en 3 líneas. Lo acepto: queda dentro de una región con scroll y no corta palabras. No lo corrijo.

## 2. Decisiones

**(a) Huecos del cajetín a 360: hay que ajustarlo (P2).** Es un rótulo de lámina y los huecos dejan el borde exterior abierto, cosa que se ve en la captura.
- **Decisión:** reordenar el DOM en vez de usar `grid-auto-flow:dense`. Con `dense`, el orden visual deja de coincidir con el que lee el lector de pantalla.
- **Cambio:** en `presentacion.py`, `celdas_cajetin` (≈`:135-139`), mover el dict «Marco vigente» para que quede justo después de «Procedencia».
- **A 1280:** fila 1 = Tipo · SHA-256 · Georreferencia · Procedencia · Marco vigente; fila 2 queda igual. Las certezas suben de posición, lo que me parece aceptable.
- **A 360:** Tipo|SHA / Georref / Procedencia / Marco|EPSG / Datum|Unidad / Declaró|Declarado el, sin huecos.

**(b) Tono rojizo con GrayText: es un artefacto de la paleta emulada, no algo que corregir.**
- En forced-colors el navegador elige el RGB de cada color del sistema; la página no lo controla. Que el valor calculado sea GrayText ya cumple T9-14.
- Que esa paleta asigne un tono rojizo a GrayText es NV.
- **Cambio solo en el test:** comparar `getComputedStyle(boton).color` con el de una sonda `<span style="color:GrayText">` insertada en la misma página, no con un RGB fijo.

**(c) «Subido por: sin dato»: la premisa no se cumple, y no hay que sembrar nada.**
- Las 11 capturas que abrí muestran «Subido por fx-coordinador».
- La razón (código): `sembrar_topo_fx.py:83-85` le pasa `usuario` a `registrar_levantamiento`, y esta función fija `creado_por=usuario` (`servicios.py:226`).
- El comentario de `test_vista_levantamiento.py:180` es falso, y la regex de `:181` acepta «sin dato» cuando no debería.

**(d) No queda P0 ni P1.**

## 3. Tareas T10 (P2; un commit cada una; PowerShell)

| # | Archivo / selector | Cambio exacto | Criterio medible | Comando |
|---|---|---|---|---|
| 1 | `gestion.css`, después de `:583` | `td .mono, th .mono { overflow-wrap: normal; white-space: nowrap; }` | A 360, en el historial, cada `td .mono` da `getClientRects().length===1`. Control negativo: si se vuelve a poner `anywhere`, falla. `scrollWidth ≤ innerWidth` de la página se mantiene | `cd web-viewer; npx playwright test -c playwright.gestion.config.ts` + `pixi run python -m pytest server/tests/ui/test_css_gestion.py -q` |
| 2 | `presentacion.py` `celdas_cajetin` | Mover «Marco vigente» después de «Procedencia» (punto a) | A 360: todas las celdas cuyo borde derecho no llega al del cajetín ±1 px vienen en pares. Lo mismo dicho en DOM: ninguna celda sin `celda--estado` queda sola en su fila. A 1280 sigue el 5×2. Test: `len(celdas) % 5 == 0` y el orden de etiquetas esperado | E2E (C) + `pixi run python -m pytest server/tests/django/test_vista_levantamiento.py -q` |
| 3 | `test_vista_levantamiento.py:180-181` | Corregir el comentario y dejar la regex en `Subido por fx-coordinador · `. Agregar un caso con `creado_por=None` que espere «sin dato» (`vistas.py:187`) | Los 2 casos pasan. El negativo falla si se quita el `else SIN_DATO` | ídem pytest |
| 4 | E2E T9-14 | Comparar contra la sonda GrayText (punto b) | El test pasa y falla si se quita `color:GrayText` de `:695` | E2E (C) |

- **(C)** = la matriz de 18 capturas regenerada.
- Después: `/verificar-cambios`, el subagente `reviewer` y el cierre T10: `docs/INFORME_ENCARGO13.md` (o el informe G-V1 que corresponda) y `knowledge/ESTADO.md`.
- **Coordenadas, unidades y precisión:** ningún efecto. No se toca `formato.py`; los golden siguen siendo `test_formato.py` y la regla 8.
- **Contratos:** ninguno.

## Qué NO afirmar
- Que la página «cumple WCAG» o que «funciona en alto contraste real»: solo se probó la emulación de Chrome.
- El RGB real de GrayText, o que el tono rojizo salga en Windows con alto contraste real: es NV.
- Que el paso de fila mide exactamente 24 px o que la tabla mide 1248 px: los medí a ojo.
- «Sin regresiones», ni que el diff completo bcced3a..HEAD esté revisado: leí el estado actual de los archivos, no el diff.
- Que las capturas tengan datos reales: son FIXTURE.

**Archivos revisados:**
- `D:\I+D\APP-INTERNA-gestion\docs\ux\FICHA_GESTION_VISUAL_T9_CORRECCIONES.md`
- `D:\I+D\APP-INTERNA-gestion\server\core\static\ui\gestion.css`
- `D:\I+D\APP-INTERNA-gestion\server\core\templates\core\_cajetin.html`
- `D:\I+D\APP-INTERNA-gestion\server\topografia\templates\topografia\levantamiento.html`
- `D:\I+D\APP-INTERNA-gestion\server\topografia\templates\topografia\_control.html`
- `D:\I+D\APP-INTERNA-gestion\server\topografia\templates\topografia\_georreferencia.html`
- `D:\I+D\APP-INTERNA-gestion\server\topografia\presentacion.py`
- `D:\I+D\APP-INTERNA-gestion\server\topografia\management\commands\sembrar_topo_fx.py`
- `D:\I+D\APP-INTERNA-gestion\server\tests\django\test_vista_levantamiento.py`
- Capturas en `D:\I+D\APP-INTERNA-gestion\web-viewer\capturas\gestion\`
