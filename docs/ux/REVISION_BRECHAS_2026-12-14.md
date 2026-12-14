Revisión de Opus 5.5 del 2026-12-14 sobre visor v3 + MVP base; decisiones del usuario D1=404 uniforme, D2/D3 aprobadas, D5/D6/D8/D9 aprobadas, CLAUDE.md autorizado.
Texto íntegro verbatim del último mensaje del agente acdad98c13ecf6f68 (planner).
Backlog: E-H, E-A (en ejecución, rama encargo-15-hardening), E-B a E-I pendientes.

claude-opus-5-5

# Ficha — Revisión post-bloque (visor v3 + MVP base): brechas y backlog (Opus 5.5 · 2026-12-14 · `encargo-11-mvp-base`, PR 13)

## 1. Objetivo y fuera de alcance
- **Objetivo:** encontrar brechas de arquitectura, seguridad, integridad, pruebas, producto, documentación y proceso, y ordenarlas en encargos pequeños para Sonnet.
- **Fuera de alcance:** H1 a H8 del revisor rutinario, que ya están corregidos. No se ejecutó nada: los conteos y resultados de pruebas no se volvieron a medir.
- **Advertencia de lectura [H]:** `D:\I+D\APP-INTERNA` no está en `main`. Está en `encargo-8-hid-agua` y tiene `knowledge/ESTADO.md` modificado sin commit (gitStatus). Por eso todas las citas son de `D:\I+D\APP-INTERNA-mvp`.

## 2. Tabla de brechas priorizadas

