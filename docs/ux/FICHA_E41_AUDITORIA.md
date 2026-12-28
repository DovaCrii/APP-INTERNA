# FICHA E41

> Auditoría de Opus 5.6 con el kit v2. Encargo 41 APROBADO por el usuario («Sí, aprobar») con las recomendaciones D1-D7. Implementa: D2 = reutilizar `LARGO_COMENTARIO`; D6 = SHA fijo, permisos mínimos y tiempo límite. D1, D3, D4, D5 y D7 no se implementan en este encargo. Falta la revisión visual.

## Auditoría integral APP-INTERNA: diagnóstico, ficha E41 y DESIGN.md

**Resultado:** no encontré P0. Lo más importante sin cubrir es que no se registran los ingresos ni las denegaciones de acceso (P1 antes de publicar en internet). El resto son mejoras P2 y P3 acotadas. No aparecen patrones AI-slop en el código.

**Alcance:** solo lectura de main + E34. No ejecuté pruebas, CI, axe, Lighthouse ni escáneres. La revisión visual queda **pendiente de las capturas**. Las rutas de las tablas son relativas a esa carpeta.

## (a) Inventario y límites de confianza

```mermaid
flowchart LR
  U[Navegador: interno / Mandante] -->|TLS, L1| P[nginx - E36]
  P -->|L2: cabeceras del proxy| D[Django + ninja]
  D -->|L3: rol por Membership| S[registro / seguimiento / topografía]
  S -->|L4: TLS + pool| B[(PostgreSQL)]
  S -->|L5: clave SHA-256| A[(Almacén)]
  B --> W[Worker topo - E39]
  D -.-> V[Visor Vite/three - E40]
```

| Límite | Qué lo protege hoy [H] | Pendiente |
|---|---|---|
| L1 internet | Django exige HTTPS y HSTS (`server/config/settings/prod.py:90-96`) | Proxy, CSP, límite por IP: E36 |
| L2 proxy | Confía en `X-Forwarded-Proto` (`prod.py:93`) | El proxy debe sobrescribirla: E36 |
| L3 autorización | 404 idéntico para no miembro e inexistente (`server/portal/acceso.py:54-60`); el Mandante recibe 404 (`:76-82`) | Registro de denegaciones: E41 |
| L4 base de datos | Producción exige PostgreSQL (`prod.py:87-88`) | Privilegios del usuario de BD: E36 |
| L5 archivos | Firma, MIME, tamaño y SHA; descarga como adjunto con `nosniff` (`server/registro/api.py:203-211`) | Procedencia: E37; antimalware: decisión D5 |

## (b) Hallazgos

### Nuevos (E41)

Estado de todos: abierto. Resultado de todos: confirmado por lectura, sin prueba ejecutada, salvo que se indique otra cosa.

