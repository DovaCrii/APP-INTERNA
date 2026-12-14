> Ficha G-V1 de Opus 5.5 del 2026-12-14, guardada textualmente; aprobada por el usuario con estas decisiones: dirección Blue Marble sin hex nuevos; Inter y JetBrains Mono solo en SHA/IDs; cajetín de certezas con franja achurada = único elemento distintivo; pantalla piloto = detalle del levantamiento.
> Enmienda D-NUM (2026-12-14, decisión del usuario): las coordenadas E/N/EL se leen SIN separador de miles (coma decimal, 3 decimales en m) en toda la plataforma; las demás magnitudes mantienen miles. Enmienda G1=c.
> G1=c (lectura con miles y decimales fijos como el visor; ingreso sin separador de miles; copia técnica exacta) · G2 = m=3 y mm=1 · G3=a (construcción de la pantalla espera la fusión del PR 12 del visor v3) · G4 detalle · G5 cajetín con franja · G6 Blue Marble · G7 Mandante 403 hasta T13.
> Origen: agente planner ad8f2494e76b831f7 (texto íntegro, sin edición). Hoy solo T0 (ADR) y T2 (formato es-CL); T1 y T3–T7 esperan el PR 12.

# Ficha: Encargo G-V1, capa visual de gestión y pantalla piloto «Levantamiento» (Opus 5.5, 2026-12-14, rama por decidir en G3)

## 1. Objetivo y fuera de alcance
**Objetivo:** definir una dirección visual técnica para las pantallas de gestión (Django) y aplicarla a una sola pantalla piloto. Se extienden los tokens actuales, no se reemplazan.

**Fuera de alcance:**
- El visor v3 (PR 12, rama `encargo-10-visor-v3`).
- La portada v2 (ya aprobada).
- `contracts/`, `reglas.py`, `geo-core` y `jej_kernel/geo.py`.
- Las acciones de escritura de Topografía (T11/T14 de su ficha).
- La proyección para el Mandante (T13).
- Publicar o desplegar.

## 2. Hallazgos y supuestos (A)
- [H] **No existe ninguna pantalla de gestión.** En ningún worktree hay plantillas Django, CSS ni htmx propios. `server/config/urls.py` solo expone admin, health y la API (`D:\I+D\APP-INTERNA-topo-ui\server\config\urls.py:12-17`). `TEMPLATES.DIRS = []` y no hay `STATICFILES_DIRS` (`server/config/settings/base.py:69-90`). La búsqueda de `{% extends`/`hx-get` en server, templates y web-viewer de todas las copias `APP-INTERNA*` da 0 resultados. Por eso el piloto **crea** la primera pantalla, no rediseña una que ya exista.
- [H] La única interfaz que hoy se ve es el visor v3. Ya tiene densidad técnica: cinta, docks, rejilla de propiedades y barra de estado. Capturas en `D:\I+D\APP-INTERNA-v3\web-viewer\capturas\tipo\*.png`, revisadas `reposo-seleccion-light-1920x1080` y `tabla-id-largo-dark-1920x1080`.
- [H] Los tokens v3 están en `D:\I+D\APP-INTERNA-v3\web-viewer\src\ui\tokens.css` (es el único archivo con literales de color; contraste probado en `test/contraste.test.ts`). La rama `topo-ui` tiene tokens **anteriores a v3**: sin `--surface-3`, `--h-fila` ni `--font-mono`.
- [H] Tipografía: Inter 400/600, Space Grotesk 700 solo en `.marca`, JetBrains Mono solo en identificadores y SHA, escala en rem con mínimo de 12 px y `tnum` medido (`ADDENDUM_TIPOGRAFIA_v3.md`; ADR 0027 §5 y §8).
- [H] Estados siempre con ícono y palabra (Error, Advertencia, Correcto, Información, FIXTURE), funciones no implementadas ocultas (ADR 0027 §7 y §10) y glosario con la columna «No usar» (`GLOSARIO_UI.md`).
- [H] La ESPEC v01 pide un solo `tokens.css` compartido por Django y el visor, y define como P0 `base.html` y los parciales `_estado`, `_tabla` y `_vacio` (`ESPEC_UX_UI_v01.md:22,78`). Nada de eso está implementado.
- [H] **Inconsistencia numérica:**
  - El visor muestra «489.573,214»: miles agrupados, 3 decimales fijos y «−» U+2212 (`web-viewer/src/ui/formato.ts:9-17`).
  - Topografía muestra el valor exacto con coma y **sin miles** (`server/topografia/textos.py:73-75`).
  - La regla 8 de la ficha Topo exige ida y vuelta exacta (diferencia 0).
