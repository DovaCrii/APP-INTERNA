> APROBADA por el usuario el 2026-12-22: K1 = A a K5 = A y precisión del ADR 0040 (`/ingresar/` GET y POST; `/salir/` solo POST). Autor: Opus 5.6.

Modelo: `claude-opus-5-6` (variante de 1M de contexto).

Solo leí archivos: no ejecuté pruebas ni comandos. Las rutas de la ficha son relativas a la raíz del repo.

## Lo que cambia el plan

1. **E24b ya está en `origin/main` (`97f9427`, PR 36) [H].** Falta E27, que está sin fusionar y no incluye `97f9427`. `encargo-28` parte de `6551f80` y solo tiene documentos.
2. **E27 no está listo para cerrar [H].** `e2e-visor` falló 2 de 2 veces en `a11y-v3.spec.ts:20`, sin diagnóstico (`docs/INFORME_ENCARGO27.md`, rama E27).
3. **Hay una fuga que el corte 2 debe cerrar [H].** Sin sesión, un proyecto inexistente da 404 y uno existente da 403, porque se busca el proyecto antes de revisar la sesión (`server/topografia/vistas.py:158-160`, E27).
4. **E30 tiene una dependencia que su ficha omite [H].** La errata E4 aprobada pide que las API respondan 404 al no miembro (ADR 0043 D1) antes de E30 T1. Hoy responden 403 (`server/registro/api.py:75-79`, `server/seguimiento/api.py:89-100`).
5. **La maqueta D2 muestra dos cosas sin respaldo [H]:** «Procedencia» del proyecto (`Project` no tiene ese campo) y «Abrir» en el visor (no hay ruta). La ficha las reemplaza u omite.

## Orden de ejecución

| Paso | Qué | Depende de | Término |
|---|---|---|---|
| 1 | **E27:** integrar `origin/main`, repetir `e2e-visor` y comparar T14 contra `97f9427` | Equipo libre | Verde, o causa demostrada. No subir el límite ni poner en cuarentena |
| 2 | Push, PR y fusión de E27 | **Usuario** | E27 en `main` |
| 3 | **E28 (D2 y barra)** | 2, o K5 para avanzar en local | Ficha E28, con D2 y barra |
| 4 | **Corte 2** (esta ficha) | 3 en `main` | §8 |
| 5 | **API 404 al no miembro** (ADR 0043 D1), PR corto | Puede ir en paralelo con 4 | Matriz rol × ruta en verde |
| 6 | **E30** T1 y T2 | 1, 2 y 5 | Su ficha |
| 7 | **E30** T3 a T7 | 4 y 6 | Su ficha. Aquí se incorpora htmx: el corte 2 no lo usa |

La comparación del paso 1 debe usar `97f9427`. La copia local de comparación está en `6551f80` y quedó desactualizada.

### Qué parte de E28 se puede construir sobre E27 sin fusionar

**Técnicamente, casi todo el código; el cierre no.** Requiere una rama local con E27 más `origin/main`.

| Tarea E28 | ¿Se puede? | Motivo |
|---|---|---|
| T1 documentos | Hecha | Commit `f5946cc` |
| T2 fuentes | Sí, necesita E27 | E27 cambió `sync_estaticos.py`, `test_estaticos.py` y `gestion.css` |
| T3 / A1 tokens | Sí | `tokens.css` y Vitest no dependen de E27; `test_contraste_estados.py` nació en E27 |
| T4 / A2, S1 a S3 | Sí, necesita E27 | Comparte `gestion.css` y `vistas.py` |
| T5 línea de marco | Sí, necesita E27 | Comparte `presentacion.py` y `vistas.py` |
| T6 / A3 E2E y capturas | Solo borrador | T0 exige una línea base verde |

**Límite:** usted aprobó U1 = A, fusionar primero y partir de `main`. Avanzar antes es una excepción (K5). Sin K5, hoy solo corresponde el paso 1.