| ID | Categoría | Sev. | Ubicación | Evidencia (redacted) | Impacto | Recomendación | Estado | Prueba / resultado | Riesgo residual |
|---|---|---|---|---|---|---|---|---|---|
| A-01 | Seguridad, registro | **P1** al publicar | `server/accounts/bloqueo.py:18,59-72`; `server/portal/vistas.py:75-87,105-108`; `server/registro/api.py:103-121` | Solo se audita `LOGIN_BLOQUEADO`; no hay ingreso, fallo ni cierre | Un ataque o un acceso indebido no se puede reconstruir | T1 | Abierto | Lectura | La IP depende de E36 |
| A-02 | Seguridad, registro | P2 | `server/registro/api.py:48-55`; `server/portal/acceso.py:58-59,76-83`; `server/seguimiento/api.py:57-65`; `prod.py:107` | 403 y 404 por permiso responden sin dejar registro | No se detecta el sondeo entre proyectos | T1 | Abierto | Lectura | Volumen de registros |
| A-03 | Seguridad, datos | P2 | `server/portal/acceso.py:103-104` | `no-store` solo para `text/html` | JSON y descargas pueden quedar en la caché del navegador | T2 | Abierto | Lectura | Archivos ya descargados |
| A-04 | Errores | P2 | `server/config/urls.py:15` | Solo `handler404`; no existen `500.html` ni `400.html` | Página genérica de Django, fuera del diseño | T3 | Abierto | Lectura; aspecto real NV | Las API devuelven HTML en un 500 |
| A-05 | Entradas | P2 | `docs/INFORME_ENCARGO34.md:46`; `server/core/entradas.py:18-27`; `server/seguimiento/vistas.py:299-301` | Solo se filtra NUL; el informe 34 declara 500 con un sustituto Unicode suelto en el ingreso | Error 500 provocable sin sesión | T4 | Abierto | Declarado en informe; no reproducido por mí | Bajo |
| A-06 | Entradas | P2 | `server/seguimiento/api.py:239-250`; `server/seguimiento/servicios.py:355-379` | Textos internos sin tope propio; solo limita el cuerpo (4 MiB). El Mandante sí tiene tope | Filas y páginas gigantes creadas por un usuario interno | T5 y D2 | Abierto | Lectura | Textos largos ya guardados |
| A-07 | Rendimiento | P2 | `server/registro/api.py:130-136,154` | Una consulta de `revision_vigente` por entregable | Lentitud proporcional al listado | T6 | Abierto | Lectura; tiempos NOT TESTED | Ninguno relevante |
| A-08 | Rendimiento | P3 | `server/seguimiento/cronograma.py:446-447` | `perfil()` por cada miembro al emitir | Consultas extra con la línea bloqueada | T6 | Abierto | Lectura | Bajo |
| A-09 | Rendimiento, API | P2 | `server/seguimiento/api.py:155-168,445-452` | Listados completos, sin tope ni página | Consumo sin límite cuando crezca | D3 | Abierto | Lectura | Permanece hasta decidir |
| A-10 | Calidad | P3 | `server/seguimiento/cronograma.py:405-407` y `427-429` | El mismo bloqueo de línea dos veces en una transacción | Consulta redundante | T6 | Abierto | Lectura | Ninguno |
| A-11 | Coherencia API | P3 | `server/registro/api.py:164-169` | Entregable inexistente responde 403, no 404 | Mensaje equivocado y desalineado con ADR 0043 | T6 | Abierto | Lectura | Clientes que esperen 403 |
| A-12 | Sesión | P2 | `server/config/settings/base.py:115-119` | 12 h absolutas, sin vencimiento por inactividad ni lista de sesiones | Equipo desatendido con sesión abierta | D1 | Abierto | Lectura | Depende de D1 |
| A-13 | Auditoría | P2 | `server/core/models.py:11-31` | La inmutabilidad se aplica solo en el ORM | Quien acceda a la BD puede alterar auditoría | D4 | Abierto | Lectura | El administrador de BD siempre podrá |
| A-14 | Archivos | P2 | `server/registro/almacen.py` | Hay validación de tipo, no de malware | Un archivo válido puede traer contenido malicioso | D5 | Abierto | Lectura | Depende de D5 |
| A-15 | Cadena de suministro | P2 | `.github/workflows/ci.yml:13-14,33` | Acciones por etiqueta, no por SHA; sin `permissions` ni `timeout-minutes` | Una etiqueta alterada ejecuta código en CI | T9 y D6 | Abierto | Lectura; permisos efectivos del repo NV | Imagen `postgres:17` también móvil |
| A-16 | Accesibilidad, UI | P2 | `server/core/static/ui/gestion.css:367-378` | Botón primario pulsado con teclado: texto blanco sobre `#bcc7d2`, cerca de 1,7:1 [E]; hover igual al reposo | Texto ilegible al pulsar y sin respuesta visual | T7 | Abierto | Cálculo a mano | Bajo |
| A-17 | Accesibilidad | P3 | `server/seguimiento/templates/seguimiento/crear.html:9-34` | El error aparece arriba, sin `aria-invalid` ni foco; `declarar.html` sí lo hace | Cuesta ubicar el campo con lector de pantalla | T8 | Abierto | Lectura | Bajo |
| A-18 | Accesibilidad | P3 | `seguimiento/_tabla_incidencias.html:4`, `declarar.html:54`, `avance.html:98` | `<th>` sin `scope`; en Seguimiento solo lo usa `compartidas.html` | Asociación menos explícita | T8 | Abierto | Lectura | Bajo |
| A-19 | CSS | P3 | `gestion.css` (detalle en d) | Reglas repetidas, una sin efecto y `--border` fuera de la reasignación | Mantención y divisor distinto, sobre todo en oscuro | T7 | Abierto | Lectura | Bajo |
| A-20 | Diseño frente a ADR | P3 | `web-viewer/src/ui/tokens.css:191,202` | Control de 28 px y fila de 24 px; ADR 0046 fija 32 y 30/38 | Densidad distinta de la aprobada | D7 | Abierto | Lectura; visual pendiente | Hasta el corte 3 |
| A-21 | Documentación | P3 | `docs/ux/GLOSARIO_UI.md`; raíz | Filas repetidas; no hay `DESIGN.md` | Criterio de diseño disperso | T10 | Abierto | Lectura | Ninguno |

