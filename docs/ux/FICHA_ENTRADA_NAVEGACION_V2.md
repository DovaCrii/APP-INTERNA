Ficha de Opus 5.5 del 2026-12-14 (v2 de la ficha aprobada el 2026-12-10, con Δ1–Δ11), guardada textualmente.
Decisiones aprobadas por el usuario el 2026-12-14: D-RUTA (a) prefijo /proyectos/<codigo>/ con rutas con nombre, D-N1 404 para el Mandante (enmienda G7 de G-V1), D-N2 ocultar lo que no existe, D-N3 portada Django con escena v2 incrustada, D-N4 Topografía visible tras su lista, D-N5 trato de usted, ADR 0040.
Se construye tras las fusiones de mvp-base y Topografía.

# Ficha: Encargo «Entrada y navegación» v2 (catálogo de módulos, barra superior y menú por proyecto)
Opus 5.5 · 2026-12-14 · rama propuesta `encargo-<n>-navegacion`, creada desde `main` después de las fusiones (§4). Sonnet confirma `<n>`.

## 0. Recuperación del original
- [H] **Recuperé el texto original completo.** Lo escribió el planner `ab83685e9d489498e` el 2026-12-10: «Ficha: Encargo «Entrada y navegación» (página de inicio, login y Centro de módulos)», con T0–T16 y D-E1…D-E11.
  - Agente: `C:\Users\cmunoz\.claude\projects\D--I-D-APP-INTERNA\13440440-9abc-47d0-bbed-3d36892a038e\subagents\agent-ab83685e9d489498e.jsonl`, línea 227 (último mensaje del agente).
  - En la sesión principal está en la línea 6848 de `…\13440440-9abc-47d0-bbed-3d36892a038e.jsonl`.
  - Hay una copia en trozos legibles en `C:\Users\cmunoz\.claude\projects\D--I-D-APP-INTERNA\13440440-9abc-47d0-bbed-3d36892a038e\tool-results\toolu_013Ki1NgMat6sQeyFepQABJu.txt`, líneas 2363–2436. Sonnet puede copiar desde ahí el texto íntegro.
- [H] **El usuario lo aprobó** con «Aprobar todo (Recomendado)»: D-E1…D-E11 quedaron según lo recomendado (resumen de la sesión principal, línea 7054). En esa ficha el ADR llevaba el número 0033, que ahora pasa a 0040.
- **Criterio de esta versión:** se toma el original como base. Solo cambia lo que contradicen fichas y decisiones aprobadas **después** del 2026-12-10. Cada cambio está en la tabla Δ.

| Δ | Original (2026-12-10) | Esta versión | Por qué |
|---|---|---|---|
| Δ1 | ADR 0033 | **ADR 0040** | El 0033 ya lo usa el rescate de Aero*. El 0040 está reservado en D-ADR (`APP-INTERNA-topo-ui\docs\ux\HOJA_DE_RUTA_2026-12-14.md:130`) |
| Δ2 | Tokens nuevos `--w-menu` y `--w-riel` | `--w-menu-proy: 15rem` y `--w-menu-riel: 3rem`. La barra usa el token existente `--h-titulo` (2 rem; 3 rem en táctil). **No** se crea `--h-barra-sup` | [H] `--w-riel` ya existe con 1,75 rem en el visor (`APP-INTERNA-v3\web-viewer\src\ui\tokens.css:167`). Los nombres nuevos son los de UI-Topo A.6. La altura de 3 rem de UI-Topo era provisional (D-U7) |
| Δ3 | Grupos del menú en MAYÚSCULAS | Grupos en minúscula de oración | G-V1, autocrítica 5 (`FICHA_GESTION_VISUAL.md:69`) |
| Δ4 | «En construcción» y «Sin permiso» visibles en el Centro y en la portada | **Ocultos** en el menú, el Centro, la portada y `/inicio/` (D-N2) | ADR 0027 §7 (`0027-…md:23`) y la restricción que dio el usuario |
| Δ5 | Módulo «Levantamientos», `/levantamientos/` | Módulo «Topografía», `/proyectos/<codigo>/topografia/` | [H] El piloto ya está implementado en esa ruta (`APP-INTERNA-gestion\server\config\urls.py:19`). UI-Topo A.0 usa el mismo nombre |
| Δ6 | Acciones `topografia.ver`, `hidraulica.ver`, etc. | Se usa la existente `topo.ver` (`roles.py:99`). Solo se agrega `visor.ver`. Las demás llegan con la pantalla de su módulo | [H] `topo.ver` ya existe. ADR 0027 §7: no se crean permisos para módulos sin pantalla |
| Δ7 | Microcopy tuteado («Ingresa tu…») | Microcopy en usted (D-N5) | [H] Lo implementado y UI-Topo usan usted (`topografia\vistas.py:23`; UI-Topo A.1) |
| Δ8 | Portada propia (login 400 + tabla) | Portada integrada con la v2: columna de 560 + escena (D-N3) | La ficha de portada v2 se aprobó después (`FICHA_MOVIMIENTO_PORTADA_V2.md:23`) |
| Δ9 | Tras un error de login, el foco va al resumen `role=alert` | `role=alert` y el foco va a «Contraseña»; botón «Ingresando…» con `aria-busy` | Portada v2, microinteracciones (`…V2.md:26`) |
| Δ10 | Viewports 1280 y 1024 | Se agregan 360 px y forced-colors | Pedido del encargo y G-V1 T7 |
| Δ11 | Ficha copiada al repo en T16 | Ficha copiada al repo en **T0** | Ya se perdió una vez |