**Ajustes para E28, ahora:**
- **Nombres de ruta en S1:** `portal:inicio`, `portal:resumen`, `topografia:lista` y `topografia:levantamiento`.
- **Línea de marco en T5:** en un levantamiento vinculado, las coordenadas de Control (`destino_m`) están en el marco **destino**. La línea debe tomar marco, EPSG y datum de `marco.vinculo.marco_destino`, y el estado del propio levantamiento. Si no, diría «EPSG: sin dato» bajo coordenadas que sí lo tienen.

---

## Ficha corte 2

# Ficha — Encargo 31: ingreso e inicio (Opus 5.6 · 2026-12-22 · rama `encargo-31-ingreso-inicio`)

El número 31 está libre según lo que revisé [S]; Sonnet lo confirma con `git log --all`. Base: `main` con E27 y E28.

### 1. Objetivo y fuera de alcance
**Objetivo:** ingreso con la escena D2, cierre de sesión, Inicio, páginas 403 y 404, sesión de 12 h y el control de acceso común que usará E30.

**Fuera:**
- Alta de cuentas, cambio o recuperación de clave, SSO y perfil.
- Lista de levantamientos, visor, búsqueda, ayuda y htmx.
- Cambios en las API, en `roles.py` y migraciones.

### 2. Hechos y supuestos
**Autenticación**
- [H] El ingreso existe solo como API JSON: 401 genérico y 429 por bloqueo (`server/registro/api.py:100-112`).
- [H] Bloqueo de 5 intentos y 15 minutos, igual para nombres inexistentes (`server/accounts/bloqueo.py`; `base.py:102-105`).
- [H] No hay `LOGIN_URL`, `SESSION_COOKIE_AGE`, `handler404` ni variable de entorno visible. Rige el valor de Django, 2 semanas.
- [H] `admin/` está siempre publicado (`urls.py:15`) y ningún modelo propio está registrado en él.

**Rutas y roles**
- [H] La única pantalla de producto es `proyectos/<codigo>/topografia/<pk>/`. `server/portal/` no existe.
- [H] Todos los roles internos tienen `topo.ver`; el Mandante no tiene acciones (`roles.py:99`). Ninguna ruta real del corte 2 produce un 403.

**Datos**
- [H] `resumen_comprobacion()` llegó con E27 y falla con puntos del caso A, que no traen `resultado`.
- [H] `servicios.vigente()` hace una consulta por levantamiento.
- [H] El servidor E2E exige `DEBUG`: ahí Django muestra su 404 técnico. Los usuarios `fx-*` no tienen clave.
- [S] Seis filas recientes y los topes de la escena son valores de interfaz, FIXTURE.

**Conflictos entre documentos aprobados**

| Conflicto | Se aplica |
|---|---|
| ADR 0040 §2 se lee como «`/ingresar/` solo POST»; §3 redirige ahí por GET | `/ingresar/` acepta GET y POST, como la ficha original; `/salir/` solo POST. Se precisa en el ADR |
| El 403 de V2 muestra el código; E28 lo prohíbe | «Su rol no permite abrir esta sección. Pida acceso al coordinador del proyecto.» |
| D2 muestra «Procedencia» del proyecto | Columna «Estado» (Activo o Cerrado). FIXTURE va en cada levantamiento |
| D2 muestra la columna «Visor» en la tabla | Se omite. La cadena conserva «No disponible» (D2, B2) |
| D2 no muestra línea de marco en Inicio; ADR 0046 §4 la exige con coordenadas | Va al pie del panel del plano, con el código LEV |

### 3. Decisiones del usuario