### Ya cubiertos por otros encargos

| Brecha | Encargo |
|---|---|
| MFA, cambio de clave, revocar membresías, último ADMIN, cierre de otras sesiones | E35 |
| CSP, cookies `__Host-`, límite por IP, access log, respaldo, purga de `IntentoLogin`, dependencias vulnerables al desplegar | E36 |
| Procedencia y verificación del almacén | E37 |
| UI Documentos | E38 |
| Topografía en UI y worker | E39 |
| Visor servido, su CSP y su caché | E40 |

### Fortalezas verificadas en código [H]

- CSRF también en el login de la API (`server/registro/api.py:97-108`).
- El intento se cuenta antes de verificar la clave (`server/accounts/bloqueo.py:89-116`).
- `next` validado (`server/portal/vistas.py:35-42`).
- El SVG de avance inserta solo números, fechas y clases fijas, no texto de usuario (`server/seguimiento/curva.py:41-99`).
- El visor no usa `innerHTML` con datos (`web-viewer/src/ui/dom.ts:1`, `iconos.ts:3`).
- E2E de gestión con axe, colores forzados y zoom equivalente al 200 % (`web-viewer/e2e-gestion/`). Su resultado actual es NOT TESTED.

### NOT TESTED

- Suite Python, Vitest, E2E, pruebas `pg` y CI de esta rama.
- axe, lector de pantalla real, Lighthouse, tiempos y volumen.
- DAST, escaneo de secretos e historial de Git, y CVE de dependencias.
- TLS, cabeceras servidas, proxy y restauración de respaldo.
- Apariencia real en claro, oscuro, táctil y móvil.

## (c) ASVS 5.0, nivel 2

Fuente: [CSV oficial v5.0.0](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.csv), consultado el 2026-12-28. No leí el final de V16. **Esto no declara conformidad.** PASS significa que el control se leyó en código, no que se probó. FAIL significa que al menos un requisito aplicable no se cumple hoy.

| Capítulo | Resultado | Fundamento |
|---|---|---|
| V1 Codificación | PASS parcial | Autoescape y ORM; sin `\|safe` en plantillas |
| V2 Validación y negocio | FAIL | 2.1.3 y 2.3.2, topes internos (A-06). Transacciones y bloqueos: PASS |
| V3 Frontend web | FAIL | 3.3.3 y 3.4.3: E36. CSRF y `next`: PASS |
| V4 API | PASS parcial | GraphQL y WebSocket N/A; 4.1.3 y 4.2.1 NOT TESTED (proxy) |
| V5 Archivos | FAIL | 5.4.3 (A-14). Tipo, nombre y descarga: PASS |
| V6 Autenticación | FAIL | 6.2.2 y 6.3.3: E35. Antifuerza bruta por cuenta: PASS |
| V7 Sesión | FAIL | 7.3.1 y 7.5.2 (A-12); 7.4.5 NV. Rotación y plazo absoluto: PASS |
| V8 Autorización | PASS parcial | 8.2.1, 8.2.2 y 8.3.1 en servidor; matriz no ejecutada |
| V9 Tokens autocontenidos | N/A | Sesión por referencia |
| V10 OAuth/OIDC | N/A | No se usa |
| V11 Criptografía | NOT TESTED | SHA-256 [H]; inventario y gestión de claves NV |
| V12 Comunicación | NOT TESTED | Requiere el despliegue de E36 |
| V13 Configuración | PASS parcial | 13.4.2 y documentación de API cerrada; 13.2.2 pendiente en E36 |
| V14 Protección de datos | FAIL | 14.3.2 (A-03) |
| V15 Arquitectura y código | FAIL | 15.2.2 (A-09); plazos de 15.1.1 NV |
| V16 Registro y errores | FAIL | 16.3.1 y 16.3.2 (A-01, A-02) |
| V17 WebRTC | N/A | No se usa |