## 1. Objetivo y fuera de alcance
**Objetivo.** Construir la entrada y la navegación de la plataforma:
- portada pública con login, integrada con la portada v2;
- `/inicio/`;
- Resumen del proyecto (Centro de módulos);
- un catálogo único de módulos que alimenta la portada, el menú, el Centro y la ayuda;
- barra superior, menú lateral por proyecto y migas;
- protección de rutas;
- el visor como escenario persistente dentro del shell (condicionado al spike);
- un prefijo canónico de URL con rutas con nombre (D-RUTA).

**Fuera de alcance:**
- Pantallas de Seguimiento, Registro, Cronograma 4D e Hidráulica (T-d13…T-d17 y sus fichas).
- La lista y las pestañas de Topografía (UI-Topo T5–T13) y el asistente G1.
- Animación de la escena (Movimiento T2–T5; aquí solo se incrusta).
- Ctrl+K, recuperación de contraseña por correo, enlaces públicos, IA (ADR 0028).
- `contracts/`, `reglas.py`, `geo-core`.

## 2. Hechos y supuestos
- [H] **Rutas HTML actuales:** solo existe `proyectos/<str:codigo>/topografia/<int:pk>/` (`gestion\server\config\urls.py:19`; `topografia\urls.py:5-9`). `admin/` siempre está publicado (`urls.py:15`). No hay login HTML; solo `_e2e/login` cuando `E2E_LOGIN` está activo (`urls.py:22-25`).
- [H] **Piloto G-V1:** sin sesión da 403 y el Mandante da 403 (G7) (`topografia\vistas.py:4-6`). El shell actual es `core/templates/base.html`, con cabecera, «Ir al contenido» y los botones de tema y densidad (`base.html:12-19`). También existen `sync-estaticos`, `dev-fx`, `e2e-gestion` y `playwright.gestion.config.ts` (`gestion\pixi.toml:71-74`).
- [H] **Roles por proyecto:**
  - alias Administrador, Coordinador BIM (COORDINADOR y DIRECCION), Proyectista (ESPECIALISTA, MODELADOR y TOPOGRAFO), Revisor y Mandante (`roles.py:40-46`);
  - `topo.ver` = AD, CO, DIR, RV y proyectistas (`:99`); `administracion.membresias` = ADMIN (`:87`);
  - el Mandante no tiene acciones (`:11-13`); una acción desconocida lanza `AccionDesconocida` (`:112-120`).
- [H] **Tokens:** `--h-titulo: 2rem` (3 rem en táctil, `tokens.css:160,277`); `--header` es oscuro en ambos temas (`:14,190`). G-V1 usa `--h-titulo` en `gestion.css:169`.
- [H] **Glosario:** «Resumen» ya existe como pestaña del levantamiento y prohíbe usar «Inicio» como su sinónimo (`gestion\docs\ux\GLOSARIO_UI.md:130`). Aquí se agrega «Resumen del proyecto» como entrada distinta.
- [H] **Del original, sin verificar hoy (NV):**
  - login API con 401 y 429 (`registro/api.py:100-112`);
  - bloqueo por nombre tecleado (`bloqueo.py:7-18`);
  - `LOGIN_MAX_FALLOS=5` y `LOGIN_BLOQUEO_SEGUNDOS=900`;
  - `?georef=validada` aceptado en cualquier modo (`v3 main.ts:18`). Sonnet lo verifica en T14.
- [S] «PR 13» = mvp-base → `main`. No encontré ese número en `knowledge/` (NV).
- [S] El orden de fusión es mvp-base → topo → topo-ui → gestion (hoja de ruta:66). F-nav necesita los archivos de `gestion`.
- NV: que el lienzo WebGL sobreviva a los intercambios de htmx (lo mide T13). La versión de htmx que se vendoriza (los spikes usaban 2.0.4).

