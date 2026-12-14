> Ficha de Opus 5.5 del 2026-12-14, guardada textualmente; aprobada por el usuario D-U1..D-U8;
> mandan sobre la ficha resumen docs/ux/FICHA_UI_TOPO_GEORREF.md en layout y flujo.
> Origen: agente planner a7594eeb97552c54b (texto íntegro, sin edición).

# Ficha — Encargo UI-Topo: sección Topografía (Topo-0 T14) y asistente de georreferencia (G1 T11)
Opus 5.5 (planner) · 2026-12-14 · rama propuesta `encargo-12-topo` (D-T0), en el worktree `D:\I+D\APP-INTERNA-mvp`. Para construir esta ficha antes hay que aprobar D-U1…D-U8 (§3).

## 1. Objetivo y fuera de alcance
**Objetivo.** Dejar especificadas, para que Sonnet las construya, dos piezas:
- **(P1) Topografía.** Tabla de levantamientos y detalle con 6 pestañas (Resumen, Georreferencia, Procesamiento, Control, Derivados, Publicar), además del diálogo «Importar manifiesto AeroGeo…».
- **(P2) Asistente G1.** Tres pasos para declarar la georreferencia, vincular y validar. El estado de georreferencia solo cambia por una acción humana declarada.

**Fuera de alcance:**
- Jobs del worker (Topo-0 T5–T10), contratos (Topo-0 T4/T9/T11/T12 y G1 T1–T3) y capas del visor (Topo-0 T13 y G1 T10).
- Portada y movimiento.
- Catálogo CRS: queda solo dentro de AeroGeo (D-T9).
- Cualquier validación de EPSG o datum.

