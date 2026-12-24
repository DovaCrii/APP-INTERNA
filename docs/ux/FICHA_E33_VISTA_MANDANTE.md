> Ficha de Opus 5.6, aprobada por el usuario el 2026-12-24 (M1=A, M2=B, M3=A, M4=A, M5=A, M6=A).

# Ficha — Encargo 33: vista del Mandante (Opus 5.6 · 2026-12-24 · rama `encargo-33-vista-mandante`)

Solo leí archivos. No ejecuté pruebas ni comandos. Las rutas son relativas a la raíz del repo. Leí el código en el árbol de la rama del encargo 32; que sea igual a `origin/main` es un dato recibido (NV, se comprueba en T0).

**Lo principal**
- El Mandante tendrá dos pantallas propias: la lista de incidencias compartidas y su detalle, donde puede comentar. No reutilizan plantillas internas.
- **Ocultar datos solo en pantalla no basta.** Con su misma sesión, el Mandante puede abrir `/api/v1/…` y leer `INC-`, `U-nnnn`, versión y SHA. Recomiendo cerrarle esa API en este encargo (M2).
- No toca `contracts/`, el kernel, `roles.py` ni migraciones con las opciones recomendadas.

## 1. Objetivo y fuera de alcance

**Objetivo:** que un Coordinador o Dirección comparta una incidencia sabiendo qué se verá, y que el Mandante la lea y la comente sin recibir datos internos.

**Fuera:**
- Avance, cortes, bandeja, actividad, topografía (ADR 0037 reservado), documentos y visor.
- Correo, adjuntos, exportación, y edición o borrado de comentarios.
- Compartir varias incidencias a la vez.

## 2. Hechos y supuestos

- [H] La pantalla interna rechaza hoy COMPARTIR (`server/seguimiento/vistas.py:44-53`; `server/tests/django/test_seg_ui_detalle.py:124`).
- [H] Comparten COORDINADOR y DIRECCION, en cualquier estado (`server/jej_kernel/seguimiento.py:66-67`).
- [H] La proyección quita eventos internos, punto y cámara, pero conserva personas, `version`, SHA y notas (`server/jej_kernel/seguimiento.py:227-257`). La nota de REASIGNAR lleva ids `U-nnnn` (`:294`).
- [H] La API entrega esa proyección al Mandante (`server/seguimiento/api.py:122-134`, `:163-185`). El ADR 0042 §2 lo acepta como brecha B17.
- [H] No encontré uso de `/api/v1` en `web-viewer/src`.
- [H] `comentar()` usa la visibilidad que traía el objeto en memoria (`server/seguimiento/servicios.py:322`). Si alguien deja de compartir en ese momento, se guarda un comentario visible en una incidencia interna.
- [H] Ninguna plantilla muestra notificaciones: el equipo no se enteraría de un comentario del Mandante.
- [H] `JEJ_CLAVE_SEUDONIMO` está decidida en el ADR 0042, pero no existe en el código.
- [H] Una incidencia CERRADA pudo verificarla un Coordinador o el autor, no solo un Revisor (`server/jej_kernel/seguimiento.py:61`). Por eso **no se usa** «Declarado y verificado por revisor» en incidencias.
- [S] 50 filas por página y 4.000 caracteres por comentario son valores de interfaz, no de ingeniería.
- NV: rendimiento con miles de incidencias.

## 3. Decisiones del usuario