## 3. Decisiones del usuario
**Ya aprobadas (2026-12-10) y vigentes:**
- D-E1 = B, condicionada al spike T13 (si falla, C declarada).
- D-E2, reducida según Δ6.
- D-E3: siempre `/inicio/`, o un `next` válido.
- D-E4: `is_superuser`.
- D-E5: estado + semver; queda acotada por D-N2.
- D-E6: el contacto lo entrega el usuario.
- D-E7: 12 h y cierre al cerrar el navegador.
- D-E8: diferido.
- D-E9: accesos recientes en el servidor, máximo 8.
- D-E10: h1 «Plataforma J.E.J.» + lockup LD (igual que la D1 de la v2).
- D-E11: primero v3.

**Nuevas:**

| ID | Decisión | Opciones | Recomendación | Bloquea |
|---|---|---|---|---|
| **D-RUTA** | Prefijo y rutas | (a) prefijo canónico único `/proyectos/<codigo>/`, rutas con nombre y espacio de nombres por app (`portal:resumen`, `visor:visor`, `topografia:lista`, `topografia:levantamiento`), un convertidor `codigo` (`^[A-Z0-9][A-Z0-9._-]{0,31}$`) y 0 rutas literales fuera de los `urls.py` · (b) `/p/<codigo>/` | **(a)**. Es el prefijo del original y el que ya está implementado. `/p/` nunca existió en el código, así que no se crean alias ni redirecciones. Las rutas `/p/<proy>/…` de UI-Topo A.0 se leen como `/proyectos/<codigo>/…`. **Migración del piloto:** la URL no cambia; el include se mueve a la URLconf del proyecto; las plantillas pasan a `{% url %}`; sin sesión pasa de 403 a 302 hacia `/ingresar/?next=` | T5b y todo lo que viene después |
| D-N1 | Mandante en una sección no permitida | 404 · 403 (G7 de G-V1, implementado) | **404**, como el original §4.1, ADR 0030 y UI-Topo A.5. Enmienda G7 | T5 y T5b |
| D-N2 | Funciones sin pantalla | (a) ocultas en todas partes: «Mis pendientes», la campana y la búsqueda por ID se difieren hasta que exista su pantalla, y las URL reservadas solo figuran en `docs/ux/MAPA_SITIO.md` · (b) como el original: texto «En construcción» sin enlace | **(a)** (ADR 0027 §7) | T1, T4, T7–T10 |
| D-N3 | Portada y v2 | (a) la plantilla Django es dueña de la página y del formulario (funciona sin JS) y la escena v2 se incrusta como recurso estático de Movimiento T6 (enmienda D5 de la v2) · (b) la página Vite de la v2 hace POST a `/ingresar/` · (c) la portada del original, sin escena | **(a)**: un solo documento y CSRF nativo. Sin Movimiento T6, la portada funciona sin escena | T4 |
| D-N4 | Topografía en el menú antes de la lista (UI-Topo T5) | (a) oculta hasta T5; el piloto solo se abre por enlace directo · (b) adelantar aquí una lista mínima | **(a)**: así no se duplica UI-Topo T5. El catálogo la activa solo, porque su ruta pasa a resolverse | T8 |
| D-N5 | Tratamiento | usted · tú | **usted** | Textos de T4 y T6–T11 |

Sin D-RUTA, D-N1 y D-N2 no se puede empezar T1 ni las tareas siguientes. C-15, PARTIR_TRAMO y S1b no afectan esta ficha.

## 4. Tareas (Sonnet 5.5, un commit por tarea)
**Bases:**
- [F-v3] = PR 12 en `main`.
- [F-mvp] = PR de mvp-base, «PR 13» [S].
- [F-topo] = topo → topo-ui → gestion en `main`.
- [Mov-T1/T6] = tareas T1 y T6 de Movimiento (tokens y página de portada).
- [UT-T5] = tarea T5 de UI-Topo.

**Comando base:** `pixi run lint; pixi run test`. Pruebas puntuales: `pixi run python -m pytest <archivo> -q`. E2E: `pixi run e2e-gestion`.

