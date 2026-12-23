> Ficha-delta de Opus 5.6 (2026-12-23) sobre la ficha E30 aprobada (S1–S4 = A). Lo de §10 no se implementa.

claude-opus-5-6[1m]

# Ficha-delta: Encargo 30, Seguimiento en pantalla (Opus 5.6 · 2026-12-23 · rama `encargo-30-seguimiento-ui`)

Complementa `docs/ux/FICHA_E30_SEGUIMIENTO.md` (S1–S4 = A) y el Bloque B (D-S1 a D-S5 aprobadas el 14-12). Donde difieran, manda esta. Solo leí archivos: no ejecuté pruebas ni comandos.

## 1. Objetivo y fuera de alcance
**Objetivo:** incidencias, bandeja, avance, historia, actividad y aviso por versión, solo para roles internos y con formularios de servidor.

**Fuera esta noche:** htmx, tablero, vista del Mandante, compartir, coordenadas del punto, declarar avance o importar CSV en pantalla, migraciones, push y PR.

## 2. Hechos que cambian el plan
- [H] **htmx no está en el repo.** Solo aparece por CDN en `spikes/s1/templates/shell.html:18`.
- [H] **El espacio de nombres `seguimiento` ya lo usa la API** (`server/seguimiento/api.py:38`). Las pantallas usan `app_name = "seg"`.
- [H] **No hay una acción de matriz para ver incidencias**, y `seguimiento.ver_avance` excluye a ADMIN (`server/accounts/roles.py:95`). Se resuelve en `portal/acceso.py`, sin tocar `roles.py`.
- [H] **El avance declarado usa trazo segmentado, no franja achurada** (ADR 0046, tabla, fila 0042 §4). Reemplaza D-S2.
- [H] **Gestión usa la variante A** (tokens `--gestion-*`). La maqueta trae los colores D2: se toma su disposición, no sus valores.
- [H] **La sombra se limita a cuatro selectores** (`test_css_gestion.py:165`). Los paneles nuevos llevan superficie y borde, sin sombra.
- [H] **En el servidor E2E las tareas van a la base de datos**, así que la QA no corre sola al sembrar.
- [H] **`pixi run lint`, `test` y `e2e-gestion` ejecutan `npm ci`** (`pixi.toml:60-74`), que puede descargar.
- [H] **Hay textos tuteados** en el kernel y los servicios («Tu rol…», «Indica el motivo»). La pantalla usa textos propios.

## 3. Qué reemplaza de la ficha original

| Original | Ahora |
|---|---|
| T0 | T0, más el Bloque B desde la rama `docs-fichas-piloto-lan` |
| T1 | T1 |
| T2 | T7 |
| T3 (T2 a T5 del Bloque B, con htmx) | T2 a T6, sin tablero ni Mandante |
| T4 | T8 y T9 |
| T5 | T10 |
| T6 | T11 |
| T7 | Cada tarea agrega su fila a la matriz y al E2E; T12 cierra |
| Rutas `seguimiento:*` y POST separados | Rutas `seg:*`; el POST va a la URL de su propia página |
| «Corte 2 pendiente» | Resuelto por E31 |

## 4. Diseño

**Rutas** (`/proyectos/<codigo>/seguimiento/…`)

| Ruta | URL | ADMIN | Otros internos | Mandante y no miembro |
|---|---|---|---|---|
| `seg:incidencias` | `incidencias/` | 200 | 200 | 404 |
| `seg:incidencia` | `incidencias/<int:numero>/` | 200, sin acciones | 200 | 404 |
| `seg:crear` | `incidencias/nueva/` | 403 | 200 | 404 |
| `seg:bandeja` | `bandeja/` | 403 | 200 | 404 |
| `seg:avance` | `avance/` | 403 | 200 | 404 |
| `seg:actividad` | `actividad/` | 403 | 200 | 404 |

- **Anónimo:** 302 a ingresar.
- **Menú:** «Seguimiento» va después de Topografía y abre Incidencias, la única vista que todos los internos pueden abrir.
- **Pestañas:** Avance, Incidencias, Bandeja y Actividad, con `.secciones`. Solo se muestran las que el rol puede abrir.

