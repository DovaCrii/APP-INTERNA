Ficha de Opus 5.5 del 2026-12-10 (agente planner ab83685e9d489498e), recuperada textualmente el 2026-12-14; aprobada por el usuario con «Aprobar todo (Recomendado)». Reemplazada por la v2 (FICHA_ENTRADA_NAVEGACION_V2.md).
Fuente: tool-results\toolu_013Ki1NgMat6sQeyFepQABJu.txt, líneas 2363–2436 (verificado idéntico al último mensaje del agente, línea 227 de su transcripción).

# Ficha: Encargo «Entrada y navegación» (página de inicio, login y Centro de módulos)
Opus 5.5 · 2026-12-10 · rama nueva desde `main`, después de fusionar v3 y mvp-base (el número de encargo es el siguiente libre en todas las ramas; lo confirma Sonnet).

## 1. Objetivo y fuera de alcance
**Objetivo.** Definir la arquitectura de información y las pantallas de entrada:
- Página pública con login.
- Inicio autenticado (`/inicio/`) y Resumen del proyecto, que funciona como Centro de módulos.
- Mapa del sitio con URLs estables.
- Navegación global: barra superior y menú lateral por proyecto.
- Catálogo único de módulos con su estado.
- Cómo se enlaza el visor con las vistas Django+htmx.

Este encargo absorbe T-d12 del Bloque B («base de gestión»).

**Fuera de alcance:**
- Pantallas internas de Tablero, Bandeja y Avance (T-d13…T-d17).
- Asistente G1 de ingreso (T11 de G1, que pide su propio wireframe).
- UI de hidráulica.
- Reproducción 4D.
- Ctrl+K.
- Recuperar la contraseña por correo.
- Enlaces públicos y funciones de IA (excluidos por ADR 0028).
- Cualquier cambio en `contracts/`, `reglas.py` o `geo-core`.

## 2. Hechos y supuestos
- [H] Login API: `/api/auth/login` exige JSON y CSRF y responde 401 «Credenciales inválidas.» exista o no la cuenta, y 429 «Cuenta bloqueada temporalmente por intentos fallidos.» (`APP-INTERNA-mvp/server/registro/api.py:100-112`).
- [H] Bloqueo: el intento se cuenta por el nombre tecleado, así que un nombre inexistente se bloquea igual (`accounts/bloqueo.py:7-10`). `LOGIN_MAX_FALLOS=5` y `LOGIN_BLOQUEO_SEGUNDOS=900` están en settings (`config/settings/base.py:95-98`). Riesgo aceptado: alguien puede bloquear una cuenta ajena (DoS) y solo se audita la transición a bloqueado (`bloqueo.py:12-18`).
- [H] Los roles van por proyecto (`Membership.rol`). Los alias son Administrador, Coordinador BIM, Proyectista, Revisor y Mandante (`accounts/roles.py:40-46`). El Mandante no tiene ninguna acción en la matriz (`roles.py:11-13`). `registro.ver` excluye al Mandante (`roles.py:83`). Las membresías solo las ve y edita el ADMIN del proyecto (`registro/api.py:217-243`).
- [H] Seguimiento: el Mandante y el Administrador no tienen bandeja (`seguimiento/api.py:309-310`). Las notificaciones ya se filtran por membresía vigente y por lo compartido con el Mandante (`seguimiento/api.py:357-368`). El Mandante recibe 404 en las incidencias INTERNA (ficha C4D, D-4; ADR 0030).
- [H] Hoy no existen rutas HTML. Solo hay `admin/`, `health/`, `api/v1/` y `api/` (`APP-INTERNA-mvp/server/config/urls.py`). `admin/` está siempre publicado.
- [H] El visor v3 es una página Vite independiente. Lee `linea`, `v`, `vista`, `pieza` y `georef` de la URL (`APP-INTERNA-v3/web-viewer/src/main.ts:12-19`) y por defecto carga `FX-L1`: muestra datos FIXTURE, no los del proyecto.
- [H] **Hallazgo de seguridad:** `?georef=validada` se acepta en cualquier modo (`main.ts:18`). Con un enlace armado, el visor mostraría «Georreferencia validada». Va como control negativo en T14 y en G1 T10.
- [H] ADR 0002 (aceptado con PostgreSQL+pool) habla de «vistas htmx en un shell de proyecto persistente». ESPEC v01 §3 propone un riel global (Inicio, Proyectos, Mis tareas, Notificaciones, Administración), `#stage` montado una vez y oculto, paneles htmx con `hx-push-url` y un objetivo de ≤300 ms (`ESPEC_UX_UI_v01.md:57`).
- [H] Bloque B: empieza con v3 fusionado en main. T-d12 = tokens generados desde `tokens.css`, htmx vendorizado y `e2e-gestion` (`FICHA_SEGUIMIENTO_C4D.md:3,29`).
- [H] Marca: el ícono se usa bajo 120 px; versión «oscuro» sobre fondos oscuros; tipografía Space Grotesk 700; no reemplaza el logo de la empresa (`_marca/levantamiento_digital/README_USO.md:18-24`). La barra `--header` es oscura en ambos temas (`tokens.css:14`, oscuro `#0b2f57`).
- [H] Las preferencias se guardan en `localStorage` con `jej.tema`, `jej.densidad` y `jej.layout/2` (`web-viewer/src/ui/{tema,densidad}.ts`, `shell/layout.ts`).
- [H] Idea tomada de AeroBim (D2, con nota de procedencia): un solo catálogo de módulos que alimenta portada, menú y ayuda, ordenado por etapa de trabajo y con la regla «ninguna descripción promete lo que no hay» (`AeroBim/services/api/apps/accounts/modulos.py:1-27,75-78`). El `/admin/` de Django se apaga en producción salvo con una variable de entorno (`AeroBim/services/api/config/urls.py:113-137`).
- [E] Para mitigar el tiempo de respuesta con usuarios inexistentes, Django ejecuta el hasher una vez. **NV en este repo**: no se prueba por tiempos, porque la prueba sería inestable.
- [S] p340 podría quedar expuesto a internet, como AeroBim por Funnel (`AeroBim/.../urls.py:116-118`). Por eso la página pública muestra lo mínimo.
- NV: que un canvas WebGL sobreviva a los intercambios de htmx sin perder el contexto. Lo mide el spike T13.