| # | Opciones | Recomendación | Bloquea |
|---|---|---|---|
| **K1** Sesión del Mandante | A: 12 h, igual que internos · B: otra duración, que usted define | **A**; el ajuste es global y hoy son 2 semanas | Duración en T1 |
| **K2** Contenido del ingreso | A: solo lo de la maqueta D2 · B: sumar módulos, «Uso interno» y versión, de la ficha del 10-12 | **A**; hoy la tabla de módulos quedaría vacía | T4 |
| **K3** Accesos recientes y avisos | A: postergar · B: incluirlos, con dos tablas nuevas | **A**; Inicio ya muestra levantamientos recientes | Nada con A; B pide otra ficha |
| **K4** Resumen mínimo del proyecto | A: adelantarlo del corte 3 · B: no; el código queda sin enlace | **A**; sin él, E30 no tiene entrada en proyectos sin levantamientos | T7 |
| **K5** Avanzar E28 en local antes de fusionar E27 | A: sí, sin push · B: esperar, como en U1 | **A**; es reversible | E28 desde T2 |

**También requieren su aprobación:** la precisión del ADR 0040 y todo push, PR o fusión.

### 4. Diseño

**Ingreso (1440×800)**
- Escena a la izquierda y columna de 528 px con caja de 392. Bajo 1024 px, solo el formulario.
- Sin cabecera ni barra lateral. Usa el tema guardado.
- El foco no se mueve al cargar. Tras un error va a «Contraseña»; se conserva el usuario y se borra la clave.
- La escena se anima solo al llegar por GET. Tras un error aparece completa y quieta.
- Funciona sin JavaScript. «Mostrar», Bloq Mayús e «Ingresando…» son mejoras opcionales.

| Caso | Código | Texto |
|---|---|---|
| Campo vacío | 200 | «Ingrese su usuario.» · «Ingrese su contraseña.» |
| Clave mala, usuario inexistente o cuenta desactivada | 200 | «Usuario o contraseña incorrectos.» |
| Bloqueo, incluido el intento que lo provoca | 429 | «Demasiados intentos fallidos con este usuario. Espere {n} minutos o pida ayuda al administrador.» |
| CSRF inválido | 403 | «El formulario venció o se abrió en otra pestaña. Vuelva a abrir la página e inténtelo de nuevo.» |
| Llega con `next` | 200 | «Ingrese para continuar.» |
| Tras salir | 200 | «Sesión cerrada.» |

**Inicio**
1. **Proyectos:** Código, Nombre, Su rol, Estado. Activos primero y luego por código.
2. **Levantamientos registrados recientemente:** Código, Nombre con enlace, Proyecto, Tipo, Georreferencia, Control, Registro. Máximo seis.
3. **Último levantamiento:** cadena de etapas y, si hay coordenadas, plano de control. Bajo 1024 px la cadena es una lista vertical.

| Quién | Qué ve |
|---|---|
| Rol interno | Los tres bloques |
| Interno sin levantamientos | Proyectos y «Aún no hay levantamientos registrados en sus proyectos.» |
| Mandante | Solo Proyectos |
| Mandante en uno e interno en otro | Levantamientos solo del segundo |
| Sin proyectos, incluida Dirección global | «Su cuenta no tiene proyectos asignados. Pida acceso al coordinador del proyecto.» |

- **Roles:** Administrador, Dirección, Coordinador, Especialista, Modelador, Topógrafo, Revisor, Mandante. Una sola tabla, compartida con la barra de E28.
- **Estados:** ícono y palabra, sin fondo ni franja, solo en pantallas nuevas (`.estado--linea`). Lo existente cambia en el corte 3.

### 5. Tareas
Un commit por tarea. Comando base: `pixi run lint; pixi run test`.

**T0 · Documentos y línea base** (E28 en `main`)
- **Archivos:** `docs/ux/FICHA_E31_INGRESO_INICIO.md`, `docs/ux/FICHA_E30_SEGUIMIENTO.md`, `docs/adr/0040-entrada-y-navegacion.md`.
- **Criterio:** documentos sin rutas locales; conteos registrados. Si algo está rojo, detenerse.
- **Comando:** `pixi run lint; pixi run test; pixi run e2e-gestion; pixi run python -m pytest server/tests/docs -q`