| # | Decisión | Opciones | Recomendación | Bloquea |
|---|---|---|---|---|
| **M1** | Qué puede hacer el Mandante | A: leer lo compartido y comentar · B: solo leer · C: también ver avance | **A**. C exige otra ficha y tocar permisos | T4, T5 |
| **M2** | API de seguimiento para el Mandante | A: dejarla abierta, como hoy · B: cerrarla con 403 · C: entregar seudónimos ⚠ `contracts/` y kernel | **B**. Con A, lo oculto en pantalla se lee por la API | T6 y publicar |
| **M3** | ¿Ve línea y elemento (`FX-L1-S04`)? | A: sí · B: no | **A**. Sirven para ubicar el problema y el ADR 0030 los permite | T2 |
| **M4** | Cómo se entera el equipo de un comentario | A: marca y filtro en la lista interna · B: nada por ahora | **A** | Parte de T5 |
| **M5** | Autor de los comentarios | A: «Usted», «Mandante», «Equipo J.E.J.», «Participante anterior» · B: nombre real entre Mandantes | **A** | T2 |
| **M6** | Enmiendas a los ADR 0040, 0042 y 0030 (§10) | A: aprobar · B: ajustar | **A** | T0 |

Con M2 = A se omite T6 y el informe declara la fuga. Push, PR y fusión requieren su autorización.

## 4. Diseño

### 4.1 Qué ve y qué no ve

| Ve | Nunca ve |
|---|---|
| Referencia `R-` + 10 hexadecimales | `INC-`, número correlativo o cantidad de incidencias internas |
| Título, descripción, tipo, prioridad, estado | Nombres, usuarios o ids `U-` |
| Vencimiento, solo como fecha | Versión, SHA o versión de diseño |
| Línea y elemento (M3) | Punto, cámara, E/N/EL o existencia de un punto guardado |
| Resolución vigente; motivo vigente si está descartada | Notas del historial, motivos de rechazo, reapertura o dejar de compartir |
| Eventos ocurridos mientras estuvo compartida: hecho y fecha | Eventos anteriores o de un periodo interno |
| Comentarios compartidos | Comentarios internos ni aviso de que existen |
| | Avisos por versión nueva, avance, bandeja, actividad, topografía |

**Límite declarado:** los textos libres se muestran tal como se escribieron. Si alguien puso un nombre en la descripción, el Mandante lo verá. La pantalla lo advierte antes de compartir.

### 4.2 Rutas y códigos

| Ruta | Nombre | Métodos |
|---|---|---|
| `/proyectos/<codigo>/seguimiento/compartidas/` | `seg:compartidas` | GET, HEAD |
| `/proyectos/<codigo>/seguimiento/compartidas/<ref>/` | `seg:compartida` | GET, HEAD, POST |

`ref` usa un convertidor con `R-[0-9a-f]{10}`.

| Quién | Resultado |
|---|---|
| Anónimo | 302 a ingresar; con `HX-Request`, 401 |
| No miembro o proyecto inexistente | 404 |
| Mandante | 200; 404 si la referencia no existe, no está compartida, colisiona o falta la clave |
| Cualquier rol interno | 404 (forma cruzada, ADR 0042) |

Las rutas `seg:*` actuales siguen dando 404 al Mandante. Todos los 404 usan la misma página.

### 4.3 Referencia `R-`

- HMAC-SHA-256 con `CLAVE_SEUDONIMO`. Mensaje exacto en UTF-8: `jej.ref-mandante/1/n{project.pk}/n{numero}`. Se toman los primeros 10 caracteres hexadecimales en minúscula.
- La colisión se busca entre **todas** las incidencias del proyecto. Las afectadas dan 404, salen de la lista y se registran con `logger.error`, sin título ni textos.
- Sin clave: 404 en ambas rutas y sin entrada en el menú. Con menos de 32 caracteres: error al iniciar.
- La referencia se mantiene si se deja de compartir y se vuelve a compartir.

### 4.4 Menú y Resumen

- **Menú del Mandante:** Inicio, Resumen, **Incidencias compartidas**. Usa el ícono existente `list-check`; no se agregan íconos.
- **Resumen, con incidencias:** panel «Incidencias compartidas» con «{n} incidencias compartidas con usted.» («1 incidencia compartida con usted.») y el enlace «Ver incidencias compartidas».
- **Resumen, sin incidencias:** se mantiene «Aún no hay contenido compartido con usted en este proyecto.»

