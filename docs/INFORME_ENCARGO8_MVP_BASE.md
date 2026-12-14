# Informe — MVP-1 primera parte (rama `encargo-11-mvp-base`)

Modelo ejecutor: `claude-sonnet-5-5`. Rama local `encargo-11-mvp-base` (worktree `D:\I+D\APP-INTERNA-mvp`, desde `origin/main` con visor v2 y H1/H1b). Sin push ni PR. Alcance: T0, T1, T3, T4 y T8 de la ficha (T2, T5 a T7 no se tocaron). `web-viewer/` no cambia.

## Línea base y resultado

| Verificación | Antes (T0) | Después |
|---|---|---|
| `pixi run lint` (ruff, formato, `lint_schemas`, `tsc`) | verde, 0 hallazgos | verde, 0 hallazgos |
| `pixi run test` pytest sin e2e | 341 pasan, 1 omitida | 408 pasan, 2 omitidas |
| `pixi run test` Vitest | 409 | 409 (base anterior; ver Corrección H3) |
| `pixi run e2e` (Django) | 2 | 2 |
| `pixi run build-visor` | verde | verde |
| `pixi run e2e-visor` (Playwright) | no concluyente (nota 1) | 111 pasan, 0 fallan (base anterior; ver Corrección H3) |

Nota 1 (Playwright): la primera corrida de línea base dio 94 pasan y 17 fallan porque el worktree `APP-INTERNA-v3` corría Playwright a la vez en el mismo puerto 5174 (`reuseExistingServer: true`), de modo que parte de las pruebas apuntó al servidor del otro worktree. Esa corrida no sirve como línea base. La corrida final se hizo con el puerto libre: dio 111 pasan y 0 fallan (1,9 min), sobre el mismo `web-viewer/` que la línea base. Como la línea base válida no se pudo medir sin colisión, el «antes» de Playwright es el 111 de `ESTADO.md`.

Corrección H3 (cifras sobre la base actual): las cifras Vitest 409 y Playwright 111 de este informe eran de la base anterior (visor v2). Sobre la base actual (`main` con visor v3, árbol fusionado de esta rama, corrida del coordinador) los conteos son: pytest 880 pasan / 3 omitidos, Vitest 693 pasan, E2E visor (Playwright) 388 pasan, E2E Django 2 pasan / 2 omitidos. Las tablas y el apartado «Conteos» conservan los números históricos de cada etapa.

Conciliación con `ESTADO.md`: cita 168 pytest (línea base del visor v2, sin H1/H1b) y 336 tras H1b; con ambas ramas fusionadas la corrida real da 341 pytest. No se desglosó la diferencia de 5 pruebas respecto de 336 (NV). Vitest 409 y Playwright 111 en total coinciden con `ESTADO.md`.

Las 67 pruebas Python nuevas: 31 en `server/tests/paquete/` y 36 en `server/tests/topo/` (una omitida: oráculo `pdal info`, `pdal` no está instalado en el entorno por defecto).

## Qué se hizo

- **T1** `docs/adr/0028-mvp-aero-p340.md` (PROPUESTO), `docs/adr/0010-licencias.md` (PROPUESTO) y `docs/PROCEDENCIA.md`. No se ejecutó nada en p340.
- **T3** `contracts/schemas/project-package-1.schema.json` (único cambio de `contracts/`, aprobado como D6) y `contracts/fixtures/paquete_fx/` con el positivo y tres negativos (SHA mal formado, `modelo.glb` faltante en una versión, `es_fixture` ausente). `lint_schemas` 0 hallazgos sin tocar `lint_schemas.py` (las claves numéricas usan `numero` y `tamano_bytes`, ya en la lista blanca). `test_contratos.py`: el conteo de esquemas pasa de 20 a 21.
- **T4** `server/jej_paquete/` (`visor_fx.py`, `armar.py`, `__main__.py`): `python -m jej_paquete armar --fx --salida DIR` y `validar --paquete DIR`. La lógica de `scripts/gen_visor_fx.py` se movió a `visor_fx.py` y el script la invoca; se comprobó que las salidas son byte a byte idénticas a las de la versión anterior (diff recursivo de las 4 versiones, comparación y georef). `armar` valida contra `project-package/1`, recalcula SHA y tamaño de cada archivo, rechaza archivos no declarados o ausentes y confirma que `comparacion-v1-v2.json` coincide con `comparar_c1` y con `c1_esperado_v1_v2.json`.
- **T8** `server/jej_topo/` (`las.py` y `tiff.py` portados de AeroConvert; `cabecera.py` nuevo): versión, formato de punto, conteo, bounds, SHA y CRS declarado (`POR_VERIFICAR`, o `PENDIENTE` si el archivo no trae CRS; nunca `VALIDADO`). Rechaza firma inválida, cabecera truncada, puntos truncados, límites no finitos y TIFF incoherente.