**T1 · Ajustes y sesión** (T0, K1)
- **Archivos:** `server/config/settings/{base,prod}.py`, nuevo `server/tests/django/test_sesion.py`, `server/tests/django/test_seguridad_config.py`.
- **Cambio:**
  - `SESSION_COOKIE_AGE` desde `JEJ_SESION_SEGUNDOS`, 43200 por defecto, con la fuente D-E7 citada.
  - `SESSION_EXPIRE_AT_BROWSER_CLOSE = True` y `LOGIN_URL = "portal:ingresar"`.
  - `JEJ_ENTORNO`: `PRUEBA` por defecto; obligatoria en producción (`PRUEBA` o `PRODUCCION`).
  - `ADMIN_DJANGO` desde `JEJ_ADMIN_DJANGO`, apagado por defecto.
- **Criterio:** la sesión vence a las 12 h del ingreso y la cookie no lleva `Max-Age`.
- **Negativos:** abrir páginas no extiende el vencimiento; producción sin `JEJ_ENTORNO` falla.
- **Comando:** `pixi run python -m pytest server/tests/django/test_sesion.py server/tests/django/test_seguridad_config.py -q`

**T2 · Rutas y acceso común** (T1)
- **Archivos nuevos:** `server/portal/{__init__,apps,urls,urls_proyecto,acceso,vistas}.py`, `server/core/templates/core/{404,403}.html`, `server/tests/django/{test_rutas_protegidas,test_sin_rutas_literales,urls_acceso}.py`.
- **Modificados:** `server/config/{urls.py,settings/base.py}`, `server/topografia/{urls,vistas}.py`, `server/tests/django/{test_vista_levantamiento,test_registro_api}.py`, `web-viewer/e2e-gestion/levantamiento.spec.ts`.
- **Cambio:**
  - `portal.acceso` ofrece `con_sesion`, `proyecto_visible` y `vista_proyecto(accion)`. **La sesión se revisa antes de buscar el proyecto.**
  - Anónimo: 302 con `next`; con `HX-Request`, 401 y `HX-Redirect`. No miembro o inexistente: 404. Mandante sin acción: 404. Interno sin acción: 403.
  - `vista_proyecto` dibuja el 403 y el 404 propios también con `DEBUG`. `handler404` cubre las demás rutas.
  - Convertidor `codigo` con la expresión de `Project.codigo`. La URL del levantamiento no cambia.
  - `admin/` se publica solo con `DEBUG` o `ADMIN_DJANGO`.
  - Toda página con sesión lleva `Cache-Control: no-store`.
- **Criterio:** matriz de 8 roles, no miembro y anónimo sobre todas las rutas de producto.
- **Negativos:**
  - Anónimo recibe la misma respuesta con proyecto real o inexistente, salvo el `next`.
  - El 404 de no miembro y el de inexistente son iguales, sin contar el token CSRF.
  - Una vista de prueba sin protección hace fallar la matriz.
  - 403 y 404 no contienen nombre ni código del proyecto.
  - Código en minúsculas o de 33 caracteres: 404.
- **Rutas literales:** la prueba excluye `api.py`, `urls.py`, comentarios y docstrings. El «grep = 0» de la ficha V2 no puede cumplirse por las rutas de la API.
- **Comando:** `pixi run python -m pytest server/tests/django -q -k "rutas or vista_levantamiento or registro_api"`

**T3 · Ingreso y salida, servidor** (T2)
- **Archivos:** `server/portal/{formularios,vistas,urls}.py`, `server/accounts/bloqueo.py` (solo agrega `minutos_restantes`), `server/portal/templates/portal/ingreso.html` básico, nuevo `server/tests/django/test_ingreso.py`.
- **Cambio:**
  - `/` y `/ingresar/` usan la misma plantilla. Con sesión, llevan a Inicio o a un `next` válido.
  - Usa `authenticate()` y vuelve a consultar el bloqueo tras el fallo. No duplica la lógica de bloqueo.
  - `next` válido: mismo host, comienza con `/` y no es `/`, `/ingresar/` ni `/salir/`.
  - Vista con `sensitive_post_parameters` y `never_cache`; `CSRF_FAILURE_VIEW` propia.