### 4.5 Lista del Mandante

- Banda: «Modo lectura · Mandante». Debajo: «Puede leer lo que el equipo J.E.J. compartió con usted y agregar comentarios.»
- H1: «Incidencias compartidas». Un panel con filtro Estado por GET, conteo y tabla.
- Orden: número interno descendente, sin mostrarlo.
- Columnas: Referencia (mono, con enlace), Título, Tipo, Prioridad, Estado, Vence.
- Bajo 40rem quedan Referencia y Título; lo demás baja bajo el título (`.seg-angosta`).

| Estado | Texto |
|---|---|
| Vacía | «Aún no hay incidencias compartidas con usted en este proyecto.» |
| Filtro sin resultados | «Ninguna incidencia compartida tiene ese estado.» y enlace «Quitar filtro» |
| Filtro inválido | «El filtro no es válido. Se muestran todas las incidencias compartidas.» |
| Algo no se puede mostrar | «Hay contenido que no se puede mostrar en este momento. Avise al equipo J.E.J.» |
| Sin fecha | «Sin fecha» |

### 4.6 Detalle del Mandante

- Enlace «Volver a incidencias compartidas», banda, H1 con el título y referencia en mono.
- Desde 73rem, dos columnas: `minmax(0, 1fr)` y 20,5rem. Bajo ese ancho, una columna en el mismo orden del código.
- **No usar** `.seg-cuerpo--detalle`: bajo 73rem oculta la columna principal (`gestion.css:1798-1803`).

| Columna | Paneles |
|---|---|
| Principal | «Descripción» · «Resolución» o «Motivo del descarte», solo si hay texto · «Comentarios» con formulario |
| Lateral | «Datos»: Estado, Tipo, Prioridad, Vence, Línea, Elemento, Responsable («Equipo J.E.J.»), Compartida el · «Novedades»: hecho y fecha, lo último primero |

- Sin descripción: «Sin descripción.» Sin comentarios: «Aún no hay comentarios.»
- Novedades usa solo estas palabras:

| Evento | Texto |
|---|---|
| COMPARTIR | «Compartida con usted» |
| INICIAR | «En curso» |
| RESOLVER | «Resuelta, por verificar» |
| VERIFICAR_CERRAR | «Verificada y cerrada» |
| RECHAZAR_RESOLUCION | «Volvió a estar en curso» |
| DESCARTAR | «Descartada» |
| REABRIR | «Reabierta» |
| REASIGNAR | «Se actualizó el responsable o el vencimiento» |

Un evento sin texto en esta tabla no se muestra y hace fallar una prueba.

**Comentar**
- Rótulo: «Comentario». Ayuda: «Lo verán el equipo J.E.J. y los demás Mandantes de este proyecto. No se puede editar ni borrar.» Botón primario: «Enviar comentario».

| Caso | Código | Texto |
|---|---|---|
| Correcto | 302 | «Comentario enviado.» |
| Vacío | 422 | «Escriba el comentario.» |
| Más de 4.000 caracteres | 422 | «El comentario admite hasta 4.000 caracteres.» |
| Carácter nulo | 422 | «El texto tiene un carácter no permitido.» |
| Dejó de estar compartida | 404 | Página común |

El error conserva lo escrito.

### 4.7 Compartir, en el detalle interno

Panel nuevo «Visibilidad para el Mandante», después de las acciones.

**Interna**
- Texto: «Interna: el Mandante no la ve.»
- Coordinador y Dirección ven un `<details>` «Compartir con el Mandante», con:
  1. «Esto verá el Mandante», con los mismos campos y la misma función que usará su pantalla.
  2. «No verá notas internas, nombres de personas, coordenadas ni lo ocurrido antes de compartir. Revise que los textos no mencionen personas ni datos internos: se muestran tal como están escritos.»
  3. «Mientras esté compartida, también verá los cambios de estado, las resoluciones, los motivos de descarte y los comentarios que usted marque como visibles.»
  4. Casilla «Leí lo que verá el Mandante».
  5. Botón secundario «Compartir con el Mandante».

