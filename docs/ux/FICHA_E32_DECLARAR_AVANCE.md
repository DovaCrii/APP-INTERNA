> Ficha E32 de Opus 5.6. Aprobada por el usuario el 2026-12-24 («Sí, aprobar todo»: D1=A, D2=A, D3=A; T0-T8).

claude-opus-5-6[1m]

# Ficha: Encargo 32, declarar avance en pantalla (Opus 5.6 · 2026-12-24 · rama `encargo-32-declarar-avance`)

Solo leí archivos: no ejecuté pruebas ni comandos. Las rutas son relativas a la raíz del repositorio. El número 32 está libre en las ramas locales [H]; confirmar en remoto (NV).

## 1. Objetivo y fuera de alcance
**Objetivo:** que un Coordinador, Dirección o Proyectista declare uno o varios tramos de una línea, con una fecha común, y vea el efecto en la vista previa.

**Fuera:** importar CSV, fotos o actas, htmx, Mandante, visor, notificación al Revisor (exigiría un tipo nuevo y una migración) y selección masiva con JavaScript.

## 2. Hechos
- [H] El servicio ya existe: `declarar_avance` valida permiso, fecha no futura, tramo de la versión vigente y motivo tardío, y audita (`server/seguimiento/cronograma.py:131-153`).
- [H] Pueden declarar COORDINADOR, DIRECCION, ESPECIALISTA, MODELADOR y TOPOGRAFO (`server/accounts/roles.py:92`).
- [H] La declaración no se edita ni se borra (`server/seguimiento/models.py:239-272`). Se corrige anulándola, hoy solo por la API (`server/seguimiento/api.py:420`).
- [H] **Redeclarar un tramo verificado le quita la verificación:** el kernel usa solo el último evento a la fecha (`server/jej_kernel/avance.py:160-170`), y el servicio no lo impide.
- [H] `declarar_avance` no bloquea la línea y `emitir_corte` sí (`cronograma.py:291`). Un corte emitido entre medio podría dejar una declaración tardía sin motivo.
- [H] `QueryDict.dict()` y `.values()` entregan solo el último valor de un campo repetido. Los tramos se leen con `getlist`.
- [H] Los mensajes del servicio tutean («Indica el motivo»): no se muestran.
- NV: rendimiento con cientos de tramos; `declarar_avance` relee la versión de diseño en cada uno.

## 3. Decisiones del usuario
T0 a T4 y T8 no dependen de ellas. T5, T6 y T7 se hacen solo con un «sí» del usuario.

| # | Decisión | Opciones | Recomendación |
|---|---|---|---|
| **D1** | ¿Anular desde la pantalla? | A: sí, Coordinador o Dirección, con motivo (T5) · B: seguir por la API | **A**: sin esto, un error de tramo no se corrige en pantalla |
| **D2** | ¿Mostrar «Declaraciones por verificar» en Avance? | A: sí, lista de lectura (T6) · B: el Revisor busca tramo por tramo | **A**: hoy nada le avisa |
| **D3** | ¿Impedir también en la API las declaraciones sin cambio? | A: sí, 409 (T7) · B: solo en la pantalla | **A**: evita perder verificaciones. Cambia una respuesta que hoy es 201 |

**No se requiere** cambiar `contracts/`, `reglas.py`, `geo-core`, `roles.py` ni crear migraciones. Tampoco un ADR nuevo: se cumplen el 0029 y el 0031.

## 4. Diseño

### 4.1 Ruta y permisos
`seg:declarar` → `/proyectos/<codigo>/seguimiento/avance/declarar/`, con `@vista_proyecto("seguimiento.declarar_avance")`. GET acepta `linea` y `tramo` (preselección). El POST va a la misma URL.

| Quién | Código |
|---|---|
| Coordinador, Dirección, Especialista, Modelador, Topógrafo | 200 |
| Revisor, Administrador | 403 |
| Mandante, no miembro | 404 |
| Anónimo | 302 a ingresar |