- **Criterio:** textos y códigos de §4; la clave de sesión cambia al ingresar.
- **Negativos:**
  - Clave mala, inexistente y desactivada: mismo código y cuerpo, sin token ni nombre tecleado.
  - Cinco fallos y luego la clave correcta: bloqueo; igual con un nombre inexistente.
  - `https://evil.example`, `//evil.example` y `/\evil.example` llevan a Inicio.
  - GET `/salir/` da 405 y no cierra la sesión; POST sin CSRF da 403.
  - Un nombre con carácter nulo o de 151 caracteres no da error 500.
  - La respuesta nunca contiene la clave.
- **Comando:** `pixi run python -m pytest server/tests/django/test_ingreso.py -q`

**T4 · Ingreso, apariencia y escena** (T3, K2; es B1 de D2)
- **Archivos nuevos:** `scripts/gen_escena_ingreso.py`, `server/core/templates/core/_escena_ingreso.html`, `server/portal/templates/portal/base_publica.html`, `server/tests/ui/test_escena_ingreso.py`.
- **Modificados:** `ingreso.html`, `server/core/static/ui/gestion.{css,js}`, `server/core/templates/core/_cabecera.html` («Cerrar sesión» como POST y «Entorno de prueba»).
- **Cambio:** portar `escena()` de la maqueta D2.
  - Sin `style=`: los retardos `--d` pasan a clases.
  - Tokens: `--lc` → `--border-strong`, `--bp` → `--border-panel`, `--ac` → `--primary`, `--s1` → `--surface`, `--tx` → `--text`.
- **Criterio:** dos ejecuciones dan el mismo SHA-256; ≤ 25 kB, ≤ 60 nodos y 0 hex; `aria-hidden` y rótulo «Dibujo decorativo» visible.
- **Negativos:** editar el SVG a mano falla; con `PRODUCCION` no aparece «Entorno de prueba».
- **Comando:** `pixi run python -m pytest server/tests/ui -q`

**T5 · Inicio, tablas** (T2)
- **Archivos nuevos:** `server/portal/consultas.py`, `server/portal/templates/portal/inicio.html`, `server/tests/django/test_inicio.py`.
- **Modificados:** `server/core/modulos.py`, `server/portal/{urls,vistas}.py`, `docs/ux/GLOSARIO_UI.md`.
- **Cambio:**
  - Levantamientos no archivados de proyectos cuyo rol tiene `topo.ver`, por `-creado_en, -pk`.
  - El marco vigente se obtiene en una sola consulta para todas las filas.
  - Control: `resumen_comprobacion` solo con vínculo; en el caso A, número de puntos; sin puntos, «sin dato».
- **Criterio:** igual número de consultas con 1 y 10 proyectos, y con 1 y 6 levantamientos.
- **Negativos:**
  - Un levantamiento ajeno o archivado no aparece; quitar la membresía lo retira.
  - El Mandante no recibe nombre, código ni conteo de levantamientos.
  - Un caso A con puntos no da error 500.
  - El EPSG de la cabecera del archivo no aparece.
- **Comando:** `pixi run python -m pytest server/tests/django/test_inicio.py -q`

**T6 · Cadena y plano** (T5; es B2 y B3 de D2)
- **Archivos nuevos:** `server/topografia/plano_svg.py`, `server/topografia/templates/topografia/{_cadena,_plano_control}.html`, `server/tests/django/{test_cadena,test_plano_svg}.py`.
- **Modificados:** `server/topografia/presentacion.py`, `inicio.html`, `gestion.css`.
- **Criterio:**
  - Los de B2 y B3: seis estados, sin marco y sin derivados; símbolos a ≥ 24 px del borde.
  - La línea de marco usa el marco destino y el estado del levantamiento.