## 3. Decisiones del usuario (opciones y recomendación)
| # | Decisión | Opciones | Recomendación | Qué bloquea |
|---|---|---|---|---|
| D-E1 | Cómo convive el visor con la gestión | A) dos documentos separados (el lienzo se recarga al volver) · B) escenario persistente: el visor se monta una vez en el shell del proyecto, la gestión entra por htmx en `#vista` y el lienzo se oculta y se pausa · C) híbrido: A, más paneles de gestión dentro de los docks del visor | **B**, condicionada al spike T13. Si el spike falla, **C**, declarado como desviación | T13, T14 |
| D-E2 | Acciones nuevas de visibilidad en `roles.py` (política de seguridad: pide aprobación) | Matriz de §4/T2 | Aprobar: `*.ver` = el mismo conjunto que `registro.ver` (AD, CO, RV, PR); el Mandante sin visor hasta que exista el estado «publicado» | T2, T7, T8 |
| D-E3 | Destino tras el login | Siempre `/inicio/` · Mandante con un solo proyecto → su Resumen | **Siempre `/inicio/`**, o `next` si es válido | T4 |
| D-E4 | Quién administra lo global (usuarios, auditoría, avisos) | `is_superuser` · grupo Django «Administradores» · ADMIN de cualquier proyecto | **`is_superuser`** (ya existe; sin migración) | T6, T12 |
| D-E5 | Qué muestra la portada sin sesión | Módulos con estado + versión semver · solo el login | **Módulos con estado + semver**, sin commit, sin versiones de dependencias y sin fecha de compilación | T4 |
| D-E6 | Contacto de soporte | Dato que entrega el usuario (no se inventa) | Mientras no llegue: «Soporte: pide ayuda al administrador de tu proyecto.» | T4 |
| D-E7 | Duración de la sesión | Por defecto de Django (2 semanas) · jornada | 12 h absolutas y cierre al cerrar el navegador (dato de UI, no de ingeniería) | T4 |
| D-E8 | «Avances por declarar» en Mis pendientes | Definirlo ahora · diferirlo | **Diferirlo**: no existe la función en el kernel. En P0 solo van los tramos de la bandeja; se define en la ficha de T-d15 | T7 |
| D-E9 | Accesos recientes | En el servidor · en `localStorage` | **En el servidor** (máx. 8, filtrados por la membresía vigente al mostrar) | T7 |
| D-E10 | Nombre visible | Marca «Levantamiento Digital · LAB» con el subtítulo «Plataforma interna J.E.J. Ingeniería» · solo «Plataforma J.E.J.» | **La primera**: h1 de la portada «Plataforma J.E.J.»; sin logo de la empresa (no está en `_marca`) | T4, T6 |
| D-E11 | Orden de fusión | v3 → main, luego mvp-base → main | Primero v3 (lo exige el Bloque B) | Todo el encargo |

Nota: «barra superior + menú lateral por proyecto» ya lo pidió el usuario. Reemplaza al riel global de ESPEC v01 §3, y la enmienda se registra en ADR 0033.

## 4. Diseño

### 4.1 Mapa del sitio (URLs estables; nombres de ruta con espacio de nombres)
**Públicas**
- `/`: portada con el login. Con sesión iniciada redirige a `/inicio/`.
- `/ingresar/`: muestra la misma plantilla y recibe el POST. Es `LOGIN_URL`.
- `/salir/`: solo POST.
- `/health/`: ya existe.

**Globales con sesión**
- `/inicio/`, `/proyectos/`, `/notificaciones/`, `/buscar/?q=`.
- `/cuenta/contrasena/`.
- `/ayuda/` con `glosario/`, `atajos/` y `acerca/`.
- `/administracion/` con `usuarios/`, `auditoria/` y `avisos/`.