**Compartida**
- «Compartida con el Mandante desde el {fecha}. La ve con la referencia {R-…}.»
- `<details>` «Dejar de compartir»: «El Mandante dejará de verla de inmediato y no recibirá aviso. Lo que ya leyó o copió no se puede retirar.» Campo «Motivo (interno)» y botón «Dejar de compartir».

| Caso | Código | Texto |
|---|---|---|
| Compartida | 302 | «{INC}: compartida con el Mandante.» |
| Dejada de compartir | 302 | «{INC}: se dejó de compartir con el Mandante.» |
| Sin casilla | 422 | «Marque que leyó lo que verá el Mandante.» |
| Sin motivo | 422 | «Escriba por qué deja de compartirla.» |
| Rol sin permiso | 403 | «Solo un Coordinador o Dirección puede cambiar esta visibilidad.» |
| Cambió entretanto | 409 | Texto de conflicto existente |
| Falta la clave o la referencia colisiona | 422; botón deshabilitado | «La vista del Mandante no está disponible para esta incidencia. Avise al administrador.» |

- Los otros roles que operan ven el estado y el botón deshabilitado con su motivo. Administrador ve solo el estado.
- **Dejar de compartir funciona siempre**, aunque falte la clave.
- En una compartida, Resolver y Descartar muestran junto al campo: «El Mandante verá este texto.»

**Comentarios internos**
- El título pasa a «Comentarios». Cada uno lleva ícono y palabra: «Interno» o «Visible para el Mandante».
- En una compartida, casilla «Visible para el Mandante», **sin marcar**. Ayuda: «Si no la marca, solo lo verá el equipo J.E.J.»
- Casilla enviada en una incidencia interna: 422, «La incidencia no está compartida: el comentario no se guardó.»

**Lista interna (M4)**
- Bajo el título: «Compartida» y, si corresponde, «Comentario del Mandante sin respuesta».
- Filtro «Mandante»: Todas · Compartidas · Con comentario sin respuesta.
- «Sin respuesta» significa que el último comentario compartido lo escribió alguien cuyo rol **vigente** es Mandante. Un comentario interno no cuenta como respuesta.

### 4.8 Autor en comentarios (M5)

| Autor | Texto |
|---|---|
| Quien está mirando | «Usted» |
| Otro con rol vigente Mandante | «Mandante» |
| Rol vigente interno | «Equipo J.E.J.» |
| Sin membresía vigente | «Participante anterior» |

### 4.9 Apariencia y accesibilidad

- D2 variante A (ADR 0046): `.seccion--panel` con superficie y borde, tokens existentes, estado con ícono, color y palabra, códigos en mono. **Sin htmx, sombras, colores literales, `style=` ni `title`.**
- Todo funciona sin JavaScript. `data-una-vez` evita el doble envío.
- Un H1 por página y paneles con H2. La tabla usa `<caption>`, `th scope` y región con nombre y foco.
- Éxito con `role="status"` y error con `role="alert"`, enlazado al campo con `aria-describedby` y `aria-invalid`.
- `<title>`: «{R-…} · Incidencias compartidas» o «Incidencias compartidas».
- Objetivos según `--objetivo-min`; foco visible; sin desborde a 360, 640, 1024 y 1280 px; colores forzados legibles.

## 5. Tareas

Un commit por tarea. Antes de cada comando: `$env:npm_config_offline="true"`. Una sola PR: **no publicar T3 sin T4 y T6**.