## 2. Hechos y supuestos
- [H] El estado de georreferencia se deriva con una función pura y nunca se edita a mano. Hay 6 estados y los absolutos son VINCULADO, EPSG_DECLARADO y EPSG_VALIDADO (`APP-INTERNA-mvp\server\jej_kernel\georref_estado.py:15-24`, `docs\ux\FICHA_GEORREF_G1.md:8-12`).
- [H] `jej_topo.ingreso.sugerir_declaracion` devuelve `caso_sugerido="A"` y `crs_horizontal_sugerido` con `fuente: CABECERA_ARCHIVO` cuando la cabecera trae EPSG (`server\jej_topo\ingreso.py:26-41`). **El kernel sí genera una sugerencia; la UI decide si la muestra (D-U1).**
- [H] `survey-frame-1` exige `declaracion` {persona `U-nnnn`, fecha, canal ∈ {ASISTENTE_WEB, API, IMPORTACION}, documento}. También exige tolerancias con fuente, `validacion` {validador, fecha} y la frase «Georreferencia NO validada» en todo estado distinto de EPSG_VALIDADO (`contracts\schemas\survey-frame-1.schema.json:36-44, 57-75, 108-109`).
- [H] `frame-link-1` pide al menos 3 puntos de AJUSTE (`minContains: 3`), uso AJUSTE o COMPROBACION, estado PROPUESTO, CONFIRMADO o RECHAZADO, y confirmación por una persona (`frame-link-1.schema.json:30-31, 36, 74-78`).
- [H] Roles: `TOPOGRAFO` pertenece al perfil «Proyectista». En `roles.py` todavía no hay acciones `topo.*` ni `georref.*`. ADMIN no figura en las acciones `diseno.*` (`server\accounts\roles.py:40-46, 78-96`).
- [H] Hoy no existen modelos Django de levantamiento, marco o job topográfico: la búsqueda de `class Levantamiento|Survey|Marco…` no encontró nada en `server\`. Tampoco hay htmx en `server\`: solo aparece en `spikes\s1\templates\shell.html:18` (`htmx.org@2.0.4`). Las pruebas «E2E de Django» no usan navegador (`server\tests\django\test_e2e.py`).
- [H] Tokens del visor v3: `APP-INTERNA-v3\web-viewer\src\ui\tokens.css` (alturas en rem; `--h-fila` 1,5 rem; cómoda 2 rem; táctil 2,75 rem). La ESPEC pide un único `tokens.css` compartido entre Django y el visor, y vendorizar htmx (`docs\ux\ESPEC_UX_UI_v01.md:13, 22`).
- [H] ADR 0030 cubre la visibilidad del Mandante **solo en incidencias**. Para topografía no hay ADR.
- **NV** No encontré la ficha de «entrada y navegación» (catálogo de módulos, barra superior y menú lateral por proyecto) en `APP-INTERNA*`. Las medidas del shell que siguen son [S] y se reemplazan por las de esa ficha cuando exista.
- [E] Que htmx 2 detenga el sondeo con una respuesta HTTP 286 (docs de htmx, sección *polling*): no lo consulté hoy y Sonnet debe verificarlo.
- [S] «Marco incompatible» al publicar = `georref_estado.comparables(marco_lev, marco_paquete, vinculos)` devuelve NO_EVALUADO.

## 3. Decisiones del usuario (opciones + recomendación)
| ID | Decisión | Opciones | Recomendación | Bloquea |
|---|---|---|---|---|
| D-U1 | EPSG que trae la cabecera | (a) mostrarlo como evidencia de solo lectura antes de declarar · (b) en el paso 1 solo decir «la cabecera trae / no trae código»; el número se muestra **después** de confirmar y solo para comparar · (c) precargarlo | **(b)**: es la lectura estricta de R5 y del control negativo pedido. (c) queda descartada porque viola R5 | T11 |
| D-U2 | Matriz de acciones (tabla §A.5) | como está propuesta · ajustarla | Como está propuesta; ADMIN solo lee (igual que `diseno.*`) | T1 y todo lo que depende |
| D-U3 | Quién registra la validación EPSG | REVISOR · REVISOR + COORDINADOR + DIRECCION (siempre ≠ declarante) | REVISOR + COORDINADOR + DIRECCION | T12 |
| D-U4 | Qué ve el Mandante en Topografía | (a) solo levantamientos compartidos: Resumen y Derivados descargables, sin coordenadas absolutas salvo en EPSG_VALIDADO · (b) nada en el MVP | **(a)**, con un ADR nuevo (siguiente número libre) que extienda ADR 0030 a topografía | T9, T13 |
| D-U5 | Eliminar un levantamiento | archivar con motivo (reversible) · eliminar con confirmación por nombre | Archivar: el SHA es inmutable y el archivo puede estar referenciado en paquetes | T6 |
| D-U6 | Edición de puntos de control | filas htmx + CSV · isla TS tipo planilla (pegar desde Excel) | htmx + CSV; isla solo si las pruebas de uso lo piden | T12 |
| D-U7 | Medidas del shell (barra 3 rem, menú 15 rem) | provisionales · esperar la ficha de entrada y navegación | Provisionales como tokens, para cambiarlas en un solo lugar | T3 |
| D-U8 | D7: tolerancias y mínimo de puntos | dato del usuario con fuente | La UI no trae valores por defecto; las pruebas usan FIXTURE | Ninguna en la UI |

Siguen solo en manos del usuario: C-15 (datos por levantamiento), D-T7 y D-T8. La UI no los presupone.

## 4. Tareas (Sonnet 5.5, un commit cada una)
Bases: **[F-v3]** = fusión de v3 en main; **[F-mvp]** = mvp-base fusionada; **[F-nav]** = ficha e implementación del shell de entrada y navegación. Rutas relativas al repositorio.

| T | Archivos | Depende de | Criterio medible (con control negativo) | Comando |
|---|---|---|---|---|
| T0 | `docs/ux/FICHA_UI_TOPO_GEORREF.md` (resumen fiel de esta ficha) | aprobación | El archivo existe y lista D-U1…D-U8 con lo decidido | `git diff --stat` |
| T1 | `server/accounts/roles.py`, `server/tests/django/test_roles_y_config.py` | D-U2, D-U3 | Matriz §A.5 exacta. Una acción desconocida → `AccionDesconocida`. CLIENTE_OBSERVADOR sin acciones de escritura | `pixi run python -m pytest server/tests/django/test_roles_y_config.py` |
| T2 | `server/topografia/{apps,models,servicios,textos}.py` + migración; `server/tests/django/test_topografia_servicios.py` | T1, [F-mvp] | El estado se guarda solo como salida de `derivar_estado`. `declarar()` sin `confirmar=True` → error y estado intacto. Actor de servicio → `PermissionDenied`. Validador = declarante → rechazo. Importar un manifiesto no cambia el estado. Todas las GET dejan el estado idéntico (estado antes = estado después, en las 6 rutas) | `pixi run python -m pytest server/tests/django/test_topografia_servicios.py` |
| T3 | `web-viewer/src/ui/tokens.css` (solo tokens de tamaño §A.6), tarea `sync-tokens` en `pixi.toml`, `server/core/static/core/tokens.css`, prueba de igualdad por SHA | [F-v3], D-U7 | SHA de la copia en Django = SHA del original. 0 literales de color nuevos. Los pares de contraste existentes siguen verdes | `pixi run test-visor` y `pixi run python -m pytest -k tokens` |
| T4 | Integrar `base_proyecto.html` (shell de [F-nav]) y vendorizar htmx en `server/core/static/` | [F-nav] | 0 solicitudes a CDN (comprobado en E2E) | `pixi run dev` + E2E de T14 |
| T5 | `server/topografia/{vistas,urls}.py`, `templates/topografia/{lista,_tabla,_fila,_insignia_georref}.html`, `static/topografia/topografia.css` | T2–T4 | §A.1: columnas y orden exactos; `aria-sort`; «n de N». Ningún `hx-target` apunta a un ancestro del shell | `pixi run python -m pytest server/tests/django/test_topografia_vistas.py` |
| T6 | `detalle.html`, `_pestana_resumen.html`, `_pestana_georreferencia.html`, archivar | T5, D-U5 | Pestañas según el patrón APG con activación manual. La URL `?pestana=` restaura la pestaña | ídem |
| T7 | `_pestana_procesamiento.html`, `_job_fila.html`, formulario de parámetros | T6, Topo-0 T5/T6 (en las pruebas basta un runner falso) | Sondeo solo en EN_COLA/EN_PROCESO; terminal → 286, sin más solicitudes en 6 s. Parámetro sin fuente ni FIXTURE → 422 | ídem |
| T8 | `_pestana_control.html`, `_pestana_derivados.html` | T6, Topo-0 T9 | RMSE solo con COMPROBACIÓN. Un AJUSTE usado como COMPROBACIÓN se rechaza. Banner de obsoleto cuando cambia `georeference_id` | ídem |
| T9 | `_pestana_publicar.html`, `_dialogo_confirmar.html` | T6, Topo-0 T11, G1 T8, D-U4 | §A.2.6: con marco incompatible el botón tiene `aria-disabled="true"` y un motivo visible; el POST da 409 y no crea paquete | ídem |
| T10 | `_dialogo_importar_aerogeo.html` | T5, Topo-0 T10 | Esquema inválido → error con motivo. Estado de georreferencia idéntico antes y después | ídem |
| T11 | `templates/topografia/asistente/{paso1,paso2}.html`, `formularios.py` | T2, T4, D-U1 | §A.3: el campo EPSG vacío no contiene el código de la cabecera. 0 `datalist`. 0 radios `checked` en un borrador nuevo | `pixi run python -m pytest server/tests/django/test_topografia_asistente.py` |
| T12 | `asistente/{paso3_vinculo,paso3_validacion}.html` | T11, G1 T5, D-U6 | Con menos de 3 puntos de AJUSTE, puntos colineales o k fuera de rango aparece la alerta literal y no se puede confirmar. Confirmar exige la casilla. Sin COMPROBACIÓN, «Confirmar vínculo…» queda deshabilitado con motivo | ídem |
| T13 | Vistas del Mandante (proyección de solo lectura) | T5–T9, ADR de D-U4 | Levantamiento no compartido → 404. En un estado distinto de EPSG_VALIDADO, el HTML no contiene coordenadas (regex §7) y sí contiene la frase obligatoria | `…pytest -k mandante` |
| T14 | Playwright para Django: `e2e-gestion/` + `playwright.config` [S: puede venir de F-nav] | T5–T13 | §A.7 completo: axe, viewports, forced-colors y reduced-motion | `pixi run e2e-visor` (o la tarea nueva `e2e-gestion`) |
| T15 | `docs/ux/GLOSARIO_UI.md` (sección Topografía) y `server/tests/django/test_glosario_topografia.py` | en paralelo con T5 | Cada cadena de `textos.py` figura en el glosario y viceversa. Los términos «No usar» no aparecen | `…pytest -k glosario` |
| T16 | `docs/INFORME_ENCARGO<n>.md`, `knowledge/ESTADO.md`, capturas en `web-viewer/capturas/topo/` | todas | Informe con el formato de los anteriores. Capturas para la revisión de diseño de Opus | `/verificar-cambios` |

T1, T2 y T15 pueden avanzar ya. T3–T14 esperan [F-v3], [F-mvp] y [F-nav].

## 5. Efecto sobre coordenadas, unidades y precisión
- La UI no transforma CRS: solo muestra y captura.
- Toda entrada de coordenadas va a float64 en el servidor. La entrada acepta **un solo** separador decimal (coma o punto) y **no acepta separador de miles**. Con más de un separador: «Use un solo separador decimal, sin separador de miles.» Así se evita que «1.234» se lea como 1234.
- La pantalla usa formato es-CL; la copia técnica usa punto.
- En un estado no absoluto, «Copiar» entrega `X Y Z (local <sistema>)`.
- Golden nuevo: ida y vuelta de 1000 valores sintéticos (entrada es-CL → float64 → pantalla → copia técnica) con diferencia 0, y rechazo de `1.234,5,6` y `1.234.567`.
- Las unidades de los puntos son m (`origen_m` y `destino_m`). Si el levantamiento declara mm, el error lo detecta el rango de k del kernel, no la UI.

## 6. Contratos tocados
Ninguno. Criterio: `git diff --stat main -- contracts server/jej_kernel/reglas.py web-viewer/src/geo-core` vacío. `roles.py` y `tokens.css` no están protegidos, pero cambian por D-U2 y D-U7.

## 7. Riesgos y controles negativos
- **Sugerencia de EPSG.** Render del asistente con una cabecera FIXTURE que trae el código 99999:
  - `input[name=epsg_h]` con `value=""`, sin `list`, sin `placeholder` con dígitos y con `autocomplete="off"`;
  - «99999» no aparece en el HTML de los pasos 1–2 (D-U1 b);
  - no existe ningún botón «Usar el de la cabecera».
- **Estado sin acción humana.** Para cada endpoint, cada GET, sondeo, importación o job terminado deja `estado_georreferencia` idéntico. Un POST sin `confirmar` da 422 y uno de un actor de servicio o IA da 403, ambos sin cambio. El estado solo puede **bajar** sin confirmación (R3) y siempre lo anuncia un `role="status"`.
- **Valores por defecto.** En un borrador nuevo, todos los campos de tolerancia, mínimo de puntos, unidades y uso de punto están vacíos o sin seleccionar (conteo de `checked` = 0; conteo de `value` no vacío = 0).
- **Mandante.** Regex `\d{1,3}(\.\d{3})+,\d+|\d{5,}[.,]\d+` → 0 coincidencias en sus páginas si el estado es distinto de EPSG_VALIDADO.
- **Publicar con marco incompatible.** El motivo está en texto visible (no solo en un tooltip) y el POST da 409.
- **Riesgo de dependencia.** Si [F-nav] define otro shell, T5–T9 solo cambian los tokens de T3.

## 8. Verificación final
`/verificar-cambios` en verde. Revisión rutinaria con el subagente `reviewer`. La revisión de diseño la hace Opus con las capturas de T16.

## 9. Cierre (Sonnet)
`docs/INFORME_ENCARGO<n>.md` (ejecutor, verificación, criterios, hallazgos, decisiones, límites) y `knowledge/ESTADO.md`: Topo-0 T14 y G1 T11 implementados, C-15 sigue abierta en datos.

---

# Anexo A — Especificación de pantallas

## A.0 Mapa de navegación
```
Catálogo de módulos → Proyecto ▸ menú lateral «Topografía»
  /p/<proy>/topografia/                       Tabla de levantamientos
    ├─ «Importar manifiesto AeroGeo…» → <dialog> → detalle del destino
    ├─ «Subir levantamiento…»         → <dialog> → detalle (pestaña Resumen)
    └─ fila (enlace en Nombre) → /p/<proy>/topografia/<lev>/?pestana=resumen|georreferencia|procesamiento|control|derivados|publicar
         ├─ Georreferencia ▸ «Declarar georreferencia» / «Cambiar declaración…»
         │     → /p/<proy>/topografia/<lev>/georreferencia/declarar/?paso=1|2|3  (borrador en servidor)
         │     → al terminar o salir: detalle ?pestana=georreferencia
         └─ «Abrir en visor» → visor v3 (isla TS; capas de Topo-0 T13); la insignia del visor enlaza a ?pestana=georreferencia (G1 T10)