**Del proyecto** (`<codigo>` cumple `^[A-Z0-9][A-Z0-9._-]{0,31}$`, `projects/models.py:17`): todo cuelga de `/proyectos/<codigo>/`.

| Módulo (grupo) | Secciones → URL | Roles que la ven | Estado al cerrar el encargo [fuente] |
|---|---|---|---|
| Resumen (Proyecto) | Centro de módulos → `/` | todos los miembros | Disponible (este encargo) |
| Visor 3D (Modelo) | `/visor/?linea=&v=&vista=&pieza=&pestana=` con `pestana` ∈ vista, modelo, corte, medir, boceto, comparar, resultados; también Capas y Vistas | AD, CO, PR, RV | Disponible · **FIXTURE** (no carga el modelo del proyecto) [main.ts:14] |
| Levantamientos (Terreno) | `/levantamientos/`, `/levantamientos/<id>/`, `/levantamientos/<id>/georreferencia/`, `/levantamientos/nuevo/` (asistente G1) | AD, CO, PR, RV | En construcción (solo existe el kernel: `jej_topo`, `georref_estado`, `vinculo`) |
| Seguimiento (Control) | `/seguimiento/tablero/`, `/bandeja/?tramo=`, `/incidencias/<INC-nnnnnn>/`, `/avance/?corte=`, `/cortes/`, `/cortes/<linea>/<fecha>/`; Mandante: `/seguimiento/compartidas/` | Tablero e incidencias: CO, PR, RV · Bandeja: CO, PR, RV · Avance y cortes: CO, PR, RV (`ver_avance`) · Compartidas: MA (y CO, PR, RV ven todo) | En construcción (API [H]; pantallas en T-d13…15) |
| Cronograma 4D (Control) | `/cronograma/`, `/cronograma/<version>/`, `/cronograma/vinculos/` | CO, PR, RV | En construcción (API [H]) |
| Registro de documentos | `/documentos/`, `/documentos/<ecodigo>/`, `/documentos/<ecodigo>/<correlativo>/` (SHA-256; la descarga va por la API) | AD, CO, PR, RV [roles.py:83] | En construcción (API [H]) |
| Hidráulica (Cálculo) | `/hidraulica/`, `/hidraulica/<caso>/` | AD, CO, PR, RV | En construcción (motor 1D solo por línea de comandos) |
| Proyecto | `/miembros/` (AD del proyecto [H]); `/parametros/` (lectura: CO, RV) | según la columna | Miembros: Disponible (lectura) · Parámetros: En construcción |
| Administración (global) | usuarios, auditoría, avisos | `is_superuser` (D-E4) | Avisos: Disponible (T12) · el resto: En construcción |
| Ayuda (global) | glosario, atajos, acerca de | todos con sesión | Disponible |

**Reglas del mapa:**
- Una sección «En construcción» **no tiene ruta registrada**: se muestra como texto sin enlace y su URL queda reservada en `docs/ux/MAPA_SITIO.md`.
- Migas de pan: `Inicio › <CÓDIGO> › <Módulo> › <Sección>`, `<nav aria-label="Migas de pan"><ol>` con `aria-current="page"` en el último elemento. Solo se enlazan migas a las que el usuario puede ir.

**Respuestas:**
- Sin sesión, petición HTML → 302 a `/ingresar/?next=<ruta>`.
- Sin sesión, petición `HX-Request` → 401 con `HX-Redirect`.
- Sin sesión, API → 401 (ya es así).
- Proyecto inexistente o sin membresía → **404, idéntico** en ambos casos.
- Rol interno sin permiso para el módulo → 403 «Sin permiso».
- Mandante en un módulo no permitido o en una incidencia INTERNA → **404**.
- `/admin/` de Django solo con `DEBUG` o `JEJ_ADMIN_DJANGO=1`.

### 4.2 Navegación global
**Barra superior**: 32 px (`--h-titulo`; cómoda y táctil según los tokens), color `--header`.
- Ícono LD en variante oscura; enlace a `/inicio/` con nombre accesible «Levantamiento Digital · LAB, Inicio». El texto de la marca se oculta por debajo de 1280 px.
- Selector de proyecto: combobox APG con filtro; primero los ACTIVO y luego el grupo «Cerrados». Al cambiar de proyecto se va a la misma sección si el rol la permite y, si no, al Resumen.
- Campo «Ir a…» (sin atajo en P0).
- Campana «n sin leer», ya diseñada en C4D: popover no modal, sin `aria-live` durante el sondeo, consulta cada 60 s solo con la pestaña visible.
- «Ayuda» siempre en el mismo lugar (WCAG 3.2.6).
- Menú de usuario: Cambiar contraseña · Preferencias (`#tema`, `#densidad`; las IDs se conservan y el movimiento se declara en los E2E) · Cerrar sesión, que es un POST.