**T0 · Base y documentos** (M1 a M6)
- **Archivos:** `docs/ux/FICHA_E33_VISTA_MANDANTE.md`, `docs/adr/0040-entrada-y-navegacion.md`, `docs/adr/0042-presentacion-mandante-y-evidencia.md`, `docs/adr/0030-visibilidad-del-mandante.md`, `docs/ux/GLOSARIO_UI.md`.
- **Cambio:** ficha, enmiendas de §10 y términos «Incidencias compartidas», «Referencia» y «Visible para el Mandante».
- **Criterio:** rama desde `origin/main` actualizado, con árbol igual al de `e32`; conteos iniciales registrados. Si algo está rojo, detenerse.
- **Negativo:** la ficha no contiene rutas locales del equipo.
- **Comando:** `git diff --stat origin/main encargo-32-declarar-avance; pixi run --frozen lint; pixi run --frozen test; pixi run --frozen e2e-gestion`

**T1 · Clave y referencia** (T0)
- **Archivos:** `server/config/settings/{base,test}.py`, `scripts/dev_fx.py`, nuevos `server/seguimiento/referencia.py` y `server/tests/django/test_seg_referencia.py`.
- **Cambio:** §4.3. `base.py` lee `JEJ_CLAVE_SEUDONIMO` sin valor por defecto; `test.py` usa una marcada FIXTURE; `dev_fx.py` genera una al azar y no la muestra.
- **Criterio:** misma entrada, misma referencia; otro proyecto, número o clave la cambia.
- **Negativos:** sin clave no hay referencia; 31 caracteres impide iniciar; una colisión simulada retira ambas y deja registro; no se usa `SECRET_KEY` como reemplazo.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_referencia.py -q`

**T2 · Datos para el Mandante** (T1, M3, M5)
- **Archivos:** nuevos `server/seguimiento/mandante.py` y `server/tests/django/test_seg_mandante_datos.py`; `server/seguimiento/{consultas,presentacion}.py`.
- **Cambio:**
  - Función única que arma un diccionario con **lista blanca** de campos (§4.1). La usan la vista previa y la pantalla del Mandante.
  - Parte de `incidencias_visibles(project, "MA")` y de `proyectar_para_mandante`. Nunca entrega el modelo ni un `User` a la plantilla.
- **Criterio:** claves exactas contra una tabla escrita a mano; igual número de consultas con 1 y 10 incidencias.
- **Negativos:** un texto centinela en cada fuente interna no aparece: comentario interno, rechazo, reapertura, reasignación, motivo de dejar de compartir y evento previo. Agregar un campo al contrato no lo muestra. Una proyección inválida se omite y activa el aviso.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_mandante_datos.py server/tests/ui/test_seg_presentacion.py -q`

**T3 · Compartir y dejar de compartir** (T2)
- **Archivos:** `server/seguimiento/{vistas,presentacion}.py`, `server/seguimiento/templates/seguimiento/{_detalle,_acciones}.html`, nuevos `_visibilidad.html` y `_datos_mandante.html`, `server/core/static/ui/gestion.css`, nuevo `server/tests/django/test_seg_ui_compartir.py`, `server/tests/django/test_seg_ui_detalle.py`.
- **Cambio:** §4.7. La vista pasa `confirmar=True` solo con la casilla marcada y traduce los textos del servicio, que tutean.
- **Criterio:** recorrido compartir, dejar de compartir y volver a compartir, con historial y auditoría.
- **Negativos:** Revisor, Especialista, Modelador, Topógrafo y Administrador reciben 403 y nada cambia; sin casilla, sin motivo o con versión vieja, nada cambia; sin clave no comparte, pero sí deja de compartir.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_compartir.py server/tests/django/test_seg_ui_detalle.py -q`

**T4 · Pantallas del Mandante** (T2)
- **Archivos:** `server/portal/acceso.py`, `server/seguimiento/urls.py`, nuevos `server/seguimiento/{convertidores,vistas_mandante}.py`, plantillas `compartidas.html` y `compartida.html`, `gestion.css`, nuevo `server/tests/django/test_seg_ui_mandante.py`, `server/tests/django/test_rutas_protegidas.py`.
- **Cambio:** §4.2, §4.5 y §4.6. `vista_proyecto` agrega `solo_mandante=False`: los internos reciben 404.
- **Criterio:** `TABLA` cubre las dos rutas con los ocho roles, no miembro y anónimo.
- **Negativos:**
  - El HTML completo no contiene `U-/d{4}`, `INC-/d+`, 64 hexadecimales, `route_sha`, `name="version"`, coordenadas FIXTURE, usuarios ni nombres.
  - `R-` ajena, no compartida, inexistente, de otro proyecto o con colisión: mismo 404, sin contar el CSRF.
  - `compartidas/INC-000001/` y `compartidas/1/`: 404.
  - Dejar de compartir da 404 en la solicitud siguiente.
  - Quitar `solo_mandante` o el filtro de visibilidad hace fallar las pruebas.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_mandante.py server/tests/django/test_rutas_protegidas.py -q`

