> Consolida fichas ya aprobadas (U1 a U7, K5). Autor: Opus 5.6.

## Ficha E28

**Encargo 28 · Sistema visual D (corte 1), consolidada.** Opus 5.6 · 2026-12-22 · ejecuta Sonnet 5.6.

- **Reemplaza como guía de trabajo** a `FICHA_E28_SISTEMA_VISUAL_D.md`, `FICHA_D2_contraste` (parte A) y `FICHA_D2_barra` (la parte A manda). Las maquetas D2 siguen siendo la referencia visual.
- **Aprobaciones:** U1 a U7 constan en esas fichas. K1 a K5 y la precisión del ADR 0040 están aprobadas según el coordinador; regístralo así en el informe.
- **Verificación:** leí el código, pero no ejecuté nada. Los contrastes y anchos marcados [E] los mide Sonnet.

### 1. Alcance

**Objetivo:** tokens D2, IBM Plex, cabecera tinta, barra lateral y línea de marco en gestión. El visor recibe solo paleta y fuentes.

**Fuera:**
- Rutas, ingreso, salida y permisos nuevos. El anónimo y el Mandante siguen en 403.
- Densidad, cajetín, franjas, fondos de estado y tarjetas (corte 3).
- Escena de ingreso, cadena y plano (D2 parte B).
- Disposición del visor y S4.
- `contracts/`, `server/jej_kernel/` y `web-viewer/src/geo-core/`.

### 2. Correcciones a las fichas de origen

| # | Hecho | Qué se hace |
|---|---|---|
| C1 | [H] `--text-subtle` ya existe (`tokens.css:18`) | Se cambia su valor; no se crea |
| C2 | [E] `--border-panel` claro da 2,61 contra `--bg`. `levantamiento.spec.ts:49-52` exige ≥ 3 en `.tabla-region` y `.cajetin` | Ambos conservan `--border-strong`. `--border-panel` va en barra, cabecera, `.vacio` y `.error-pagina`. **La prueba no se relaja** |
| C3 | [H] El auditor solo acepta pesos 400 y 600 (`e2e/legibilidad.ts:56`); el ADR 0046 aprueba 500 en gestión | Opción `pesos` en `auditar()`; por defecto sigue 400/600 para el visor |
| C4 | [E] Con la barra, cinco columnas de cajetín no caben a 1024 px | El corte de `.cajetin` y `.cifras` pasa de `60rem` a `73rem` (60 + 13 de barra) |
| C5 | [H] `test_estaticos.py:20` omite pruebas si falta el paquete `inter` | Apuntar a `ibm-plex-sans`; si no, se omitirían en silencio |
| C6 | [H] `gestion.css` no admite `rgb()` | La sombra de la maqueta entra como token `--elev-panel` |
| C7 | [H] La clase `.estado` lleva fondo y la miden las pruebas de E27 | Barra y línea de marco usan clases propias, sin fondo de estado |

### 3. Rama local

**Requisito:** E27 en verde. Trabajar en un worktree aparte, sin tocar los cambios sin commit de la raíz.

```powershell
git fetch origin
git status --short                      # debe salir vacío
git switch -c encargo-28-local encargo-28-sistema-visual-d
git merge --no-ff encargo-27-estados-gestion
git merge --no-ff origin/main           # puede decir "Already up to date"
git merge-base --is-ancestor origin/main HEAD; $LASTEXITCODE                  # 0
git merge-base --is-ancestor encargo-27-estados-gestion HEAD; $LASTEXITCODE   # 0
```

- **Conflictos previsibles:** `knowledge/ESTADO.md` y el índice de ADR; conservar ambas entradas. Si el conflicto es de código, detenerse.
- Sin rebase, push ni PR. Un commit por tarea, con sus pruebas actualizadas.
- Cuando E27 se fusione, integrar `origin/main` otra vez y repetir toda la verificación antes del PR.

### 4. Tokens finales