| T | Archivos | Depende | Criterio medible (con controles negativos) | Comando |
|---|---|---|---|---|
| T0 | `docs/ux/FICHA_ENTRADA_NAVEGACION.md` (original íntegro desde el `.txt` de §0 + esta ficha como «v2»), `docs/adr/0040-entrada-y-navegacion.md` (PROPUESTO) | aprobación | El ADR lista cada URL de §5.1, D-RUTA, los códigos de respuesta, D-E1, D-N2 y la enmienda de ESPEC v01 §3 (riel global → barra + menú), y cita ADR 0002, 0023, 0027 §7, 0030, 0035 y 0037 (reservado). El 0040 no está usado en ninguna rama | `git log --all --name-only --format= -- docs/adr \| Select-String "0040-"` (solo el archivo nuevo) |
| T1 | `server/core/modulos.py` (`Modulo`, `Seccion` con `nombre_ruta`, `grupo`, `descripcion`, `fixture: bool`, `fuente`), `docs/PROCEDENCIA.md` (AeroBim), `server/tests/django/test_modulos.py` | T0, D-RUTA, D-N2 | Orden y grupos fijados contra una constante escrita a mano. Disponible ⇔ `reverse(nombre_ruta)` resuelve. **Negativos:** una sección con nombre de ruta inexistente queda Oculta y nunca da error 500; un grupo fuera del enum falla; una descripción con «próximamente», «en construcción» o «beta» falla | `pixi run python -m pytest server/tests/django/test_modulos.py -q` |
| T2 | `server/accounts/roles.py` (solo `visor.ver` = AD, CO, DIR, RV + proyectistas), `modulos_para(user, project)` → lista visible, `server/tests/django/test_modulos_roles.py` | T1, D-E2 | Matriz exhaustiva de 8 roles × módulos contra la tabla §5.3. **Negativos:** el Mandante nunca recibe Visor ni Topografía; una acción desconocida lanza `AccionDesconocida`; `makemigrations --check` queda vacío | ídem con `test_modulos_roles.py` |
| T3 | `server/core/templates/{base.html (barra), base_proyecto.html, core/_barra_superior.html, core/_menu_proyecto.html, core/_migas.html}`, `server/core/static/ui/{navegacion.js, htmx.min.js}`, tokens `--w-menu-proy` y `--w-menu-riel` en `web-viewer/src/ui/tokens.css`, `docs/VERSIONES.md` (htmx y licencias) | [F-v3], [F-topo], después de [Mov-T1] en el carril de `tokens.css` | El SHA de la copia de tokens es igual al de la fuente (`sync-estaticos`). 0 literales de color nuevos. 0 `<script>` ni `style=` en línea. 0 URL a CDN. `htmx.config.includeIndicatorStyles=false`. **Negativo:** un hex inyectado en `gestion.css` hace fallar `test_css_gestion` | `pixi run sync-estaticos; pixi run python -m pytest server/tests/ui -q; pixi run test-visor` |
| T4 | `server/portal/{apps,urls,views}.py` (`portada`, `ingresar`, `salir`), `templates/portal/{publica,_form_ingreso}.html`, settings `LOGIN_URL`, `JEJ_ENTORNO`, `JEJ_VERSION`, `JEJ_CONTACTO_SOPORTE`, `SESSION_*` y `CSRF_FAILURE_VIEW`; `server/tests/django/test_ingreso.py` | T3, D-N3, D-N5, D-E3/5/6/7 | Textos de §6 literales. **Negativos:** (a) usuario inexistente frente a contraseña mala: mismo código y mismo cuerpo, sin contar el token; (b) 5 fallos y luego la contraseña correcta → texto de bloqueo, el mismo con un nombre inexistente; (c) `next=https://evil.example` y `//evil.example` → `/inicio/`; (d) GET `/salir/` → 405; (e) POST sin CSRF → página CSRF; (f) con FX-SECRETO-01 sembrado, la portada no contiene su código, su nombre ni «Django»; (g) `is_active=False` → mensaje genérico; (h) sin JS el login funciona; (i) la portada no lista módulos ocultos | `…pytest server/tests/django/test_ingreso.py -q` |
| T5 | `server/portal/acceso.py` (`proyecto_visible` → 404, `exigir_seccion`), compuerta de `admin/` (`DEBUG` o `JEJ_ADMIN_DJANGO=1`), `server/tests/django/test_rutas_protegidas.py` parametrizado con **todas** las rutas del catálogo | T3, D-N1 | Sin sesión → 302 con `next`. Con `HX-Request` → 401 + `HX-Redirect`. **Negativos:** cualquier 200 sin sesión hace fallar; proyecto inexistente y proyecto sin membresía dan un 404 de cuerpo idéntico; Mandante en Visor o Topografía → 404; interno sin permiso → 403 con el texto de §6; `admin/` → 404 con `DEBUG=False` | ídem |
| T5b | D-RUTA: `server/config/urls.py`, `server/portal/urls_proyecto.py` (convertidor `codigo`), `topografia/urls.py` (app_name `topografia`), plantillas del piloto con `{% url %}`, `test_vista_levantamiento.py` actualizado (403 → 302 y Mandante → 404, declarados), `server/tests/django/test_sin_rutas_literales.py` | T5, D-RUTA | La URL del piloto queda idéntica antes y después (`reverse` = `/proyectos/FX-P1/topografia/<pk>/`). **Negativos:** `grep "/proyectos/"` en plantillas y `.py` fuera de `urls.py` y pruebas = 0; `/p/FX-P1/…` → 404; un código en minúsculas o de 33 caracteres → 404 | ídem + `pixi run e2e-gestion` (`levantamiento.spec` sigue verde) |
| T6 | Plantillas de T3, `navegacion.js` (combobox APG, botón de menú, plegado persistido en `localStorage["jej.menu/1"]`, hoja modal en <768), `web-viewer/e2e-gestion/navegacion.spec.ts`, siembra `sembrar_fx` con 5 roles | T2, T5b, D-E4 | Orden de tabulación: salto → barra → menú → main. Esc devuelve el foco. axe con 0 serious/critical en ambos temas a 360×800, 1024×768, 1280×800 y 1280 al 200 %. `scrollWidth ≤ innerWidth` (**negativo**: un nodo de 2000 px inyectado hace fallar). Foco ≥2 px, no tapado. forced-colors: el ítem activo tiene borde `Highlight` y la palabra visible. Con reduced-motion, `getAnimations().length==0` y transiciones de 0 s. **Negativo de rol:** al Mandante el menú no le da ningún `href` fuera de {Inicio, Resumen, Ayuda} | `pixi run e2e-gestion` |
| T7 | `templates/portal/inicio.html`, modelo `portal.AccesoReciente` + migración (registra solo GET 200 a rutas del catálogo), `test_inicio.py` | T5b, T6, D-E9, D-N2 | Mis proyectos, Accesos recientes y Avisos. `assertNumQueries` igual con 1 y con 10 proyectos. **Negativos:** al quitar la membresía, el acceso reciente desaparece; con D-N2 = a, 0 ocurrencias de «pendientes» y de `bandeja` | ídem |
| T8 | `templates/portal/proyecto_resumen.html`, `test_resumen.py` | T7, D-N4 | El conjunto de `href` por rol es igual a §5.3. **Negativos:** una sección visible cuya URL no da 200 a un rol permitido hace fallar; el Mandante ve la banda «Modo lectura · Mandante» y 0 tarjetas internas; 0 textos «Sin permiso» y 0 «En construcción» | ídem |
| T9 | Campana y `/notificaciones/` | **diferida** si D-N2 = a (pasa a T-d13) | — | — |
| T10 | `/buscar/?q=`, «Ir a…» sobre proyectos propios y secciones visibles | T5b | **Negativo:** un proyecto ajeno buscado da la misma respuesta que uno inexistente | ídem |
| T11 | `/ayuda/{glosario,atajos,acerca}/`; `GLOSARIO_UI.md` (términos de §6) | T3 | `glosario.test.ts` y `test_glosario_*` verdes. 0 términos de la columna «No usar» | `pixi run test` |
| T12 | `portal.AvisoServicio` (≤280 caracteres, info o aviso, vigencia), `/administracion/avisos/`, banda de entorno | T4, D-E4 | **Negativos:** un aviso vencido no aparece; un no-superusuario recibe 403 | ídem |
| T13 | `spikes/s5_escenario_persistente/` (desechable) | D-E1, [F-v3] | 20 idas y vueltas: mismo canvas y mismo contexto, 0 `webglcontextlost`, heap y p95 medidos. Si no cumple §5.6, se aplica C y se declara | informe con cifras |
| T14 | `web-viewer/src/main.ts` (`montarVisor`, `pausar` y `reanudar`; no toca `geo-core`), CSS de `shell/layout.ts`, `templates/portal/visor.html` | T13 aprobado, T6 | Conteo E2E igual a la línea base, con las IDs movidas declaradas. Lienzo de 692×644 a 1280×800 compacta. Picking ±1 mm. `#estado-georef` intacto. **Negativo:** fuera de pruebas, `?georef=validada` muestra «Georreferencia NO validada» | `pixi run build-visor; pixi run e2e-visor` |
| T15 | `e2e-gestion/capturas.spec.ts` (@capturas, no se commitea) | T4–T12 | 2 temas × {360×800, 1024×768, 1280×800, 1280 al 200 %} × {portada, error, bloqueo, inicio, inicio vacío, resumen CO, resumen MA, 403, 404, hoja del menú a 360} | `pixi run e2e-gestion -- --grep @capturas` |
| T16 | `docs/ux/MAPA_SITIO.md` (URLs, incluidas las reservadas), `docs/INFORME_ENCARGO<n>.md`, `knowledge/ESTADO.md` | todas | Informe con el formato de los anteriores; registra Δ1–Δ11 y las desviaciones | `/verificar-cambios` |