### 4.2 Entradas
- **Encabezado de Avance:** enlace `.boton` «Declarar avance», antes de «Nueva incidencia», con la línea en curso. Solo para quien puede declarar y si hay línea.
- **Panel del tramo:** bloque «Declarar», antes de «Por verificar», solo si el tramo existe en la versión vigente.
  - Con permiso: enlace «Declarar avance de este tramo».
  - Sin permiso: botón deshabilitado y «Solo un Coordinador, Dirección o Proyectista puede declarar.»

### 4.3 Página
```
Volver al avance
Línea [FX-L1 ▾] [Ver]
┌ Tramos            11 tramos · versión de diseño 2 ┐ ┌ Declaración ───────────────┐
│ Tramo          Tarea            Estado   Última   │ │ Qué declara                │
│ ☐ FX-L1-S04    Montaje tramo A  ▬ …      19-12 …  │ │ ( ) Completado             │
│ ☑ FX-L1-S07    Montaje tramo B  ▭ …      —        │ │ ( ) No completado          │
│ …                                                 │ │ Fecha del hecho [________] │
│                                                   │ │ Motivo [_________________] │
│                                                   │ │ [Declarar avance]          │
└───────────────────────────────────────────────────┘ └────────────────────────────┘
```
- **Estructura:** `<form class="seg-cuerpo seg-cuerpo--panel" method="post" data-una-vez>`, con `.seg-principal` y `.seg-lateral`. Dos `.seccion--panel`, sin sombra. Bajo 73rem queda en una columna, con la tabla primero.
- **Selector de línea:** formulario GET aparte, encima, con `.filtros`.
- **Tabla:** `.tabla-region` y `.seg-tabla`. Orden: tarea del último cronograma y luego orden del trazado; «Sin tarea» al final. Sin paginar, porque se perdería la selección.
- **Estado:** `.seg-segmento` más el texto visible «Pendiente», «Declarado, sin evidencia» o «Declarado y verificado por revisor».
- **Última declaración:** «19-12-2026 · fx-especialista», o «Sin declaraciones».
- **Bajo 40rem:** Tarea y Última pasan bajo el tramo con `.seg-angosta`. Estado sigue visible, con una clase propia: no usar `.col-estado`, que se oculta.
- **Fila marcada:** `tr:has(input:checked)` con `--sel-bg`.
- **Valores iniciales:** la fecha es hoy en Santiago. «Qué declara» no trae opción elegida, porque el registro no se edita.
- **Sin paso de confirmación:** el aviso permanente queda junto al botón.

### 4.4 Textos exactos

| Lugar | Texto |
|---|---|
| Título de página | «Declarar avance · Seguimiento {proyecto} · Plataforma J.E.J.» |
| Ayuda de Completado | «El tramo quedó terminado en la fecha indicada.» |
| Ayuda de No completado | «El tramo dejó de estar terminado desde la fecha indicada.» |
| Bajo la fecha, con corte | «Último corte de avance de {línea}: {fecha}. Si la fecha es igual o anterior, escriba el motivo; ese corte no cambia.» |
| Bajo la fecha, sin corte | «La línea {línea} no tiene cortes de avance emitidos.» |
| Rótulo del motivo | «Motivo (obligatorio si la fecha es igual o anterior al último corte de avance)» |
| Junto al botón | «La declaración no se edita ni se borra. Declarar no equivale a verificar en terreno.» |
| Sin líneas | «Este proyecto aún no tiene líneas.» |
| Sin versión vigente | «La línea {línea} no tiene una versión de diseño vigente: no se puede declarar.» |
| Versión sin tramos | «La versión de diseño vigente no tiene tramos.» |
| Sin cronograma (permite declarar) | «Sin cronograma: puede declarar, pero el avance no se calcula hasta que un Coordinador importe uno.» |
| Parámetro GET inválido | «Un parámetro no es válido: se muestra la selección por defecto.» |
| Éxito, completado | «{línea}: {n} tramos declarados completados al {fecha}. Falta la verificación de un Revisor.» |
| Éxito, no completado | «{línea}: {n} tramos declarados no completados al {fecha}.» |

