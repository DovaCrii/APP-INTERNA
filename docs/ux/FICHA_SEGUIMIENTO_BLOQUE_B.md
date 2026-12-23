> Ficha O-1 de Opus 5.5 del 2026-12-14, guardada textualmente.
> Decisiones aprobadas por el usuario el 2026-12-14 («Aprobar todo»): D-S1 (a) seudónimo del Mandante solo en la presentación, ADR 0042 enmienda 0030 §1; D-S2 (a) franja en «Declarado, sin evidencia», enmienda 0035 §4; D-S3 (b) transiciones, comentarios y formulario mínimo para crear; D-S4 (a) leer cortes, vista previa, emitir y verificar (declarar/importar por API); D-S5 (a) evidencia = verificación de un Revisor distinto del declarante.
> El número del ADR lo confirma Sonnet con git log --all.

# Ficha O-1: FICHA_SEGUIMIENTO_BLOQUE_B, UI Django del seguimiento para el piloto LAN D6 (Opus 5.5 · 2026-12-14 · rama propuesta `encargo-<n>-seguimiento-ui`, creada desde `main` con G-V1 y F-nav ya fusionados)

## 1. Objetivo y fuera de alcance
**Objetivo:** construir las pantallas HTML de seguimiento, servidas por el servidor con htmx y sin SPA, sobre la capa G-V1 y el shell de F-nav:
- T-d13: tablero y lista de incidencias con filtros, más el detalle.
- T-d14: bandeja, con «Por verificar» primero.
- T-d15: avance físico y corte de avance, con la curva SVG y el estado «Declarado, sin evidencia» visible.
- Vista del Mandante en modo lectura (ADR 0030), sin identificadores internos (B17).

**Fuera de alcance:**
- T-d16 (panel en el visor) y T-d17 (glosario y legibilidad).
- La campana y `/notificaciones/`: siguen ocultas por D-N2.
- Importar el CSV y declarar avance desde la UI (salvo que D-S4 = b).
- Paginar la API y el seudónimo en la API (eso es E-I).
- `contracts/`, `reglas.py`, `geo-core` y `jej_kernel/*`.

## 2. Hechos y supuestos
- [H] La API v1 ya tiene listar con filtros estado/responsable/prioridad/tipo/línea/q, detalle con `acciones` {permitida, motivo}, acciones 403/404/409/422, comentarios, bandeja paginada por tramo, cortes, vista previa, verificar y anular (`server\seguimiento\api.py:179-531`). No pagina el listado (B16).
- [H] **El Mandante recibe hoy datos internos.** El filtro por COMPARTIDA y `proyectar_para_mandante` funcionan (`api.py:115,188-211`), pero la respuesta conserva `U-nnnn`, `version`, `route_sha256` y `design_version` (`api.py:138,162`; ADR 0030 §1 «ids U-nnnn»; INFORME_ENCARGO8_MVP_BASE.md:115). Además, `INC-nnnnnn` es correlativo por proyecto (`models.py:101-103`): los saltos entre números revelan cuántas incidencias internas hay.
- [H] **El Mandante nunca recibe `punto` ni `camara`.** `estado_georreferencia_verificado` devuelve siempre None (`jej_kernel\seguimiento.py:260-281`).
- [H] Avance y bandeja:
  - `seguimiento.ver_avance` excluye a AD y a MA (`accounts\roles.py:95`). La bandeja da 403 a MA y AD (`api.py:309`).
  - Con D-N1, en la UI el Mandante recibe 404 y el miembro interno sin permiso, 403.
- [H] No existe un modelo de «evidencia» documental. Lo que hay es la verificación de un Revisor distinto del declarante (`models.py:239-292`). `progress-cut/1` trae `real_declarado_pct`, `real_verificado_pct` y, por elemento, `completado` y `verificado` (`contracts\schemas\progress-cut-1.schema.json:50-89`).
- [H] Restricciones de ADR 0035:
  - La franja achurada se usa «para FIXTURE y georreferencia no validada, y para nada más» (`docs\adr\0035-capa-visual-gestion.md:15`).
  - D-NUM: E/N/EL se leen sin separador de miles con `es_cl_coord` (`:17`; `core\templatetags\formato.py:23`).
