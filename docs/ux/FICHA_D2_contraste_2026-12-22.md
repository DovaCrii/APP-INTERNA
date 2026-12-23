> APROBADA por el usuario el 2026-12-22: U4 = A, U5 = A, U6 = A, con la enmienda al ADR 0046. Autor: Opus 5.6.


# Maqueta D2: más contraste y carácter técnico

No rendericé la maqueta ni ejecuté pruebas. Los contrastes son [E], calculados a mano con la fórmula WCAG, y Sonnet debe medirlos.

**Propuesta:**
- **Contraste:** cabecera color tinta, tres planos de superficie distinguibles, contornos definidos y texto más oscuro. IBM Plex y la jerarquía no cambian.
- **Ingreso:** dibujo isométrico lineal de nube, malla y cañería. Se traza una vez y queda quieto.
- **Inicio:** las tablas siguen arriba. El espacio vacío de abajo muestra el último levantamiento, con su cadena de estados y su plano de control.

## 1. Hallazgos (consultados el 22-12-2026)

| Fuente | Qué muestra | Qué tomo |
|---|---|---|
| [QGIS, diseñador de modelos](https://docs.qgis.org/4.2/en/docs/user_manual/processing/modeler.html) (act. 24-11-2026) | Flujo de elementos enlazados, con conteos reales en los enlaces | Cadena de etapas con estado y conteo del servidor |
| [Cesium ion](https://cesium.com/learn/ion/uploading-data-with-the-asset-importer/) (sin fecha) | Estados finales explícitos: `COMPLETE`, `ERROR`, `DATA_ERROR` | Un fallo se ve en la cadena, no se suaviza |
| [ArcGIS Reality Studio](https://www.esri.com/arcgis-blog/products/arcgisrealitystudio/imagery/measuring-and-managing-control-points-efficiently-in-arcgis-reality-studio) (fecha NV) ¹ | Puntos de control y comprobación sobre un mapa | Plano vectorial pequeño |
| [Propeller](https://www.propelleraero.com/blog/how-to-use-survey-checkpoints-to-validate-drone-data-accuracy/) (10-09-2020) | Comprobación separada del ajuste | Símbolos distintos: triángulo y círculo |
| [Linear](https://linear.app/blog/how-we-redesigned-the-linear-ui) (28-03-2024) | Más contraste, apariencia neutra y acento limitado | Profundidad con neutros, no con más colores |
| [web.dev](https://web.dev/articles/animations-guide) (sin fecha) | `transform` y `opacity` son las propiedades baratas de animar | Base del movimiento |
| [WCAG 2.2.2](https://www.w3.org/WAI/WCAG21/Understanding/pause-stop-hide.html) y [1.4.11](https://www.w3.org/WAI/WCAG21/Understanding/non-text-contrast.html) (act. 16-11-2026) | Pausa si el movimiento pasa de 5 s; 3:1 en controles y gráficos informativos | Todo termina antes de 2 s |

¹ La página respondió 403; leí solo el resumen del buscador. No encontré evidencia útil sobre los ingresos de Speckle, Rerun o Trimble Connect.

## 2. Criterio: qué informa y qué decora

| Elemento | Tipo | Dato que lo alimenta |
|---|---|---|
| Dibujo del ingreso | **Decorativo**, rotulado en pantalla | Ninguno |
| Dibujos de cada etapa | **Decorativos**, `aria-hidden` | Ninguno |
| Registro | Informa | `Levantamiento.creado_en` |
| Georreferencia | Informa | `MarcoLevantamiento.estado` vigente |
| Control | Informa | `puntos_control()`: comprobaciones dentro de tolerancia |
| Derivados | Informa | Conteo de `DerivadoTopo.estado`; manda el peor |
| Visor | Informa | Ilustrativo en la maqueta. En producción, «No disponible» hasta el corte 7 |
| Plano de control | Informa | `destino_m` y residuos del vínculo; la flecha va sin escala |

La línea entre etapas es continua solo si la etapa anterior está correcta. Así, un control en tolerancia no aparenta validar la georreferencia.

## 3. Tokens antes → después

Aplican a gestión y visor. Cada celda muestra el color y, entre paréntesis, su contraste.

**Superficies y contornos**

| Token (contraste medido contra) | Claro | Oscuro |
|---|---|---|
| `--bg` (panel) | `#f3f5f7` (1,09) → `#e6ecf2` (**1,19**) | `#101418` (1,08) → `#0a0e13` (**1,20**) |
| `--surface` | `#ffffff`, igual | `#171c22` → `#1a222b` |
| `--surface-2`, `--zebra` (panel) | `#f8f9fb` (1,06) → `#eef2f6` (**1,12**) | `#1d242c` → `#212b36` (1,12) |
| `--surface-3`, `--hover-bg`: menú y encabezados (panel) | `#e9edf1` (1,18) → `#d0dae4` (**1,42**) | `#262e38` (1,25) → `#2a3643` (**1,31**) |
| `--border`, `--divisor`, `--pulsado-bg` (panel) | `#dce1e7` (1,32) → `#bcc7d2` (**1,72**) | `#2e3843` (1,44) → `#3d4b5a` (**1,80**) |
| `--border-panel`, nuevo (panel) | usaba `--border` (1,32) → `#8494a5` (**3,11**) | (1,44) → `#5f7183` (**3,19**) |
| `--border-strong`, controles (panel) | `#758291` (3,92) → `#566475` (**6,04**) | `#76838f` (4,42) → `#8e9dad` (**5,79**) |
| `--sel-bg` (panel) | `#e3eef7` (1,18) → `#c7ddf0` (**1,40**) | `#1e3345` (1,32) → `#1b3d5a` (**1,42**) |
| `--header` (texto blanco) | cabecera blanca → `#14293d` (**14,9**) | cabecera de panel → `#16324a` (**13,2**) |

**Texto, acento y estados** (contraste sobre panel / sobre `--surface-3`)

| Token | Claro | Oscuro |
|---|---|---|
| `--text` | `#16202b` (16,5 / 14,0) → `#0e1721` (**18,0** / 12,7) | `#e4e9ee` (14,0 / 11,2) → `#f2f5f8` (**14,7** / 11,2) |
| `--text-muted` | `#4b5766` (7,4 / 6,3) → `#33404e` (**10,6 / 7,5**) | `#a5b0bc` (7,8 / 6,2) → `#c3cdd8` (**10,0 / 7,6**) |
| `--text-subtle` | `#5b6776` (5,8 / 4,9) → `#465462` (**7,8 / 5,5**) | `#97a3b0` (6,7 / 5,3) → `#aebac7` (**8,1 / 6,2**) |
| `--primary` y derivados | `#1f6fa8` (5,4 / 4,6) → `#155a8f` (**7,3 / 5,1**) | `#6db7e8` (7,8 / 6,3) → `#7fc4f2` (**8,5 / 6,5**) |
| `--on-primary` (sobre acento) | `#ffffff` (5,4 → **7,3**) | `#0e1a24` (8,1) → `#08141f` (**9,8**) |
| `--aviso-fg` | `#8a4b00` (6,8 / 5,8) → `#743d00` (**8,7 / 6,2**) | `#f0b45a` (9,3 / 7,5) → `#ffc46b` (**10,2 / 7,8**) |
| `--ok-fg` | `#17663f` (7,0 / 5,9) → `#0f5535` (**8,9 / 6,3**) | `#6ccb98` (8,7 / 7,0) → `#7fddaa` (**9,8 / 7,5**) |
| `--error-fg` | `#ae2a1f` (6,7 / 5,7) → `#961f17` (**8,4 / 5,9**) | `#f49a90` (8,1 / 6,5) → `#ffaca3` (**8,9 / 6,8**) |
| `--accent-text` | `#1a7568` (— / 4,7) → `#125f54` (**7,5 / 5,3**) | sin cambio (— / 5,9) |
| `--info-fg` | `#175cd3` (6,0) → `#134fb8` (**7,4 / 5,2**) | sin cambio (— / 7,0) |

- El texto principal claro sobre el menú baja de 14,0 a 12,7 porque el menú se oscurece. Sigue muy sobre 4,5.
- `--accent-text` e `--info-fg` deben cambiar en claro: con los valores anteriores quedarían en 3,9 y 4,2 sobre el nuevo `--surface-3`.
- Los encabezados de tabla pasan a franja `--surface-3`, peso 600 y texto `--text-muted`.

### Enmienda al ADR 0046

Cambia valores ya aprobados, por lo que requiere su visto bueno. Texto propuesto:

> **Enmienda 2026-12-22, contraste y profundidad.** §1: se mantienen los neutros con un acento azul y se reemplazan los valores por la tabla D2. Se agrega `--border-panel`. §3: la cabecera de gestión usa `--header` (tinta), no `--surface`. Se agrega §8: los esquemas informativos usan solo datos del servidor y los decorativos se declaran como tales; toda animación es finita, dura menos de 2 s y respeta `prefers-reduced-motion`. No cambian §2, §4, §5 ni §6.

## 4. Maqueta

La barra superior es de revisión y no forma parte del producto. «Ver antes» muestra la maqueta D original.

(La maqueta está en el archivo .html adjunto.)

## 5. Ficha: contraste D2 y esquemas (Opus 5.6 · 2026-12-22)

### 5.1 Objetivo y encaje
- **Parte A, dentro de E28** (rama `encargo-28-sistema-visual-d`): tokens, contornos y cabecera. Modifica sus tareas T3, T4 y T6. Parte después de fusionar E24b y E27.
- **Parte B, corte 2** (ingreso e inicio): esquemas. Depende de la Parte A y de las rutas de ese corte, que necesita ficha propia. Estas tareas se suman a ella.
- **Fuera:** disposición del visor, `--lienzo*`, `--escena-*`, `--viewcube-*`, `--cat-*`, `--cmp-*`, vínculo entre levantamiento y modelo, y cambios al kit de marca.

### 5.2 Hechos y supuestos
- [H] `tokens.css` es común a gestión y visor, según la ficha E28. La Parte A recolorea ambos.
- [H] `_etapas()` en `server/topografia/vistas.py:102` ya arma registro, georreferencia, control y derivados.
- [H] `puntos_control()` en `server/topografia/presentacion.py:206` entrega E/N/EL y residuos solo si hay vínculo. En el caso A no hay coordenadas.
- [H] `FICHA_MOVIMIENTO_PORTADA_V2.md` tiene aprobada una intro de 4,8 s, más cargada que esta.
- [S] Los presupuestos de peso y tiempo son FIXTURE de interfaz.

### 5.3 Decisiones del usuario

| # | Opciones | Recomendación | Bloquea |
|---|---|---|---|
| **U4** Contraste | A: tabla D2 y enmienda al ADR 0046 · B: conservar los valores de E28 | **A** | T3 de E28 |
| **U5** Cabecera | A: tinta · B: clara, con borde definido | **A**; es lo que más separa los planos | T4 de E28 |
| **U6** Ingreso | A: esta escena breve reemplaza la intro de 4,8 s · B: mantener la aprobada | **A**; es más sobria y liviana | B1 |

### 5.4 Tareas

**A1 · Tokens** (reemplaza los valores de T3)
- **Archivos:** `web-viewer/src/ui/tokens.css`, `web-viewer/test/{contraste,contraste-roles}.test.ts`, `server/tests/ui/test_contraste_estados.py`, `docs/adr/0046-direccion-visual-d.md`.
- **Valores:** los de §3, en el bloque claro y en los dos bloques oscuros. Los fondos `--*-bg` de estado no cambian.
- **Criterio:**
  - Texto ≥ 4,5 sobre `--bg`, las tres superficies y `--sel-bg`; `--text-muted` ≥ 7 sobre panel y `--surface-3`.
  - `--border-strong` ≥ 3 sobre todas las superficies; `--border-panel` ≥ 3 sobre panel.
  - Panel contra fondo ≥ 1,15 y panel contra `--surface-3` ≥ 1,30.
- **Negativos:** restaurar `--accent-text: #1a7568` falla en claro; `--border-strong: #a0aab5` falla; alterar un solo bloque oscuro falla.
- **Comando:** `pixi run test`

**A2 · Aplicación en gestión** (se suma a T4)
- **Archivos:** `server/core/static/ui/gestion.css`, `server/core/templates/core/_cabecera.html`, `server/tests/ui/test_css_gestion.py`.
- **Cambios:**
  - Cabecera en `--header` y menú en `--surface-3`.
  - Paneles con `--border-panel` y encabezado en `--surface-2`.
  - `th` en `--surface-3`, peso 600.
  - Sombra corta solo en paneles, como en la maqueta.
- **Criterio:** cero hex fuera de `tokens.css`; el foco se ve sobre la cabecera con ≥ 3:1.
- **Negativo:** foco `--primary` sobre `--header` en claro falla; ahí se usa `--on-header`.
- **Comando:** `pixi run python -m pytest server/tests/ui -q`

**A3 · Capturas** (se suma a T6)
- **Alcance:** gestión y visor, en claro y oscuro, a 360×800 y 1280×800.
- **Cambios de prueba:** en `contraste.test.ts` y `estados-e27.spec.ts:262` la cabecera pasa a `--header`. Reemplaza lo indicado en E28 §2.6.
- **Criterio:** axe sin violaciones y categorías `--cat-*` y `--cmp-*` medidas de nuevo sobre el panel oscuro.
- **Comando:** `pixi run e2e-gestion; pixi run e2e-visor`, nunca en paralelo.

**B1 · Escena del ingreso** (U6, A1)
- **Archivos nuevos:** `scripts/gen_escena_ingreso.py`, `server/core/templates/core/_escena_ingreso.html`, `server/tests/ui/test_escena_ingreso.py`. También `gestion.css` y la plantilla de ingreso del corte 2.
- **Cambio:** portar `escena()` de la maqueta a un generador determinista. El producto sirve SVG estático, sin JS.
- **Criterio:**
  - Dos ejecuciones dan el mismo SHA-256; ≤ 25 kB sin comprimir, ≤ 60 nodos y 0 hex.
  - SVG con `aria-hidden="true"` y rótulo «Dibujo decorativo» visible.
  - Bajo 1024 px la escena se oculta y el formulario ocupa el ancho.
- **Negativo:** editar el SVG a mano hace fallar la comparación con el generador.
- **Comando:** `pixi run python -m pytest server/tests/ui/test_escena_ingreso.py -q`

**B2 · Cadena del último levantamiento** (corte 2)
- **Archivos:** `server/topografia/{presentacion,vistas}.py`, nuevo `server/topografia/templates/topografia/_cadena.html`, plantilla de Inicio, nuevo `server/tests/django/test_cadena.py`.
- **Selección:** levantamientos no archivados de proyectos donde el rol tiene `topo.ver`, por `-creado_en, -pk`.
- **Reglas:**
  - Reutilizar `estado_georref` y `puntos_control`, sin derivar estados nuevos.
  - Derivados: fallido, luego pendiente o en curso, luego terminado.
  - Control: `error` si alguna comprobación está fuera. En el caso A, mostrar solo el número de puntos.
  - Visor: «No disponible», con `MOTIVO_SIN_VISOR`, hasta el corte 7.
- **Criterio:** correcto en los seis estados de georreferencia, sin marco y sin derivados; lo ausente se lee «sin dato».
- **Negativos:**
  - Control en tolerancia con `VINCULADO` nunca muestra «validada» ni línea continua tras Georreferencia.
  - Un levantamiento de un proyecto ajeno no aparece.
  - El Mandante y quien no tiene levantamientos no ven el bloque.
- **Comando:** `pixi run python -m pytest server/tests/django/test_cadena.py -q`

**B3 · Plano de control** (B2)
- **Archivos:** nuevos `server/topografia/plano_svg.py`, `_plano_control.html` y `server/tests/django/test_plano_svg.py`.
- **Cambio:** SVG del servidor con la escala por extensión de E28 T1. El corte 3 lo reutiliza.
- **Criterio:** símbolos a ≥ 24 px del marco; `aria-label` con puntos y residuo; enlace a la tabla de control.
- **Negativos:** un solo punto o puntos coincidentes no dividen por cero; en el caso A se lee «Este control no incluye coordenadas»; intercambiar E y N falla.
- **Comando:** `pixi run python -m pytest server/tests/django/test_plano_svg.py -q`

**B4 · Movimiento, rendimiento y accesibilidad** (B1 a B3)
- **Archivos:** `gestion.css`, nuevo `web-viewer/e2e-gestion/esquemas-d2.spec.ts`.
- **Reglas:** solo `opacity`, `transform` y, en los dos trazos de la cañería, `stroke-dash*`. Sin repetición.
- **Criterio:**
  - Ninguna animación en curso a los 2500 ms y ≤ 15 por pantalla.
  - Ninguna tarea larga > 50 ms durante la animación y CLS 0.
  - Con `reduced-motion`, 0 animaciones y dibujo completo.
  - Formulario usable desde el inicio; 0 solicitudes externas; axe sin violaciones; sin desborde a 360 px ni con zoom de 200 %.
- **Negativo:** una animación `infinite` hace fallar la prueba.
- **Comando:** `pixi run e2e-gestion`

### 5.5 Coordenadas y contratos
Sin efecto en coordenadas, unidades ni precisión almacenadas: el plano solo convierte a píxeles para dibujar. No toca `contracts/`, `reglas.py` ni `geo-core`. Lo cubren `geo.test.ts` y `picking.spec.ts`, sin cambios.

### 5.6 Riesgos: detenerse y volver a Opus si
- Un par de contraste no cumple o una categoría del visor pierde legibilidad.
- La cabecera tinta afecta el logo o los íconos del visor.
- La cadena no cabe a 1280 px. Bajo 1024 px debe pasar a lista vertical.
- El bloque de Inicio agrega consultas por cada levantamiento.

### 5.7 Cierre
`/verificar-cambios`, `reviewer`, revisión de capturas por Opus, informe del encargo y `knowledge/ESTADO.md`. No afirmar cumplimiento WCAG global. La reversión es un commit por tarea, sin migraciones.


**Archivos de referencia**
- `docs\ux\maqueta_D_2026-12-22.html`
- `docs\ux\FICHA_E28_SISTEMA_VISUAL_D.md`
- `docs\adr\0046-direccion-visual-d.md`
- `docs\ux\FICHA_MOVIMIENTO_PORTADA_V2.md`
- `web-viewer\src\ui\tokens.css`
- `server\topografia\presentacion.py`
- `server\topografia\vistas.py`