Con un solo tramo: «{tramo}: declarado completado al {fecha}. Falta la verificación de un Revisor.» o «{tramo}: declarado no completado al {fecha}.»

**Tras el éxito:** 302 a Avance con `linea`, `ver=previa` y `fecha` de hoy. Con un solo tramo se agrega `elemento`.

### 4.5 Errores
Se validan en este orden y se muestra el primero. Nada se guarda (todo o nada) y se conserva todo lo enviado.

| Caso | Código | Texto | Campo |
|---|---|---|---|
| Línea ajena o inexistente en el POST | 404 | Página común | — |
| Carácter nulo | 422 | «El texto tiene un carácter no permitido.» | Motivo |
| Sin versión vigente | 422 | El de 4.4 | — |
| Sin tramos | 422 | «Elija al menos un tramo.» | Tramos |
| Tramo que no está en la versión vigente | 422 | «{tramos}: no existe en la versión de diseño vigente. Revise la selección.» | Tramos |
| Sin opción, o valor desconocido | 422 | «Elija qué declara.» | Qué declara |
| Fecha vacía o ilegible | 422 | «Indique la fecha del hecho.» | Fecha |
| Fecha futura | 422 | «La fecha del hecho no puede ser futura.» | Fecha |
| Tardía sin motivo | 422 | «Esa fecha es igual o anterior al último corte de avance emitido: escriba el motivo.» | Motivo |
| Ya completado a esa fecha | 409 | «Sin cambio: {tramos} ya figura completado al {fecha}. Quítelo de la selección.» | Tramos |
| No completado sin nada que revertir | 409 | «Sin cambio: {tramos} no figura completado al {fecha}. Quítelo de la selección.» | Tramos |

- **Lista de tramos:** hasta 5 identificadores y luego «y {n} más». Con varios: «no existen», «figuran» y «Quítelos».
- **Texto enviado que no es un tramo vigente:** se muestra escapado y cortado a 64 caracteres.

### 4.6 Regla de «sin cambio»
No es un cálculo de avance: solo impide registros redundantes.
- **Último evento:** entre las declaraciones no anuladas con fecha ≤ la indicada, el mayor por (`fecha_declaracion`, `creado_en`, `id`), que es el orden del kernel (`avance.py:324-327`).
- **Rechazo:** si ese evento ya dice lo mismo, o si se declara «No completado» sin eventos previos.
- **Se acepta** una fecha anterior a la de una declaración existente, porque cambia el estado en ese período.

### 4.7 Accesibilidad
- Error con `id="error-declarar"` y `role="alert"`. El campo afectado lleva `aria-invalid="true"`, `aria-describedby="error-declarar"` y `autofocus`. En Tramos, el foco va a la primera casilla.
- `aria-describedby` conserva también la ayuda propia de la fecha y de cada opción.
- Casillas en `role="group"` con el nombre «Tramos». Cada `<label>` contiene la casilla y el identificador, con alto mínimo `--objetivo-min`.
- «Qué declara» es `<fieldset>` con `<legend>`.
- Todo funciona con teclado y sin JavaScript. Sin `style=`, `title` ni colores literales.

## 5. Tareas
Cada tarea cierra con `pixi run --frozen lint; pixi run --frozen test` y un commit local.

**T0 · Base**
- **Hacer:** crear la rama desde `main` si el PR 41 ya se fusionó; si no, desde `encargo-30-seguimiento-ui`. Guardar esta ficha en `docs/ux/FICHA_E32_DECLARAR_AVANCE.md`, sin rutas locales.
- **Criterio:** línea base verde, con los conteos anotados.
- **Comando:** `pixi run --frozen test`