- [H] El modelo de Topografía ya existe: `Levantamiento`, `MarcoLevantamiento.estado` (seis estados de `georref_estado`), `VinculoMarcos.datos` y `DerivadoTopo`, con estados PENDIENTE, EN_CURSO, TERMINADO y FALLIDO (`server/topografia/models.py:27-135`).
- [H] Hay Playwright 1.65.2, `@axe-core/playwright` 4.14.1, `@fontsource/*` y `@tabler/icons` 3.57.0 en `web-viewer/package.json` (v3). Los E2E de Django son solo pytest, sin navegador.
- [H] La marca Blue Marble no se deforma ni se recolorea (`D:\I+D\_marca\levantamiento_digital\README_USO.md:21`).
- NV: las fichas «Entrada y navegación» y «Taller + Terreno» y los wireframes de Topografía de hoy no están en el repo (búsqueda en `docs/` y `knowledge/` de todas las copias). No supongo su contenido. Si los wireframes definen layout o flujo, mandan sobre esta ficha en eso; esta ficha cubre solo la capa visual.
- [S] La estructura de puntos de control en `VinculoMarcos.datos` se lee de `contracts/schemas/frame-link-1.schema.json`. No la verifiqué campo por campo.

## 3. Quién usa la plataforma y qué hace hoy (B)
Equipo interno de J.E.J. con roles definidos en `server/accounts/roles.py:18-25`: Dirección/Coordinador BIM, especialistas, modeladores, topógrafos y revisores. El cliente entra como Mandante u observador, con vista restringida.

Lo implementado [H]:
- Revisar modelos sintéticos en el visor: medir, cortar, bocetear y comparar versiones.
- Por API, sin interfaz: incidencias y bandeja, avance y cortes, entregables y revisiones, membresías.
- Topografía: registrar levantamientos, declarar, vincular y validar marcos, archivar con motivo. Hay modelos y servicios, pero no interfaz.

No hay portafolio, tablero ni mapa implementados.

## 4. Plan visual compacto (C)
**Paleta (todo existente, 0 hex nuevos):**

| Rol | Claro | Oscuro |
|---|---|---|
| Fondo | #F5F8FB | #0B1A2E |
| Superficie | #FFFFFF | #0F2238 |
| Texto | #1A2B3C | #E6EDF3 |
| Cabecera | #0B3D6E | #0B2F57 |
| Primario y foco | #1F6FA8 | #58B7E6 |
| Advertencia y franja de no validado | #B54708 | #FDB022 |

**Tipografías:** Inter 400/600 para interfaz y cifras (`tnum`); JetBrains Mono solo para SHA, `jej_id` y `marco_id`. Space Grotesk solo en el lockup.

**Layout:** cabecera fina, migas de pan, título y cajetín de certezas en la parte superior. Debajo, secciones planas separadas por divisores de 1 px y tablas de ancho completo.

**Principios:** el dato antes que el adorno; todo valor lleva unidad y procedencia; «no verificado» se ve sin depender del color; una sola audacia.

**Autocrítica (qué cambié de la versión 0 y por qué):**
1. Tarjetas con sombra por sección: es el kit SaaS genérico. Pasa a ser una hoja plana con superficies y divisores.
2. Space Grotesk en el h1 para «distinguir»: contradice el ADR 0027. La distinción se traslada al cajetín, que viene del oficio (el rótulo de una lámina).
3. Un acento nuevo «terreno» (cobre): era un tell, y además la identidad «Taller + Terreno» sigue sin decidir. Lo eliminé. Con 0 hex nuevos, cambiar de identidad después solo toca tokens.
4. Chips de estado con relleno de color: dependían del color. Ahora llevan ícono, palabra y franja achurada.
5. Grupos en MAYÚSCULAS como en el visor («IDENTIDAD»): es el tell del eyebrow. En gestión van en oración en minúscula. El visor no se toca.
6. Monoespaciada para etiquetas y cifras: solo queda en identificadores y SHA.
7. Animación de trazado del cajetín al entrar: era movimiento sin función. La eliminé; el único momento orquestado sigue siendo la portada v2.
8. Riel de navegación completo de la ESPEC §3: inventaba destinos que no existen (ADR 0027 §7). Queda solo una cabecera, a la espera de «Entrada y navegación».
9. Tablas convertidas en tarjetas en móvil: se pierde la comparación por columnas. Pasan a ser una región con scroll propio y primera columna fija.