| Token | Claro | Oscuro |
|---|---|---|
| `--bg` | `#e6ecf2` | `#0a0e13` |
| `--surface` | `#ffffff` | `#1a222b` |
| `--surface-2`, `--zebra` | `#eef2f6` | `#212b36` |
| `--surface-3`, `--hover-bg` | `#d0dae4` | `#2a3643` |
| `--border`, `--divisor`, `--pulsado-bg` | `#bcc7d2` | `#3d4b5a` |
| `--border-panel` (nuevo) | `#8494a5` | `#5f7183` |
| `--border-strong` | `#566475` | `#8e9dad` |
| `--sel-bg` | `#c7ddf0` | `#1b3d5a` |
| `--header` | `#14293d` | `#16324a` |
| `--text` | `#0e1721` | `#f2f5f8` |
| `--text-muted` | `#33404e` | `#c3cdd8` |
| `--text-subtle` | `#465462` | `#aebac7` |
| `--primary`, `--focus`, `--sel-borde`, `--tab-activa`, `--divisor-activo` | `#155a8f` | `#7fc4f2` |
| `--on-primary` | `#ffffff` | `#08141f` |
| `--focus-halo` | `#ffffff` | `#171c22` |
| `--aviso-fg` | `#743d00` | `#ffc46b` |
| `--ok-fg` | `#0f5535` | `#7fddaa` |
| `--error-fg` | `#961f17` | `#ffaca3` |
| `--accent-text` | `#125f54` | sin cambio |
| `--info-fg` | `#134fb8` | sin cambio |
| `--elev-panel` (nuevo) | `0 1px 2px rgb(14 23 33 / 16%), 0 3px 8px rgb(14 23 33 / 7%)` | `0 1px 2px rgb(0 0 0 / 50%)` |

- **Tamaños:** `--fs-22: 1.375rem`, `--fs-mono: 0.78125rem`, `--h-cabecera: 2.75rem`, `--h-marco: 1.75rem`, `--w-menu-proy: 13rem`, `--w-menu-riel: 4.5rem`. En táctil, cabecera `3rem` y marco `2.75rem`.
- **Fuentes:** `--font-ui` y `--font-marca` usan IBM Plex Sans; `--font-mono`, IBM Plex Mono. Se conservan los respaldos del sistema.
- **No cambian:** `--on-header*`, `--carga-barra`, `--tooltip-*`, `--lienzo*`, `--escena-*`, `--viewcube-*`, `--cat-*`, `--cmp-*`, `--deshabilitado-fg`, `--accent`, `--info-bg` ni los demás fondos `--*-bg` de estado.

### 5. Tareas

Orden: T0 → T1 → T2 → T3 → T4 → S1 → S2 → S3 → T5 → T6. Los E2E nunca corren en paralelo.

**T0 · Línea base**
- Registrar commit y conteos sobre la rama ya integrada.
- **Comando:** `pixi run lint; pixi run test; pixi run e2e-gestion; pixi run e2e-visor`
- **Criterio:** todo en verde. Si algo está rojo, detenerse e informar; no reintentar hasta que pase.

**T1 · Documentos**
- Lo original ya está en `f5946cc`. Falta guardar esta ficha, sin rutas locales.
- **Archivo:** `docs/ux/FICHA_E28_CONSOLIDADA.md`.
- **Criterio:** la ficha no contiene rutas locales y las pruebas de documentos pasan.
- **Negativo:** agregar una ruta con letra de unidad a la ficha hace que `rg` la encuentre.
- **Comando:** `pixi run python -m pytest server/tests/docs -q; rg -n "[A-Z]:[\\/]" docs/ux/FICHA_E28_CONSOLIDADA.md`. La única coincidencia admitida es el ejemplo del punto anterior y el comando de §3; al guardarla, reemplazarlos por texto genérico.

**T2 · Fuentes, licencia y logo**
- **Archivos:**
  - `web-viewer/{package.json,package-lock.json}`, `web-viewer/src/ui/fuentes.ts`
  - nuevo `web-viewer/public/licencias/OFL-IBM-Plex.txt`
  - `scripts/sync_estaticos.py`, `server/tests/ui/test_estaticos.py`
  - `server/core/static/ui/gestion.css` (`@font-face`), `web-viewer/src/ui/tokens.css` (solo familias)
  - `web-viewer/e2e/{tipografia,sin-cdn,titulos,tooltip}.spec.ts`
  - `docs/VERSIONES.md`, `LICENSE-NOTICES`