- [H] Choque de términos: en el glosario, «Corte» significa la caja de sección del visor (`docs\ux\GLOSARIO_UI.md:13,28`). En esta ficha siempre se escribe «Corte de avance».
- [H] Algunos mensajes del servicio están tuteados (`servicios.py:233` «Confirma que leíste…»). La UI no los muestra tal cual: los reemplaza por textos propios.
- [H] Ninguna de las dos bases está en `main`: G-V1 (`core/templates`, `gestion.css`) no está en `APP-INTERNA-hard` (glob vacío) y `server/portal/` no existe en ningún worktree. F-nav está sin implementar.
- [H] ADR reservados hasta 0041 (`HOJA_DE_RUTA_2026-12-14.md:104-108`). [S] El siguiente libre es 0042; Sonnet lo confirma con `git log --all`.
- [S] `kbandeja.texto_vencimiento` produce los textos de C4D («Vencida hace n días»…). NV: no leí su cuerpo.
- NV: que htmx conserve el foco en los intercambios; el rendimiento con más de 500 incidencias.

## 3. Decisiones del usuario (sin ellas se bloquean T0, T2, T4 y T6)
| Id | Opciones | Recomendación | Bloquea |
|---|---|---|---|
| D-S1 Seudónimo del Mandante | (a) Solo en la presentación: referencia opaca `R-` + HMAC(SECRET_KEY, proyecto+número)[:10]; personas como «Equipo J.E.J.»; sin `version`, SHA ni DesignVersion; la API sigue con U-nnnn hasta E-I (límite declarado); ADR 0042 enmienda ADR 0030 §1 · (b) UI y API ahora: toca `proyectar_para_mandante` (kernel) y la validación de `issue/1`, por lo que requiere aprobación de contrato · (c) dejarlo como hoy | **(a)** | T0, T2, T4 |
| D-S2 Franja en «Declarado, sin evidencia» | (a) Sí: ADR 0042 enmienda ADR 0035 §4. El significado no cambia: «no verificado» · (b) No: solo ícono y palabra de Advertencia | **(a)** | T0, T6 |
| D-S3 Escrituras de incidencias | (a) Transiciones («Mover a…», «Verificar y cerrar», rechazar, compartir con confirmación) y comentarios, sin crear · (b) lo de (a) más un formulario mínimo para crear (línea y `jej_id` tecleado, que el servidor valida contra la versión vigente según `servicios.py:139-146`; sin punto ni cámara), porque el piloto D6=a no tiene visor · (c) solo lectura | **(b)** | T4 |
| D-S4 Alcance del avance | (a) Lectura de cortes emitidos, vista previa, «Emitir corte de avance» (CO/DIR) y «Verificar» declaración (RV); declarar e importar quedan por API · (b) lo de (a) más declarar e importar el CSV en la UI | **(a)**: el PR queda ≤20 commits (D8); (b) va en una ficha siguiente | T6 |
| D-S5 Qué es «evidencia» | (a) Verificación registrada por un Revisor distinto del declarante, que es lo que existe. Textos «Declarado, sin evidencia» y «Declarado y verificado por revisor» · (b) adjunto documental (foto o acta): modelo y contrato nuevos, en otra ficha | **(a)**, sin afirmar nada en terreno | T6 |

## 4. Rutas con nombre (app `seguimiento`, `app_name="seguimiento"`, incluida desde `portal/urls_proyecto.py` de F-nav T5b)
`seguimiento:incidencias` `…/seguimiento/incidencias/?vista=tablero|lista&estado&responsable&prioridad&tipo&linea&q` · `seguimiento:incidencia` `…/incidencias/<ref>/` (INC-nnnnnn para internos y R-xxxxxxxxxx solo para MA; con la forma cruzada → 404) · `seguimiento:accion` POST `…/<ref>/acciones/<accion>/` · `seguimiento:comentar` POST `…/<ref>/comentarios/` · `seguimiento:crear` (si D-S3 = b) · `seguimiento:bandeja` `…/seguimiento/bandeja/?tramo&desde` · `seguimiento:avance` `…/seguimiento/avance/?linea&corte=AAAA-MM-DD` · `seguimiento:emitir_corte` POST · `seguimiento:verificar_avance` POST `…/avance/declaraciones/<id>/verificar/`. Cero rutas literales fuera de `urls.py` (control de T5b).