## Qué se portó y de dónde

| Archivo | Origen | Cambios |
|---|---|---|
| `server/jej_topo/las.py` | AeroConvert `f47f588` `apps/formats/las.py` | sin pyproj (EPSG del WKT por estructura), campos `offset_datos` y `longitud_registro`, controles de truncado, sin tamaño de punto por defecto |
| `server/jej_topo/tiff.py` | AeroConvert `f47f588` `apps/formats/tiff.py` | `origen` descuenta el píxel (i, j) del punto de atadura; resto literal |

Licencia MIT © 2026 Cristóbal Muñoz — DovaCrii, verificada en el `LICENSE` de AeroConvert. Detalle en `docs/PROCEDENCIA.md`. No se portó nada de otros repositorios.

## Efecto sobre coordenadas, unidades y precisión

Ninguno sobre `geo-core`, `reglas.py` ni los marcos del ADR 0004. `jej_topo` devuelve coordenadas tal como están en la cabecera, con `unidades: SIN_VERIFICAR` (no asume metros ni EPSG).

## Controles negativos incluidos

Contrato: tres negativos de fixture, rutas inseguras, reloj con fecha sin fuente, `que_no_demuestra` vacío. Paquete: archivo alterado, ausente, no declarado, extra en disco, `indice_sha256` distinto, `es_fixture` ausente, carpeta con contenido, resultado hidráulico que pasa a OBSOLETO al cambiar `route_sha256`, tres corridas con el mismo hash. Topo: firma inválida, cabecera LAS y LAS 1.4 truncadas, puntos truncados y cuenta declarada de más, límites NaN, 40 000 VLR declarados, TIFF truncado, BigTIFF con offsets distintos de 8, WKT sin autoridad. Aislamiento por AST: ni `jej_kernel` ni `jej_hidraulica` importan `jej_paquete` ni `jej_topo`; `jej_topo` no importa Django, otros paquetes `jej_*` ni pyproj.

## Desviaciones y límites

1. El tercer negativo del contrato («archivo referenciado faltante») es de forma (falta `modelo.glb` en una versión). Que una ruta referenciada esté en `archivos` y que el archivo exista en disco con su SHA lo comprueba `jej_paquete.validar` (con sus propios negativos), no el esquema.
2. `armar` solo implementa `--fx`; no hay modo con datos reales (decisión D3).
3. Los archivos de texto que escribe el generador del visor y el motor hidráulico se escriben con `write_text`, que en Windows usa CRLF: sus SHA son estables entre corridas en la misma plataforma, pero pueden diferir entre Windows y Linux. `paquete.json` sí se escribe con LF. No se cambió el comportamiento previo del generador para no alterar la salida del visor.
4. `datos_locales/` del worktree es un enlace al `datos_locales/` del repositorio principal; `pixi run gen-visor-fx` (y por tanto `e2e-visor`) escribe ahí datos FIXTURE idénticos a los que generaba antes (gitignorados).
5. `jej_topo` lee lo declarado; no valida EPSG, datum ni unidades (C-15 abierta). `candidato_cog` no verifica el orden de los IFD. Los LAZ/COPC de prueba son solo cabecera sintética (no hay datos comprimidos): la verificación de tamaño de la sección de puntos se omite en ellos. El oráculo `pdal info` está escrito y no se ejecutó (sin `pdal` en el entorno por defecto).
6. Los lectores portados se probaron solo con archivos sintéticos; no con archivos de escáneres o fotogrametría reales.
7. No se afirma «sin regresiones»: las pruebas existentes pasan con los conteos de la tabla, y `web-viewer/` no cambió.

---

# Segunda parte: servidor S0 y seguimiento C4D (Sonnet 5.5, `claude-sonnet-5-5`)