## (d) CSS, tokens y AI-slop

**Duplicación en `gestion.css`**
- `.ultimo > .seccion` está repetida (1250 y 1255), igual que `.linea-marco` (842 y 1429).
- Los controles se definen en tres lugares: 339-352, 1469 y 2157.
- Hay cerca de nueve bloques `@media (max-width: 40rem)` dispersos.
- Los dos bloques oscuros de `tokens.css` son idénticos a propósito y una prueba lo exige: no tocar.

**Especificidad**
- `:root:root:root` (53-63) es deliberado para reasignar superficies. Se conserva.
- Los selectores `:root[data-menu]…:has()` (619-648) son largos, pero reescribirlos hoy no compensa el riesgo.
- `thead th { min-block-size }` (1022) no tiene efecto.

**Contraste [E], calculado a mano**

| Par | Razón | Lectura |
|---|---|---|
| Enlace `#155a8f` sobre franja `#c2cdd8` | 4,50:1 | Pasa justo; no aclarar ninguno |
| Texto `#2c3845` sobre franja | 7,4:1 | Bien |
| Foco activo `#4a90c8` sobre blanco | 3,4:1 | Bien (mínimo 3) |
| Primario pulsado con teclado, claro | cerca de 1,7:1 | **Falla** |
| Primario pulsado con teclado, oscuro | cerca de 2,1:1 | **Falla** |

`web-viewer/test/contraste.test.ts:208-275` ya cubre las superficies y textos de gestión, así que no hace falta otra suite: solo sumar el estado pulsado.

**AI-slop:** no vi glassmorphism, degradados ornamentales, emojis, tarjetas infladas ni textos de relleno. La cuadrícula y el dibujo del ingreso son la única decoración y se declaran como tal (`ingreso.html:8`). Falta confirmarlo con capturas.

---

## (e) Ficha E41: correcciones de auditoría

### 1. Objetivo y fuera de alcance

**Objetivo:** cerrar A-01 a A-21 en cambios pequeños y reversibles, sin quitar funciones.

**Fuera de alcance:** todo lo de E35-E40; `contracts/`, `server/jej_kernel/reglas.py`, `web-viewer/src/geo-core/`; stack y dependencias; rediseño.

### 2. Hechos y supuestos

- [H] Los hallazgos citan líneas de la rama `audit`. Sonnet las reubica antes de editar.
- [S] E34 se integra antes de partir.
- [S] E35 y E36 tocan `portal/vistas.py`, `prod.py` y el middleware. T1 usa señales de Django para no chocar con ellos.
- NV: que las pruebas de la rama estén en verde. Es el primer paso.

### 3. Decisiones del usuario

| ID | Decisión | Opciones | Recomendación | Bloquea |
|---|---|---|---|---|
| D1 | Vencimiento por inactividad | a) ninguno; b) 30 min; c) 2 h, manteniendo 12 h absolutas | **c)** [E]: equilibra lectura prolongada y riesgo. Enmienda ADR 0040 §8 | Ficha posterior |
| D2 | Tope de textos internos | a) reutilizar `LARGO_COMENTARIO`; b) otro valor; c) sin tope | **a)**: ya existe y es coherente con el Mandante | T5 |
| D3 | Listados de API | a) `limite` y `desde` opcionales, respuesta por defecto igual; b) paginación obligatoria; c) esperar | **a)**: compatible, pero no fuerza un tope a clientes actuales | Ficha posterior |
| D4 | Inmutabilidad de auditoría en BD | a) usuario de BD sin `UPDATE` ni `DELETE` en esa tabla; b) trigger; c) solo ORM | **a)**, dentro de E36 | E36 |
| D5 | Antimalware en subidas | a) análisis en el servidor; b) política más antivirus de los equipos; c) aceptar el riesgo | **a)** antes de aceptar archivos de externos; requiere ADR | Encargo propio |
| D6 | Endurecer CI | a) SHA fijo, permisos mínimos y tiempo límite; b) solo permisos; c) igual | **a)** | T9 |
| D7 | Densidad ADR 0046 | a) en el corte 3, con capturas; b) ahora | **a)**: cambia todas las pantallas | Corte 3 |