**Matriz rol × ruta** (anónimo → 302 `/ingresar/?next=`; no miembro o proyecto inexistente → 404 con cuerpo idéntico):
| Ruta | AD | CO/DIR | PR | RV | MA |
|---|---|---|---|---|---|
| incidencias | 200, lectura (acciones deshabilitadas con motivo) | 200 | 200 | 200 | 200, solo lista de compartidas |
| incidencia | 200 | 200 | 200 | 200 | 200 si está compartida y la ref es R-; si no, 404 |
| acción | 403 con motivo | según el kernel | según el kernel | según el kernel | 404 |
| comentar | según el servicio | 201 | 201 | 201 | 201 (siempre COMPARTIDO) |
| bandeja | 403 | 200 | 200 | 200 | 404 |
| avance y emitir/verificar | 403 | 200 / emitir | 200 / – | 200 / verificar | 404 |

## 5. Wireframes
**Tablero, 1280×800 compacta** (barra, menú y migas de F-nav):
```
Inicio › FX-P1 › Seguimiento › Incidencias                         [Tablero|Lista]  [+ Nueva incidencia]
Filtros: Estado[▾] Responsable[▾] Prioridad[▾] Tipo[▾] Línea[▾] Buscar[____] [Filtrar] [Quitar filtros]   12 de 40 (role=status)
┌ (i) Abierta 5 ─────┬ (◐) En curso 3 ────┬ (!) Resuelta, por verificar 2 ┬ (✓) Cerrada (verificada), último corte de avance 2 ┐
│INC-0…0012  Alta    │                    │                                │                                                │
│Fuga en junta T-07  │  tarjeta: ID mono truncado al medio · título 13/600, 2 líneas · tipo · responsable                        │
│Vencida hace 3 días │  · vencimiento en texto · [Mover a… ▾] (solo destinos permitidos)                                         │
└────────────────────┴────────────────────┴────────────────────────────────┴────────────────────────────────────────────────┘
Descartadas: filtro Estado = Descartada (no es columna).
```
Debajo de 1024, las columnas se apilan como secciones con h2 y conteo. A 360, la vista por defecto es la lista. Lista: tabla G-V1 con ID, Título, Tipo, Prioridad, Estado, Responsable, Vence y Línea; región con scroll propio, ID fijo y `aria-sort`.

**Detalle (interno):** cajetín (Estado · Tipo · Prioridad · Responsable · Vence · Visibilidad · Datos FIXTURE▨) y secciones General · Ancla · Fechas · Historial · Comentarios.
```
Ancla   Línea L-01 · Elemento TR-S03 (mono) · Versión de diseño 4
        Punto   E (m) 489573,214   N (m) 6290112,005   EL (m) 512,340  [Copiar]   ▨(!) Georreferencia NO validada
        (!) Ancla obsoleta: el elemento cambió en la versión vigente (C1 MODIFICADO). No cambia el estado.
Acciones: [Iniciar] [Resolver…] [Verificar y cerrar] [Rechazar resolución…] (las deshabilitadas, con motivo visible al lado)
```
**Detalle del Mandante:** banda «Modo lectura · Mandante», `R-7f3a…` y personas «Equipo J.E.J.». Sin punto, cámara, versión ni SHA. Solo comentarios compartidos y un formulario «Comentar»: «Este comentario lo verá el equipo J.E.J.».