Migas: «<Proyecto> / Topografía / <Nombre>» [ / «Declarar georreferencia»]
```
El prefijo `/p/<proy>/` es [S] y lo define [F-nav].

## A.1 Tabla de levantamientos (htmx)
**Layout a 1280×800:** barra superior `--h-barra-sup` 3 rem · menú lateral `--w-menu-proy` 15 rem · contenido 65 rem con un relleno de 1 rem.
- **Encabezado (5 rem):** migas en 12/400 `--text-muted`; h1 «Topografía» en 20/600 `--font-marca`; conteo «<N> levantamientos» en 13 `--text-muted`. A la derecha: «Subir levantamiento…» (primario), «Importar manifiesto AeroGeo…» (secundario).
- **Barra de filtros (2,5 rem):** «Filtrar levantamientos» (búsqueda, 16 rem, placeholder «Nombre o ID»); menús «Georreferencia ▾», «Tipo ▾», «Procesamiento ▾», «Publicación ▾»; «Quitar filtros»; a la derecha, «Columnas ▾».
- **Tabla:** cabecera `--h-cabecera-tabla` y filas `--h-fila` con `--zebra`. Pie de 2 rem: «<n> de <N>» y paginación de 50 filas.
- **Medidas calculadas [E]:** 23 filas visibles en densidad compacta a 1280×800 y 22 a 1024×768 (por el cálculo de alturas).

**Columnas por defecto (orden y ancho):**
1. Georreferencia 10 rem (insignia)
2. Nombre `minmax(12rem,1fr)`: enlace al detalle; el ID va en un tooltip
3. Tipo 5 rem (LAS · LAZ · COPC · GeoTIFF · Manifiesto AeroGeo)
4. Marco 10,5 rem: «A · EPSG <n>», «C · <sistema>», «B · sin georreferencia» o «sin declarar»
5. Procesamiento 10 rem
6. Publicación 7,5 rem
7. Actualizado 6 rem: `dd-mm-aaaa`, orden por defecto descendente
8. ⋯ 2 rem: Abrir · Abrir en visor · Declarar georreferencia · Archivar…

En «Columnas ▾», ocultas por defecto: ID (mono, truncado medio) · QA control · Responsable · SHA.

A 1024×768: el menú lateral pasa a riel de 3 rem y la columna Actualizado se oculta (sigue disponible en «Columnas»). Sin scroll horizontal de la página; a zoom 200 % el contenedor de la tabla tiene scroll propio (excepción de WCAG 1.4.10 para tablas de datos).

**Insignias (ícono + palabra; el borde de 1 px se ve también en forced-colors):**

| Estado | Tabla | Token |
|---|---|---|
| PENDIENTE_DECLARAR | «Sin declarar» | aviso |
| SIN_GEORREFERENCIA | «Sin georreferencia» | info |
| LOCAL_DECLARADO | «Local declarado» | aviso |
| VINCULADO | «Vinculado · NO validado» | aviso |
| EPSG_DECLARADO | «EPSG declarado · NO validado» | aviso |
| EPSG_VALIDADO | «Validado» | ok |

En el detalle se usan los textos completos de G1 (`FICHA_GEORREF_G1.md:15`).

**Procesamiento:** «Sin procesar» · «En cola» · «En proceso · <etapa>» · «Terminado» · «Falló» · «Obsoleto».
**Publicación:** «Borrador» · «Publicado» · «Compartido con mandante».

**Estados de la tabla:**
- **Vacío, con permiso:** «Aún no hay levantamientos en este proyecto.» / «Suba un archivo LAS, LAZ, COPC o GeoTIFF, o importe un manifiesto AeroGeo.»
- **Vacío, sin permiso:** «Cuando el equipo de topografía suba levantamientos, aparecerán aquí.»
- **Vacío, Mandante:** «No hay levantamientos compartidos con usted.»
- **Filtro sin resultados:** «Ningún levantamiento coincide con los filtros.» y el botón «Quitar filtros».
- **Cargando:** se muestra solo si pasan más de 300 ms; «Cargando levantamientos…» con `aria-busy` y sin animación.
- **Error:** «No se pudo cargar la lista: <motivo>.» y el botón «Reintentar».
- **Sin acceso (403):** «No tiene acceso a la topografía de este proyecto.»

## A.2 Detalle del levantamiento
**Encabezado (5,5 rem):**
- migas;
- h1 = nombre;
- línea de insignias: georreferencia (texto G1), publicación, «SHA-256 <8…8>» con botón «Copiar SHA» y FIXTURE cuando aplique;
- acciones a la derecha: «Abrir en visor» (si no hay GLB queda deshabilitado con el motivo «Sin derivados para el visor: procese el MDT.») y «⋯» (Archivar…).

**Pestañas (2,25 rem):** `role=tablist`; activa con barra de 3 px `--tab-activa`; activación manual (Enter o Espacio) para no disparar una solicitud con cada flecha; `hx-get` hacia `#panel-topo` con `hx-push-url`.

