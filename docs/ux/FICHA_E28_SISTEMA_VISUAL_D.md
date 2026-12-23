> Aprobada por el usuario el 2026-12-22 (dirección D). Autor: Opus 5.6.
> U1 a U3 aprobadas el 2026-12-22: el ADR 0046 quedó «aceptado»; el borrador de §1 se conserva como se redactó.

claude-opus-5-6

No ejecuté pruebas. Los contrastes y escalas nuevos son [E]; Sonnet los mide. En los bloques 1 y 2 las rutas son relativas, porque van al repo.

**Hallazgos que cambian el plan**
- [H] `tokens.css` es único para visor y gestión (`scripts/sync_estaticos.py:22`), así que cambiar la paleta también recolorea el visor.
- [H] No hay rutas HTML de Inicio ni de lista de levantamientos (`server/config/urls.py:14-20`). El menú del corte 1 tendrá un solo destino real.
- [H] El plano de control existe solo en la maqueta. Aquí se corrige la maqueta; el plano real va en el corte 3.
- [H] La maqueta tiene rutas `file:///` locales (líneas 14-18) y fuentes incrustadas. Hay que limpiarla antes de versionarla.
- [H] `DISENO_D` omite que también cambia el ADR 0027 §2 (densidad).

---

## 1. ADR: `docs/adr/0046-direccion-visual-d.md`

```markdown
# ADR 0046 — Dirección visual D: sobria y técnica

- Estado: propuesto
- Fecha: 2026-12-22
- Origen: `docs/ux/DISENO_D_2026-12-22.md`; el usuario aprobó la dirección D (solo apariencia)

## Contexto
Gestión y visor comparten `tokens.css`, con paleta Blue Marble, Inter,
Space Grotesk y JetBrains Mono. La georreferencia se muestra de formas
distintas y gestión no tiene navegación común.

## Decisión
1. Paleta neutra con un acento azul, en claro y oscuro. `tokens.css` sigue
   siendo el único origen de color.
2. IBM Plex Sans 400/500/600 para leer; IBM Plex Mono 400/500 para
   coordenadas, medidas y códigos. OFL-1.1, servidas localmente, sin CDN.
3. Gestión: cabecera de 44 px con migas, menú de 208 px y línea de marco de
   28 px. En táctil crecen.
4. La línea de marco muestra marco, EPSG, datum vertical, unidad y
   georreferencia en toda pantalla con coordenadas. No se oculta. Lo ausente
   se lee «sin dato».
5. Estado = ícono con color y palabra, sin fondo. FIXTURE = etiqueta neutra
   con cuadro rayado.
6. Densidad objetivo: filas de 30/38 px y controles de 32 px.
7. Aplicación por cortes. Lo no migrado conserva su regla anterior.

| ADR | Qué reemplaza | Corte |
|---|---|---|
| 0024 §1 | «Los valores de la ESPEC no se modifican» | 1 |
| 0024 §5 | Inter y Space Grotesk | 1 |
| 0027 §1 | Valores de los tokens v3; se mantiene la fuente única | 1 |
| 0027 §5 y §8 | Familias, pesos y mono solo para identificadores | 1 |
| 0027 §2 | Alturas de densidad | 3 gestión, 6 visor |
| 0027 §3 y §14 | Regiones, cinta y modo lienzo | 6 |
| 0035 §1 y §2 | «0 hex nuevos» y tipografía | 1 |
| 0035 §3 | Cajetín como único elemento distintivo | 1 agrega la línea; 3 lo retira |
| 0035 §4 | Franja achurada | 1 solo en la línea; 3 el resto |
| 0035, enmienda E27 | Fondos por estado, tarjetas e ícono FIXTURE | 3 |
| 0042 §4 | Franja del avance declarado: pasa a trazo segmentado | 8 |

Se mantienen: 0004, 0023, 0024 §2-4, §6 y §7, 0027 §4, §6, §7, §9-13, §15
y §16, 0035 §5 (D-NUM), 0040, 0042 §1-3 y 0043.

## Consecuencias
- Cambian todas las capturas y las pruebas que fijan colores o fuentes.
- Hasta el corte 6 el visor conserva cabecera, barra de estado y disposición.
- Sin efecto en coordenadas, unidades ni precisión.
- Reversible: sin migraciones ni contratos.
- No se afirma cumplimiento WCAG global ni «sin regresiones».

## Alternativas descartadas
- Tokens separados para gestión: rompen la fuente única.
- Cambiar todo el visor ahora: mezcla paleta con reescritura de interfaz.
- Fuentes por CDN: contradice los ADR 0024 y 0027.

## No decide
Creación de cuentas, vínculo levantamiento–modelo ni M4.
```