**Bandeja:**
```
Resumen: Por verificar 2 · Vencidas 1 · Vence hoy 0 · Próximos 7 días 3 · Más adelante 4 · Sin fecha 1   (los 0 van sin caja)
h2 Por verificar (2)  | ID | Título | Resolvió | Resuelta | [Verificar y cerrar] [Rechazar resolución…] |
h2 Vencidas (1) …  tablas ordenables; [Ver más] pagina con `desde` (htmx, y sin JS con enlace GET)
```
**Avance:**
```
Línea [L-01▾]  Corte de avance [2026-12-11 · cronograma v2 · 3f9a1c0e…e02b ▾]   [Vista previa]  [Emitir corte de avance]
KPI: Programado 42,0 % · Real declarado 38,5 % · de ello, verificado 20,1 % · Desviación −3,5 pp    Estado: (!) Parcial (excluye 2 tareas)
Curva S (SVG del servidor, role=img + tabla equivalente)  ─ programado   ┄● real declarado   ○ corte en preparación
Tareas | WBS | Tarea | Inicio | Fin | Peso (m) | Fuente | Longitud derivada (m) | Prog. % | Real % | Desv. (pp) | Estado |
Declaraciones | Elemento | Fecha | Declaró | ▨(!) Declarado, sin evidencia  ó  (✓) Declarado y verificado por revisor | [Verificar] |
Alertas: elemento sin tarea · tarea sin elementos · vínculo huérfano · elemento en varias tareas
```
**Estados de todas las pantallas:**
- Cargando: la región lleva `aria-busy` y muestra «Cargando…» en `role=status`; sin spinner infinito.
- Error: parcial `_error` con ícono y «Error».
- Sin permiso: el MA recibe 404 «Página no encontrada…»; el interno, 403 (textos de F-nav §6).

## 6. Microcopy es-CL (usted)
- Vacíos:
  - «Aún no hay incidencias en este proyecto.»
  - «Sin resultados para estos filtros.» [Quitar filtros]
  - MA: «Aún no hay incidencias compartidas con usted en este proyecto.»
  - Bandeja: «Su bandeja está vacía: no tiene incidencias asignadas ni resoluciones por verificar.»
  - «Aún no hay cortes de avance emitidos para la línea {L}.»
  - «Sin cronograma. Un coordinador debe importar un CSV J.E.J. (schedule-csv/1) para calcular el avance.»
  - Textos de C4D en usted: «Programado: sin método declarado» · «Sin día de corte declarado en los parámetros del proyecto» (y «Emitir corte de avance» deshabilitado con ese motivo) · «Total no evaluado: {n} tareas sin peso con fuente» · «Unidad de peso kg no admitida en MVP-1».
- Errores:
  - 409: «La incidencia cambió mientras la editaba: ahora está {estado} ({persona}). Recargue para ver el cambio.» (al MA nunca se le muestra la persona).
  - 422 de texto: «Escriba la resolución.» / «Escriba el motivo.»
  - Compartir: «Confirme que leyó qué verá el Mandante: título, descripción, tipo, prioridad, estado, vencimiento, resolución vigente y los eventos desde hoy. No verá notas internas, personas ni coordenadas.» [ ] «Lo leí» [Compartir con el Mandante]
- Estados: Abierta · En curso · Resuelta, por verificar · Cerrada (verificada) · Descartada.
- No se usan: issue, ticket, task, Dashboard, ni «Corte» a secas.