Rama local `encargo-11-mvp-base`, sin push ni PR. Un commit por tarea. No se tocó `web-viewer/`, `geo-core`, `reglas.py`, `.claude/settings.json` ni CLAUDE.md. `contracts/` solo para lo autorizado (issue/1, progress-cut/1, `c3_*` en project-parameters, gramática de `consulta_elementos`).

## Tareas

- **T-d5 (avance C3, antes T7)** `server/jej_kernel/avance.py`, `consulta_elementos.py`; contratos `progress-cut-1`; fixtures de cronograma con oráculo calculado aparte (`math.dist`): 5 casos más la curva.
- **T5 (servidor S0)** `accounts/roles.py` (matriz única de roles), `acceso.py`, bloqueo tras 5 intentos fallidos (`bloqueo.py`, modelo `IntentoLogin`), `server/registro/` (entregables y revisiones con subida validada por firma, MIME y tamaño, clave por SHA, escritura atómica y verificación en la descarga), `config/settings/db.py` (PostgreSQL con pool sin valor por defecto), ADR 0002 aceptado.
- **T-d1 a T-d4, T-d6** contratos y kernel: `issue/1`, `seguimiento.py` (máquina de estados como datos, 1800 combinaciones probadas), `bandeja.py` (tramos excluyentes, «hoy» inyectado).
- **T-d7** `server/seguimiento/` modelos y migración 0001 (restricciones de resolución, motivo y verificador distinto).
- **T-d8** `seguimiento/servicios.py`: crear, transicionar con UPDATE condicional, comentar, ancla obsoleta con C1, notificaciones y auditoría.
- **T-d9** `seguimiento/cronograma.py`: importar todo o nada, declarar y verificar avance, vista previa y emisión de cortes inmutables.
- **T-d10** `seguimiento/api.py` montada en `/api/v1/`: 401/403/404/409/422; el Mandante solo accede a lo compartido (resto 404).
- **T-d11** `docs/adr/0029-seguimiento-incidencias-y-avance-c3.md` (propuesto; enmienda ADR 0018 §C3).

## Qué se portó y de dónde

AeroBim `b7ded835434255c1bff86dbffa71ec873d92495e`: matriz de roles (`accounts/roles.py`), almacén de archivos (`registro/almacen.py`) y modelos de registro (`registro/models.py`). AeroConvert: ver primera parte. Filas en `docs/PROCEDENCIA.md`. Nada de AeroNexo ni AeroLink.

## Conteos

| | Antes | Después |
|---|---|---|
| pytest (sin e2e) | 408 | 661 (2 omitidas) |
| Vitest | 409 | 409 |
| e2e Django | 2 | 2 |

`pixi run lint`, `pixi run build-visor` ejecutados; `web-viewer/` sin cambios; `git status` limpio. Playwright no se ejecutó (el visor v3 usa el puerto 5174).

## Efecto sobre coordenadas, unidades y precisión

Ninguno sobre marcos espaciales. El avance usa longitud 3D de tramos del route-model (m); porcentajes redondeados a 4 decimales.

## Desviaciones y límites

1. Bloqueo de login propio (modelo `IntentoLogin`) en vez de django-axes; cubre también `/admin/`.
2. La unidad de peso admitida es solo `m`; otras se alertan.
3. El Mandante no tiene acciones en el registro de documentos.
4. Sin comprobación de idoneidad ISO en el registro.
5. progress-cut usa `design_version_numero` y arrays `tareas_evaluadas`/`tareas_no_evaluadas` (por la regla de sufijos de unidad del lint).
6. La prueba de concurrencia intercala una transición dentro de la misma transacción de test (SQLite); no se probó con PostgreSQL real ni con hilos.
7. CLAUDE.md sigue diciendo ADR 0002 «propuesto»; no se tocó (requiere al humano).
8. Sin UI (Bloque B). Las fechas de los cortes son las de la fixture (dic. 2026) y las pruebas inyectan «hoy».
9. No se afirma «sin regresiones»: las pruebas existentes pasan con los conteos de la tabla.

---

# Tercera parte: correcciones de seguridad y ficha 11b (Sonnet 5.5, `claude-sonnet-5-5`)