| # | P | Brecha | Evidencia [H] | Impacto | Esfuerzo [E] |
|---|---|---|---|---|---|
| B1 | **P0** | Producción exige PostgreSQL, pero ninguna prueba Django ni migración corre contra PostgreSQL. La CI usa solo SQLite en Windows. | `server/config/settings/prod.py:56-57`; `.github/workflows/ci.yml:8-30`; en `tests/` solo se prueba la construcción de la configuración (`test_roles_y_config.py:104`) | Las migraciones y la concurrencia no están verificadas en el motor de producción | 1–2 d |
| B2 | **P0** | Sigue abierto el defecto de S1b: dos `publicar` simultáneos dan `IntegrityError` (500) en vez de `BaseDesactualizada`. `publicar` no bloquea la `Line`. | `design/services.py:213-240` (sin `select_for_update`); `design/models.py:51-52` (`una_vigente_por_linea`); `knowledge/ESTADO.md:6` | Error 500 en un flujo crítico; no hay control negativo en PostgreSQL | 0,5 d (depende de B1) |
| B3 | **P0** | No existe respaldo ni restauración de la plataforma (BD + almacén con verificación de SHA). C-12 y P0-14 exigen «restauración probada (<2 h)». | Al buscar «respaldo/backup» solo aparecen menciones a p340 (`ADR 0028:18`, `INFORME_ENCARGO8_MVP_BASE.md:157`); `PLAN_V2:186,190` | No se puede hacer el piloto en LAN: el riesgo de perder datos no está controlado | 2–3 d |
| B4 | **P0** | Las membresías no se pueden revocar: no hay endpoint, no hay `admin.py` y solo existe `update_or_create`. Un ADMIN puede dar ADMIN a cualquiera, no hay protección del último ADMIN y la auditoría no guarda el rol anterior (`antes`). | `registro/api.py:229-243`; `accounts/roles.py:87`; no hay `admin.py` en `server/**` | Quitar el acceso (por ejemplo, al Mandante) obliga a usar el shell | 1 d |
| B5 | **P0** | El despliegue no existe como artefacto. El tope del cuerpo, la sobrescritura de `X-Forwarded-Proto` y el límite por IP se delegan al proxy solo en comentarios. | `config/settings/base.py:56-60`; `prod.py:10-11`; `accounts/bloqueo.py:12-15`; no hay guía Caddy/nginx en `docs/` | Si el proxy queda mal configurado: HTTPS falsificable, disco lleno, bloqueos de cuentas como denegación de servicio | 1–2 d |
| B6 | P1 | `Membership.clasificacion_max` es un control muerto: ningún código lo lee. Tampoco hay distinción entre usuario interno y externo (C-13), así que una cuenta del Mandante puede recibir COORDINADOR. | `accounts/models.py:6-7,24,33`; búsqueda de `clasificacion` sin usos fuera de migraciones | Da una falsa sensación de control y es la base que necesita la política de IA por clasificación (C-14) | 1 d |
| B7 | P1 | No hay prueba de la matriz rol × endpoint que recorra todas las rutas (nivel 9 del plan). Además, quien no es miembro recibe 403, mientras el plan pide 404. | `PLAN_V2:184,190` (P0-05 «404 sin membresía»); `registro/api.py:4-5`; `seguimiento/api.py:96-100` | Un endpoint nuevo sin `exigir` no lo detecta ninguna prueba | 1 d |
| B8 | P1 | La inmutabilidad de la auditoría existe solo en el ORM: no hay REVOKE en PostgreSQL ni cadena de hashes (dirección aprobada, sin implementar). | `core/models.py:11-31`; `knowledge/ESTADO.md:14` | Por SQL directo se puede alterar la auditoría sin que se note | 1–2 d |
| B9 | P1 | El almacén por SHA es global entre proyectos. `SourceFile` conserva el `subido_por`, el nombre y la extensión del primer proyecto que subió el archivo. Se escribe en disco antes que en la BD, sin recolección de huérfanos. Falta el ADR 0006 «almacenamiento inmutable». | `core/models.py:52-61`; `registro/servicios.py:44-64` (disco en :49, BD en :50+); `almacen.py:194-206`; `PLAN_V2:214` | La procedencia se cruza entre proyectos; se acumulan archivos huérfanos; una misma huella con otra extensión queda inconsistente | 1–2 d + ADR |
| B10 | P1 | Un IFC subido (hasta 200 MiB) se procesa dentro del mismo proceso con `ifcopenshell.open`, sin tiempo máximo ni límite de memoria. | `worker/jej_worker/ifc_cabecera.py:61`; [S] que hoy se invoque desde la subida | Nivel 8 del plan («archivo hostil») sin cubrir | 1 d |
| B11 | P1 | Los marcos y vínculos existen solo como contrato y kernel; no se guardan en Django. `estado_georreferencia_verificado` vale None y no hay invalidación de vínculos cuando cambia un marco. | `knowledge/ESTADO.md:13,37`; `docs/ux/FICHA_GEORREF_G1.md:3` | El Mandante sigue sin coordenadas (correcto, pero bloquea producto); la caducidad no está definida | Ficha Opus |
| B12 | P1 | El visor no está conectado al servidor: lee `/datos` estático. Las pruebas E2E usan solo fixtures sintéticos, en Chrome con SwiftShader, sin WebKit (el motor del iPad) y sin nube de puntos. | `web-viewer/src/app/app.ts:50`; `web-viewer/playwright.config.ts:3,16`; sin `COPC` ni nube en `src` | No se pueden medir los presupuestos de C-12 (≥20 FPS en iPad con 1–1,5 M de puntos; ≥30 FPS p95 en PC; GPU ≤1,5 GB). La autorización de archivos del visor no se ha probado | Ficha Opus + 3–5 d |
| B13 | P1 | La documentación contradice el estado real (detalle en §6 más abajo). `/verificar-cambios` compara contra una línea base ambigua. | Ver §6 | Una baja de conteos puede pasar inadvertida | 0,5 d |
| B14 | P1 | No hay `LOGGING` ni observabilidad. La sesión dura el valor por defecto de Django (2 semanas) y no hay expiración por inactividad. | `config/settings/base.py` (sin `LOGGING` ni `SESSION_*`) | Un piloto sin trazas operativas; sesiones largas también para el Mandante | 0,5 d + decisión |
| B15 | P2 | Integridad entre proyectos no forzada en la BD: no se garantiza que `Incidencia.project` sea el proyecto de `line`, ni lo mismo en `CorteAvance`. Solo lo comprueba el servicio. | `seguimiento/models.py:45-59,317-322`; `servicios.py:170` | Riesgo si aparece otra vía de escritura | 0,5 d |
| B16 | P2 | Escalabilidad: el listado de incidencias no se pagina; la bandeja carga todas las RESUELTA del proyecto; `ancla_obsoleta` ejecuta C1 en cada detalle. | `seguimiento/api.py:179-211,318-333`; `servicios.py:351-363` | Latencia con muchas incidencias (no medida) | 1 d |
| B17 | P2 | El Mandante ve identificadores `U-nnnn` de autores internos; `/admin/` está montado sin modelos registrados. | `seguimiento/api.py:138,160-166`; `config/urls.py:13` | Enumeración menor; superficie de ataque innecesaria | 0,5 d |
| B18 | P2 | El gate S0–S2 tiene salvedades: S0 no se hizo en un Windows limpio y S2 midió memoria −13 % (criterio ±5 %) y aun así se declaró PASA. No hay guía de instalación probada en VM limpia (C-12). | `docs/INFORME_GATE_S0_S2.md:8-9`; `PLAN_V2:186` | Un criterio de C-12 queda sin evidencia | 1 d |
| B19 | P2 | Proceso: PRs de 96 y 60 commits (dato tuyo, no verificado). Sin ficha versionada H1, MVP-1 partes 1–2 y la ficha de hallazgos del revisor (en `docs/ux/` solo están C4D, 11b, G1, Aero, v3…). La numeración de informes no calza con las ramas (`encargo-11` → `INFORME_ENCARGO8`). | Glob de `docs/**/FICHA*.md`; `docs/INFORME_*.md` | Revisión humana inviable; trazabilidad débil | Política |