**Qué puede avanzar ya:** T0, T1 y T2, más T13 si [F-v3] está. T3–T12 esperan [F-mvp] y [F-topo]. T14 espera T13. La escena de T4 espera [Mov-T6]; sin ella, T4 se entrega sin escena. Topografía pasa a visible cuando llegue [UT-T5]. Ninguna tarea toca `server/topografia/vistas.py`, salvo T5b y solo en lo de acceso.

## 5. Diseño
### 5.1 Mapa de navegación
```
/  (portada + login; con sesión → /inicio/)      /ingresar/ (POST)   /salir/ (POST)
└─ /inicio/  Mis proyectos · Accesos recientes · Avisos        [barra global; sin menú]
   └─ /proyectos/<CÓDIGO>/                 portal:resumen  «Resumen» (Centro de módulos)
       ├─ visor/?linea&v&vista&pieza&pestana   visor:visor     Visor 3D  [FIXTURE]
       ├─ topografia/                          topografia:lista         (visible tras UT-T5)
       │   └─ <pk>/?pestana=…                  topografia:levantamiento (piloto G-V1)
       │       └─ georreferencia/declarar/?paso=1|2|3   (UI-Topo A.3)
       └─ seguimiento/ · documentos/ · cronograma/ · hidraulica/ · miembros/
              → reservadas en MAPA_SITIO.md; sin ruta registrada (D-N2)
/ayuda/{glosario,atajos,acerca}/   /administracion/avisos/ (is_superuser)   /buscar/?q=
Migas: Inicio › <CÓDIGO> › <Módulo> › <Sección>   (nav «Migas de pan», aria-current="page")
```