**T1 · Servicio por lote** (T0)
- **Archivos:** `server/seguimiento/cronograma.py`; nuevo `server/tests/django/test_seg_declarar_servicio.py`; `server/tests/django/test_concurrencia_pg.py`.
- **Hacer:**
  - `estados_declarados(line, fecha)`: por tramo, estado 0, 1 o 2, fecha y persona, en una sola consulta.
  - `SinCambio(Duplicado)`, con la lista `tramos`.
  - `declarar_tramos(project, usuario, line, jej_ids, completado, fecha, hoy=None, motivo="")`: atómica; exige permiso, bloquea la línea con `select_for_update`, quita repetidos, aplica 4.6 y llama a `declarar_avance` por tramo.
  - `declarar_avance` no cambia.
- **Criterio:**
  - Tres tramos crean tres filas y tres auditorías.
  - `estados_declarados` coincide con los `elementos` de `vista_previa` al 11, 18 y 22-12.
- **Negativos:**
  - Un tramo malo entre tres: 0 filas y 0 auditorías.
  - Redeclarar el S01 verificado: `SinCambio`, y sigue verificado.
  - Tras anular una declaración, se puede volver a declarar.
  - El SHA de los cortes emitidos no cambia y `auditar_corte` da verdadero.
  - Al quitar el filtro de anuladas, falla una prueba. Comprobarlo y restaurar.
- **PostgreSQL:** dos declaraciones simultáneas del mismo tramo dejan una fila. En Windows se omite; hasta que corra en CI queda NV.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_declarar_servicio.py -q`

**T2 · Página** (T1)
- **Archivos:** `server/seguimiento/urls.py`, `vistas.py` y `presentacion.py` (textos); nueva plantilla `templates/seguimiento/declarar.html`; `server/core/static/ui/gestion.css`; `server/tests/django/test_rutas_protegidas.py`; nuevo `test_seg_ui_declarar.py`.
- **Hacer:** 4.1 y 4.3 a 4.7. `Rechazo` gana un `campo` opcional, vacío por defecto.
- **Criterio:** cada fila de 4.5 tiene una prueba de código, texto, campo marcado y 0 filas nuevas. El número de consultas del GET es igual con 1 y 50 declaraciones.
- **Negativos:**
  - POST del Revisor, 403; del Mandante, 404; sin CSRF, 403.
  - Una línea de otro proyecto da 404.
  - Un 422 con tres tramos marcados conserva los tres.
  - Un motivo con `<script>` sale escapado.
  - Ningún texto tutea.
- **Fechas:** fijar `hoy_santiago` en `servicios` y en `cronograma`, como en `test_seg_ui_avance_post.py:101-102`.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_declarar.py server/tests/django/test_rutas_protegidas.py server/tests/ui -q`

**T3 · Entradas** (T2)
- **Archivos:** `base_seguimiento.html`, `_historia.html`, `vistas.py`, `test_seg_ui_entradas.py`.
- **Criterio:** los enlaces llevan la línea y el tramo correctos.
- **Negativos:** el Revisor ve el motivo y ningún enlace; un `elemento` inexistente no ofrece declarar; el enlace no aparece en Incidencias, Bandeja ni Actividad.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_entradas.py server/tests/django/test_seg_ui_avance.py -q`

**T4 · Recorrido y capturas** (T3)
- **Archivo:** `web-viewer/e2e-gestion/seguimiento.spec.ts`; capturas en `web-viewer/capturas/gestion/e32/`.
- **Criterio:**
  - El Modelador declara S08 y el Revisor lo verifica. Repetir sin JavaScript con S09.
  - Sin desborde a 360, 640, 1024 y 1280 px; tabla sin columnas cortadas a 360 y 1280; axe sin violaciones en ambos temas; 0 solicitudes externas.
  - Tras un 422, el foco está en el campo con error.
  - Capturas: inicial, 422 por motivo, 409 y colores forzados.
- **Negativos:** con 200 filas no hay desborde de página; el segundo envío se descarta.
- **Comando:** `pixi run --frozen e2e-gestion`

**T5 · Anular** (T3, solo si D1 = A)
- **Archivos:** `vistas.py`, `_historia.html`, nuevo `test_seg_ui_anular.py`.
- **Hacer:** en el panel del tramo, bloque «Declaraciones vigentes» con las no anuladas. Cada una lleva un `<details>` «Anular declaración», con «Motivo» y botón no primario. El POST va a Avance, con acción `ANULAR`, y usa `anular_avance`.
- **Textos:**
  - Ayuda: «Deja de contarse desde ahora. Los cortes de avance emitidos no cambian.»
  - Éxito: «{tramo}: declaración del {fecha} anulada.»
  - Sin motivo, 422: «Escriba el motivo.»
  - Ya anulada, 409: «Esa declaración ya fue anulada.»
  - Sin permiso, 403: «Solo un Coordinador o Dirección puede anular.»
- **Negativos:** una declaración de otro proyecto da 404; el SHA de los cortes no cambia; el Modelador recibe 403.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_anular.py -q`