**Cuerpo:** principal `1fr` + aside «Ficha técnica» de 20 rem (`--w-aside`): formato, tamaño, puntos o píxeles (según la cabecera), extensión en unidades de origen, unidades declaradas, marco, procedencia (versión de AeroGeo + SHA), subido por y fecha. Con un contenido menor de 60 rem (a 1024), el aside pasa a `<details>` «Ficha técnica» sobre el panel.

1. **Resumen.** Lista del flujo, una fila por etapa: Subida · Cabecera leída · Georreferencia · Procesamiento · Control · Publicación. Cada fila lleva estado (ícono + palabra) y un enlace a la siguiente acción. Debajo, «Avisos» con los textos del kernel, por ejemplo «El CRS de la cabecera difiere del declarado».
2. **Georreferencia.** Rejilla de etiqueta, valor y fuente con: Caso, CRS horizontal, Cota, Unidades, Sistema local, Documento, «Declaró: <nombre> (U-nnnn) · <fecha> · <canal>», Vínculo (RMS y número de puntos, enlace), Validación. Botones «Declarar georreferencia» (si está PENDIENTE) o «Cambiar declaración…», y «Registrar validación…» (D-U3).
   - Tabla «Historial de marcos»: ID, estado, fecha, persona y motivo de baja.
   - Recuadro fijo: «La plataforma no valida EPSG ni datum: exige declararlos y los compara por igualdad.»