**Formularios**
- POST con CSRF. Si resulta, redirige (302) y muestra el aviso en `#aviso`, con `role="status"`.
- Si falla, se dibuja la misma página con 403, 409 o 422, conservando lo escrito y con `role="alert"`.
- Una acción que exige texto va dentro de `<details>`. Una acción no permitida va deshabilitada, con el motivo visible.
- Todo funciona sin JavaScript.

**Disposición**
- **Desde 73rem:** contenido y panel lateral de 20,5rem.
- **Bajo 73rem:** una columna. En el detalle se oculta la lista y aparece «Volver a la lista».
- **Densidad:** la de E28 y E31, con tablas `.tabla-region`, estados `.estado--linea`, y códigos y cifras en mono.

**Panel de «Secciones del proyecto»**
- Clase nueva `.seccion--panel`: fondo `--surface`, borde `--border-strong`, sin sombra. La cabecera lleva solo borde inferior y sus hijos no tienen margen entre sí.
- Se aplica a la sección que contiene `.secciones-resumen` en `resumen.html` y a todos los paneles de E30.

**Contraste (sin tokens nuevos), en ambos temas**

| Elemento | Token | Sobre | Mínimo |
|---|---|---|---|
| Texto y texto secundario | `--text`, `--text-muted` | panel, fila alterna, `--sel-bg` | 4,5 |
| Enlace | `--primary` | los mismos | 4,5 |
| Íconos de estado | `--aviso-fg`, `--ok-fg`, `--info-fg` | los mismos | 4,5 |
| Tramo pendiente | borde `--border-strong` | panel, `--sel-bg` | 3 |
| Tramo declarado | trazo segmentado `--primary` | panel, `--sel-bg` | 3 |
| Tramo verificado | relleno `--ok-fg` | panel, `--sel-bg` | 3 |
| Curva | `--text-muted`, `--primary`, `--ok-fg` | panel | 3 |

- La fila seleccionada debe ganar a la fila alterna y a `.col-id`.
- Cada tramo lleva su estado en texto accesible. La curva distingue por trazo y tiene tabla equivalente.
- En `forced-colors`, los tres estados siguen distinguiéndose por forma.
- Barras y curva son SVG del servidor: 0 `style=`, 0 `title` y 0 colores literales.

## 5. Tareas

**Reglas comunes**
- **Sin descargas:** antes de todo, `$env:npm_config_offline="true"`, y usar `pixi run --frozen`. Si falta algo en caché, no descargar: crear la rama dentro del árbol de E31, que ya tiene el entorno.
- **Cierre de cada tarea:** `pixi run --frozen lint; pixi run --frozen test`, su comando propio y un commit local.
- **Pantallas:** cada una agrega su fila a `TABLA` en `test_rutas_protegidas.py` y a `PANTALLAS` en `web-viewer/e2e-gestion/seguimiento.spec.ts`.
- **Si una tarea sigue roja tras dos intentos:** revertir solo esa, anotarla y seguir con las que no dependan de ella.

**T0 · Base y documentos**
- **Hacer:** crear la rama desde E31 y fusionar API 404 en local. Copiar el Bloque B, la maqueta y esta ficha (`docs/ux/FICHA_E30_DELTA.md`), sin rutas locales.
- **Criterio:** línea base verde y conteos anotados.
- **Detenerse si:** hay conflicto en código que no sea de pruebas o documentos.
- **Comando:** `pixi run --frozen e2e-gestion`

**T1 · Consultas compartidas** (T0)
- **Archivos:** nuevo `server/seguimiento/consultas.py`; `server/seguimiento/api.py`.
- **Hacer:** extraer el filtro por perfil, las acciones con motivo y la bandeja.
- **Criterio:** las pruebas de la API pasan sin editarlas.
- **Negativo:** al quitar el filtro del Mandante, falla una prueba existente. Comprobarlo y restaurar.
- **Comando:** `pixi run --frozen python -m pytest server/tests -q -k seguimiento`

**T2 · Textos y datos de prueba** (T1)
- **Archivos nuevos:**
  - `server/seguimiento/presentacion.py`
  - `server/seguimiento/management/__init__.py`, `management/commands/__init__.py` y `management/commands/sembrar_seguimiento_fx.py`
  - `server/tests/ui/test_seg_presentacion.py`
  - `server/tests/django/test_sembrar_seguimiento_fx.py`