**Detalle de B13 [H]:**
- `CLAUDE.md:17,18,43` sigue diciendo «ADR 0002 propuesto» y «encargos 1 y 2», pero `docs/adr/0002-pila-servidor.md:3` dice «aceptado 2026-12-10». La lista de ADR omite 0024–0033 y las apps nuevas (`registro`, `seguimiento`, `jej_*`).
- `knowledge/ESTADO.md`:
  - Encabezado `:1` con fecha 12-10.
  - Contradicción: `:18` dice «0002 aceptado» y `:22` lo deja «propuesto».
  - `:10` dice «sin push ni PR», pero el visor v3 ya está fusionado (PR 12).
  - Siete líneas base distintas (`:7,9,10,15,16,17,18`).
- `knowledge/INDEX.md:10` solo lista los informes 1, 2 y el del gate.
- Faltan los ADR planificados 0001, 0003, 0006–0009, 0011, 0013–0015 y 0019–0022 (`PLAN_V2:214`), y hay 11 ADR en estado propuesto.

**Accesibilidad y rendimiento del visor (punto 5), lo que sí hay [H]:**
- axe con control negativo.
- Heap JS ±5 % tras 20 ciclos.
- Cambio de pestaña p95 ≤300 ms (`e2e/v2-a11y-rendimiento.spec.ts:69,109-145`).

Lo que falta: FPS, memoria de GPU, WebKit/iPad, lector de pantalla y teclado en un navegador distinto de Chrome (`INFORME_ENCARGO7.md:52,108`).