**T5 · Comentarios** (T3, T4, M1, M4)
- **Archivos:** `server/seguimiento/{servicios,vistas,vistas_mandante,consultas}.py`, `_detalle.html`, `compartida.html`, `_tabla_incidencias.html`, `_lista.html`, nuevo `server/tests/django/test_seg_comentarios.py`, `test_seg_ui_detalle.py`, `test_seg_ui_incidencias.py`.
- **Cambio:**
  - `comentar()` vuelve a leer la incidencia con `select_for_update()` antes de decidir la visibilidad.
  - Comentario del Mandante, casilla interna, marca y filtro de §4.7.
- **Criterio:** el comentario del Mandante queda COMPARTIDO; el interno sin casilla queda INTERNO.
- **Negativos:**
  - Con un objeto desactualizado, ni Mandante ni interno guardan un comentario compartido en una incidencia interna.
  - El Mandante envía `accion=INICIAR` o `visible_mandante=0`: no cambia estado ni visibilidad.
  - Sin CSRF, 403. Un `<script>` sale escapado.
  - Un comentario interno no quita «sin respuesta».
  - Consultas constantes en la lista interna.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_comentarios.py server/tests/django/test_seg_ui_detalle.py server/tests/django/test_seg_ui_incidencias.py -q`

**T6 · Cerrar la API al Mandante** (T4, **solo con M2 = B**)
- **Archivos:** `server/seguimiento/api.py`, `server/tests/django/{test_matriz_api_404,test_seguimiento_api,test_seguimiento_georref,test_seguimiento_endurecimiento}.py`.
- **Cambio:** el perfil MA recibe 403 **antes** de buscar línea o incidencia. `/notificaciones` ya no le entrega elementos de proyectos donde es Mandante.
- **Criterio:** la matriz de abajo se cumple.
- **Negativos:** incidencia compartida, interna e inexistente dan el mismo 403; línea real e inexistente también; quien es Mandante en un proyecto e interno en otro conserva solo las notificaciones del segundo.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django -q -k "matriz_api or seguimiento"`