- **Modificado:** `scripts/dev_fx.py` (siembra al final).
- **Siembra en FX-P1, solo por servicios:**
  - Georreferencia, parámetros (más los `c3_*` del oráculo), línea FX-L1 v1 y cronograma, todo desde `contracts/fixtures`.
  - La QA se ejecuta llamando a la tarea de forma directa.
  - Orden: corte 11-12; declarar S01 a S03 y verificar S01; corte 18-12; declarar S04 a S06 y verificar S04. Se pasa `hoy` explícito.
  - Incidencias en los cinco estados, con vencimientos relativos a hoy.
- **Criterio:** los cinco estados tienen ícono y palabra; dos siembras dejan los mismos conteos; el corte 18-12 coincide con el oráculo.
- **Negativos:** ningún motivo mostrado tutea; un texto tuteado inyectado se detecta.
- **Comando:** `pixi run --frozen python -m pytest server/tests/ui/test_seg_presentacion.py server/tests/django/test_sembrar_seguimiento_fx.py -q`

**T3 · Sección, lista de incidencias y panel del Resumen** (T2)
- **Archivos nuevos:**
  - `server/seguimiento/urls.py` y `vistas.py`
  - `server/seguimiento/templates/seguimiento/base_seguimiento.html`, `incidencias.html` y `_lista.html`
  - `server/tests/django/test_seg_ui_incidencias.py`
  - `web-viewer/e2e-gestion/seguimiento.spec.ts`
- **Modificados:**
  - `server/config/urls.py`
  - `server/portal/acceso.py`: `vista_proyecto(accion=None, solo_internos=False)`
  - `server/core/modulos.py`: campo `solo_internos`
  - `server/core/templates/core/_menu.html`, `server/core/static/ui/gestion.css`, `server/portal/templates/portal/resumen.html`
  - `scripts/sync_estaticos.py`: íconos `list-check`, `clock`, `flag` y `versions`, ya instalados
  - `docs/ux/GLOSARIO_UI.md` y las pruebas del §7
- **Lista:** filtros por GET (estado, responsable, prioridad, tipo, línea, texto), «n de N» y 50 filas por página (valor de interfaz).
- **Criterio:** mismo número de consultas con 1 y 50 incidencias; pasan los contrastes del §4; el panel del Resumen usa `--surface`.
- **Negativos:**
  - El Mandante recibe un 404 igual al de un proyecto inexistente, sin contar el token CSRF.
  - Una incidencia de otro proyecto no aparece.
  - Un filtro inválido muestra todo y un aviso.
  - Sin `.seccion--panel`, la prueba de fondo del Resumen falla.
- **Comandos:**
  - `pixi run --frozen python -m pytest server/tests -q -k "seg_ui or rutas or barra or resumen or estaticos or css or contraste"`
  - `pixi run --frozen e2e-gestion`

**T4 · Detalle, acciones y comentarios** (T3)
- **Archivos nuevos:** `_detalle.html` y `_acciones.html` en las plantillas de seguimiento; `server/tests/django/test_seg_ui_detalle.py`.
- **Modificado:** `vistas.py`.
- **Acciones:** iniciar, resolver, verificar y cerrar, rechazar, descartar, reabrir y reasignar, siempre con `servicios.transicionar`. Los comentarios son siempre internos.
- **Punto o cámara:** se lee «Punto guardado; se verá en el visor», sin coordenadas.
- **Criterio:** el 409 dice el estado actual y quién lo cambió, y no modifica nada.
- **Negativos:**
  - Quien resolvió no puede cerrar, tampoco con un POST manual (403).
  - Sin texto obligatorio: 422, y lo escrito se conserva.
  - Sin CSRF: 403.
  - `COMPARTIR` por POST: 422, sin cambios.
  - Un título con `<script>` sale escapado.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_detalle.py -q`

**T5 · Nueva incidencia** (T4)
- **Archivos:** `crear.html`, `server/tests/django/test_seg_ui_crear.py`, `vistas.py` y `gestion.js` (evita el doble envío).
- **Campos:** línea, elemento, tipo, título, descripción, prioridad, responsable y vencimiento. Ni prioridad ni responsable vienen elegidos.
- **Negativos:** elemento inexistente, 422; responsable ajeno o de rol que no opera, 422 con el mismo texto; ADMIN, 403; ningún error consume correlativo.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_crear.py -q`