## 3. Decisiones del usuario (con recomendación)
| Id | Decisión | Opciones | Recomendación | Qué bloquea |
|---|---|---|---|---|
| D1 | Respuesta a quien no es miembro | (a) 403 uniforme, como hoy; (b) 404 uniforme, como pide el plan en P0-05 | **(b)**: 404 para «no miembro o no existe» y 403 solo para el miembro sin rol. Cambiarlo requiere tocar las pruebas existentes. | E-B T3 |
| D2 | Quién puede otorgar ADMIN | (a) cualquier ADMIN del proyecto; (b) solo un superusuario o DIRECCION global; (c) (a) más doble confirmación | **(b)**, con protección del último ADMIN | E-B T1 |
| D3 | Usuario interno o externo | (a) campo `User.tipo` con guarda (un externo solo recibe CLIENTE_OBSERVADOR); (b) esperar a OIDC (C-13) | **(a)** ahora; OIDC después | E-B T2 |
| D4 | Política de sesión (duración e inactividad, distinta para el Mandante) | Valores a definir por ti | Decisión de política, marcada FIXTURE; **no se inventan cifras** | E-C T4 |
| D5 | Alcance del almacén | (a) blob global con procedencia por proyecto (tabla puente), ADR 0006; (b) blob por proyecto (duplica disco) | **(a)** | E-D |
| D6 | Orden del piloto en LAN | (a) piloto con registro y seguimiento, sin visor integrado; (b) esperar visor↔servidor y presupuestos de iPad | **(a)**, declarando que C-12 queda parcial | Planificación de E-F y E-G |
| D7 | Retención de `IntentoLogin` y auditoría | Valores a definir por ti | Decisión tuya (política), sin valor por defecto | E-C T5 |
| D8 | Tamaño de PR | (a) 1 ficha = 1 PR, como máximo unos 20 commits [E]; (b) como hasta ahora | **(a)**; además, versionar cada ficha en `docs/fichas/` antes de implementar | Todo el backlog |
| D9 | ADR propuestos (0010, 0024–0033) | Aceptar, ajustar o dejar | Revisarlos en bloque con Opus; mínimo, aceptar 0030 (Mandante) y 0032 (marcos) antes del piloto | E-H |
| — | C-15 (datos de georreferencia por levantamiento), parámetros de L2, PARTIR_TRAMO | Siguen abiertas | No se toman aquí | B11 y E-F |

## 4. Backlog en encargos para Sonnet (orden y dependencias)

**E-H Higiene documental** (primero, 0,5 d; sin dependencias)
- T1 `CLAUDE.md` §1, §5: ADR 0002 aceptado, ADR 0024–0033 con su estado, carpetas actuales. Criterio: `rg -n "0002 pila servidor \(PROPUESTO\)|BD: ADR 0002 propuesto" CLAUDE.md` da 0 coincidencias.
- T2 `knowledge/ESTADO.md`: una sola sección «Línea base vigente» (con fecha y commit); el resto pasa a «Histórico»; se corrigen `:10` y `:22`. Criterio: `rg -c "Línea base vigente" knowledge/ESTADO.md` = 1.
- T3 `knowledge/INDEX.md`: enlazar todos los `docs/INFORME_*.md` y `docs/ux/FICHA_*.md`. Criterio: cada archivo de esos globs aparece en INDEX (verificar con `rg`).
- T4 `docs/adr/README.md`: tabla con número, estado y los ADR planificados que no existen. Criterio: lista 0001–0033.

**E-A Paridad con PostgreSQL y concurrencia** (P0, 1,5–2 d; tras E-H)
- T1 `.github/workflows/ci.yml`: job `linux-pg` (`ubuntu-latest`, servicio `postgres`, `JEJ_DB_*`, pool) que ejecuta `pixi run test-py` y `pixi run e2e`. Criterio: el job está en verde y ejecuta el mismo número de pruebas que Windows.
- T2 `server/config/settings/test.py`: elige el motor por `JEJ_DB_ENGINE` (sin valores de pool por defecto: los fija la CI). Comando: `pixi run test-py` con y sin la variable.
- T3 `server/design/services.py::publicar`: `Line.objects.select_for_update()` antes de leer la versión vigente; traducir el `IntegrityError` residual a `BaseDesactualizada`. Prueba nueva en `server/tests/django/test_concurrencia_pg.py` (marcada `pg`, con dos hilos): **control negativo**, sin el bloqueo debe fallar. Comando: `pixi run pytest -m pg`.
- T4 Migraciones: `manage.py migrate` desde cero y `makemigrations --check` en PostgreSQL dentro del job. Criterio: salida 0.