## 7. Tareas (Sonnet 5.5; un commit por tarea; comando base `pixi run lint; pixi run test`)
| T | Archivos | Dep. | Criterio medible (con negativos) | Comando |
|---|---|---|---|---|
| T0 | `docs/ux/FICHA_SEGUIMIENTO_BLOQUE_B.md` (esta ficha, textual), `docs/adr/0042-presentacion-mandante-y-evidencia.md` (PROPUESTO; enmienda 0030 §1 y 0035 §4) | D-S1, D-S2 | El número no está usado en ninguna rama. Cita ADR 0018, 0029, 0030, 0035 y 0040 | `git log --all --name-only --format= -- docs/adr \| Select-String "0042-"` |
| T1 | `server/seguimiento/consultas.py` (extrae de `api.py` listar, detalle, acciones y bandeja); `api.py` pasa a usarlo | G-V1, F-nav T5 | El conteo de pruebas de la API y sus cuerpos no cambian. **Negativo:** quitar el filtro de MA en `consultas` hace fallar `test_api_seguimiento` | `pixi run python -m pytest server/tests -q -k seguimiento` |
| T2 | `server/seguimiento/presentacion.py` (estado → nivel, ícono y palabra; seudónimo; `vista_mandante` sin U-, version, sha ni DesignVersion), `server/tests/ui/test_seg_presentacion.py` | T1, D-S1 | Los 5 estados tienen ícono y palabra; solo «Declarado, sin evidencia» lleva `.no-verificado` (RESUELTA y CERRADA no). La referencia es estable y distinta entre proyectos. **Negativo:** el HTML del MA con FX-SECRETO sembrado no coincide con `U-\d{4}\|INC-\d{6}\|[0-9a-f]{64}\|route_sha` ni con el nombre de ningún usuario | `…pytest server/tests/ui/test_seg_presentacion.py -q` |
| T3 | `seguimiento/{urls,vistas}.py`, `templates/seguimiento/{incidencias,_tablero,_lista,_filtros,_tarjeta}.html` | T2, F-nav T3/T5b | Filtros por GET funcionan sin JS; «n de N» en `role=status`. «Mover a…» como botón de menú APG, sin arrastre ni atajos de una tecla (F-nav §5.5). **Negativos:** un filtro inválido muestra todo y un aviso; el partial con `HX-Request` como MA lista solo las compartidas | `…pytest server/tests/django/test_seg_ui_incidencias.py -q` |
| T4 | `templates/seguimiento/{incidencia,_acciones,_comentarios,_compartir,_crear}.html`, vistas POST con CSRF | T3, D-S3 | Transiciones solo por el servicio: 409 muestra el texto de §6 y el estado no cambia. Coordenadas con `es_cl_coord` y franja. **Negativos:** MA con `INC-…` o con una ref de incidencia interna recibe 404 de cuerpo idéntico al de una inexistente; compartir sin «Lo leí» da 422; un POST sin CSRF falla; 0 textos del servicio en tú | `…test_seg_ui_detalle.py -q` |
| T5 | `templates/seguimiento/{bandeja,_tramo}.html` | T1 | Suma de tramos = total. **Negativos:** MA → 404; AD → 403; «Verificar y cerrar» no aparece a quien resolvió la incidencia | `…test_seg_ui_bandeja.py -q` |
| T6 | `seguimiento/curva.py` (SVG determinista), `templates/seguimiento/{avance,_kpi,_tareas,_declaraciones,_alertas}.html` | T1, D-S2/4/5 | Dos renders del mismo corte dan el mismo SHA del SVG; «−» U+2212; la tabla equivalente iguala la curva. Los KPI salen de `progress-cut/1`, sin recalcular. **Negativos:** cambiar un punto cambia el SHA; MA → 404; AD → 403; una declaración sin verificar siempre muestra «Declarado, sin evidencia» | `…test_seg_ui_avance.py -q` |
| T7 | `server/tests/django/test_seg_matriz_rutas.py` | T3–T6 | Recorre todas las `seguimiento:*` × {AD, CO, DIR, PR, RV, MA, no miembro, anónimo} contra la tabla de §4. **Negativo:** una vista falsa sin control de acceso hace fallar la prueba | ídem |
| T8 | `seguimiento/management/commands/sembrar_seguimiento_fx.py` (solo por servicios; incidencias en los 5 estados, 2 compartidas, 1 corte, declaraciones con y sin verificar) | T1 | Idempotente; todo con `es_fixture=True` | `…test_sembrar_seguimiento_fx.py -q` |
| T9 | `web-viewer/e2e-gestion/seguimiento.spec.ts` (+@capturas, no se commitea) | T3–T8 | axe con 0 serious/critical en 2 temas × {360×800, 1024×768, 1280×800, 1280 al 200 %}. `scrollWidth ≤ innerWidth` (negativo: nodo de 2000 px). Foco ≥2 px no tapado. forced-colors: palabra visible y `.no-verificado` con borde doble. reduced-motion sin animaciones. Tras un intercambio htmx el foco vuelve al disparador | `pixi run e2e-gestion` |
| T10 | Revisión de diseño de Opus con las capturas; T11, correcciones de Sonnet | T9 | Correcciones aplicadas y T9 en verde | ídem |

Criterio global: `test_css_gestion` sigue en verde con 0 literales de color nuevos, 0 `style=` y 0 `title`; `git diff main -- web-viewer/src/ui/tokens.css server/accounts/roles.py` vacío.