**Menú lateral del proyecto**: 240 px (rango 200–320), o riel de 48 px plegado (`localStorage["jej.menu/1"]`).
- Grupos por etapa de trabajo, encabezados 12/600 en MAYÚSCULAS: PROYECTO · MODELO · TERRENO · CONTROL · DOCUMENTOS · CÁLCULO.
- Los módulos con secciones se despliegan con botones `aria-expanded`.
- A 1024 px va plegado por defecto. En la ruta del visor se oculta y se abre como hoja con el botón «Secciones del proyecto» de la barra, para que el lienzo no cambie de tamaño.

### 4.3 Wireframes (claro u oscuro con los mismos tokens; `[data-tema]`)
**Portada, 1280×800**
```
[banner 40] ícono LD · «Levantamiento Digital · LAB» | «Plataforma interna J.E.J. Ingeniería»      [Tema: automático]
[banda 28, si JEJ_ENTORNO≠PRODUCCION] (matraz) FIXTURE · «Entorno de desarrollo: solo datos sintéticos.»
[main máx. 1200; columnas 400 | 1fr; separación 32]
 ┌ h2 Ingresar ───────────────┐  h1 Plataforma J.E.J.  + párrafo ≤72 ch
 │ Usuario   [______________] │  h2 Módulos: tabla 3 col (Módulo · Qué encuentras · Estado), 9 filas de 24
 │ Contraseña[__________][Mostrar] h2 Uso interno: 4 viñetas
 │ (aviso Bloq Mayús)         │  h2 Avisos de servicio (solo si hay vigentes)
 │ [ Ingresar ] (primario)    │
 │ ayuda de bloqueo y cuentas │
 └────────────────────────────┘
[footer 32] Versión 0.x · Soporte … · sello LD
```
- El login va primero en el DOM y en la vista (columna izquierda).
- A 1024 px: columnas 360 | 1fr, separación 24. Por debajo de 768 px: una sola columna con el login arriba. Reflujo a 320 px de CSS (WCAG 1.4.10).
- Sello completo de 120 px solo en la portada: dos `<img>` (claro y oscuro) alternados por `[data-tema]` con `display:none`.

**`/inicio/`, 1280×800 (sin menú lateral)**
- Barra de 32.
- `main`: h1 «Inicio» y rejilla de 2/3 + 1/3.
- Columna izquierda:
  - «Mis pendientes»: tabla Proyecto · Vencidas · Vence hoy · Próximos 7 días · Por verificar. Cada cifra enlaza a `bandeja/?tramo=`.
  - «Mis proyectos»: tabla Código (mono) · Nombre · Estado · Tu rol · Módulos (chips enlazados).
- Columna derecha: «Accesos recientes» (8), «Avisos de servicio», «General» (Administración solo para `is_superuser`, Ayuda).
- A 1024 px: una sola columna.

**`/proyectos/<c>/` Resumen = Centro de módulos, 1280×800**
- Menú de 240.
- `main` (≈992 útiles): migas; encabezado con código, nombre, estado y «Tu rol: Coordinador BIM».
- Rejilla de tarjetas en 3 columnas (2 a 1024 px). Tarjeta:
  - ícono 24 + título 14/600 + estado a la derecha (ícono + palabra);
  - «Qué encuentras» en 13, máx. 2 líneas;
  - lista de secciones como enlaces (las secciones en construcción, como texto con «en construcción»);
  - pie con cifras solo si están verificadas y permitidas (Seguimiento: «2 vencidas · 3 por verificar», de la misma función de la bandeja);
  - chip FIXTURE si los datos son sintéticos.
- **Mandante**: banda «Modo lectura · Mandante» y solo la tarjeta «Incidencias compartidas»; nunca tarjetas «Sin permiso» ni «En construcción».

**Visor dentro del shell (D-E1 = B)**
- La barra superior de 32 reemplaza la barra de título de 32 del visor, así que el lienzo sigue en **692×644 a 1280×800 compacta** (criterio de T14).
- El menú lateral se oculta.
- Navegar a una vista de gestión oculta `#escenario` y pausa el bucle de render. Volver lo muestra sin recargar.
- Cambiar de proyecto recarga la página completa (es correcto).

### 4.4 Textos es-CL exactos
**Login**
- Etiquetas: «Usuario», «Contraseña», «Ingresar», botón «Mostrar» o «Ocultar» (`aria-pressed`, nombre accesible «Mostrar contraseña»).
- Ayuda fija, con valores leídos de settings: «Tras {LOGIN_MAX_FALLOS} intentos fallidos con un mismo usuario, el ingreso se bloquea durante {LOGIN_BLOQUEO_SEGUNDOS/60} minutos.» · «Las cuentas las crea y restablece un administrador; no hay registro abierto.»
- Campo vacío: «Ingresa tu usuario.» / «Ingresa tu contraseña.»
- Credenciales: «Usuario o contraseña incorrectos.» Es el mismo texto si la cuenta no existe o está inactiva.
- Bloqueo, que también aparece en el intento que lo provoca: «Demasiados intentos fallidos con este usuario. Espera {n} minutos o pide ayuda al administrador.»
- CSRF: «El formulario venció o se abrió en otra pestaña. Vuelve a cargar la página e inténtalo de nuevo.»
- Con `next`: «Ingresa para continuar.»
- Al salir: «Cerraste sesión.» (`role=status`).
- Bloq Mayús: «Bloq Mayús está activado.»
- Error del servidor: «Error del servidor. Vuelve a intentarlo; si se repite, avisa al administrador indicando la hora ({hh:mm}).»