**T6 · Bandeja** (T4)
- **Archivos:** `bandeja.html`, `server/tests/django/test_seg_ui_bandeja.py`, `vistas.py`.
- **Orden:** Por verificar, Vencidas, Vence hoy, Próximos 7 días, Más adelante, Sin fecha.
- **Criterio:** la suma de tramos es el total, y los conteos son iguales a los de la API.
- **Negativo:** lo que resolvió la propia persona no aparece en «Por verificar».
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_bandeja.py -q`

**T7 · Historia y comparación, sin pantalla** (T2)
- **Archivos nuevos:** `server/seguimiento/historia.py`, `server/tests/django/test_seg_historia.py`.
- **Hacer:** `eventos(project, linea, elemento, tipo, pagina)` y `comparar_cortes(base, actual)`, que solo resta valores ya guardados.
- **Criterio:** mismo número de consultas con 1 y 50 eventos; orden por fecha del hecho y luego de registro.
- **Negativos:**
  - Un tramo de otro proyecto no aparece.
  - Una tarea NO_EVALUADO, o un tramo que falta en un corte, se lee «no comparable», nunca «sin cambio».
  - Una anulación se muestra.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_historia.py -q`

**T8 · Avance, lectura** (T3 y T7)
- **Archivos nuevos:** `server/seguimiento/curva.py`; plantillas `avance.html`, `_tramos.html`, `_tareas.html` e `_historia.html`; `server/tests/django/test_seg_ui_avance.py`.
- **Parámetros GET:** `linea`, `cronograma` (por defecto el último importado, siempre a la vista), `ver`, `fecha`, `base` y `elemento`.
- **Contenido:** lecturas, tramos, curva, tareas, alertas y «Qué no demuestra». Cada tramo es un enlace que abre su historia.
- **Avisos:** «Sin emitir: puede cambiar» en la vista previa. Si los dos cortes usan distinta versión de diseño o cronograma, se dice.
- **Criterio:** las cifras son las de `progress-cut/1`; dos dibujos de la misma curva dan el mismo SHA-256; un solo punto no divide por cero.
- **Negativos:**
  - Sin línea, versión vigente, cronograma o método declarado hay texto propio, nunca error 500 ni 0 %.
  - Abrir la vista previa no crea filas.
  - Con 200 tramos sintéticos no hay desborde.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_avance.py -q`

**T9 · Verificar avance y emitir corte** (T8)
- **Archivos:** `vistas.py`, `avance.html`, `_historia.html`, `server/tests/django/test_seg_ui_avance_post.py`.
- **Verificar:** solo Revisor. Fecha y, si es tardía, motivo.
- **Emitir:** solo Coordinador o Dirección, sobre la fecha en vista previa y con la casilla «Entiendo que el corte emitido no se recalcula».
- **Negativos:**
  - El declarante no puede verificar.
  - Verificar después no cambia el SHA de un corte emitido.
  - Se rechazan sin crear filas: día no declarado, fecha futura, fecha repetida y casilla sin marcar.
  - Una declaración de otro proyecto da 404.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_avance_post.py -q`

**T10 · Actividad** (T3 y T7)
- **Archivos:** `actividad.html`, `server/tests/django/test_seg_ui_actividad.py`, `vistas.py`.
- **Contenido:** eventos por día, con filtros de tipo, línea y elemento, y 50 por página.
- **Criterio:** muestra la fecha del hecho y, si difiere, la de registro.
- **Negativo:** el texto de los comentarios no aparece.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_actividad.py -q`

**T11 · Aviso por versión nueva** (T4 y T6)
- **Archivos:** `consultas.py`, `bandeja.html`, `_lista.html`, `_detalle.html`, `sembrar_seguimiento_fx.py`, `server/tests/django/test_seg_ancla.py`.
- **Hacer:** calcular C1 una vez por par de versiones, solo para incidencias pendientes, con el mismo resultado que `servicios.ancla_obsoleta`.
- **Siembra:** publicar una v2 FIXTURE que cambie `spec_ref` de S05. Si la QA la rechaza, omitirla y declararlo.
- **Criterio:** 20 incidencias del mismo par producen una sola comparación.
- **Negativos:** sin tolerancia vigente se lee «no evaluado»; el estado y la versión de la incidencia no cambian; un elemento sin cambios no avisa.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ancla.py -q`