**E-B Ciclo de vida de membresías y aislamiento** (P0/P1, 1,5 d; tras A, D1–D3)
- T1 `registro/api.py` y `accounts/roles.py`: `DELETE /proyectos/{c}/membresias/{u}`, protección del último ADMIN, regla D2, auditoría con `antes`. Pruebas en `server/tests/django/test_membresias.py`, con negativos: el último ADMIN no se borra; un ADMIN no otorga ADMIN si D2 = (b).
- T2 `accounts/models.py`: `User.tipo` (migración) y guarda de rol externo (D3). Negativo: un usuario externo no recibe COORDINADOR (422).
- T3 `server/tests/django/test_matriz_endpoints.py`: recorre `api.get_openapi_schema()` de las dos APIs × 8 roles × no miembro × anónimo, contra una tabla esperada declarada en la prueba. Negativo: un endpoint falso sin `exigir` hace fallar la prueba. Aplica D1.
- T4 `clasificacion_max`: hacerlo cumplir en registro (campo `clasificacion` en `Entregable`) o eliminarlo con migración. Requiere que tú decidas cuál. Criterio: 0 campos sin uso (`rg clasificacion_max`).
- Comando de verificación: `pixi run test-py`, `pixi run e2e`.

**E-C Operación para el piloto en LAN** (P0, 3–4 d; tras A)
- T1 `scripts/respaldo.py` y `scripts/restaurar.py`: `pg_dump` más manifiesto SHA del almacén; la restauración verifica cada `SourceFile` contra el disco. Criterio: restaurar en una BD vacía y obtener las mismas filas y 0 fallos de SHA. **Control negativo:** un archivo alterado se informa como INTEGRIDAD_ROTA. Prueba en `server/tests/django/test_respaldo.py`.
- T2 `docs/operacion/DESPLIEGUE_LAN.md` y `deploy/Caddyfile.ejemplo`: tope del cuerpo, sobrescritura de `X-Forwarded-Proto`, límite por IP en el login, TLS. Criterio: `manage.py check --deploy` limpio con `prod.py` (la prueba ya existe; se amplía).
- T3 `docs/operacion/GUIA_INSTALACION.md` probada en una VM limpia (cierra la salvedad de S0). Criterio: tiempos anotados [H].
- T4 `config/settings/base.py`: `LOGGING` estructurado y política de sesión según D4 (FIXTURE marcado si no hay decisión).
- T5 Tarea de limpieza de `IntentoLogin` según D7.

**E-D Almacén y archivos hostiles** (P1, 2 d; tras D5; Opus redacta antes el ADR 0006)
- T1 Tabla de procedencia por proyecto; `subir_revision` deja de usar el `subido_por` y el nombre del `SourceFile` de otro proyecto.
- T2 `scripts/huerfanos.py --simular`: lista archivos del almacén sin `SourceFile`. Negativo: no borra nada en modo simulación.
- T3 `ifc_cabecera` en un subproceso con tiempo máximo y memoria acotada (valores FIXTURE marcados). Negativo: un IFC sintético patológico termina por tiempo máximo y no cuelga el worker.

**E-E Auditoría robusta** (P1, 1–2 d; tras A)
- T1 Migración solo para PostgreSQL: `REVOKE UPDATE, DELETE` sobre `core_auditevent` y las tablas de historial para el rol de la app. Negativo: un `UPDATE` por SQL falla.
- T2 Cadena de hashes (dirección ya aprobada en ADR 0033), con verificador `manage.py verificar_auditoria`. Negativo: alterar una fila rompe la cadena.

**E-F Visor ↔ servidor y T10 de G1** (P1; necesita **ficha de diseño de Opus** antes: endpoints de escena autorizados, persistencia de marcos y vínculos, caducidad)
- Bloqueado por: fusión de PR 13, C-15 (para pasar de «no validado»), D6.