### 4. Tareas

Rama `encargo-41-auditoria` desde `main` con E34 integrado. Un commit por tarea. T1 a T4 deben cerrarse **antes de publicar en internet**.

**T0. Línea base**
- Archivos: ninguno. Depende de: nada.
- Criterio: conteos de pasadas y omitidas anotados. Si algo falla, detenerse e informar.
- Comando: `pixi run lint`; `pixi run test`; `pixi run e2e`; `pixi run e2e-gestion`

**T1. Registro de eventos de seguridad (A-01, A-02)**
- Archivos: nuevo `server/core/seguridad.py`; nuevo `server/accounts/senales.py`; `apps.py` de `accounts` (crearlo si falta); `server/portal/acceso.py`; `server/registro/api.py`; `server/seguimiento/api.py`; `server/config/settings/prod.py`; nuevo `server/tests/django/test_registro_seguridad.py`.
- Depende de: T0.
- Diseño:
  - Logger `jej.seguridad`, nivel INFO en producción. Una línea JSON por evento, armada con `json.dumps`.
  - Eventos: `INGRESO_OK`, `INGRESO_FALLIDO`, `INGRESO_BLOQUEADO`, `SESION_CERRADA`, `ACCESO_DENEGADO`.
  - Ingreso y cierre por las señales `user_logged_in`, `user_login_failed` y `user_logged_out`. El 429 de la API corta antes de `authenticate`: registrarlo explícitamente.
  - Campos: hora con zona, evento, id de usuario o `null`, nombre de la ruta, estado HTTP e id de proyecto o `null`.
  - Nunca: nombre tecleado, clave, cookie, cuerpo, ruta completa ni IP (la IP la aporta el access log de E36).
- Criterio: un evento por ingreso correcto, fallo, bloqueo, cierre, 403 y 404 por permiso, en portal y en ambas API. Las respuestas no cambian.
- Controles negativos: clave escrita en el campo de usuario no aparece en el registro; un salto de línea en la entrada no crea una segunda línea; cuenta existente e inexistente producen la misma respuesta HTTP; una falla del logger no impide ingresar.
- Comando: `pixi run pytest server/tests/django/test_registro_seguridad.py server/tests/django/test_ingreso.py server/tests/django/test_matriz_api_404.py`

**T2. Sin caché para toda respuesta con sesión (A-03)**
- Archivos: `server/portal/acceso.py`; `server/tests/django/test_sesion.py`.
- Depende de: T0.
- Diseño: HTML con sesión siempre `no-store`. Las demás respuestas con sesión lo llevan solo si no traen `Cache-Control`, para respetar E40.
- Criterio: JSON de ambas API y la descarga de una revisión llevan `no-store`; la descarga conserva SHA, nombre y contenido.
- Controles negativos: una respuesta con `private, no-cache` no cambia; una respuesta anónima no recibe la cabecera por este middleware.
- Comando: `pixi run pytest server/tests/django/test_sesion.py server/tests/django/test_registro_api.py`

**T3. Páginas 400 y 500 propias (A-04)**
- Archivos: nuevos `server/core/templates/500.html` y `400.html`; nuevo `server/tests/django/test_paginas_error.py`.
- Depende de: T0.
- Diseño: autónomas, sin `base.html`, usuario ni consultas; usan `tokens.css` y `gestion.css`.
  - 500: «No se pudo completar la solicitud.» y «Inténtelo de nuevo. Si continúa, avise al administrador.»
  - 400: «La solicitud no es válida.»
  - Ambas con enlace «Ir a Inicio».
- Criterio: con `DEBUG=False`, una vista de prueba que falla da 500 con ese texto y cero consultas. Un host no permitido da 400.
- Controles negativos: no aparecen la traza, la ruta ni el texto de la excepción.
- Comando: `pixi run pytest server/tests/django/test_paginas_error.py`