**Portada**
- h1 «Plataforma J.E.J.».
- Párrafo: «Herramienta web interna de J.E.J. Ingeniería para el trabajo de ingeniería digital por proyecto: modelo 3D del trazado, levantamientos, documentos y seguimiento.»
- Uso interno:
  - «Uso exclusivo de personal de J.E.J. Ingeniería y de mandantes invitados a un proyecto.»
  - «Cada persona ve solo los proyectos en que es miembro y lo que su rol permite.»
  - «Las acciones sobre diseño, documentos e incidencias quedan registradas en la auditoría.» (Sonnet verifica que el registro lo audite; si no, quita «documentos».)
  - «Los valores marcados FIXTURE son sintéticos y no tienen fuente de ingeniería.»
- Versión: «Versión {JEJ_VERSION}»; si falta, «Versión: sin dato».

**Descripciones del catálogo** («Qué encuentras»)
- Visor: «Modelo del trazado en 3D: vistas, capas, corte, medición, boceto y comparación de versiones.»
- Seguimiento: «Incidencias sobre elementos del modelo, bandeja personal, avance físico y cortes.»
- Cronograma 4D: «Cronogramas J.E.J. importados y vínculo de tareas con elementos.»
- Registro: «Entregables y revisiones con su huella SHA-256.»
- Levantamientos: «Nubes de puntos y georreferencia declarada por levantamiento.»
- Hidráulica: «Resultados del motor hidráulico 1D asociados al trazado.»
- Ayuda: «Glosario de la interfaz, atajos y acerca de.»

**Estados** (ícono + palabra)
- «Disponible».
- «En construcción»: «Aún no hay pantalla para este módulo.» En Hidráulica: «El motor 1D existe como línea de comandos; aún no está integrado a la plataforma.»
- «Sin permiso»: «Tu rol en {código} ({rol}) no permite abrir este módulo. Pide acceso al coordinador del proyecto.» (solo roles internos).
- «FIXTURE»: «Muestra datos sintéticos; aún no carga el modelo del proyecto.»

**Vacíos**
- «Tu cuenta no tiene proyectos asignados. Pide acceso al coordinador del proyecto.»
- «No tienes pendientes en tus proyectos.»
- «Aún no hay accesos recientes.»
- «No tienes notificaciones.»
- «Sin resultados para «{q}».»
- «Aún no hay incidencias compartidas contigo en este proyecto.»
- 404: «Página no encontrada. La dirección no existe o no tienes acceso a ella.» [Ir a Inicio]

### 4.5 Accesibilidad (WCAG 2.2, lo que se mide)
- Enlace de salto «Saltar al contenido» como primer elemento enfocable.
- Landmarks: `header` (banner), `nav` «Navegación del proyecto», `nav` «Migas de pan», `main`, `footer`. Un h1 por página.
- Foco visible con `--focus` + halo. `scroll-padding-top` igual a la altura de la barra (2.4.11).
- Objetivos ≥24×24 (2.5.8).
- Autenticación accesible (3.3.8): `autocomplete="username"` y `"current-password"`, pegar permitido, sin CAPTCHA.
- Errores con `aria-invalid` y `aria-describedby`, más un resumen `role=alert` que recibe el foco. Tras un error se conserva el usuario y se borra la contraseña.
- Combobox, botón de menú y despliegues según APG. Esc cierra y el foco vuelve al disparador.
- Estados nunca solo con color; `forced-colors`; `prefers-reduced-motion`.

### 4.6 Rendimiento (metas [E], medidas)
- Portada: el login funciona sin JS. `portal.js` ≤15 KB gzip con `defer`. Fuentes autoalojadas: Inter 400/600 y Space Grotesk 700, solo latín.
- `/inicio/` p95 ≤300 ms en local, con una siembra FIXTURE de 20 proyectos y 2.000 incidencias. El número de consultas es constante entre 1 y 10 proyectos (una sola consulta agregada para los pendientes).
- Escenario: alternar visor y gestión p95 ≤300 ms (ESPEC §3), 0 callbacks de rAF con el visor oculto y el mismo contexto WebGL.

## 5. Tareas
Hay un commit por tarea. Comando base para todas: `pixi run lint; pixi run test`.

- **T0 · ADR 0033 (PROPUESTO)** «Entrada, navegación y shell». Archivo: `docs/adr/0033-entrada-y-navegacion.md`.
  - Contenido: mapa de URLs, catálogo único, códigos de respuesta (§4.1), opción elegida en D-E1, enmienda de ESPEC v01 §3 (riel → barra + menú) y referencias a ADR 0002, 0023, 0028, 0029, 0030 y 0032.
  - Criterio: cada URL de §4.1 aparece en el ADR.