**E-G Presupuestos del visor** (P1/P2; tras F para datos reales)
- T1 Proyecto `webkit` en `playwright.config.ts` (solo funcional). Criterio: suite en verde o fallos inventariados.
- T2 `bench/visor/`: FPS p95 y primer render con un GLB sintético de 5 000 elementos, en GPU real (no SwiftShader). Informativo; no afirma nada sobre iPad.
- T3 Protocolo manual para iPad y lector de pantalla (NVDA) en `docs/visor/`.
- La nube de 1–1,5 M de puntos depende de P0-10 (cargador COPC), que hoy no existe.

**E-I Escalabilidad de seguimiento** (P2, 1 d): paginar el listado de incidencias; filtrar la bandeja en SQL; cachear `ancla_obsoleta` por par de versiones; restricción `line.project = project` en la BD (B15); seudónimo opaco para el Mandante (B17); quitar `/admin/` si no se usa.

**Orden:** E-H → E-A → (E-B ∥ E-C) → E-E → E-D → E-I → E-F → E-G.

## 5. Efecto sobre coordenadas, unidades y precisión
- E-A a E-E y E-I: **ninguno**.
- E-F toca el visor y la georreferencia. Lo cubren los golden de `geo-core` (<0,01 mm) y `test_c1_marcos.py`. La excepción `georef_fx_validada.json` se cierra ahí.

## 6. Contratos tocados (requieren aprobación humana)
- E-A a E-E: ninguno.
- E-F: probablemente amplía `project-package/1` o crea un contrato de escena por API. Requiere tu aprobación previa.
- No se toca `reglas.py` ni `geo-core`.

## 7. Riesgos y controles negativos
- El job de PostgreSQL puede destapar fallos que hoy pasan en SQLite. Se reportan como hallazgos, no como regresión del encargo.
- B4 y B7 cambian códigos HTTP: las pruebas existentes de 403 cambiarán (D1).
- Cada tarea P0/P1 ya trae arriba su control negativo; no se acepta una prueba sin él.

## 8. Verificación final
`/verificar-cambios` en cada encargo, revisión con el subagente `reviewer` y revisión de Opus en E-F y E-G (diseño).

## 9. Cierre (lo hace Sonnet)
Un `docs/INFORME_ENCARGO<n>.md` por encargo y `knowledge/ESTADO.md` con **una** línea base vigente.

## Qué NO afirmar
- Que el sistema está «listo para piloto» o que cumple C-12: faltan B1–B5, la semana de piloto, la VM limpia y los presupuestos de iPad.
- Que funciona en PostgreSQL más allá de lo medido en S1b. Que el aislamiento por proyecto es completo: no hay matriz exhaustiva.
- Que la auditoría es inmutable más allá del ORM. Que el visor rinde ≥20/30 FPS, funciona en iPad o con lector de pantalla, o es WCAG AA.
- Que el visor no tiene regresiones (ADR 0023). Que la georreferencia está validada (C-15 abierta).
- Las cifras de 96 y 60 commits y que las fichas no versionadas no estén en otro lugar: **NV** (no ejecuté git).

Archivos clave revisados:
- `D:\I+D\APP-INTERNA-mvp\server\design\services.py`
- `D:\I+D\APP-INTERNA-mvp\server\registro\api.py`
- `D:\I+D\APP-INTERNA-mvp\server\registro\servicios.py`
- `D:\I+D\APP-INTERNA-mvp\server\core\models.py`
- `D:\I+D\APP-INTERNA-mvp\server\accounts\models.py`
- `D:\I+D\APP-INTERNA-mvp\server\seguimiento\api.py`
- `D:\I+D\APP-INTERNA-mvp\.github\workflows\ci.yml`
- `D:\I+D\APP-INTERNA-mvp\knowledge\ESTADO.md`
- `D:\I+D\APP-INTERNA-mvp\CLAUDE.md`
- `D:\I+D\APP-INTERNA-mvp\knowledge\archivo\PLAN_V2_2026-12-09.md`