**T4. Sustitutos Unicode sueltos (A-05)**
- Archivos: `server/core/entradas.py`; `server/portal/formularios.py`; `server/seguimiento/vistas.py`; `server/seguimiento/vistas_mandante.py`; `server/tests/django/test_entradas_hostiles.py`; `server/tests/django/test_ingreso.py`.
- Depende de: T0.
- Diseño: primero una prueba que reproduzca el 500. Luego una función única `tiene_caracter_no_permitido` (NUL o U+D800 a U+DFFF) usada en todas las entradas que hoy revisan NUL.
- Criterio: las API responden 422 y el ingreso muestra el mensaje común; ningún 500.
- Controles negativos: tildes, «ñ», emoji válido y caracteres fuera del plano básico se aceptan igual que antes.
- Comando: `pixi run pytest server/tests/django/test_entradas_hostiles.py server/tests/django/test_ingreso.py server/tests/django/test_seg_ui_entradas.py`

**T5. Topes de texto internos (A-06)**
- Archivos: `server/seguimiento/servicios.py`; `server/seguimiento/cronograma.py`; plantillas `crear.html`, `_acciones.html`, `_visibilidad.html`, `_detalle.html`, `_historia.html` y `declarar.html` de Seguimiento; `server/tests/django/test_servicios_endurecidos.py`.
- Depende de: **D2** y T4.
- Diseño: validar en el servicio, para cubrir pantalla y API. Mensaje con el máximo, texto conservado en el formulario. Sin migración.
- Criterio: longitud máxima aceptada, máxima más uno rechazada con 422.
- Controles negativos: un registro antiguo más largo se lee y cambia de estado sin error; nunca se trunca en silencio.
- Comando: `pixi run pytest server/tests/django/test_servicios_endurecidos.py server/tests/django/test_seguimiento_api.py`

**T6. Consultas y coherencia (A-07, A-08, A-10, A-11)**
- Archivos: `server/registro/api.py`; `server/seguimiento/cronograma.py`; `server/tests/django/test_registro_api.py`; `server/tests/django/test_seguimiento_cronograma.py`.
- Depende de: T1.
- Diseño:
  - Correlativo vigente por subconsulta, con el mismo orden que la propiedad `revision_vigente`.
  - En `emitir_corte`, obtener el perfil desde `m.rol` con la tabla existente y quitar el segundo bloqueo (427-429). Conservar el primero.
  - Entregable inexistente: 404 «No encontrada.»
- Criterio: igual número de consultas con 1 y con 20 entregables; mismo JSON; los mismos destinatarios de notificación; mismo `resultado_sha256` para el mismo corte e instante.
- Controles negativos: no miembro sigue en 404; miembro sin permiso sobre un entregable existente sigue en 403; dos emisiones simultáneas dejan un solo corte (prueba `pg`).
- Si una prueba vigente exige el 403, detenerse y consultar.
- Comando: `pixi run pytest server/tests/django/test_registro_api.py server/tests/django/test_seguimiento_cronograma.py`; `pixi run -e s1b test-py` con PostgreSQL disponible

**T7. CSS: estados del primario y limpieza (A-16, A-19)**
- Archivos: `server/core/static/ui/gestion.css`; `web-viewer/test/contraste.test.ts`; `server/tests/ui/test_css_gestion.py`.
- Depende de: T0. Dos commits: estados y limpieza.
- Diseño:
  - Primario `:hover`: subrayado del texto, fondo igual.
  - Primario `:active`: fondo `--primary`, texto `--on-primary` y borde interior de 2 px con `--on-primary`. Sin tokens nuevos.
  - Agregar `--border: var(--gestion-divisor)` a la reasignación.
  - Fusionar reglas idénticas y eliminar la regla sin efecto. No reordenar los `@media`.
- Criterio: `--on-primary` sobre `--primary` de al menos 4,5:1 en ambos temas y en estado pulsado. Capturas antes y después iguales, salvo primario y divisores afectados.
- Controles negativos: una prueba detecta `--pulsado-bg` como fondo del primario; deshabilitado no cambia al pasar o pulsar; el botón se distingue en `forced-colors`.
- Comando: `pixi run test-visor`; `pixi run pytest server/tests/ui`; `pixi run e2e-gestion`

**T8. Accesibilidad de formularios y tablas (A-17, A-18)**
- Archivos: `server/seguimiento/vistas.py`; `crear.html`, `_tabla_incidencias.html`, `declarar.html`, `avance.html` y las demás tablas de Seguimiento con `<th>`; `server/tests/django/test_seg_ui_crear.py`; `web-viewer/e2e-gestion/seguimiento.spec.ts`.
- Depende de: T5 si D2 está aprobada; si no, T4.
- Diseño: seguir el patrón de `declarar.html`: mensaje junto al campo, `aria-invalid`, `aria-describedby` y foco. `scope="col"` en las cabeceras.
- Criterio: un solo elemento enfocado, que es el campo con error; valores conservados; axe sin violaciones.
- Controles negativos: un error general sin campo no marca ninguno; sin error no hay `aria-invalid`.
- Comando: `pixi run pytest server/tests/django/test_seg_ui_crear.py`; `pixi run e2e-gestion`