- **Negativos:**
  - Control en tolerancia con `VINCULADO` nunca dice «validada» ni dibuja línea continua tras Georreferencia.
  - Un punto o puntos coincidentes no dividen por cero.
  - Intercambiar E y N falla.
  - El caso A dice «Este control no incluye coordenadas» y no lleva línea de marco.
- **Comando:** `pixi run python -m pytest server/tests/django/test_cadena.py server/tests/django/test_plano_svg.py -q`

**T7 · Resumen mínimo del proyecto** (T5, **solo con K4 = A**)
- **Archivos:** nuevos `server/portal/templates/portal/resumen.html` y `server/tests/django/test_resumen.py`; `server/portal/{urls_proyecto,vistas}.py`, `server/core/modulos.py`, `inicio.html`.
- **Contenido:** nombre, código, estado, rol, secciones con ruta y levantamientos recientes del proyecto. Sin indicadores.
- **Criterio:** los enlaces por rol coinciden con una tabla escrita a mano.
- **Negativos:** el Mandante ve «Modo lectura · Mandante», «Aún no hay contenido compartido con usted en este proyecto.» y ningún enlace interno; no aparecen «próximamente» ni «en construcción».
- **Comando:** `pixi run python -m pytest server/tests/django/test_resumen.py -q`

**T8 · Datos de prueba, E2E y capturas** (T4 a T7; incluye B4)
- **Archivos nuevos:** `server/portal/management/{__init__.py,commands/__init__.py,commands/sembrar_acceso_fx.py}`, `server/tests/django/test_sembrar_acceso_fx.py`, `web-viewer/e2e-gestion/ingreso-inicio.spec.ts`.
- **Modificados:** `scripts/dev_fx.py`, `web-viewer/playwright.gestion.config.ts`.
- **Cambio:**
  - Usuarios nuevos para los roles que faltan, sin proyectos y con dos proyectos. No se tocan los `fx-*` actuales.
  - La clave de ingreso se genera al azar en cada corrida y se pasa por `JEJ_FX_CLAVE`. El comando se niega sin `E2E_LOGIN`.
- **Criterio:**
  - Recorrido real: ingreso con teclado, Inicio, levantamiento, salida. «Atrás» no muestra Inicio.
  - Sin JavaScript también se ingresa.
  - Sin desborde a 360, 640, 1024 y 1280 px; axe sin violaciones en ambos temas; 0 solicitudes externas.
  - Ninguna animación a los 2500 ms, ≤ 15 por pantalla y CLS 0; con movimiento reducido, 0.
- **Negativos:** una animación `infinite` falla; un nodo de 2000 px falla; sin `E2E_LOGIN` no se asigna clave.
- **Capturas:** ingreso normal, con error y bloqueado; Inicio de topógrafo, Mandante y sin proyectos; 403, 404 y Resumen. Ambos temas, a 360×800 y 1280×800. El 403 se captura con una respuesta de prueba, porque no hay ruta real que lo produzca.
- **Comando:** `pixi run e2e-gestion`

### 6. Coordenadas, unidades, precisión y contratos
- **Sin efecto en datos almacenados.** El plano solo convierte a píxeles; E y N se muestran en metros y los residuos en milímetros, con el formato existente.
- **Cobertura:** `test_plano_svg.py` con `vinculo_fx.json`, `test_formato.py`, y `geo.test.ts` y `picking.spec.ts` sin cambios.
- **Contratos:** ninguno. Debe quedar vacío: `git diff --stat origin/main -- contracts server/jej_kernel web-viewer/src/geo-core server/accounts/roles.py`
- **Migraciones:** ninguna. `pixi run python server/manage.py makemigrations --check --dry-run`

### 7. Pruebas existentes que cambian