## Correcciones de seguridad (revisión del reviewer, APTO CON OBSERVACIONES)
Aplicadas en tres commits: (1) anti-marco, `config/settings/prod.py`, validadores de contraseña, hosts, SSL de BD; (2) intento contado antes de verificar la contraseña con `select_for_update`, auditoría solo en la transición de bloqueo, login con JSON y CSRF estrictos (`/api/auth/csrf`), SHA verificado al reutilizar archivos y descarga desde el mismo descriptor; (3) seguimiento: reasignar/crear sin filtrar existencia, tope de vínculos (`CRONOGRAMA_MAX_VINCULOS`), notificaciones por membresía vigente, contador con carrera, bandeja sin N+1 y paginada, `AvanceElemento` inmutable, `_incidencia()` muerto eliminado, `LICENSE-NOTICES`, ADR 0002 alineado.
Límites: `check --deploy` se prueba con un módulo envoltorio de `prod.py` con SQLite en memoria porque `psycopg` no está instalado (las opciones de BD se prueban en `construir_databases`); `CRONOGRAMA_MAX_VINCULOS` (200000) y `DATA_UPLOAD_MAX_MEMORY_SIZE` (4 MiB) son políticas sin fuente (decisión pendiente); el bloqueo de cuenta es una denegación de servicio posible y crea una fila por nombre tecleado (documentado en `accounts/bloqueo.py`); el tope del cuerpo completo debe fijarse también en el proxy.

## Ficha 11b (T1 a T12)
ADR 0030 y 0031 (PROPUESTOS). Contrato `issue-1` con `DEJAR_DE_COMPARTIR` (aditivo; fixture compartir-dejar-compartir y negativo). Kernel: `Regla.visibilidad_origen`, `evaluar(..., visibilidad)` (sin dato: se deniega), `proyectar_para_mandante`, matriz exhaustiva de 4000 casos. `ComentarioIncidencia.visibilidad` (INTERNO por defecto, migración 0003 de datos). Servicios y API: el Mandante ve campos vigentes, solo los eventos de los periodos compartidos y los comentarios COMPARTIDO; compartir exige `confirmar`. Avance: `verificado_en`, motivos, `AnulacionAvance`, `conocido_a` y `cortes_emitidos` en el kernel (`avance_esperado_fx.json` idéntico byte a byte, probado), alertas AVISO, curva congelada, `auditar_corte`, orden de cortes, `emitido_en` explícito.
Desviaciones: texto del aviso «declarado no completado el…» cuando `completado=False` (la ficha fija solo «completado»); la vista del Mandante conserva `version` (cuenta eventos internos; decisión pendiente); la banda «Hay n registros tardíos…» de la vista previa es de UI y no se implementó; `evaluar` sin visibilidad deniega (más estricto que «compatibilidad»).
Límites (no afirmar lo contrario): cortes emitidos antes del cambio tienen curvas recalculadas; verificaciones previas sin `verificado_en` hacen no confiable `auditar_corte` en cortes anteriores a la migración; los comentarios del equipo hechos antes en incidencias ya compartidas pasan a INTERNO, y «Mandante» en la migración se decide por el rol actual; `registrado_en` no prueba cuándo ocurrió algo en terreno; sin inmutabilidad legal ni bitemporalidad completa; concurrencia no probada en PostgreSQL (la emisión de cortes serializa por línea con `select_for_update`, efectivo solo en PostgreSQL); no se afirma «sin regresiones».
Conteos: pytest sin e2e 661 -> 742 (2 omitidas), Vitest 409 -> 409, e2e Django 2 pasan (1 omitida). Revisión del subagente `reviewer`: sin hallazgos críticos; se corrigieron el desempate por instante, `evaluar` fallando cerrado, `auditar_corte` sin parámetros y el bloqueo por línea.

---

# Cuarta parte: ficha G1, georreferencia por levantamiento (Sonnet 5.5, `claude-sonnet-5-5`)

Alcance: T0 a T9 y T12 (sin T10 visor ni T11 asistente web). Un commit por tarea en `encargo-11-mvp-base` (`G1-T0` a `G1-T9`), sin push.