3. **Procesamiento.**
   - **Tabla de jobs:** Job · Estado · Etapa · Inicio · Duración · Parámetros (valor + fuente o FIXTURE) · Salida (SHA) · ⋯ (Ver registro, Reintentar).
   - **Nuevo procesamiento:** formulario sin valores por defecto, con un par «valor + Fuente» y la casilla «Valor FIXTURE (sin fuente de ingeniería)» por parámetro.
   - **Bloqueado si el estado es PENDIENTE_DECLARAR** (salvo `topo_validar`): «Declare la georreferencia antes de procesar: los derivados dependen del marco.» con el enlace «Declarar georreferencia».
   - **En proceso:** «En proceso · etapa: <texto del worker> · desde <hh:mm>». La barra de avance aparece solo si el worker informa una fracción; no hay spinner.
   - **Falló:** «Falló en la etapa «<etapa>»: <motivo>.»
   - **Anuncio por `role=status`:** solo al llegar a un estado terminal.
4. **Control.**
   - Tabla: Punto · Uso · dE · dN · dH · d2D (mm) · Resultado.
   - Línea: «RMSE calculado solo con puntos de COMPROBACIÓN (<n>).»
   - Sin tolerancia con fuente: «Sin tolerancia con fuente: NO_EVALUADO.»
   - Marcos distintos: «Comparación no disponible: los levantamientos están en marcos distintos».
   - Pie fijo: «Este control no afirma cumplimiento de ninguna norma.»