**T9. CI (A-15)**
- Archivo: `.github/workflows/ci.yml`.
- Depende de: **D6**.
- Diseño: `permissions: contents: read`; cada acción fijada al SHA oficial de la versión actual, con la versión en comentario; `timeout-minutes` según la duración observada con holgura. No quitar trabajos ni pasos.
- Criterio: los cuatro trabajos corren y terminan en verde.
- Control negativo: una búsqueda de `uses:.*@v` no devuelve resultados.
- Comando: ejecución de la PR, cuando el usuario autorice publicarla.

**T10. DESIGN.md y glosario (A-21)**
- Archivos: nuevo `DESIGN.md` en la raíz con el texto de (f); `docs/ux/GLOSARIO_UI.md`; enlace en `knowledge/INDEX.md`.
- Depende de: revisión de capturas por Opus.
- Criterio: rutas existentes, ningún hexadecimal en `DESIGN.md` y glosario sin filas duplicadas. Si dos filas repetidas difieren, consultar.
- Comando: `pixi run pytest server/tests/docs server/tests/django/test_glosario_topografia.py`

**Orden:** T0, T1, T2, T3, T4, T6, T7, luego T5, T8, T9 y T10 según decisiones y capturas.

### 5. Coordenadas, unidades y precisión

Sin efecto. No se tocan marcos, geometría ni golden. T6 exige además que el SHA del corte no cambie.

### 6. Contratos

Ningún archivo de `contracts/`. Dos cambios visibles de API: entregable inexistente pasa de 403 a 404, y los textos sobre el tope dan 422.

### 7. Riesgos

| Riesgo | Control |
|---|---|
| El registro filtra una clave escrita como usuario | Nunca registrar lo tecleado; prueba dedicada |
| Choque con E35 o E36 | Integrar en serie; releer `prod.py` y el middleware antes de T1 y T2 |
| `no-store` pisa la caché del visor | Respetar una cabecera existente |
| Quitar el bloqueo equivocado | Conservar el primero; prueba `pg` |
| La limpieza CSS altera pantallas | Commit aparte y capturas comparadas |

**Límite por conocer:** `LOGIN_BLOQUEADO` ya guarda en auditoría el nombre tecleado (`bloqueo.py:66-72`). E41 no lo cambia; conviene tratarlo con la retención en E36.

### 8. Verificación

`/verificar-cambios` completo y luego el subagente `reviewer`. Opus revisa capturas de T3, T7 y T8 en claro, oscuro, 1280 px y 360 px.

### 9. Cierre

`docs/INFORME_ENCARGO41.md` y `knowledge/ESTADO.md`, con modelo ejecutor, pruebas ejecutadas, omitidas y límites. Sin push ni PR sin autorización.

---

## (f) Contenido de `DESIGN.md`