- **Cambios:**
  - `@fontsource/ibm-plex-sans` 5.3.1 y `@fontsource/ibm-plex-mono` 5.3.2, exactas. Retirar Inter, Space Grotesk y JetBrains Mono.
  - Gestión: Sans 400/500/600 y Mono 400/500. Visor: Sans 400/600 y Mono 400.
  - `sync_estaticos` copia también el `LICENSE` de cada paquete y los dos íconos LD. Se conservan los cuatro íconos propios de E27.
- **Criterio:** 5 `woff2` en gestión, 3 en el visor y licencia en ambos. «111111» y «000000» difieren < 0,01 px en cada peso de Sans.
- **Negativos:** sin `LICENSE`, la sincronización falla. «iiiiii» y «MMMMMM» sí difieren; reemplaza el negativo «sin tnum», que en Plex puede no aplicar (NV).
- **Comando:** `pixi run sync-estaticos; pixi run python -m pytest server/tests/ui/test_estaticos.py -q; pixi run e2e-visor`

**T3 · Tokens**
- **Archivos:**
  - `web-viewer/src/ui/tokens.css`, `web-viewer/src/ui/estilos.css` (solo `.marca`: 700 → 600)
  - `web-viewer/test/{contraste,contraste-roles,tipografia}.test.ts`
  - `server/tests/ui/test_contraste_estados.py`
- **Cambio:** los valores de §4 en el bloque claro y en los dos oscuros.
- **Criterio:**
  - Texto ≥ 4,5 sobre `--bg`, las tres superficies y `--sel-bg`, incluidos los colores de estado y `--accent-text`.
  - `--text-muted` ≥ 7 sobre panel y `--surface-3`.
  - `--border-strong` ≥ 3 en todas las superficies; `--border-panel` ≥ 3 sobre panel.
  - Panel contra fondo ≥ 1,15 y contra `--surface-3` ≥ 1,30.
- **Negativos:** fallan `#808080` como texto, `--accent-text: #1a7568` en claro, `--border-strong: #a0aab5` y alterar un solo bloque oscuro.
- Medir `--focus-halo` oscuro sobre la nueva superficie e informarlo, sin cambiarlo.
- **Comando:** `pixi run test`

**T4 · Cabecera y paneles**
- **Archivos:**
  - `server/core/templates/base.html`, nuevo `core/_cabecera.html`
  - `server/topografia/templates/topografia/levantamiento.html`
  - `server/core/static/ui/gestion.{css,js}`
  - nuevo `server/tests/django/test_navegacion_d.py`, `server/tests/ui/test_css_gestion.py`
  - `web-viewer/e2e/legibilidad.ts`, `web-viewer/e2e-gestion/levantamiento.spec.ts`
- **Cabecera:**
  - 44 px, fondo `--header`, borde inferior `--border-panel`.
  - `LD_icono_oscuro.svg` en ambos temas, porque el fondo siempre es oscuro. Es el que ya usa el visor (`index.html:13`).
  - Texto «Levantamiento Digital». El `<title>` no cambia.
  - Las migas pasan de la página a la cabecera. Lo que no tiene ruta va como texto.
  - `<details>` de usuario con tema y densidad, mismos `id`. Su panel usa `--surface`, `--text` y `--border-strong`. Sin «Salir» ni «Perfil».
- **Paneles:**
  - `--elev-panel` solo en `.tabla-region`, `.cajetin`, `.vacio` y `.error-pagina`. Las tarjetas de cifras siguen sin sombra.
  - Encabezado de sección en `--surface-2`.
  - `th` de encabezado con `--surface-3`, peso 600 y `--text-muted`.
- **Tipografía:** `h1` en `--fs-22`; `.num` y `.mono` en `--font-mono`, y `--fs-mono` salvo donde ya hay un tamaño específico, como las cifras de 24 px.
- **Criterio:** alto de 44 px a 1280; foco sobre la cabecera ≥ 3:1 con `--on-header`; cero literales de color fuera de `tokens.css`.
- **Negativos:** foco `--primary` sobre `--header` claro falla; 403 y 404 no muestran nombre ni código del proyecto; un peso 700 inyectado se detecta.
- **Comando:** `pixi run python -m pytest server/tests/django/test_navegacion_d.py server/tests/ui -q; pixi run e2e-gestion`