5. **Derivados.**
   - Tabla: Derivado (MDT COG · Curvas GeoJSON · Curvas DXF BORRADOR · Volumen · GLB del visor) · Versión · Job · Parámetros · SHA · Estado (Vigente u Obsoleto) · ⋯ (Descargar, Abrir en visor).
   - Banner de obsoleto (aviso): «Derivados obsoletos: la georreferencia cambió el <fecha> (marco <id>). Vuelva a procesar para actualizarlos.»
6. **Publicar.**
   - **Lista de condiciones** (ícono + palabra cada una): QA publicable (0 fallas y 0 sin evaluar) · Derivados vigentes · Marco compatible con el paquete · Frase «Georreferencia NO validada» presente si el estado es distinto de EPSG_VALIDADO.
   - **Paquete:** selector de paquete y casillas de los derivados a incluir. Bloque «Lo que esta publicación no demuestra:» con la lista de solo lectura.
   - **Bloqueos.** «Publicar…» queda con `aria-disabled` y `aria-describedby` apuntando al motivo, que se muestra como texto visible:
     - marco incompatible: «No se puede publicar: el marco de este levantamiento («<nombre>», <estado>) no es comparable con el del paquete («<nombre>», <estado>). Vincule los marcos o elija un paquete con el mismo marco.»
     - QA: «No se puede publicar: QA con <f> fallas y <ne> sin evaluar.»
   - **Diálogo de publicación:** «Publicar en el paquete <nombre>». El foco inicial va a «Cancelar»; luego «Publicar».
   - **«Compartir con el mandante…»** (D-U4). Si el estado es distinto de EPSG_VALIDADO: «Coordenadas no validadas: no se comparten con el mandante. Verá el ID y los derivados sin coordenadas absolutas.» Exige la casilla «Entiendo lo que verá el mandante». «Dejar de compartir…» exige motivo.

**Diálogo «Importar manifiesto AeroGeo…»** (`<dialog>` modal, 40 rem):
- Campos: archivo `.json`; destino («Levantamiento existente» o «Nuevo»).
- Vista previa: versión de AeroGeo, SHA del árbol o wheel, bases y puntos de control (marco y época), `plano_local@1` (huella).
- Avisos fijos: «La huella identifica el archivo; no lo autentica.» · «Importar no cambia el estado de georreferencia: los puntos entran como candidatos.»
- Errores: «El archivo no es un manifiesto aerogeo/manifiesto@1: <motivo>.» · «Versión de manifiesto no soportada: <v>.» · «Fuera del radio de validez del plano local: no se proyecta.»
- Botón: «Importar como candidatos».

**Archivar** (D-U5): motivo obligatorio. Botón «Archivar levantamiento», nunca «Eliminar».

## A.3 Asistente G1 (htmx, página completa dentro del shell)
**Layout:**
- encabezado de 5 rem: h1 «Declarar georreferencia · <nombre>»;
- indicador de pasos horizontal de 2,5 rem con `aria-current="step"`: «1 ¿Qué sistema trae?» · «2 Declarar y confirmar» · «3 Puntos de control»;
- rejilla: formulario `1fr` (máx. 46 rem) + aside de 20 rem «Lo que dice el archivo»;
- barra de acciones fija abajo, de 3,5 rem: «Salir sin declarar» · «Atrás» · «Guardar borrador» · «Siguiente» / «Confirmar declaración…».

En el paso 3, el aside se convierte en una franja resumen de 2 rem para que la tabla use 63 rem. A 1024, el aside pasa a `<details>`.

**Paso 1.** `fieldset` con la leyenda «¿En qué sistema vienen las coordenadas de este levantamiento?». Radios sin selección inicial:
- «A · Sistema con código EPSG»: «El levantamiento declara un sistema proyectado con código EPSG en su documento de respaldo.»
- «B · Sin georreferencia»: «Coordenadas arbitrarias del escáner o del modelo, sin sistema de referencia.»
- «C · Coordenadas locales de obra»: «Plano topográfico local o sistema de la obra, con nombre y documento de respaldo.»
- Sin elección: «Elija A, B o C para continuar.»
- «Salir sin declarar»: «El levantamiento seguirá «Sin declarar».»
- Aside (D-U1 b): «La cabecera trae un código EPSG: se mostrará para compararlo cuando confirme su declaración.» o «La cabecera no trae código EPSG.» o «La cabecera trae WKT sin código EPSG; no se deduce el código.»

**Paso 2 (según el caso).**
- **Caso A:**
  - «EPSG horizontal» (`inputmode=numeric`, `autocomplete=off`, sin placeholder ni datalist). Ayuda: «Escriba el código del documento de respaldo. La plataforma no valida el código: solo exige declararlo.»
  - «Fuente del CRS horizontal».
  - `fieldset` «Cota (datum vertical)»: «Código EPSG vertical» / «Geoide o datum descrito» / «Sin datum vertical: cota local», más «Fuente de la cota».