### 5.2 Medidas (tokens; 0 hex nuevos)
| Elemento | Medida |
|---|---|
| Barra superior | `--h-titulo` (2 rem; 3 rem con `pointer:coarse`), fondo `--header` |
| Menú lateral | `--w-menu-proy` 15 rem |
| Menú plegado (riel) | `--w-menu-riel` 3 rem; plegado por defecto en <1280 |
| Menú a <768 | hoja modal de `min(20rem, 85vw)` |
| Ítem del menú | `--h-fila` (24 px compacta, 32 cómoda, 44 táctil) |

Estados con ícono Tabler + palabra. Tarjetas planas: borde de 1 px `--border`, sin sombra, hover de 120 ms (v2).

### 5.3 Visibilidad al cerrar el encargo
| Ítem | AD | CO/DIR | PR (ESP/MOD/TOPO) | RV | MA |
|---|---|---|---|---|---|
| Resumen | sí | sí | sí | sí | sí (banda de solo lectura, vacío) |
| Visor 3D (FIXTURE), `visor.ver` | sí | sí | sí | sí | no → 404 |
| Topografía, `topo.ver` (tras UT-T5) | sí | sí | sí | sí | no → 404 hasta ADR 0037 |
| Ayuda (barra) | sí | sí | sí | sí | sí |
| Administración (barra) | solo `is_superuser` | | | | |

### 5.4 Wireframes
**Barra superior y Centro de módulos, 1280×800:**
```
┌[LD] Levantamiento Digital · LAB │ Proyecto [FX-P1 · Patio norte ▾] │ [Ir a…      ] │ (?) Ayuda │ [CM ▾]┐ 2rem
├──────────────┬─────────────────────────────────────────────────────────────────────────────────┤
│[«] Plegar    │ Inicio › FX-P1 › Resumen                                                        │
│ Proyecto     │ FX-P1 · Patio norte   (matraz) FIXTURE   Estado: Activo   Su rol: Coordinador BIM│
│ ▌Resumen     │ ─────────────────────────────────────────────────────────────────────────────── │
│ Modelo       │ Módulos del proyecto (2)                                                        │
│  Visor 3D    │ ┌ (cubo) Visor 3D ──────── (matraz) FIXTURE ┐┌ (mapa) Topografía ── Disponible ┐│
│ Terreno      │ │ Modelo del trazado en 3D: vistas, corte,  ││ Levantamientos y georreferencia  ││
│  Topografía  │ │ medición, boceto y comparación.           ││ declarada por levantamiento.     ││
│              │ │ Vista · Corte · Medir · Boceto · Comparar ││ Levantamientos                   ││
│ 15rem        │ └───────────────────────────────────────────┘└──────────────────────────────────┘│
└──────────────┴─ 3 col ≥1280 · 2 col 1024 · 1 col <768 ────────────────────────────────────────┘
```
**1024×768:** menú en riel de 3 rem (ícono + nombre accesible + tooltip con `--tooltip-*`, sin `title`); el texto de la marca se oculta.