```markdown
# DESIGN.md: Levantamiento Digital (J.E.J. Ingeniería)

Resumen operativo del diseño aprobado. Si hay diferencias, mandan los ADR 0040 y 0046.
Los colores y medidas viven solo en `web-viewer/src/ui/tokens.css`; aquí se citan por nombre.

## 1. Carácter
Mesa de instrumentos ordenada: herramienta técnica, densa y sobria para ingeniería y topografía.
Es una intranet autenticada: sin portada comercial, eslóganes ni recursos de sitio público.

## 2. Principios
1. El dato y su procedencia van primero: fuente, versión, fecha y estado a la vista.
2. Lo desconocido se dice: «sin dato» o «no evaluado», nunca un cero ni un valor supuesto.
3. Una acción principal por bloque.
4. Lo que no existe no se muestra; no hay «próximamente».
5. Lo que el rol no permite se explica junto al control cuando la persona puede ver la sección.

## 3. Color
- Neutros más un único acento azul (`--primary`).
- Gestión: variante «chasis tinta», con los tokens `--gestion-*`. El visor usa la paleta D2.
- Error, aviso, correcto e información solo comunican estado; no decoran.
- Los colores de datos del visor no se usan en gestión.
- Tema claro y oscuro con el mismo significado. Texto >= 4,5:1; bordes de control y foco >= 3:1.

## 4. Tipografía
- IBM Plex Sans 400/500/600 para la interfaz.
- IBM Plex Mono 400/500 para códigos, coordenadas, cifras y SHA.
- Fuentes locales, sin CDN. Cifras alineadas a la derecha y tabulares.

## 5. Espacio, forma y densidad
- Escalas de espacio y tipografía: las de `tokens.css`.
- Radios pequeños; sombra solo en capas flotantes autorizadas.
- Objetivo ADR 0046: filas de 30 px (compacta) y 38 px (cómoda), controles de 32 px.
  Gestión lo adopta en el corte 3; hasta entonces rige lo implementado.
- Objetivo táctil de 44 px; mínimo general de 24 px.

## 6. Estructura
- Cabecera con migas; menú lateral plegable con rótulos; bajo 60rem, panel modal.
- Línea de marco siempre visible donde hay coordenadas: marco, EPSG, datum vertical, unidad y
  georreferencia.
- Contenido en paneles y tablas. Una tabla ancha se desplaza dentro de su región, no la página.

## 7. Componentes
- Estado: ícono y palabra; el color nunca es la única señal.
- FIXTURE: etiqueta neutra con cuadro rayado, distinta de error y aviso.
- Botón: principal, normal, deshabilitado con motivo. Reposo, hover, foco y pulsado se distinguen.
- Formulario: rótulo visible, ayuda asociada, error junto al campo, foco en el error y texto conservado.
- Vacío: qué falta y, si corresponde, a quién pedirlo.
- Gráfico: series distinguibles por trazo y marcador, con tabla de valores equivalente.

## 8. Movimiento
Breve y finito, menor de 2 s. Se respeta `prefers-reduced-motion`. Nada parpadea ni se repite.

## 9. Accesibilidad
Meta: WCAG 2.2 AA, sin declarar conformidad mientras no exista una evaluación completa.
Todo se opera con teclado; foco visible; zoom de 200 % sin desborde de página; `forced-colors`.

## 10. Lenguaje
Español de Chile, trato de usted, frases cortas. Términos de `docs/ux/GLOSARIO_UI.md`.
Los mensajes dicen qué pasó y qué hacer; no exponen datos técnicos ni permisos ajenos.

## 11. Mandante
Vista de lectura con comentarios. No muestra nombres internos, notas, coordenadas ni cambios
ocurridos mientras el contenido fue interno. Antes de compartir se ve exactamente lo que verá.

## 12. No usar
Degradados ornamentales, vidrio esmerilado, sombras difusas, emojis, tarjetas sin función,
métricas inventadas, texto de relleno, tooltips con `title`, colores fuera de `tokens.css`, CDN.

## 13. Antes de aprobar una pantalla
- [ ] Estados vacío, error, sin permiso, deshabilitado y con textos largos.
- [ ] Claro, oscuro, 1280 px, 360 px, zoom 200 % y teclado.
- [ ] Sin dato, FIXTURE y no verificado se reconocen sin depender del color.
- [ ] Capturas revisadas por Opus.

Fuentes: `docs/adr/` (0040, 0046), `docs/ux/DISENO_D_2026-12-22.md`, `docs/ux/GLOSARIO_UI.md`.
```

## Lo que falta para cerrar

1. **Usuario:** responder D2 y D6, que bloquean T5 y T9. D1, D3, D4, D5 y D7 no frenan E41.
2. **Capturas** para la revisión visual: ingreso, Inicio, Resumen, incidencias con detalle, avance, declarar, vista del Mandante, levantamiento y 404. Idealmente en claro y oscuro, a 1280 px y 360 px.
3. **Sonnet:** puede partir con T0 a T4, T6 y T7 cuando se apruebe la ficha y E34 esté integrado.

Sources:
- [OWASP ASVS 5.0.0 (CSV oficial)](https://raw.githubusercontent.com/OWASP/ASVS/v5.0.0/5.0/docs_en/OWASP_Application_Security_Verification_Standard_5.0.0_en.csv)