## 5. Dirección final (D)
**Estados, siempre con ícono Tabler y palabra del glosario:**

| Palabra | Ícono | Color (claro / oscuro) |
|---|---|---|
| Error | circle-x | #B42318 / #F97066 |
| Advertencia | alert-triangle | #B54708 / #FDB022 |
| Correcto | circle-check | #067647 / #47CD89 |
| Información | info-circle | #175CD3 / #84CAFF |
| FIXTURE | flask | texto neutro + franja |

**Mapeo de los estados de georreferencia:**
- `EPSG_VALIDADO`: Correcto, «EPSG validado».
  - Nota del 2026-12-14 (T9-9, enmienda de Opus 5.5): «EPSG validado» → «Georreferencia validada» (término del glosario, `docs/ux/GLOSARIO_UI.md`). El texto original de la línea se conserva.
- Los otros cinco: Advertencia, «Georreferencia NO validada», más el estado literal.
- `DerivadoTopo`: Pendiente y En curso como Información (sin spinner infinito), Terminado como Correcto, Fallido como Error con el `detalle` visible.

**Elemento distintivo único: el cajetín de certezas.**
- Es una rejilla tipo rótulo de lámina: celdas con etiqueta de 12 px en `--text-muted` y en minúscula, valor de 14 px y filetes de 1 px `--border-strong`.
- Lleva las cuatro certezas de la ESPEC §1: tipo y SHA, marco vigente y su versión, estado de georreferencia, EPSG y datum declarados, unidad (sale del marco; si falta, «sin dato»), quién declaró y cuándo, y FIXTURE.
- Las celdas no verificadas (FIXTURE o georreferencia distinta de `EPSG_VALIDADO`) llevan una **franja achurada de 6 px a 45°** en el borde izquierdo, nunca bajo el texto. Esto se mide como objeto no textual de ≥3:1 con `--aviso-fg` o `--text-muted`.
- En `forced-colors` la franja se reemplaza por `border-left: 6px double CanvasText`.
- Significado único y consistente en toda la plataforma: achurado = no verificado.

**Tipografía y escala:** h1 `--fs-20` 600, h2 `--fs-16` 600, cuerpo `--fs-14`, tablas `--fs-13` con `--lh-tabla`, etiquetas `--fs-12`. La prosa (por ejemplo «qué no demuestra») se limita a `max-inline-size: 72ch`.

**Espaciado y densidad:** escala `--esp-*` de 4 px. Filas de 24 px en modo compacto, 32 px en modo cómodo y 44 px con `pointer:coarse`. Las sombras solo en popovers (`--elev-pop`).

**Tablas:**
- Cabecera fija `--surface-3`, `aria-sort`, filas en cebra.
- Cifras alineadas a la derecha con `tnum`, unidad en la cabecera («E (m)», «Residuo (mm)»).
- «sin dato» literal.
- Identificador largo con `truncarMedio` 8/6 y el texto completo en el DOM.
- Botón «Copiar» con formato técnico exacto.
- Filtros por GET en un `<form>`, sin JavaScript obligatorio; el conteo «n de m» se anuncia con `role=status`.
- Formato de los números: según G1.

**Mapas y visores:** el piloto no tiene mapa (no hay biblioteca de mapas en la pila). Solo un botón «Abrir en el visor». El lienzo y su color no cambian.

## 6. Pantalla piloto y componentes (E)
**Piloto: detalle del levantamiento**, en `/proyectos/<codigo>/topografia/<id>/`, de solo lectura. Es la pantalla más representativa del brief: tablas, filtros, unidades, estados, coordenadas E/N/EL y la regla dura de georreferencia.