| Prueba | Cambio |
|---|---|
| `test_vista_levantamiento.py:57` y `:65` | Mandante 403 → 404; anónimo 403 → 302 |
| `levantamiento.spec.ts:222` | Lo mismo |
| `test_registro_api.py:152` | Activa `admin/` de forma explícita y comprueba además que apagado da 404 |
| `test_seguridad_config.py` | Agrega `JEJ_ENTORNO` |

Cualquier otra falla se informa; no se ajusta el valor esperado.

### 8. Riesgos: detenerse y volver a Opus si
- El 404 difiere entre no miembro e inexistente por algo distinto del token.
- Inicio agrega consultas por fila.
- La cadena no cabe a 1280 px con la barra desplegada.
- La escena supera su peso o provoca saltos.
- E28 cambió los nombres de ruta o el catálogo.

**Riesgos que quedan:**
- Conocer un usuario permite bloquearlo 15 minutos (ya aceptado en `bloqueo.py`).
- Un navegador que restaura pestañas puede conservar la sesión hasta las 12 h.
- No se miden diferencias de tiempo de respuesta.
- Las cuentas se crean por consola hasta el corte 5.

### 9. Verificación y cierre
- **Verificación:** `/verificar-cambios`, `pixi run e2e`, `pixi run e2e-gestion` y `reviewer`; después, revisión de capturas por Opus y correcciones por Sonnet.
- **Cierre:** `docs/INFORME_ENCARGO31.md` y `knowledge/ESTADO.md`.
- **Reversión:** un commit por tarea, sin migraciones.
- **No afirmar:** cumplimiento WCAG, «seguro», «sin enumeración» más allá de las pruebas ni «sin regresiones».

### 10. Qué entrega a E30
- `vista_proyecto(accion)`, `proyecto_visible`, `urls_proyecto.py`, el catálogo de secciones y la matriz de rutas, que E30 amplía.
- Usuarios de prueba para los ocho roles.
- **No entrega:** htmx, incidencias de prueba ni el 404 de las API (paso 5 del orden).

---

## Para decidir mañana

1. **K1 a K5.** Recomiendo A en todas.
2. **Fusión de E27**, cuando `e2e-visor` esté verde o la falla tenga causa demostrada.
3. **Precisión del ADR 0040:** `/ingresar/` acepta GET y POST; `/salir/`, solo POST.

**Archivos clave**
- `docs\ux\FICHA_E28_SISTEMA_VISUAL_D.md`
- `docs\ux\FICHA_D2_contraste_2026-12-22.md`
- `docs\ux\FICHA_D2_barra_2026-12-22.md`
- `docs\ux\FICHA_ENTRADA_NAVEGACION_V2.md`
- `docs\adr\0040-entrada-y-navegacion.md`
- `docs\INFORME_ENCARGO27.md`
- `server\topografia\vistas.py`
- `docs\ux\ERRATAS_FICHAS_PILOTO_LAN_2026-12-14.md`
- `docs\ux\maqueta_D2_2026-12-22.html`
- `docs\ux\FICHA_E30_seguimiento_2026-12-22.md`

## Enmiendas del 2026-12-23 (revisión de Opus)
Aprobación del usuario comunicada al ejecutor por la sesión coordinadora.
- **§7 ampliada:** `test_navegacion_d.py` (Mandante 404, anónimo 302), `test_barra_lateral.py` (404 del Mandante y catálogo con la URLconf real), `test_rutas_protegidas.py` (el 403 sin barra ni migas), `sistema-d.spec.ts` T6 (404 del Mandante) y `barra-lateral.spec.ts` S3 (reescrita a 1024 px).
- **§4, texto de CSRF:** «Vuelva a abrir la página» en lugar de «Vuelva a cargar la página», más el enlace «Ir a Ingresar».
- **Otros:** «Ir a Inicio» en el 403; «1 minuto» en singular; hasta 40rem «Entorno de prueba» va en el menú de usuario.