**T7 · Menú y Resumen** (T4)
- **Archivos:** `server/core/modulos.py`, `server/core/templates/core/_menu.html`, `server/portal/vistas.py`, `server/portal/templates/portal/resumen.html`, `server/tests/django/{test_barra_lateral,test_resumen,test_navegacion_d}.py`.
- **Cambio:** §4.4. Módulo `compartidas` con `solo_mandante=True`, visible solo si hay clave.
- **Criterio:** tabla por rol escrita a mano; Mandante: `inicio`, `resumen`, `compartidas`.
- **Negativos:** ningún interno ve la entrada; sin clave desaparece; el conteo no incluye internas ni de otros proyectos; Inicio no cambia.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_barra_lateral.py server/tests/django/test_resumen.py server/tests/django/test_navegacion_d.py server/tests/django/test_inicio.py -q`

**T8 · Recorrido y capturas** (T3 a T7)
- **Archivos:** nuevo `web-viewer/e2e-gestion/vista-mandante.spec.ts`; capturas en `web-viewer/capturas/gestion/e33/`.
- **Recorrido:** el Coordinador crea una incidencia, la comparte y comenta; el Mandante la abre desde el menú y responde; el Coordinador ve «sin respuesta» y contesta; deja de compartir; el Mandante recibe 404. Crea su propia incidencia para no alterar los datos de otros recorridos.
- **Criterio:** con y sin JavaScript; axe sin violaciones en ambos temas; sin desborde en los cuatro anchos; colores forzados; 0 solicitudes externas.
- **Negativo:** revisar también el HTML recibido por el navegador con las expresiones de T4.
- **Capturas:** lista normal, vacía y con filtro sin resultados; detalle abierto, cerrado, descartado y con error; panel de compartir abierto, compartido y deshabilitado; Resumen. Ambos temas, a 360×800 y 1280×800.
- **Comando:** `pixi run --frozen e2e-gestion`

### Matriz negativa del Mandante

| Superficie | Esperado |
|---|---|
| `seg:incidencias`, `nueva`, `incidencia`, `bandeja`, `avance`, `avance/declarar`, `actividad`; GET y POST donde exista | 404 |
| `topografia:levantamiento` | 404 |
| `seg:compartidas` y `seg:compartida` válida | 200, sin datos prohibidos |
| `/api/v1/…/incidencias` GET y POST; `/{inc}`; `/acciones/{accion}`; `/comentarios` | 403 idéntico (M2 = B) |
| `/api/v1/…/bandeja`, `cronogramas`, `avance`, `verificar`, `anular`, `cortes`, `vista-previa`, corte por fecha | 403 |
| `/api/v1/notificaciones` | 200 sin elementos de proyectos donde es Mandante |
| `/api/v1/notificaciones/{nid}/leer` | 404 |
| `/api/v1/notificaciones/leer_todas` | 200; no toca esas notificaciones |
| `/api/proyectos/…` del registro: entregables, revisiones, archivo, membresías | 403 |
| Cualquier ruta de un proyecto ajeno o inexistente | 404 |

### Pruebas existentes que cambian

| Prueba | Cambio |
|---|---|
| `test_seg_ui_detalle.py:124` | COMPARTIR sin la casilla nueva sigue en 422; el éxito se prueba en T3 |
| `test_seg_ui_detalle.py:138` | `visible_mandante` en una interna: 302 → 422 |
| `test_barra_lateral.py:20-61` | Entrada `compartidas` y orden del catálogo |
| `test_resumen.py` | El Mandante gana un solo enlace |
| `test_matriz_api_404.py:50-117` | Mandante 403 en incidencias (M2 = B) |
| `test_seguimiento_api.py:142`, `:239`, `:281` | Mandante 403; sus comprobaciones de fuga pasan a T2 y T4 **antes** de editarlas |
| `test_seguimiento_georref.py:103` | Igual; la ausencia de coordenadas se prueba en HTML |
| `test_seguimiento_endurecimiento.py:135` | La notificación deja de verse aunque esté compartida |

Cualquier otra falla se informa; no se cambia el valor esperado.

## 6. Coordenadas, contratos y migraciones

- **Coordenadas, unidades y precisión:** sin efecto. El Mandante no recibe coordenadas. No cambia ningún resultado de referencia.
- **Contratos:** ninguno. Debe quedar vacío: `git diff --stat origin/main -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py web-viewer/src/ui/tokens.css`
- **Migraciones:** ninguna: `pixi run --frozen python server/manage.py makemigrations --check --dry-run`

## 7. Riesgos

**Detenerse y volver a Opus si:**
- Hace falta tocar el kernel, `contracts/`, `roles.py` o una migración.
- El 404 difiere por algo más que el CSRF.
- Algún cliente real usa la API como Mandante.
- La lista necesita consultas por fila.

**Quedan abiertos:**
- Nombres o datos internos escritos en textos libres.
- Lo ya leído o copiado no se puede retirar.
- Rotar la clave cambia todas las referencias `R-` y rompe los enlaces guardados.
- No hay límite de comentarios por minuto.
- No se miden diferencias de tiempo de respuesta.

## 8. Verificación final

1. `/verificar-cambios`, `pixi run --frozen e2e` y `pixi run --frozen e2e-gestion`.
2. `reviewer`, con foco en fugas por HTML, API y mensajes de error.
3. Revisión de capturas por Opus; Sonnet aplica las correcciones.

## 9. Cierre por Sonnet

- `docs/INFORME_ENCARGO33.md` y `knowledge/ESTADO.md`, con modelo ejecutor, archivos, pruebas y límites.
- Indicar que cada servidor necesita `JEJ_CLAVE_SEUDONIMO`, sin escribir su valor.
- Brecha B17: cerrada solo para la API de seguimiento, y solo con M2 = B.
- **No afirmar:** «sin fugas», «anónimo», cumplimiento WCAG ni «sin regresiones».

## 10. Texto propuesto de las enmiendas

**ADR 0040, sección nueva al final**

> ## Enmienda (fecha de aprobación): vista del Mandante
> Reemplaza en §5 el punto «Mandante».
>
> **Mandante:** ve Inicio, Resumen (con la banda «Modo lectura · Mandante»), **Incidencias compartidas** y Ayuda cuando exista.
> 1. Incidencias compartidas tiene rutas propias: `seguimiento/compartidas/` y `seguimiento/compartidas/<R-…>/`. Solo muestra incidencias con visibilidad COMPARTIDA_MANDANTE y permite comentar.
> 2. Los roles internos reciben 404 en esas rutas. El Mandante recibe 404 en las demás rutas de Seguimiento.
> 3. Sin `JEJ_CLAVE_SEUDONIMO`, la entrada no aparece y las rutas responden 404.
> 4. Topografía responde 404 hasta que exista el ADR 0037 (reservado). Documentos, avance, bandeja y actividad responden 404.
> 5. La entrada es del catálogo único (§4) y depende del rol; no agrega acciones a la matriz de permisos.

**ADR 0042, sección nueva** (el punto 1 solo con M2 = B)

> ## Enmienda (fecha de aprobación)
> 1. Reemplaza la Decisión 2: la API de Seguimiento responde 403 al Mandante, sin distinguir si la incidencia existe o está compartida. `/notificaciones` no le entrega elementos de proyectos donde es Mandante. Los contratos no cambian.
> 2. En comentarios, el Mandante ve «Usted», «Mandante», «Equipo J.E.J.» o «Participante anterior». Nunca nombres ni ids.
> 3. Los roles internos pueden ver la referencia `R-` dentro del detalle interno. La ruta con `R-` les sigue respondiendo 404.
> 4. En incidencias se usan las palabras del estado. «Declarado y verificado por revisor» queda para el avance, porque una incidencia también puede verificarla un Coordinador o su autor.

**ADR 0030, sección nueva**

> ## Enmienda (fecha de aprobación)
> En la pantalla del Mandante, los eventos compartidos muestran solo el hecho y la fecha, sin notas. La resolución y el motivo de descarte vigentes se muestran aparte. Si se aprueba la enmienda del ADR 0042, el Mandante deja de usar la API de Seguimiento.

## Archivos clave

- `server/seguimiento/vistas.py`
- `server/seguimiento/servicios.py`
- `server/seguimiento/api.py`
- `server/seguimiento/consultas.py`
- `server/portal/acceso.py`
- `server/core/modulos.py`
- `server/jej_kernel/seguimiento.py` (solo lectura)
- `docs/adr/0040-entrada-y-navegacion.md`
- `docs/adr/0042-presentacion-mandante-y-evidencia.md`
- `server/tests/django/test_rutas_protegidas.py`
- `server/tests/django/test_matriz_api_404.py`

**Para empezar falta su respuesta a M1 a M6.** Recomiendo A en todas, salvo M2, donde recomiendo B.