```
1280 px
[LD] Plataforma J.E.J.   FX-P1 / Topografía / LEV-12        tema  densidad  usuario
Levantamiento: Nube FX patio norte                          [Abrir en el visor]
+-----------+--------------+---------------+------------------+------------------+
| Tipo      | SHA-256      | Marco vigente | Georreferencia   |▨ Datos           |
| COPC      | 3f9a1c0e…e02b| versión 3     |▨ NO validada     |  FIXTURE         |
+-----------+--------------+---------------+------------------+------------------+
| EPSG decl.| Datum vert.  | Unidad        | Declaró          | Registrado       |
| sin dato  | sin dato     | m             | topógrafo FX     | 12-12-2026 10:41 |
+-----------+--------------+---------------+------------------+------------------+
Qué no demuestra: (frases de textos.QUE_NO_DEMUESTRA, ≤72ch)
Puntos de control                         4 de 4  [Copiar]
| ID    |        E (m) |          N (m) |  EL (m) | Residuo (mm) |
Derivados   Estado [Todos v] [Filtrar]    3 de 4
| Tipo | Estado           | SHA de salida | Actualizado |
Historial del marco (versiones 1 a 3)

360 px: el cajetín pasa a 2 columnas; cada tabla queda en una región con scroll
propio (role=region, tabindex=0, aria-label) y la columna ID fija; sin scroll
horizontal de página.
```

**Se toca (todo nuevo salvo `config/urls.py` y `pixi.toml`):**
- `server/core/templates/base.html`.
- Parciales `_cajetin`, `_estado`, `_vacio` y `_error`.
- `server/core/static/ui/gestion.css`.
- `server/core/formato.py` y sus filtros de plantilla.
- `server/topografia/{vistas,urls}.py` y la plantilla del piloto.
- Comando de siembra FIXTURE.
- Tarea `sync-estaticos`.
- E2E en `web-viewer/e2e-gestion/`.

**No se toca:**
- Visor v3, `web-viewer/src/**` y `tokens.css` del visor (solo se copia).
- Portada.
- `contracts/`, `reglas.py`, `geo-core`.
- `worker/jej_topo` (lo trabaja otro agente).
- Servicios de Topografía (solo se leen).
- El kit de marca.

**Rama:** según G3. Recomiendo un worktree nuevo `encargo-13-gestion-visual` creado desde `encargo-12-topo-ui`, después de fusionar el PR 12 en `main` y de llevar `main` a la línea de Topografía.

## 7. Tareas para Sonnet (F)
Un commit por tarea. Los comandos son de PowerShell. [S]: confirmar que `pixi run python -m pytest <ruta>` respeta el `rootdir` y los settings del repo; si no, usar `pixi run test`.

- **T0: ficha y ADR.** Archivos: `docs/ux/FICHA_GESTION_VISUAL.md` y `docs/adr/00NN-capa-visual-gestion.md` (PROPUESTO, con el siguiente número libre en **todas** las ramas; hoy el más alto que veo es 0034). Criterio: número no usado.
  Comando: `git log --all --name-only --format= -- docs/adr | Select-String "00\d\d-" | Sort-Object -Unique`.
- **T1: estáticos compartidos** (depende de G3). Archivos: `scripts/sync_estaticos.py`, una tarea en `pixi.toml` y `STATICFILES_DIRS` en `base.py`. Copia `tokens.css`, los woff2 latinos (Inter 400/600, Space Grotesk 700, JetBrains Mono 400) y un sprite de 6 íconos Tabler a `server/static_gen/ui/` (en `.gitignore`); `dev` depende de esta tarea.
  Criterios: SHA de `tokens.css` copiado = SHA del original (control negativo: alterar 1 byte hace fallar); 0 URL `http(s)://` en CSS y plantillas.
  Comando: `pixi run sync-estaticos; pixi run python -m pytest server/tests/ui/test_estaticos.py -q`.
- **T2: formato es-CL en Python** (depende de G1 y G2). Archivos: `server/core/formato.py` y `server/core/templatetags/formato.py`.
  Criterios: los mismos casos que `formato.ts`: 489573.2143 da «489.573,214»; −1234.5 da «−1.234,500»; −0,0004 da «0,000»; None y NaN dan «sin dato» (nunca «nan»). La copia técnica sin miles vuelve exacta al float64. El golden de la regla 8 de Topografía sigue en verde.
  Comando: `pixi run python -m pytest server/tests/ui/test_formato.py server/tests/django/test_topografia_servicios.py -q`.