**S1 · Catálogo y datos de la barra**
- **Archivos:** nuevo `server/core/modulos.py`, `server/topografia/{presentacion,vistas}.py`, nuevo `server/tests/django/test_barra_lateral.py`.
- **Catálogo:** zona, orden, ruta y acción. **Primero se resuelve la ruta y después el rol**, porque `visor.ver` no existe y lanza `AccionDesconocida`.
- **Nombres de ruta fijados:** `portal:inicio`, `portal:resumen`, `topografia:lista`, `topografia:levantamiento`. Lo que no resuelve no aparece.
- **Orden de secciones:** Resumen, Topografía, Visor 3D, Personas.
- **`levantamientos_por_georreferencia()`:**
  - Grupos «NO validada» y «Validada», cada uno por `-creado_en, -pk`, con nombre, código y tipo.
  - Conteo = total real del grupo. Máximo seis filas entre ambos (FIXTURE), siempre con el actual incluido.
  - Sin marco va en «NO validada». Un grupo vacío no se muestra.
  - Solo no archivados; si el actual lo está, aparece con «Archivado».
  - «Ver todos ({n})» solo si existe `topografia:lista`.
- **En este corte** la barra muestra solo proyecto (nombre, código y rol) y levantamientos. Sin «Cambiar» ni título «Topografía», porque no tienen destino.
- **Criterio:** matriz de 8 roles, sin membresía y Dirección global contra una tabla escrita a mano; mismas consultas con 1 y con 10 levantamientos.
- **Negativos:**
  - Una ruta inexistente no genera enlace ni error 500.
  - El Mandante no recibe Topografía, Visor ni Personas.
  - Solo `EPSG_VALIDADO` cae en «Validada».
  - Un levantamiento de otro proyecto no aparece.
- **Comando:** `pixi run python -m pytest server/tests/django/test_barra_lateral.py -q`

**S2 · Plantilla y estilo de la barra**
- **Archivos:**
  - nuevos `core/_menu.html` y `core/_menu_levantamientos.html`; `base.html`, `gestion.css`
  - `scripts/sync_estaticos.py`, `server/tests/ui/{test_estaticos,test_css_gestion}.py`
  - `docs/ux/GLOSARIO_UI.md`, `server/tests/django/test_vista_levantamiento.py`
  - `web-viewer/e2e-gestion/correcciones-t9.spec.ts`
- **Medidas:**
  - 208 px desplegada y 72 px plegada, con rótulo visible de 12 px, única excepción al mínimo de 13.
  - Nombre 14/20 primero, hasta 3 líneas y sin sangría. Debajo, código y tipo en mono 13/18.
  - Filas ≥ 36 px, 16 px entre grupos, íconos de 20 px con trazo de 1,75.
- **Página actual:** fondo de panel, barra de acento de 3 px, peso 600 y un solo `aria-current="page"` dentro de la barra.
- **Íconos Tabler** según las siluetas de la maqueta: Resumen, hoja con líneas; Topografía, dos cerros; Plegar, doble flecha sin marco.
- El relleno de `main` sigue en 16 px; con 20 px la tabla podría bajar de 1024 px. Aplicar C4.
- **Criterio:** enlaces ≥ 11:1 y secundarios ≥ 7:1 sobre `--surface-3`; «Nube FX patio norte» y «Ortomosaico FX acceso» completos a 208 px.
- **Negativos:**
  - `white-space: nowrap` hace fallar la prueba de nombres.
  - Repetir un trazo entre dos íconos falla.
  - 403 y 404 no contienen nombre, código ni levantamientos. Como no hay Inicio ni Ayuda, tampoco muestran una barra vacía ni «Menú».
- **Comando:** `pixi run sync-estaticos; pixi run python -m pytest server/tests/ui server/tests/django -q; pixi run e2e-gestion`

**S3 · Plegado, móvil y teclado**
- **Archivos:** `server/core/static/ui/gestion.js`, `gestion.css`, nuevo `web-viewer/e2e-gestion/barra-lateral.spec.ts`.
- **Plegado:** `localStorage["jej.menu/1"]` se aplica antes de pintar. «Plegar» aparece solo si hay secciones con enlace, así que en este corte no aparece ni parte plegada.
- **Bajo 60rem:**
  - El mismo `<nav>` pasa a un `<dialog>` modal de `min(20rem, 85vw)`.
  - «Menú» lleva `aria-expanded`. Esc cierra y devuelve el foco.
  - Filas ≥ 44 px en táctil.