**360×800:**
```
┌[LD][≡][FX-P1 ▾]        [⌕][?][CM]┐   ≡ = «Secciones del proyecto» → <dialog> hoja izq.
│ ‹ FX-P1 · Resumen                 │   migas compactas: enlace al nivel superior
│ h1 FX-P1 · Patio norte            │
│ ┌ Visor 3D ……………… FIXTURE ┐       │   tarjetas en 1 columna; sin scroll horizontal
```
**Portada 1280×800 (D-N3 = a):**
```
[banda 1.75rem si JEJ_ENTORNO≠PRODUCCION] (matraz) FIXTURE · Entorno de desarrollo: solo datos sintéticos.
┌ columna 35rem (primera en el DOM) ───┬ escena v2 (aria-hidden; estática <1280; oculta <1024) ┐
│ [lockup LD]                          │  «la lámina que se construye» · 4800 ms, una vez/sesión│
│ h1 Plataforma J.E.J.  + párrafo ≤72ch│  SISTEMA LOCAL SINTÉTICO (FIXTURE)                     │
│ h2 Ingresar                          │                                                        │
│ Usuario    [______________]          │                                                        │
│ Contraseña [__________][Mostrar]     │                                                        │
│ [ Ingresar ]   ayuda de bloqueo/cuentas                                                       │
├──────────────────────────────────────┴────────────────────────────────────────────────────────┤
│ h2 Módulos (Módulo · Qué encuentra · Estado; solo Disponibles) │ h2 Uso interno │ h2 Avisos  │
[footer] Versión {JEJ_VERSION} · Soporte: {JEJ_CONTACTO_SOPORTE} · sello LD
```
**`/inicio/`:** sin menú lateral. Columnas 2/3 «Mis proyectos» (Código en mono · Nombre · Estado · Su rol · Módulos con enlaces) y 1/3 «Accesos recientes» + «Avisos de servicio» + «General». A <1024, una sola columna.

### 5.5 Teclado y ARIA
- Enlace «Ir al contenido» primero. Landmarks `header`, `nav` «Navegación del proyecto», `nav` «Migas de pan», `main` y `footer`. Un h1 por página.
- `scroll-padding-top` = `--h-titulo`.
- Combobox, botón de menú y hoja `<dialog>` según APG: Esc cierra y el foco vuelve al disparador. Sin atajos de una tecla.
- `aria-current="page"` en el ítem activo. Plegar: `aria-expanded`.
- Objetivos ≥24×24.
- `autocomplete` `username` y `current-password`; se puede pegar; sin CAPTCHA.

### 5.6 Rendimiento [E]
- Login sin JS. `navegacion.js` ≤15 kB gzip.
- `/inicio/` p95 ≤300 ms local con 20 proyectos FIXTURE.
- Alternar visor y gestión p95 ≤300 ms, con 0 rAF con el visor oculto.

## 6. Microcopy es-CL (usted, D-N5) y glosario
**Login:**
- Etiquetas: «Usuario» · «Contraseña» · «Ingresar» / «Ingresando…» · «Mostrar» / «Ocultar» (nombre accesible «Mostrar contraseña»).
- Campos vacíos: «Ingrese su usuario.» · «Ingrese su contraseña.»
- Credenciales: «Usuario o contraseña incorrectos.»
- Bloqueo: «Demasiados intentos fallidos con este usuario. Espere {n} minutos o pida ayuda al administrador.»
- Ayuda fija: «Tras {LOGIN_MAX_FALLOS} intentos fallidos con un mismo usuario, el ingreso se bloquea durante {min} minutos.» · «Las cuentas las crea y restablece un administrador; no hay registro abierto.»
- CSRF: «El formulario venció o se abrió en otra pestaña. Vuelva a cargar la página e inténtelo de nuevo.»
- Con `next`: «Ingrese para continuar.» · Al salir: «Sesión cerrada.» · «Bloq Mayús está activado.»
- Error del servidor: «Error del servidor. Vuelva a intentarlo; si se repite, avise al administrador indicando la hora ({hh:mm}).»

**Shell:**
- «Proyecto» · «Ir a…» · «Ayuda» · «Cambiar contraseña» · «Preferencias» · «Cerrar sesión».
- «Plegar menú» / «Desplegar menú» · «Secciones del proyecto» · «Módulos del proyecto ({n})» · «Su rol: {rol}» · «Modo lectura · Mandante».

**Vacíos y errores:**
- «Su cuenta no tiene proyectos asignados. Pida acceso al coordinador del proyecto.»
- «Aún no hay accesos recientes.»
- «Aún no hay contenido compartido con usted en este proyecto.»
- «Sin resultados para «{q}».»
- 404: «Página no encontrada. La dirección no existe o no tiene acceso a ella.» [Ir a Inicio]
- 403: «Su rol en {código} ({rol}) no permite abrir esta sección. Pida acceso al coordinador del proyecto.»