- **T1 · Catálogo** (depende de T0). Archivos: `server/core/modulos.py` (dataclasses `Modulo` y `Seccion`; estado ∈ {DISPONIBLE, EN_CONSTRUCCION} con `fuente`; `ruta=None` si está en construcción; nota de procedencia de AeroBim en `docs/PROCEDENCIA.md`) y `server/tests/django/test_modulos.py`.
  - Criterio: 9 módulos en el orden de §4.1, fijados contra una constante escrita a mano.
  - Negativos: un estado fuera del enum falla; una sección DISPONIBLE sin ruta resoluble falla; una sección EN_CONSTRUCCION con ruta falla.

- **T2 · Visibilidad por rol** (depende de T1 y **D-E2 aprobada**). Archivos: `server/accounts/roles.py` (acciones `visor.ver`, `topografia.ver`, `hidraulica.ver`, `cronograma.ver`, `seguimiento.ver_tablero`, `seguimiento.ver_compartidas`), `modulos_para(user, project)` en `server/core/modulos.py` → {DISPONIBLE, EN_CONSTRUCCION, SIN_PERMISO, OCULTO} y `server/tests/django/test_modulos_roles.py`.
  - Criterio: matriz exhaustiva de 8 roles × módulos × secciones contra una tabla esperada.
  - Negativos: el Mandante nunca recibe SIN_PERMISO ni EN_CONSTRUCCION, siempre OCULTO; una acción desconocida lanza `AccionDesconocida`; `makemigrations --check` queda vacío.

- **T3 · Base de gestión (= T-d12).** App `server/portal/` (`apps.py`, `urls.py`, `views.py`), `templates/portal/{base,_barra_superior,_menu_proyecto,_migas}.html`, `static/portal/{portal.css,portal.js,htmx.min.js,iconos.svg}`, `scripts/gen_tokens_gestion.py` y la tarea pixi `gen-tokens-gestion`. Versión de htmx y licencias de fuentes e íconos en `docs/VERSIONES.md`.
  - Criterios: la copia de `tokens.css` es igual byte a byte a la fuente (prueba); 0 literales de color en `portal.css` (grep); 0 `<script>` o `style=` en línea en las plantillas (prueba que las recorre); `htmx.config.includeIndicatorStyles=false` en `meta`; sin CDN.

- **T4 · Portada y login** (depende de T3, D-E3, D-E5, D-E6 y D-E7). Vistas `portada`, `ingresar` (GET y POST, con `authenticate` y re-chequeo de `bloqueo.esta_bloqueado` tras el fallo), `salir` (POST); `templates/portal/{publica,_form_ingreso}.html`; settings `LOGIN_URL`, `LOGIN_REDIRECT_URL`, `JEJ_ENTORNO`, `JEJ_VERSION`, `JEJ_CONTACTO_SOPORTE`, `SESSION_*` y `CSRF_FAILURE_VIEW`; prueba `server/tests/django/test_ingreso.py`.
  - Criterios: los textos de §4.4 coinciden literalmente.
  - Negativos:
    - (a) usuario inexistente frente a contraseña mala de uno real: mismo código y mismo cuerpo una vez quitado el token CSRF;
    - (b) 5 fallos y luego la contraseña correcta → texto de bloqueo; con un nombre inexistente, el mismo texto;
    - (c) `next=https://evil.example` y `next=//evil.example` → `/inicio/`;
    - (d) GET a `/salir/` → 405;
    - (e) POST sin CSRF → página CSRF con su texto;
    - (f) con un proyecto FIXTURE «FX-SECRETO-01» sembrado, la portada no contiene su código ni su nombre ni el texto «Django»;
    - (g) usuario `is_active=False` → mensaje genérico.

- **T5 · Protección de rutas** (depende de T3). Archivos: `server/portal/acceso.py` (`proyecto_visible` → `Http404`; `exigir_modulo`), compuerta de `admin/` en `server/config/urls.py`, `server/tests/django/test_rutas_protegidas.py` parametrizado con **todas** las rutas resueltas del catálogo.
  - Criterios: sin sesión → 302 con `next` correcto; con `HX-Request` → 401 + `HX-Redirect`.
  - Negativos: cualquier ruta que dé 200 sin sesión hace fallar la prueba; un proyecto inexistente y uno sin membresía dan el mismo cuerpo 404; `admin/` → 404 con `DEBUG=False` y sin la variable.

- **T6 · Barra superior, menú y migas** (depende de T2, T3 y D-E4). Plantillas de T3, `portal.js` (combobox, botón de menú, despliegues, riel persistido) y `web-viewer/e2e-gestion/navegacion.spec.ts` contra Django con la siembra `manage.py sembrar_fx` (comando nuevo con datos FIXTURE).
  - Criterios: el orden de tabulación es salto → barra → menú → main; Esc devuelve el foco; axe sin violaciones en ambos temas a 1280×800 y 1024×768; a 200 %, 0 solapes.
  - Negativo: a un Mandante el menú no le muestra ningún `href` fuera de {Resumen, Compartidas, Ayuda}.