- **Caso C:** «Nombre del sistema local», «Descripción», «Fuente» y «Manifiesto plano_local@1 (opcional)»: lista de manifiestos importados «<nombre> · SHA <8…8>», sin preselección.
- **Caso B:** aviso informativo «Solo medidas relativas. Para obtener E/N/EL, vincule con puntos de control en el paso 3.»
- **Todos los casos:**
  - `fieldset` «Unidades lineales» («metros (m)» / «milímetros (mm)», sin selección inicial) y «Fuente de las unidades».
  - «Documento de respaldo»: «Nombre y referencia del documento, no su contenido.»
  - Línea de solo lectura: «Declara: <nombre> (U-nnnn) · <fecha> · Asistente web».
  - Casilla «Declaro que estos datos provienen del documento indicado.»
  - Recuadro del resultado (no es una sugerencia; lo calcula `derivar_estado` sobre el borrador): «Al confirmar, el estado pasará de «<actual>» a «<nuevo>».»
- **Errores:** resumen `role=alert` con foco y enlaces a los campos; `aria-invalid` + `aria-describedby`; «Indique la fuente de <campo>.»
- **Diálogo «¿Confirmar la declaración?»:** lista de definición con todo lo declarado. Si reemplaza una declaración: «Esta declaración reemplaza la vigente (<id>). Se crea un marco nuevo, el estado pasa a «<nuevo>» y <n> derivados quedan obsoletos.» Foco inicial en «Volver»; botón «Confirmar declaración».
- **Tras confirmar:** `role=status` «Declaración registrada. Estado: <nuevo>.» Recién entonces, en el caso A, el aside muestra «Cabecera: EPSG <n>» y, si corresponde, «El CRS de la cabecera difiere del declarado».

**Paso 3 para B y C: «Vincular con un marco georreferenciado».**
- «Marco destino»: solo marcos del proyecto en EPSG_DECLARADO o EPSG_VALIDADO. Si no hay: «No hay marcos con EPSG en el proyecto. Declare primero un levantamiento de caso A.»
- Tabla con caption «Puntos de control (origen local → destino E/N/EL, m)». Columnas: ID 5 · Uso 8 («Elegir…» / «Ajuste» / «Comprobación») · X · Y · Z · E · N · EL 7 rem cada una (6,5 rem a 1024) · Fuente 6 · ⋯ 2.
- Botones «Agregar punto», «Importar CSV…», «Agregar desde manifiesto AeroGeo…». Los puntos importados entran sin uso asignado.
- Tolerancias: «Tolerancia de residuo 2D (mm)» + «Fuente», «Tolerancia de residuo vertical (mm)» + «Fuente». Nota: «Sin valor por defecto: use el de su especificación técnica.»
- «Calcular vínculo» → bloque «Vínculo propuesto»:
  - ΔE, ΔN, Δh (m), Giro (°), Escala k;
  - tabla de residuos;
  - «RMS de ajuste: 2D <x> mm · H <y> mm (<n> puntos de ajuste)» y «Comprobación independiente: máx. 2D <x> mm (<m> puntos)»;
  - alertas literales de G1 (escala fuera de rango, colineales, residuo en <id>);
  - con menos de 3 puntos de AJUSTE: «Se necesitan al menos 3 puntos de ajuste.»
- «Rechazar vínculo» · «Confirmar vínculo…»: deshabilitado sin COMPROBACIÓN, con el motivo «Agregue puntos de COMPROBACIÓN independientes.» El diálogo exige la casilla «Revisé los residuos y la comprobación con puntos independientes.» Nota fija: «Un vínculo por similitud no es una transformación geodésica rigurosa.»

**Paso 3 para A: «Validación con puntos de comprobación».**
- Tabla: ID · Residuo (mm) · Fuente.
- Campos «Tolerancia de residuo (mm)» + «Fuente» y «Mínimo de puntos» + «Fuente».
- «Registrar validación…»: para el declarante queda deshabilitado con el motivo «Usted declaró este marco: la validación la registra otra persona.»
- Salida: «Terminar sin puntos»; el estado se mantiene.

## A.4 Teclado, ARIA, forced-colors y reduced-motion
- **Atajos:** no hay atajos de una tecla (WCAG 2.1.4). Esc cierra los diálogos y devuelve el foco al botón que los abrió.
- **Teclado:** enlace «Saltar al contenido». En la tabla hay 2 paradas de Tab por fila (Nombre y ⋯). Las pestañas siguen el patrón APG (flechas, Inicio, Fin).
- **ARIA:** tabla con `<caption>` oculto; `aria-sort`; `aria-busy` en `#panel-topo`; `role=status` solo para cambios terminales.
- **Forced-colors:** insignias con borde `1px solid CanvasText`; foco `2px solid Highlight`; `aria-disabled` en `GrayText`; íconos en `currentColor`.
- **Reduced-motion** (o `jej.movimiento=0`): 0 transiciones; solo hover de 120 ms en el modo normal.
- **Táctil:** con `pointer:coarse`, objetivos de 44 px.