**Catálogo:**
- Visor: «Modelo del trazado en 3D: vistas, corte, medición, boceto y comparación de versiones.»
- Topografía: «Levantamientos y georreferencia declarada por levantamiento.»
- FIXTURE: «Muestra datos sintéticos; aún no carga el modelo del proyecto.»

**Portada:** los textos del original §4.4 (párrafo y «Uso interno»), pasados a usted.

**Glosario (T11):** se agregan Inicio · Resumen del proyecto · Módulos del proyecto · Secciones del proyecto · Accesos recientes · Ir a… · Plegar menú · Modo lectura · Mandante. «No usar»: Dashboard, Home, Login, Logout, Próximamente, Beta.

## 7. Coordenadas y contratos
- **Coordenadas, unidades y precisión:** ninguno. No se tocan ADR 0004, `geo-core` ni `formato`. El único riesgo es T14 (contenedor del lienzo). Lo cubren el golden de picking ±1 mm de `e2e-visor`, el lienzo de 692×644 y las IDs `#estado-coord|epsg|datum|georef`.
- **Contratos:** ninguno. `git diff --stat main -- contracts server/jej_kernel/reglas.py web-viewer/src/geo-core` debe quedar vacío.
- **Aprobación humana:** `roles.py` (`visor.ver`, dentro de D-E2), ADR 0040, la enmienda de ESPEC §3, la de G7 de G-V1 (D-N1) y la de D5 de la v2 (D-N3). En `tokens.css` solo se agregan 2 tokens de tamaño.

## 8. Riesgos y controles negativos
| Riesgo | Control |
|---|---|
| Enumeración de usuarios o proyectos | T4 (a)(b)(g) y T5: cuerpos idénticos |
| Un catálogo que miente | T1/T8: visible ⇔ la ruta resuelve y da 200 |
| Ruta literal que diverge | T5b: grep = 0 |
| Choque de tokens con el visor | Δ2; test-visor y prueba de contraste verdes |
| Conflicto en `tokens.css` y `topografia/urls.py` con UI-Topo y Movimiento | Carril único: Mov-T1 → F-nav T3 → UI-Topo T3. T5b antes de UI-Topo T5 |
| DoS por bloqueo ajeno; `IntentoLogin` crece sin límite | Se documentan; fuera de alcance |
| `?georef=validada` | Negativo de T14 |
| Membresía revocada | Filtro al mostrar (T7) |

## 9. Verificación y cierre
- `/verificar-cambios` contra la línea base de `main` ya fusionado.
- `pixi run e2e`, `pixi run e2e-visor` y `pixi run e2e-gestion`.
- Revisión rutinaria con el subagente `reviewer`. Revisión de diseño de Opus sobre las capturas de T15, con sus correcciones.
- Cierre (lo hace Sonnet): `docs/INFORME_ENCARGO<n>.md` (ejecutor, verificación, criterios, hallazgos, decisiones D-E y D-N, Δ1–Δ11, límites) y `knowledge/ESTADO.md`.

## 10. Qué NO afirmar
- «Sin regresiones».
- «Cumple WCAG 2.2 AA» o uso probado con lector de pantalla.
- «Seguro» o «sin enumeración» más allá de las pruebas.
- Rendimiento en p340.
- Que el WebGL persista fuera de Chrome.
- Que «Disponible» signifique apto para producción: el visor sigue con datos FIXTURE.
- Georreferencia validada ni avance verificado.
- Paridad con ACC, BIMcollab o Trimble.
- Que este texto sea idéntico al original: es una v2 con Δ1–Δ11 declarados.

**Archivos de referencia:**
- `D:\I+D\APP-INTERNA-gestion\docs\ux\FICHA_GESTION_VISUAL.md`
- `D:\I+D\APP-INTERNA-topo-ui\docs\ux\FICHA_UI_TOPO_GEORREF_WIREFRAMES.md`
- `D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_MOVIMIENTO_PORTADA_V2.md`
- `D:\I+D\APP-INTERNA-topo-ui\docs\ux\HOJA_DE_RUTA_2026-12-14.md`
- `D:\I+D\APP-INTERNA-gestion\server\accounts\roles.py`
- `D:\I+D\APP-INTERNA-gestion\server\config\urls.py`
- `D:\I+D\APP-INTERNA-gestion\server\topografia\{urls,vistas}.py`
- `D:\I+D\APP-INTERNA-gestion\server\core\templates\base.html`
- `D:\I+D\APP-INTERNA-v3\web-viewer\src\ui\tokens.css`
- `D:\I+D\APP-INTERNA-gestion\docs\adr\0027-visor-v3-interfaz-de-ingenieria.md`
- `D:\I+D\APP-INTERNA-gestion\docs\ux\GLOSARIO_UI.md`