**T12 · Recorrido, capturas y cierre** (las que hayan quedado verdes)
- **E2E:**
  - Crear, iniciar y resolver una incidencia; otra persona la cierra.
  - El mismo recorrido sin JavaScript.
  - Sin desborde a 360, 640, 1024 y 1280 px; axe sin violaciones en ambos temas; 0 solicitudes externas; `forced-colors`.
- **Negativos:** un nodo de 2000 px falla; con los tres estados de tramo dibujados iguales, la prueba de forma falla.
- **Capturas:** `web-viewer/capturas/gestion/e30/`, en ambos temas, a 360 y 1280 px, para revisión de Opus.
- **Documentos:** `docs/INFORME_ENCARGO30.md` y `knowledge/ESTADO.md`.
- **Comando:** `pixi run --frozen e2e; pixi run --frozen e2e-gestion`

## 6. Coordenadas, contratos y migraciones
- **Coordenadas, unidades y precisión:** sin efecto. No se muestran E/N/EL. Porcentajes y pp llevan 1 decimal, solo al mostrar. Lo cubre `avance_esperado_fx.json`, sin cambios.
- **Contratos:** ninguno. Debe quedar vacío: `git diff --stat origin/main -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py web-viewer/src/ui/tokens.css`. Si E31 ya cambia `tokens.css` respecto de `main`, comparar ese archivo contra E31.
- **Migraciones:** ninguna. `pixi run --frozen python server/manage.py makemigrations --check --dry-run`

## 7. Pruebas existentes que cambian (T3)

| Prueba | Cambio |
|---|---|
| `test_barra_lateral.py` | «Seguimiento» en la tabla por rol, el orden y la URLconf real |
| `test_resumen.py` | Primer enlace: Seguimiento; el Mandante sigue sin enlaces |
| `test_rutas_protegidas.py` | Filas `seg:*`, argumento `numero` y una incidencia FIXTURE |
| `test_estaticos.py` | De 12 a 16 íconos Tabler y de 16 a 20 en total |

Cualquier otra falla se corrige en el código o se informa; no se ajusta el valor esperado.

## 8. Detenerse y dejarlo anotado si
- Hace falta tocar un archivo prohibido, migrar o descargar.
- La historia o la lista agregan consultas por fila.
- La vista previa falla con la v2 sembrada: quitar la v2 y seguir.
- El puerto 8791 está ocupado: no cerrar el proceso ajeno; postergar el E2E.

## 9. Verificación final
`/verificar-cambios`, subagente `reviewer` y, después, revisión de capturas por Opus.

**No afirmar:** avance comprobado en terreno, cumplimiento WCAG, rendimiento con proyectos grandes ni «sin regresiones».

## 10. Pendiente del usuario (no se implementa)

| Tema | Opciones | Recomendación |
|---|---|---|
| **htmx** | A: autorizar la descarga y guardarlo en el repo · B: seguir con formularios | **B** hasta ver el uso real |
| **Tablero por columnas** (aprobado el 14-12, ausente en la maqueta) | A: hacerlo después · B: dejar solo la lista | **A**, tras revisar las capturas |
| **«Compartir con el Mandante»** | A: ocultarlo hasta que él tenga pantalla · B: mostrarlo ya | **A**: hoy lo compartido solo le llega por la API |
| **Vista del Mandante** | A: encargo aparte, con enmienda al ADR 0040 §5 · B: no hacerla | **A** |
| **Declarar avance en pantalla** | A: próxima ficha · B: seguir por la API | **A** |
| **Publicación** | Push, PR y fusión de E30, después de los PR 39 y 40 | Tras revisar las capturas |

**Pendiente de Opus:** decidir si los paneles nuevos llevan sombra (viene de E31, C5).

## Archivos clave
- `docs\ux\FICHA_E30_SEGUIMIENTO.md`
- `docs\ux\FICHA_SEGUIMIENTO_BLOQUE_B.md`
- `docs\ux\maqueta_seguimiento_2026-12-22.html`
- `server\portal\acceso.py`
- `server\core\modulos.py`
- `server\core\static\ui\gestion.css`
- `server\seguimiento\servicios.py`
- `server\seguimiento\cronograma.py`
- `server\seguimiento\api.py`