- **General:** la lista se desplaza por separado. Sin JS, la barra queda desplegada, y apilada bajo 60rem. Son enlaces normales, sin `role="menu"` ni rótulo emergente.
- **Criterio:**
  - Sin desborde a 360, 640, 1024 y 1280, ni con zoom de 200 %.
  - axe sin violaciones en ambos temas; elemento activo distinguible en `forced-colors`.
  - Dos nombres que solo difieren al final se distinguen en tres líneas.
  - Ningún rótulo plegado se corta, con Plex ni con respaldo.
- Los nombres largos y las cuatro secciones se inyectan en el DOM de la prueba; no se cambia la siembra.
- **Negativos:** un valor inválido en `localStorage` no rompe la página; con el panel abierto, Tab no llega al contenido; quitar el nombre de un ícono falla.
- **Comando:** `pixi run e2e-gestion`

**T5 · Línea de marco**
- **Archivos:** nuevo `core/_linea_marco.html`, `server/topografia/{presentacion,vistas}.py`, `levantamiento.html`, `gestion.css`, nuevo `server/tests/django/test_linea_marco.py`.
- **Contenido:** marco, EPSG, datum vertical, unidad y georreferencia. Lo ausente o «PENDIENTE» se lee «sin dato».
- **Función:** `linea_marco(lev, marco, marco_coord=None)`. El estado sale de `estado_georref`, es **siempre el del propio levantamiento** y enlaza a `?pestana=georreferencia`.
- **Pestaña Control de un vinculado:** las coordenadas mostradas son `destino_m`. Por eso marco, EPSG, datum y unidad describen `marco.vinculo.marco_destino`, con unidad en metros.
- **Fuente:** nunca leer el EPSG de `cabecera_archivo`.
- **Presentación:**
  - 28 px, fija al pie, con `scroll-padding`. A 360 px usa varias líneas, con el estado primero.
  - Sin franja achurada ni fondo de estado: ícono con color y palabra.
  - La posición fija la da el contenedor, para reutilizar el parcial en Inicio sin fijarlo.
- **Criterio:** correcta en los seis estados y sin marco; visible al inicio y al final del desplazamiento; no tapa el foco.
- **Negativos:**
  - Solo `EPSG_VALIDADO` dice «Georreferencia validada», aunque el control esté en tolerancia.
  - Sin EPSG se lee «sin dato».
  - En Control de LEV-2, usar el marco propio hace fallar la prueba.
- **Comando:** `pixi run python -m pytest server/tests/django/test_linea_marco.py -q; pixi run e2e-gestion`

**T6 · E2E y capturas**
- **Archivos:** nuevo `web-viewer/e2e-gestion/sistema-d.spec.ts`.
- **Capturas**, en claro y oscuro, a 360×800 y 1280×800:
  - Resumen y Control con `fx-topografo`.
  - Panel abierto a 360.
  - Nombres largos inyectados.
  - 403 del Mandante.
  - Visor.
  - `forced-colors` a 1280.
- **Administrador:** sin captura. Su barra solo cambia el rol y ya la cubre S1.
- **Criterio:** `document.fonts` informa Plex; 0 solicitudes externas; axe sin violaciones; ningún foco tapado; `--cat-*` y `--cmp-*` medidos de nuevo sobre el panel oscuro.
- **Negativo:** al bloquear los `woff2`, la detección de Plex falla.
- **Comando:** `pixi run e2e-gestion; pixi run e2e-visor`

### 6. Pruebas existentes que cambian

Los números de línea pueden correrse al integrar.

| Prueba | Cambio | Tarea |
|---|---|---|
| `contraste.test.ts:121-124` | Valores D2, incluido `header` | T3 |
| `contraste-roles.test.ts:34-45` | `--accent-text` y estados permitidos en superficies; `--accent` sigue prohibido y se vuelve a medir ([E] 2,95) | T3 |
| `tipografia.test.ts:40,61,80` | Marca 600, escala con 22; 700 se rechaza también en `.marca` | T3 |
| `e2e/tipografia.spec.ts` | Plex y cifras de ancho uniforme | T2 |
| `e2e/sin-cdn.spec.ts:33` | De 4 a 3 fuentes | T2 |
| `e2e/titulos.spec.ts:98`, `tooltip.spec.ts:27,32` | Plex Mono | T2 |
| `test_estaticos.py:20,48-76,104-110` | Paquete, licencias, íconos y conteos | T2, S2 |
| `levantamiento.spec.ts:47,96,192` | Pesos con 500, orden de Tab, abrir el menú de usuario | T4 |
| `test_vista_levantamiento.py:595` | `aria-current` de 2 a 3 | S2 |
| `correcciones-t9.spec.ts:111-119` | Tabla y su negativo, de 1240 a 1024 px | S2 |
| `e2e/ux.spec.ts:223-246` (UX-8) | Cabecera D2: oscuro `rgb(22, 50, 74)` y claro `rgb(20, 41, 61)`; se agrega `data-tema="oscuro"` tras recargar. Omitida en la versión inicial; aprobada por Opus el 2026-12-23 | T3 |