- **T7 · `/inicio/`** (depende de T5, T6, D-E8 y D-E9). Archivos: `server/seguimiento/pendientes.py` (`pendientes_de(user, hoy)`, que reutiliza `kbandeja.clasificar`), modelo `portal.AccesoReciente` con migración, registro de accesos solo en GET 200 a rutas del catálogo, `templates/portal/inicio.html` y `test_inicio.py`.
  - Criterios: las cifras por proyecto son iguales a los totales de `/api/v1/proyectos/<c>/bandeja` (prueba cruzada); `assertNumQueries` igual con 1 y con 10 proyectos.
  - Negativos: un usuario Mandante en P1 y Proyectista en P2, con P1 sembrado con 3 incidencias INTERNA vencidas: la fila de P1 no aparece en «Mis pendientes» ni hay ningún enlace a `/proyectos/P1/seguimiento/bandeja`; al quitar la membresía, el acceso reciente desaparece.

- **T8 · Resumen o Centro de módulos** (depende de T7). Archivos: `templates/portal/proyecto_resumen.html` y `test_resumen.py`.
  - Criterio: el conjunto de `href` por perfil es igual a la matriz esperada de T2.
  - Negativos: el Mandante no ve los textos «Sin permiso» ni «En construcción» ni cifras de incidencias INTERNA; una sección marcada DISPONIBLE cuya URL no da 200 a un rol permitido hace fallar la prueba.

- **T9 · Campana y `/notificaciones/`** (depende de T6). Fragmento `/notificaciones/campana/` renderizado en el servidor sobre `_notificaciones_visibles`.
  - Criterio: «n sin leer»; sin `aria-live`; el sondeo se detiene con `document.hidden`.
  - Negativo: un Mandante no recibe notificaciones de incidencias INTERNA.

- **T10 · «Ir a…»** (depende de T5). Ruta `/buscar/` que busca proyectos propios, secciones del catálogo y una ID exacta (`INC-nnnnnn`, código de entregable) con el permiso comprobado.
  - Negativo: una ID INTERNA buscada por un Mandante da la misma respuesta que una ID inexistente.

- **T11 · Ayuda** (depende de T3). `/ayuda/glosario/` generado desde `docs/ux/GLOSARIO_UI.md` por un script en la compilación; `/ayuda/acerca/` con la versión; se añaden a `GLOSARIO_UI.md` los términos del shell (Inicio, Resumen, Secciones del proyecto, Mis pendientes, Accesos recientes, Ir a…).
  - Criterio: `glosario.test.ts` sigue verde.

- **T12 · Avisos de servicio y banda de entorno** (depende de T4 y D-E4). Modelo `portal.AvisoServicio` (texto ≤280, nivel info o aviso, vigencia) y su pantalla en `/administracion/avisos/`.
  - Negativos: un aviso vencido no se muestra; un no-superusuario recibe 403.

- **T13 · Spike del escenario persistente** (depende de D-E1). Carpeta nueva `spikes/s5_escenario_persistente/`, desechable.
  - Mide: 20 idas y vueltas entre gestión y visor en Chrome; mismo elemento canvas y mismo contexto; 0 `webglcontextlost`; crecimiento del heap; p95 del cambio.
  - Criterio de paso: las metas de §4.6. Informe con las cifras medidas. Si no pasa, se aplica la opción C y se declara.

- **T14 · Visor en el shell** (depende de T13 aprobado, T6 y la fusión de v3).
  - Archivos: `web-viewer/src/main.ts` (exporta `montarVisor(contenedor, params)`, parámetro `pestana`, `pausar()` y `reanudar()`), el CSS de `shell/layout.ts` (dimensiones del contenedor en vez del viewport) y `templates/portal/visor.html`. No se tocan `geo-core` ni `contracts`.
  - Criterios: el conteo E2E de Playwright es igual a la línea base, con las IDs movidas declaradas; lienzo de 692×644 a 1280×800 compacta; picking ±1 mm (E2E existente); texto de `#estado-georef` intacto.
  - Negativo: en una compilación que no es de prueba, `?georef=validada` sigue mostrando «Georreferencia NO validada».
  - Comando: `pixi run build-visor; pixi run e2e-visor`.

- **T15 · Capturas para la revisión de Opus.** `e2e-gestion/capturas.spec.ts` (@capturas, no se commitea).
  - Matriz: 2 temas × {1280×800, 1024×768, 1280×800 a 200 %} × {portada, error de login, bloqueo, inicio, inicio vacío, resumen CO, resumen MA, 404, 403}.

- **T16 · Cierre.** `docs/ux/FICHA_ENTRADA_NAVEGACION.md` (copia de esta ficha aprobada), `docs/ux/MAPA_SITIO.md` (URLs, incluidas las reservadas), informe y `knowledge/ESTADO.md`.