- **T3: `base.html` y `gestion.css`.** Archivos: los de esa tarea.
  Criterios:
  - `lang="es-CL"`, enlace «Ir al contenido», landmarks `header` y `main`.
  - El tema usa la misma clave de `localStorage` que `web-viewer/src/ui/tema.ts`.
  - `font-synthesis: none`.
  - `:focus-visible` con anillo de 2 px `--focus` y halo de 2 px.
  - Bloques `@media (forced-colors)` y `(prefers-reduced-motion)`.
  - Test: `gestion.css` tiene 0 literales hex, `rgb()` o `hsl()` (control negativo con un hex inyectado), 0 atributos `title` en plantillas y 0 tamaños de letra fuera de `--fs-*`.
  Comando: `pixi run python -m pytest server/tests/ui/test_css_gestion.py -q`.
- **T4: parciales y glosario.** Archivos: `_estado.html`, `_cajetin.html`, `_vacio.html`, `_error.html` y una sección «Gestión y Topografía» en `docs/ux/GLOSARIO_UI.md` (si el PR 12 no está fusionado, en `docs/ux/GLOSARIO_GESTION.md`).
  Criterios:
  - Cada estado tiene un ícono `aria-hidden` y una palabra visible del glosario.
  - FIXTURE y los 5 estados no validados llevan `.no-verificado`; `EPSG_VALIDADO` no (control negativo).
  - Ninguna etiqueta usa términos de la columna «No usar».
  - Los textos se toman de `topografia/textos.py`, sin duplicarlos.
  Comando: `pixi run python -m pytest server/tests/ui/test_parciales.py -q`.
- **T5: datos FIXTURE.** Archivo: `server/topografia/management/commands/sembrar_topo_fx.py`, que pasa **solo por los servicios** (nunca escribe `estado` a mano). Siembra 2 levantamientos, 1 vínculo con 4 puntos y derivados en los 4 estados.
  Criterios: comando idempotente; todo con `es_fixture=True`; ninguna tolerancia por defecto (si falta la fuente, «sin dato»).
  Comando: `pixi run python -m pytest server/tests/django/test_sembrar_topo_fx.py -q`.
- **T6: vista piloto.** Archivos: `server/topografia/{vistas,urls}.py`, `config/urls.py` y `topografia/levantamiento.html`.
  Criterios y controles negativos:
  - 200 para TOPOGRAFO y REVISOR.
  - 403 para MANDANTE y CLIENTE_OBSERVADOR hasta T13 (G7).
  - El `estado` y el número de marcos quedan idénticos antes y después de 3 GET (regla 5).
  - El EPSG de `cabecera_archivo` no aparece en el HTML (D-U1 b).
  - `?derivados=FALLIDO` filtra y anuncia «1 de 4»; un valor inválido muestra todo y un aviso.
  - El SHA aparece truncado 8/6 y completo en el DOM.
  Comando: `pixi run python -m pytest server/tests/django/test_vista_levantamiento.py -q`.
- **T7: E2E y capturas.** Archivos: `web-viewer/playwright.gestion.config.ts` (con `webServer` = nueva tarea `dev-fx`: migrar, sembrar y servir) y `web-viewer/e2e-gestion/levantamiento.spec.ts`.
  Matriz: 360×800 y 1280×800, claro y oscuro, más 1280×800 al 200 %, `forced-colors` y reduced-motion.
  Criterios:
  - `scrollWidth ≤ innerWidth` de la página (control negativo: un nodo de 2000 px inyectado hace fallar).
  - axe: 0 violaciones serious o critical.
  - Contraste por nodo de texto ≥4,5:1 y franjas, bordes de control y foco ≥3:1 en ambos temas (control negativo: un par de 2,85 falla).
  - Recorrido con Tab: saltar al contenido, abrir en el visor, filtros, copiar y regiones de tabla; cada foco con contorno de ≥2 px y no tapado.
  - Las regiones de tabla son alcanzables y desplazables con teclado.
  - `forced-colors`: la palabra de estado es visible y `.no-verificado` tiene borde doble.
  - reduced-motion: `getAnimations().length == 0` y `transition-duration` de 0 s.
  - Capturas en `web-viewer/capturas/gestion/` (no se commitean).
  Comando: `cd web-viewer; npx playwright test -c playwright.gestion.config.ts`.
- **T8: revisión de Opus.** Opus revisa las capturas de escritorio y móvil y el código, y emite correcciones de diseño. No se cierra sin ellas.
- **T9: correcciones.** Sonnet aplica la ficha de correcciones y repite T7.
- **T10: cierre.** `/verificar-cambios`, subagente `reviewer`, `docs/INFORME_ENCARGO<n>.md` con el formato de los informes anteriores y actualización de `knowledge/ESTADO.md`.