## 8. Dependencias y conflictos de archivos
- **Dependencias:**
  - G-V1 (PR 17) en `main`.
  - F-nav: T3 (`base_proyecto.html` y htmx vendorizado), T5 (`proyecto_visible` 404 y `exigir_seccion`), T5b (`urls_proyecto.py` y convertidor) y T6 (`sembrar_fx` con 5 roles).
  - ADR 0030 aceptado antes del piloto (D9).
- **Conflictos y carriles:**
  - `roles.py`: 0 cambios.
  - `settings`: 0 cambios; se usa `BANDEJA_PAGINA_MAX`.
  - `tokens.css`: 0 cambios.
  - `GLOSARIO_UI.md`: 0 cambios (lo hace T-d17); se registran los términos en el informe.
  - `topografia/urls.py`: 0 cambios.
  - `portal/urls_proyecto.py` y `core/modulos.py` (sección «Seguimiento»): carril F-nav; se editan después de F-nav T5b.
  - Sprite de íconos en `scripts/sync_estaticos.py` (G-V1): solo se agregan íconos Tabler.

## 9. Coordenadas, unidades y contratos
- **Coordenadas:** solo cambia la presentación del punto de la incidencia.
  - E/N/EL en m, sin miles, 3 decimales y U+2212 (D-NUM); la copia técnica es exacta.
  - Siempre con franja y «Georreferencia NO validada» mientras `estado_georreferencia_verificado` sea None.
  - Golden: `test_formato` de G-V1 más un caso nuevo: 489573.2143 → «489573,214» y −12.5 → «−12,500».
- **Unidades:**
  - Longitudes con `es_cl_m`.
  - Porcentajes y pp con 1 decimal: criterio de presentación [S], igual que G2; se confirma en T10.
  - Sin cálculo nuevo.
- **Contratos:** ninguno. `git diff main -- contracts server/jej_kernel web-viewer/src/geo-core` debe quedar vacío (con D-S1 = b dejaría de estarlo y requeriría aprobación).

## 10. Riesgos y controles negativos
- Fuga al Mandante por partials htmx, atributos `data-*` o `HX-Trigger`: T2/T3/T7 revisan el HTML y las cabeceras.
- Enumeración por cuerpos 404 distintos: T4/T7.
- El listado no está paginado (B16): se declara; va a E-I.
- La API sigue entregando U-nnnn al Mandante: límite declarado mientras D-S1 = a.
- Choque de «Corte» con el glosario: §6.

## 11. Verificación y cierre
- `/verificar-cambios`, subagente `reviewer` y revisión de diseño de Opus (T10).
- Cierre (lo hace Sonnet): `docs/INFORME_ENCARGO<n>.md` (ejecutor, verificación, criterios, hallazgos, D-S1…D-S5, límites) y `knowledge/ESTADO.md`.

## 12. Qué NO afirmar
- Avance verificado en terreno, ni que «evidencia» sea un respaldo documental.
- Que el Mandante no pueda enumerar nada por la API: B17 queda abierta en la API si D-S1 = a.
- Compatibilidad BCF ni paridad con ACC, BIMcollab, P6 o Synchro.
- WCAG AA, uso con lector de pantalla o iPad.
- «Sin regresiones».
- Georreferencia validada.
- Rendimiento con muchas incidencias.
- Que el piloto esté listo (faltan B1–B5).

Archivos clave:
- `server\seguimiento\api.py`
- `server\seguimiento\models.py`
- `server\jej_kernel\seguimiento.py`
- `server\accounts\roles.py`
- `docs\ux\FICHA_SEGUIMIENTO_C4D.md`
- `docs\ux\FICHA_ENTRADA_NAVEGACION_V2.md`
- `docs\ux\REVISION_BRECHAS_2026-12-14.md`
- `docs\adr\0030-visibilidad-del-mandante.md`
- `docs\adr\0035-capa-visual-gestion.md`
- `docs\ux\FICHA_GESTION_VISUAL.md`
- `docs\ux\GLOSARIO_UI.md`
- `server\core\templates\core\_estado.html`
- `server\core\templates\core\_cajetin.html`

Nota: no edité nada. Para guardar la ficha en el repo, Sonnet la escribe en T0.