## A.5 Roles (propuesta D-U2/D-U3; las acciones son nuevas en `roles.py`)
| Acción | Admin | Coord. BIM | Proyectista (ESPEC/MODEL) | TOPOGRAFO | Revisor | Mandante |
|---|---|---|---|---|---|---|
| `topo.ver` | sí | sí | sí | sí | sí | solo lo compartido (D-U4) |
| `topo.subir` / `importar_aerogeo` | — | sí | — | sí | — | — |
| `topo.procesar` | — | sí | — | sí | — | — |
| `georref.declarar` / `confirmar_vinculo` | — | sí | — | sí | — | — |
| `georref.validar` (≠ declarante) | — | sí | — | — | sí | — |
| `topo.publicar` | — | sí | — | — | sí | — |
| `topo.compartir_mandante` | — | sí | — | — | — | — |
| `topo.archivar` | — | sí | — | — | — | — |

DIRECCION equivale a Coordinador BIM. Los roles internos sin permiso ven el botón deshabilitado con «Requiere el rol <roles>.» Al Mandante no se le muestra lo interno y recibe 404. La IA o un actor de servicio reciben 403 en toda escritura.

## A.6 Tokens
**Se usan los existentes:** superficies `--bg`, `--surface(-2,-3)`, `--header`/`--on-header`; texto `--text(-muted,-subtle)`; bordes `--border(-strong)`; `--primary`; `--focus(-halo)`; estados `--{error,aviso,ok,info}-{fg,bg}`; tabla y selección `--zebra`, `--hover-bg`, `--sel-bg`/`--sel-borde`, `--tab-activa`, `--deshabilitado-fg`; `--tooltip-*`; espaciado y forma `--esp-*`, `--radio-*`, `--elev-1/2/pop`; tipografía `--fs-12…24`, `--lh-ui`/`--lh-tabla`, `--font-ui`/`--font-mono`/`--font-marca`; tamaños `--control-h`, `--h-fila`, `--h-cabecera-tabla`, `--icono(-s)`; movimiento `--dur-hover`/`--dur-panel`.

**Nuevos propuestos (solo tamaño, ningún color):** `--h-barra-sup: 3rem` · `--w-menu-proy: 15rem` · `--w-menu-riel: 3rem` · `--w-aside: 20rem` · `--h-acciones-asistente: 3.5rem`. El estado «Obsoleto» usa `--text-muted` con ícono y palabra; no lleva color nuevo.

## A.7 Criterios de aceptación de la UI (E2E, T14)
1. axe: 0 violaciones en la tabla, en las 6 pestañas, en los 3 pasos y en los 3 diálogos, en ambos temas y ambas densidades.
2. A 1280×800 y 1024×768: `scrollWidth ≤ innerWidth`; al menos 20 filas visibles en compacta; la barra de acciones del asistente siempre visible.
3. Con reduced-motion: `document.getAnimations().length === 0` a los 300 ms.
4. Los controles negativos de §7 pasan.
5. Todas las acciones se alcanzan solo con teclado (recorrido con Tab registrado) y el foco vuelve al botón que abrió cada diálogo.
6. 0 solicitudes a dominios externos.

## A.8 Qué NO afirmar
- Que la plataforma valida EPSG o datum.
- Que el vínculo es una transformación geodésica rigurosa.
- Que AeroGeo procesa nubes o terreno.
- Que un RMSE «cumple ASPRS» o una norma chilena.
- Que C-15 está resuelta en datos.
- Exactitud absoluta de algún levantamiento.
- «Cumple WCAG 2.2 AA» (solo los criterios probados) o uso verificado con lector de pantalla.
- «Sin regresiones».
- Medidas del shell como definitivas mientras no exista la ficha de entrada y navegación (NV).

Archivos base consultados:
- `D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_TOPO0_AEROGEO.md`
- `D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_GEORREF_G1.md`
- `D:\I+D\APP-INTERNA-mvp\server\jej_topo\ingreso.py`
- `D:\I+D\APP-INTERNA-mvp\server\jej_kernel\georref_estado.py`
- `D:\I+D\APP-INTERNA-mvp\server\accounts\roles.py`
- `D:\I+D\APP-INTERNA-mvp\contracts\schemas\survey-frame-1.schema.json`
- `D:\I+D\APP-INTERNA-mvp\contracts\schemas\frame-link-1.schema.json`
- `D:\I+D\APP-INTERNA-mvp\docs\adr\0030-visibilidad-del-mandante.md`
- `D:\I+D\APP-INTERNA-v3\web-viewer\src\ui\tokens.css`
- `D:\I+D\APP-INTERNA-v3\docs\ux\GLOSARIO_UI.md`
- `D:\I+D\APP-INTERNA-v3\docs\ux\VISOR_V3.md`
- `D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_MOVIMIENTO_PORTADA_V2.md`