## 8. Coordenadas, unidades y precisión
Ningún efecto en el cálculo ni en los marcos: no se tocan ADR 0004, `geo-core`, `contracts/` ni `reglas.py`. Cambia solo la **presentación**. La cubren el golden de la regla 8 de Topografía (`test_topografia_servicios.py:151`) y los casos de T2. La copia técnica conserva el valor exacto.

## 9. Riesgos
- Conflicto con T14, que definen los wireframes no versionados: mitigación con G3, y si se contradicen, mandan los wireframes en layout y flujo.
- Desfase de tokens antes de fusionar el PR 12: mitigación con G3.
- Decimales fijos que ocultan precisión: mitigación con G1 y G2, más la copia exacta.
- Archivos agregados en `web-viewer/` que choquen con v3: son solo archivos nuevos.

## 10. Decisiones del usuario (G)
| # | Opciones | Recomendación | Qué bloquea |
|---|---|---|---|
| G1 Formato de lectura | a) miles y decimales fijos en todo (como el visor); b) exacto sin miles en todo (como Topografía); c) lectura en tablas y cajetín con miles y decimales fijos, ingreso sin miles (ADR 0027 §15), copia exacta | **c** | T2 y T6 |
| G2 Decimales por magnitud | m = 3 (como el visor) y mm = 1 [S]; o 3 en todo | m = 3, mm = 1, a confirmar con fuente o criterio propio | T2 |
| G3 Rama y momento | a) esperar la fusión del PR 12 y crear la rama desde `topo-ui` actualizado; b) empezar ya desde `topo-ui` con `var(--x, respaldo)` y revalidar el contraste tras la fusión; c) pilotear en la bandeja de seguimiento | **a** (una sola fuente de tokens) | T1 en adelante |
| G4 Pantalla piloto | detalle del levantamiento, o lista de levantamientos | **detalle** (concentra coordenadas, estados y unidades) | T6 |
| G5 Elemento distintivo | cajetín con franja achurada; cajetín sin franja; ninguno | **cajetín con franja** | T3 y T4 |
| G6 Identidad | mantener Blue Marble en el piloto mientras «Taller + Terreno» sigue pendiente | **sí** (0 hex nuevos: cambiarla después solo toca tokens) | ninguna |
| G7 Mandante en el piloto | 403 hasta T13, o implementar ahora la proyección | **403** (la regla 3 se cumple sin adelantar T13) | T6 |

También hace falta saber si los wireframes de Topografía de hoy están guardados en algún archivo; Sonnet debe preguntarlo antes de T6.

## 11. Qué NO afirmar (H)
- «Rediseño de la plataforma»: no existían pantallas de gestión.
- «Sin regresiones».
- «Cumple WCAG 2.2 AA» o «accesible con lector de pantalla»: solo los criterios medidos.
- Aptitud para daltónicos.
- Que la plataforma valide EPSG o datum.
- Que la identidad «Taller + Terreno» esté adoptada.
- El contenido de las fichas «Entrada y navegación» y «Taller + Terreno» y de los wireframes de hoy: no los leí.
- Soporte en iPad o en táctil real (solo emulación).

Archivos clave consultados:
- `D:\I+D\APP-INTERNA-v3\web-viewer\src\ui\tokens.css`
- `D:\I+D\APP-INTERNA-v3\web-viewer\src\ui\formato.ts`
- `D:\I+D\APP-INTERNA-v3\docs\adr\0027-visor-v3-interfaz-de-ingenieria.md`
- `D:\I+D\APP-INTERNA-v3\docs\ux\ESPEC_UX_UI_v01.md`
- `D:\I+D\APP-INTERNA-v3\docs\ux\GLOSARIO_UI.md`
- `D:\I+D\APP-INTERNA-v3\docs\ux\ADDENDUM_TIPOGRAFIA_v3.md`
- `D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_MOVIMIENTO_PORTADA_V2.md`
- `D:\I+D\APP-INTERNA-topo-ui\docs\ux\FICHA_UI_TOPO_GEORREF.md`
- `D:\I+D\APP-INTERNA-topo-ui\server\topografia\models.py`
- `D:\I+D\APP-INTERNA-topo-ui\server\topografia\textos.py`
- `D:\I+D\APP-INTERNA-topo-ui\server\config\urls.py`
- `D:\I+D\_marca\levantamiento_digital\README_USO.md`