`estados-e27.spec.ts:262` **no cambia**: ya espera `--header`. Cualquier otra falla se informa; no se ajusta el valor esperado.

### 7. Coordenadas y contratos

Sin efecto en coordenadas, unidades ni precisión, y sin migraciones. Lo cubren `geo.test.ts` y `picking.spec.ts` (±1 mm), sin cambios. Este comando debe salir vacío:

`git diff --stat origin/main -- contracts server/jej_kernel web-viewer/src/geo-core`

### 8. Detenerse y volver a Opus si

- E27 o la línea base están en rojo.
- Las cifras de Plex Sans no tienen ancho uniforme.
- La barra de estado del visor pasa a dos líneas o cambia el tamaño del lienzo.
- Un par de contraste no cumple, o una categoría del visor pierde legibilidad.
- La cabecera tinta afecta el logo o los íconos del visor.
- El estado de georreferencia obliga a una consulta por levantamiento.
- El plegado produce un salto visible al cargar.
- Con Plex, un nombre de prueba supera tres líneas o un rótulo se corta.
- Falta una definición de diseño.

### 9. Pendiente de revisión visual

Sonnet no da por aprobado nada de esta lista. Opus revisa las capturas y el usuario decide.

1. Cabecera tinta y logo, en ambos temas.
2. Barra desplegada y panel a 360 px, con nombres normales y largos.
3. Línea de marco en Resumen y en Control, donde describe el marco de destino.
4. **Borde de tablas y cajetín (C2):** queda más marcado que en la maqueta.
5. Cajetín en dos columnas entre 960 y 1168 px (C4).
6. Visor recoloreado y categorías sobre panel oscuro.
7. `--focus-halo` oscuro y `forced-colors`.
8. Barra plegada de 72 px: aquí solo se prueba con secciones inyectadas; se revisa de verdad en el corte 2.

### 10. Cierre y reversión

- **Cierre local:** `/verificar-cambios`, `reviewer`, `docs/INFORME_ENCARGO28.md` y `knowledge/ESTADO.md`. El estado queda como «implementado en rama local, pendiente de revisión visual y de fusión de E27».
- El informe incluye modelo ejecutor, commits, conteos reales, contrastes medidos y desviaciones. No afirmar cumplimiento WCAG global ni «sin regresiones».
- **Requiere aprobación del usuario:** fusionar E27, y el push, PR y fusión de E28.
- **Reversión:** `git revert` de T6 a T2 y luego `pixi run sync-estaticos`.

**Archivos de origen**
- `docs\ux\FICHA_E28_SISTEMA_VISUAL_D.md`
- `docs\ux\FICHA_D2_contraste_2026-12-22.md`
- `docs\ux\FICHA_D2_barra_2026-12-22.md`
- `docs\ux\maqueta_D2_2026-12-22.html`
- `docs\ux\maqueta_D2_barra_2026-12-22.html`

## Pendientes heredados de la revisión de E27 (no bloquean su PR)
1. Un máximo nulo mostraría «sin dato» con el peso de una cifra (`gestion.css`, reglas `.sin-dato` y `.cifras`).
2. «3 versiónes» debe decir «versiones» (`topografia/_georreferencia.html`; ya estaba en `main`).
3. A 360 px, «Siguiente paso» queda cortado en Resumen.
4. Un «· sin dato» unido a la persona no recibe el tono neutro (`topografia/vistas.py`).
5. Falta captura de Control con «Fuera de la tolerancia» y con una cifra «sin dato».
6. El comentario de `core/estados.py` dice «ícono Tabler», pero cuatro íconos son propios.