## Qué se hizo
- T0: ADR 0032 (PROPUESTO), amplía ADR 0004 sin contradecirlo; libre en todas las ramas y worktrees (0029 a 0031 ya usados).
- T1 y T2: contratos `survey-frame-1` (6 positivos, 10 negativos) y `frame-link-1` (positivo generado con similitud FIXTURE conocida, 7 negativos). 
- T3: cambios aditivos en `georeference-1`, `issue-1` (`marco` y `estado_georreferencia`, con if/then), `comparison-1`, `project-package-1` (`marcos[]`, `vinculos[]`, dos roles) y `sketch-1`.
- T4: `jej_kernel/georref_estado.py` (estado derivado, R1/R2, permisos desde `contracts/fixtures/georref/matriz_permisos.json`, comparables, matriz 6x6 exhaustiva).
- T5: `jej_kernel/vinculo.py` (ajuste, residuos, `invertir`, `componer`, verificación). Golden de composición contra `geo.escena_a_proyectado` en 1000 puntos por marco, tolerancia 0,01 mm.
- T6: `jej_topo/ingreso.py` (la cabecera sugiere; nunca devuelve VINCULADO ni EPSG_VALIDADO).
- T7: `comparar.guardia_marcos` y `comparar_c1_con_marcos` (mismo marco: resultado idéntico a `comparar_c1`).
- T8: `jej_paquete armar --fx --con-marcos` y `validar` (estado copiado = derivado, frase obligatoria, roles). El paquete por defecto no cambia.
- T9: seguimiento rechaza con 422 un punto PROYECTADO sin estado absoluto; la vista del Mandante quita `punto` y `camara` salvo EPSG_VALIDADO.

## Efecto sobre coordenadas, unidades y precisión
`geo.py` y `web-viewer/` sin cambios (`git diff` vacío). La composición produce un `Marco` nuevo con las mismas fórmulas de ADR 0004; golden 0,01 mm.

## Desviaciones
1. Orden: T5 (vínculo) se hizo antes que T4 porque `georref_estado` verifica el vínculo con `vinculo.verificar_vinculo`.
2. T7: en el kernel solo existe C1; no hay C2 que proteger. `guardia_marcos` es genérica y queda lista para C2. Con vínculo, B se lleva al marco de A (se agregó `vinculo.invertir`); los ids que se comparan son los de `georeference_id`.
3. T7: con el mismo `georeference_id` el resultado NO lleva el campo `georeference_id` en `entradas` (para que sea idéntico al actual); solo lo lleva con vínculo.
4. T8: `georef-validada.json` del paquete es `georef_fx_validada.json`, que por R2 es incoherente (VALIDADO con epsg null). `armar.validar` NO aplica R2 a ese archivo (rompería el paquete por defecto); la prueba de R2 está en `test_georref_estado`. Se corrige al cambiar el fixture por defecto a EPSG_DECLARADO en T10 (visor).
5. T9: no hay modelo de marco en la base: el estado del punto lo envía el cliente y el contrato lo valida; el servidor no lo deriva de un marco persistido. Un punto sin `marco` ni `estado_georreferencia` (formato anterior) se acepta, y el mandante deja de ver sus coordenadas.
6. Los EPSG de los fixtures son sintéticos (987654 en contratos; 65432 y 65433 en pruebas de cabecera LAS, que solo admite 16 bits). No son códigos reales; grep sin hallazgos.

## Límites (no afirmar lo contrario)
La plataforma no valida EPSG ni datum; el vínculo no es una transformación geodésica rigurosa; C-15 queda resuelta en el modelo y abierta en datos; no se prueba exactitud absoluta; el visor y el asistente web (T10, T11) no existen todavía.

## Conteos
pytest sin e2e 742 a 849 (2 omitidas); Vitest 409 a 409; e2e Django 2 pasan (1 omitida); esquemas 23 a 25; fixtures previos válidos con el mismo conteo (4 de los 5 contratos tocados con fixtures, comprobados en `test_contratos_aditivos_g1`). No se afirma «sin regresiones»: pasan las pruebas existentes.

---

# Quinta parte: ficha de rescate de Aero* (T1 a T7; Sonnet 5.5, `claude-sonnet-5-5`)

Commits `R-T1` a `R-T6` más este informe (T7), en `encargo-11-mvp-base`, sin push. No se implementó ODA, IA, enlaces públicos, auditoría encadenada ni respaldo de p340: solo dirección aprobada en el ADR 0033.