**T6 · Por verificar** (T3, solo si D2 = A)
- **Archivos:** `vistas.py`, `avance.html`, `test_seg_ui_avance.py`.
- **Hacer:** panel «Declaraciones por verificar», después de Tramos y también cuando no hay lectura. Muestra tramo (enlace a su panel), fecha y persona, solo si el último evento del tramo está completado y sin verificar.
- **Vacío:** «No hay declaraciones por verificar en {línea}.»
- **Negativos:** no aparecen las anuladas, las verificadas ni las de otra línea; mismo número de consultas con 1 y 50.
- **Comando:** `pixi run --frozen python -m pytest server/tests/django/test_seg_ui_avance.py -q`

**T7 · API** (T1, solo si D3 = A)
- **Archivos:** `server/seguimiento/api.py` (usa `declarar_tramos` con un tramo) y `test_seguimiento_api.py`.
- **Criterio:** la respuesta 201 no cambia; la repetición da 409.
- **Detenerse si** una prueba existente exige repetir una declaración: no ajustar el valor esperado.
- **Comando:** `pixi run --frozen python -m pytest server/tests -q -k seguimiento`

**T8 · Cierre**
- **Archivos:** `docs/ux/GLOSARIO_UI.md` («Declarar avance», «Completado», «No completado», «Fecha del hecho» y, con D1, «Anular declaración»), `docs/INFORME_ENCARGO32.md` y `knowledge/ESTADO.md`.

## 6. Coordenadas, contratos y migraciones
- Sin efecto en coordenadas, unidades ni precisión. Lo cubre `contracts/fixtures/cronograma/avance_esperado_fx.json`, sin cambios.
- Debe quedar vacío: `git diff --stat <base> -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py web-viewer/src/ui/tokens.css`
- Sin migraciones: `pixi run --frozen python server/manage.py makemigrations --check --dry-run`

## 7. Riesgos: volver a Opus si
- Hace falta tocar un archivo de §6 o agregar JavaScript.
- `estados_declarados` no coincide con la vista previa.
- Una línea real supera los 900 tramos: Django rechaza más de 1000 campos por envío (valor por defecto; el proyecto no lo cambia en lo que revisé).
- La tabla no cabe a 360 px con el estado visible.

## 8. Verificación final
`/verificar-cambios`, subagente `reviewer` y revisión de capturas por Opus. Push, PR y fusión requieren autorización del usuario.

**No afirmar:** avance comprobado en terreno, cumplimiento WCAG, concurrencia probada sin el resultado de CI, rendimiento con líneas grandes ni «sin regresiones».

## Archivos clave
- `server/seguimiento/cronograma.py`
- `server/seguimiento/vistas.py`
- `server/seguimiento/templates/seguimiento/_historia.html`
- `server/core/static/ui/gestion.css`
- `server/jej_kernel/avance.py` (solo lectura)
- `docs/adr/0031-fechas-de-avance-hecho-y-registro.md`