**Orden de construcción:**
1. Fusionar v3 y mvp-base en main.
2. T0 → T1 → T2 → T3 → T4/T5 → T6 → T7/T8 → T9–T12.
3. Después, el Bloque B (T-d13…T-d15). Cada pantalla que se termina cambia su sección a DISPONIBLE en el catálogo.
4. T13/T14 **antes de T-d16**, porque el panel de incidencias del visor exige el mismo canvas.
5. Por último G1 T10/T11.

## 6. Efecto sobre coordenadas, unidades y precisión
- Ninguno previsto. No se tocan `contracts/`, `reglas.py`, `geo-core` ni ADR 0004.
- Único riesgo: T14 cambia el contenedor del lienzo. Lo cubren el golden de picking ±1 mm de los E2E del visor, el tamaño del lienzo medido y las IDs `#estado-coord|epsg|datum|georef`.

## 7. Qué requiere aprobación humana
- **Contratos (`contracts/`, `reglas.py`, `geo-core`):** ninguno.
- **`server/accounts/roles.py` (D-E2):** es política de seguridad; requiere aprobación del usuario antes de T2.
- **Pendiente de aceptar:** ADR 0033 nuevo (propuesto) y la enmienda de ESPEC v01 §3.
- **Tokens nuevos** (`--w-menu`, `--w-riel`) en `web-viewer/src/ui/tokens.css`: dentro de ADR 0024/0027, con sus pruebas de contraste.

## 8. Riesgos y controles negativos
| Riesgo | Control |
|---|---|
| Enumeración de usuarios | Cuerpos idénticos en T4(a)(b)(g); el texto de bloqueo es el mismo para nombres inexistentes |
| Bloquear una cuenta ajena (DoS) [H bloqueo.py:12-15] | Se documenta; límite por IP en el proxy si el piloto lo exige |
| Tabla `IntentoLogin` que crece sin límite [H bloqueo.py:16-17] | Fuera de alcance; queda como pendiente |
| Un estado del catálogo que miente | Prueba de T8: DISPONIBLE ⇒ la ruta da 200 a un rol permitido |
| Cifras que no coinciden entre pantallas | Una sola función (`pendientes_de` → `kbandeja`) con prueba cruzada |
| Mandante con roles distintos según el proyecto | El rol se evalúa por proyecto; negativos de T7 y T8 |
| `/admin/` publicado | Compuerta en T5 |
| Riesgos de T14: `?georef=validada`, CSP con htmx o three, memoria WebGL oculta | Negativo de T14; prueba de CSP sin errores de consola; métricas del spike |
| Membresía revocada que sigue apareciendo | Filtro al mostrar los accesos recientes; las notificaciones ya se filtran [H] |

## 9. Verificación final
- `/verificar-cambios` contra la línea base de la rama fusionada.
- `pixi run e2e`, `pixi run e2e-visor` y la nueva tarea `e2e-gestion`.
- Revisión por el subagente `reviewer`.
- Revisión de diseño por Opus sobre las capturas de T15, con la rúbrica de 9 criterios.

## 10. Cierre (lo hace Sonnet)
- `docs/INFORME_ENCARGO<n>.md`: ejecutor, verificación, criterios, hallazgos (incluido el de `main.ts:18`), decisiones D-E*, desviaciones y límites.
- Actualizar `knowledge/ESTADO.md`.

**Qué NO afirmar:**
- Conformidad WCAG 2.2 AA global ni uso probado con lector de pantalla.
- «Seguro» o «sin enumeración» más allá de las pruebas listadas.
- Rendimiento en p340.
- Que el WebGL persista en navegadores no medidos (solo Chrome).
- Que «Disponible» signifique apto para producción; el visor sigue con datos FIXTURE.
- Georreferencia validada ni avance verificado.
- «Sin regresiones».
- Paridad con ACC, BIMcollab o Trimble.

**Archivos de referencia:**
- D:\I+D\APP-INTERNA-mvp\server\accounts\roles.py
- D:\I+D\APP-INTERNA-mvp\server\accounts\bloqueo.py
- D:\I+D\APP-INTERNA-mvp\server\registro\api.py
- D:\I+D\APP-INTERNA-mvp\server\seguimiento\api.py
- D:\I+D\APP-INTERNA-mvp\server\config\urls.py
- D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_SEGUIMIENTO_C4D.md
- D:\I+D\APP-INTERNA-mvp\docs\ux\FICHA_GEORREF_G1.md
- D:\I+D\APP-INTERNA-mvp\docs\adr\0030-visibilidad-del-mandante.md
- D:\I+D\APP-INTERNA-v3\docs\ux\FICHA_VISOR_V3.md
- D:\I+D\APP-INTERNA-v3\docs\ux\ESPEC_UX_UI_v01.md
- D:\I+D\APP-INTERNA-v3\docs\ux\GLOSARIO_UI.md
- D:\I+D\APP-INTERNA-v3\web-viewer\src\main.ts
- D:\I+D\APP-INTERNA-v3\web-viewer\src\ui\tokens.css
- D:\I+D\_marca\levantamiento_digital\README_USO.md
- D:\I+D\AeroBim\services\api\apps\accounts\modulos.py