## Qué se hizo
- ADR 0033 (PROPUESTO): enmienda ADR 0028 (L14-15) y ADR 0010 (L17); cita ADR 0004 y 0032. Numeral libre en todas las ramas (`git log --all`).
- `server/jej_topo/ifc_georef.py` (Python puro): `normalizar_map_conversion`, `grados_compuestos`, `situa`, `epsg_de_nombre` y `parametros_desde_map_conversion`. Un subproceso comprueba que importarlo no carga `ifcopenshell`.
- `worker/jej_worker/ifc_cabecera.py`: lector con ifcopenshell; IFC2X3 da vía vacía sin excepción.
- `jej_topo.ingreso.sugerir_declaracion_ifc`: siempre PENDIENTE_DECLARAR; caso C con vínculo informativo y aviso de puntos de comprobación; ninguna salida contiene VINCULADO ni EPSG_VALIDADO.
- `docs/PROCEDENCIA.md`: dos filas nuevas. AeroBim re-verificado: HEAD `b7ded835434255c1bff86dbffa71ec873d92495e`, `ifc.py` sin cambios locales (`git status --porcelain` vacío) e idéntico entre `b7ded83` y su último commit propio `82a9b37`.

## Efecto sobre coordenadas, unidades y precisión
Ninguno sobre geo-core. Desde el commit previo a este encargo, `git diff` es vacío en `geo.py`, `web-viewer/`, `reglas.py`, `contracts/` y `CLAUDE.md`. `parametros_desde_map_conversion` produce parámetros para `vinculo.aplicar` (metros): golden contra la fórmula IFC ±0,01 mm en 1000 puntos por cada combinación de unidades; +50 mm inyectados se delatan con `vinculo.residuos`.

## Control negativo del signo
`(0, -30, 0)` da −0,5 (el original daba +0,5); signos mezclados dan None.

## Desviaciones
1. T2 y T5 van en un solo commit (`R-T2+T5`): las funciones de T5 viven en el mismo archivo.
2. `ifcopenshell` solo está en el entorno pixi `geo` (no instalado aquí). Las pruebas del worker usan `importorskip` y se omiten en el entorno por defecto; las corrí con el `ifcopenshell` 0.8.5 del venv de AeroBim (solo lectura, vía `PYTHONPATH`): 4 pasan. En CI por defecto quedan omitidas.
3. La verificación «`git diff --stat main` vacío» no puede cumplirse a la letra: la rama ya lleva el trabajo aprobado de G1 y 11b (contratos nuevos). Se verificó contra el commit previo a este encargo: vacío.
4. `grados_compuestos` rechaza signos mezclados (p. ej. `(-33, 26, 15)` da None): IFC exige el mismo signo en todos los componentes; el original lo aceptaba. Decisión conservadora, revisable.
5. La IFC2X3 de prueba se escribe como texto STEP porque la API de ifcopenshell exige usuario y aplicación en ese esquema.
6. `Scale` se toma como factor aplicado a coordenadas en unidades locales que da unidades del mapa (k = s·Um/Ul); su semántica en IFC4.3 es NV. Con mm locales, m del mapa y Scale = 1 sale k = 1000 y el vínculo lo rechaza («revise unidades»).

## Límites (no afirmar lo contrario)
El IFC no valida un vínculo (R1/R5 de G1); no hay exactitud absoluta; semántica de `Scale` NV; C-17 (pedir DXF) y C-14 (IA apagada) siguen vigentes; no se afirma «sin regresiones».

## Conteos
pytest sin e2e 849 a 880 (3 omitidas; antes 2); Vitest 409 a 409 (693 sobre la base actual con visor v3); e2e Django 2 pasan (2 omitidos sobre la base actual); E2E visor 388 sobre la base actual; esquemas 25 a 25 (sin cambios en `contracts/`).


## Aprobación humana de contratos (2026-12-14)
El usuario aprobó en chat, el 2026-12-14, los cambios en `contracts/schemas/` que el revisor señaló sin aprobación visible: `progress-cut-1`, `project-parameters-1` y `schedule-csv-1`. En `schedule-csv-1`, `consulta_elementos` pasa de texto libre a un patrón cerrado: es un cambio **rompiente** (un CSV anterior con una consulta fuera del patrón deja de validar) y queda aprobado y declarado como tal. Las aprobaciones previas de G1 y `project-package/1` ya constaban. Pendiente de aprobación futura: ninguno de los 10 esquemas cambiados en este PR.