---

## 2. Ficha — Encargo 28: sistema visual D, corte 1

Opus 5.6 · 2026-12-22 · rama `encargo-28-sistema-visual-d`. [H] No encontré otro uso del número 28 en `docs/` ni `knowledge/`.

### 2.1 Objetivo y fuera de alcance
**Objetivo:** tokens, Plex, cabecera, menú y línea de marco en gestión; paleta y fuentes en el visor.

**Fuera:**
- Rutas nuevas, ingreso y salida.
- Densidad, cajetín, franjas, fondos de estado y tarjetas.
- Disposición del visor, `contracts/`, `reglas.py` y `geo-core`.

### 2.2 Hechos
- [H] npm, 22-12-2026: [`@fontsource/ibm-plex-sans` 5.3.1](https://registry.npmjs.org/@fontsource/ibm-plex-sans/latest) y [`ibm-plex-mono` 5.3.2](https://registry.npmjs.org/@fontsource/ibm-plex-mono/latest), ambas OFL-1.1.
- [H] E24b informa `e2e-visor` verde (447). E27 lo informa rojo, con una falla sin diagnóstico.
- NV: cifras de ancho uniforme en Plex Sans y conflictos entre ambas ramas.

### 2.3 Decisiones del usuario

| # | Opciones | Recomendación |
|---|---|---|
| U1 Base | A: fusionar E27 y E24b, y partir de `main` · B: rama local de integración | **A**, tras cerrar sus revisiones |
| U2 Visor | A: recibe paleta y fuentes ahora · B: todo en el corte 6, con tokens separados | **A**; B exige cambiar el ADR |
| U3 | Aceptar el ADR 0046 y los cambios de pruebas de §2.6 | **Sí** |

Sin U1 a U3 solo puede avanzar T1.

### 2.4 Tokens (T3)

| Token | Claro | Oscuro |
|---|---|---|
| `--bg` | `#f3f5f7` | `#101418` |
| `--surface` | `#ffffff` | `#171c22` |
| `--surface-2`, `--zebra` | `#f8f9fb` | `#1d242c` |
| `--surface-3`, `--hover-bg` | `#e9edf1` | `#262e38` |
| `--border`, `--divisor`, `--pulsado-bg` | `#dce1e7` | `#2e3843` |
| `--border-strong` | `#758291` | `#76838f` |
| `--text` | `#16202b` | `#e4e9ee` |
| `--text-muted` | `#4b5766` | `#a5b0bc` |
| `--text-subtle` (nuevo, [E] ≥ 4,8) | `#5b6776` | `#97a3b0` |
| `--primary`, `--focus`, `--sel-borde`, `--tab-activa`, `--divisor-activo` | `#1f6fa8` | `#6db7e8` |
| `--on-primary` | `#ffffff` | `#0e1a24` |
| `--focus-halo` | `#ffffff` | `#171c22` |
| `--sel-bg` | `#e3eef7` | `#1e3345` |
| `--aviso-fg` | `#8a4b00` | `#f0b45a` |
| `--ok-fg` | `#17663f` | `#6ccb98` |
| `--error-fg` | `#ae2a1f` | `#f49a90` |
| `--accent-text` | `#1a7568` | sin cambio |

- `--accent-text` cambia porque el actual daría cerca de 4,42 sobre el fondo nuevo [E].
- **Tamaños nuevos:** `--fs-22: 1.375rem`, `--fs-mono: 0.78125rem`, `--h-cabecera: 2.75rem`, `--w-menu-proy: 13rem`, `--h-marco: 1.75rem`. En táctil, cabecera 3rem y marco 2.75rem.
- **No cambian:** `--header`, `--on-header*`, `--carga-barra`, `--tooltip-*`, `--lienzo*`, `--escena-*`, `--viewcube-*`, `--cat-*`, `--cmp-*`, `--info-*` ni los fondos `--*-bg` de estado.

### 2.5 Tareas

**T0 · Línea base.** Tras U1, registrar commit y conteos.
- Comando: `pixi run lint; pixi run test; pixi run e2e-gestion; pixi run e2e-visor`
- Si algo está rojo, detenerse e informar.

**T1 · Documentos y plano.**
- Archivos:
  - `docs/ux/DISENO_D_2026-12-22.md`
  - `docs/ux/maqueta_D_2026-12-22.html`
  - `docs/ux/FICHA_E28_SISTEMA_VISUAL_D.md`
  - `docs/adr/0046-direccion-visual-d.md`
  - `docs/adr/README.md` (0046 y siguiente libre 0047)
  - `server/tests/docs/test_indice_adr.py` (sus negativos usan 0046: pasan a 0047)
- En la maqueta, quitar los `@font-face` incrustados y locales; dejar `fuentes/` relativa y respaldo del sistema.
- **Causa de PC-1 [E]:**
  - En Control, el punto queda en y≈278 y lo tapa el rótulo «Flecha sin escala» (y 275–292).
  - En las figuras de 250 y 220 px, el símbolo cruza el marco inferior.
- **Ajuste en `plano()`:** reemplazar la escala fija por esta y quitar `data-z` como escala (se conserva como selector):

```js
const L=50,B=h-24,R=c.dataset.vec?20:0,es=PT.map(p=>p[2]),ns=PT.map(p=>p[3]),
 e0=Math.min(...es),e1=Math.max(...es),n0=Math.min(...ns),n1=Math.max(...ns),
 z=Math.min((w-8-L-96)/(e1-e0),(B-R-8-48)/(n1-n0)),
 X=e=>(L+w-8)/2+(e-(e0+e1)/2)*z,Y=n=>(8+B-R)/2-(n-(n0+n1)/2)*z;
```

- Calcular los límites de la cuadrícula desde los bordes visibles, no con 900–1400 fijos.
- Criterio: los cuatro símbolos quedan a ≥ 24 px del marco y del rótulo, a 318, 250 y 220 px de alto. **Negativo:** con la escala anterior, PC-1 no cumple.
- Comando: `pixi run python -m pytest server/tests/docs -q`; `rg -n "file:///|[A-Z]:[\\/]|base64" docs/ux/maqueta_D_2026-12-22.html` sin resultados.

**T2 · Fuentes y licencia** (T0, U3).
- Archivos:
  - `web-viewer/package.json`, `web-viewer/package-lock.json`, `web-viewer/src/ui/fuentes.ts`
  - `web-viewer/public/licencias/OFL-IBM-Plex.txt`
  - `scripts/sync_estaticos.py`, `server/tests/ui/test_estaticos.py`
  - `docs/VERSIONES.md`, `LICENSE-NOTICES`
- Versiones exactas; retirar los tres paquetes anteriores. Gestión usa Sans 400/500/600 y Mono 400/500; el visor, Sans 400/600 y Mono 400.
- `sync_estaticos` copia también el `LICENSE` de cada paquete y los dos íconos LD de `web-viewer/public/marca/`.
- Criterio: cinco `woff2` latinos en gestión, tres en el visor y licencia presente en ambos. **Negativo:** sin `LICENSE`, `sync-estaticos` falla.
- Comando: `pixi run sync-estaticos; pixi run python -m pytest server/tests/ui/test_estaticos.py -q`

**T3 · Tokens** (T2).
- Archivos:
  - `web-viewer/src/ui/tokens.css`, `web-viewer/src/ui/estilos.css` (solo `.marca`: 700 → 600)
  - `web-viewer/test/{contraste,contraste-roles,tipografia}.test.ts`
  - `server/tests/ui/test_contraste_estados.py`
- `--font-ui` y `--font-marca` usan Plex Sans; `--font-mono`, Plex Mono.
- Criterio: texto ≥ 4,5, no texto ≥ 3 y bloques oscuros idénticos. **Negativos:** `#808080` como texto falla; alterar un solo bloque oscuro falla.
- Comando: `pixi run test`

**T4 · Cabecera y menú** (T3).
- Archivos:
  - `server/core/templates/base.html`; nuevos `core/_cabecera.html` y `core/_menu.html`
  - nuevo `server/core/modulos.py`; `server/topografia/vistas.py`
  - `server/topografia/templates/topografia/levantamiento.html`
  - `server/core/static/ui/gestion.{css,js}`
  - nuevo `server/tests/django/test_navegacion_d.py`; `server/tests/ui/test_css_gestion.py`
- **Cabecera:** ícono LD según tema, «Levantamiento Digital», migas y `<details>` de usuario con tema y densidad (mismos `id`). Fondo `--surface`. Sin «Salir» ni «Perfil»: no existen.
- **Menú:** nombre y código del proyecto, más «Levantamiento actual». Un módulo aparece solo si su ruta resuelve y el rol lo permite (ADR 0040 §4).
- **Bajo 60rem:** botón «Menú» con `aria-expanded`; Esc cierra y devuelve el foco. Sin JS, el menú se ve apilado.
- **Tipografía:** `h1` en `--fs-22`; `.num` y `.mono` en `--font-mono` y `--fs-mono`.
- Criterio: 44 y 208 px a 1280×800; sin desborde a 360, 640 y 1024. **Negativos:** una ruta inexistente no genera enlace; las páginas 403 y 404 no muestran nombre ni código del proyecto.
- Comando: `pixi run python -m pytest server/tests/django/test_navegacion_d.py server/tests/ui -q`

**T5 · Línea de marco** (T4).
- Archivos:
  - nuevo `server/core/templates/core/_linea_marco.html`
  - `server/topografia/{presentacion,vistas}.py`, `levantamiento.html`, `gestion.css`
  - nuevo `server/tests/django/test_linea_marco.py`
- `linea_marco(lev, marco)` reutiliza `estado_georref`; no deriva estados. El estado enlaza a `?pestana=georreferencia`.
- Fija al pie, con `scroll-padding` para no tapar el foco. A 360 px pasa a varias líneas, con el estado primero.
- Criterio: correcta en los seis estados y sin marco; visible al inicio y al final del desplazamiento. **Negativos:** solo `EPSG_VALIDADO` dice «Georreferencia validada», aunque el control esté en tolerancia; sin EPSG se lee «sin dato».
- Comando: `pixi run python -m pytest server/tests/django/test_linea_marco.py -q`

**T6 · E2E y capturas** (T5).
- Archivos: nuevo `web-viewer/e2e-gestion/sistema-d.spec.ts` y las pruebas de §2.6.
- Capturas de Resumen y Control a 360×800 y 1280×800, y del visor a 1280×800, en ambos temas.
- Criterio: `document.fonts` informa Plex; 0 solicitudes externas; axe sin violaciones; ningún foco tapado. **Negativo:** al bloquear los `woff2`, la detección de Plex falla.
- Comando: `pixi run e2e-gestion; pixi run e2e-visor`, nunca en paralelo.

### 2.6 Pruebas existentes que cambian

| Prueba | Cambio |
|---|---|
| `contraste.test.ts:121-124` | Valores D; `header` igual |
| `contraste-roles.test.ts:34,42-45` | Pares prohibidos vueltos a medir |
| `tipografia.test.ts:39-41,61` | Marca 600 y escala con 22 |
| `e2e/tipografia.spec.ts` | Plex; cifras de ancho uniforme |
| `e2e/sin-cdn.spec.ts:33` | De 4 a 3 fuentes |
| `e2e/titulos.spec.ts:98`, `tooltip.spec.ts:27,32` | Plex Mono |
| `correcciones-t9.spec.ts:111` | Tabla de ≥ 1240 a ≥ 1024 px, por el menú |
| `estados-e27.spec.ts:262` | Cabecera sobre `--surface` |
| `levantamiento.spec.ts:96,192` | Orden de Tab; abrir el menú de usuario |

Cualquier otra falla se informa; no se ajusta el valor esperado.

### 2.7 Coordenadas y contratos
Sin efecto en coordenadas, unidades ni precisión. Lo cubren `geo.test.ts` y `picking.spec.ts` (±1 mm), sin cambios. Contratos tocados: ninguno; `git diff --stat <base> -- contracts server/jej_kernel web-viewer/src/geo-core` debe quedar vacío.

### 2.8 Riesgos: detenerse y volver a Opus si
- Las cifras de Plex Sans no tienen ancho uniforme.
- La barra de estado del visor pasa a dos líneas (`barra-una-linea.spec.ts`).
- Cambia el tamaño del lienzo.
- Un par de contraste no cumple.

### 2.9 Cierre y reversión
- **Cierre:** `/verificar-cambios`, `reviewer`, revisión de capturas por Opus, `docs/INFORME_ENCARGO28.md` y `knowledge/ESTADO.md`.
- **Reversión:** un commit por tarea; `git revert` de T6 a T2 y luego `pixi run sync-estaticos`. Sin migraciones. El ADR queda propuesto o reemplazado, no se borra.

---

## 3. Cortes 2 y 3

| | Corte 2: ingreso e inicio | Corte 3: proyecto y control |
|---|---|---|
| **Alcance** | `/`, `/ingresar/`, `/salir/`, `/inicio/`, 403 y 404, sesión de 12 h | Resumen del proyecto, lista, levantamiento rediseñado, plano SVG y densidad D |
| **Depende de** | Corte 1; ADR 0040 y 0043; ficha V2 de entrada | Corte 1; Inicio del corte 2 para las migas |
| **Cambia** | Anónimo de 403 a 302; Mandante de 403 a 404 | Retira cajetín, franjas, fondos de estado y tarjetas |
| **Control clave** | Misma respuesta ante todo ingreso fallido; `next` externo lleva a Inicio | Tabla en y ≤ 360; símbolos a ≥ 24 px del borde, también con puntos extremos |
| **No necesita** | Alta de cuentas: usa las existentes | Vínculo con modelo: «Abrir en el visor» sigue deshabilitado |

Cada corte requiere ficha propia.

---

## 4. Aprobaciones y exclusiones

**Requiere aprobación humana**
1. U1 a U3, incluidas las fusiones de E27 y E24b.
2. Push, PR y fusión del encargo 28.
3. Cualquier cambio en `contracts/`, `reglas.py` o `geo-core`; este corte no lo prevé.

**Sigue sin decidir; nada de lo anterior lo supone**
- **Cómo se crean las cuentas:** bloquea el corte 5.
- **Vínculo levantamiento–modelo:** bloquea el corte 7.
- **M4:** pegar E/N/EL en un boceto local puede dejar el punto a cientos de kilómetros (`docs/INFORME_ENCARGO24.md`, §6). Requiere ficha propia.

**También fuera:** SSO, recuperación por correo, perfil, 4D, íconos de otros productos y renombrar los puntos de control de `contracts/`.

**Archivos de origen**
- `docs/ux/DISENO_D_2026-12-22.md`
- `docs/ux/maqueta_D_2026-12-22.html`
- `server/core/templates/base.html` (rama `encargo-27-estados-gestion`)
- `web-viewer/src/ui/tokens.css` (rama `encargo-24-visor-marcos`)
