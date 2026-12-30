# ADR 0040 — Entrada y navegación de la plataforma

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-14
- Origen: ficha «Entrada y navegación» v2 (`docs/ux/FICHA_ENTRADA_NAVEGACION_V2.md`, Opus 5.5, en `main`; original íntegro en `docs/ux/FICHA_ENTRADA_NAVEGACION_ORIGINAL_2026-12-10.md`), decisiones D-RUTA (a), D-N1, D-N2, D-N3, D-N4 y D-N5; ficha O-5 (D-A3): ficha no versionada en `main` (rama `docs-fichas-piloto-lan` o informe del planner); NV
- Relación: cita ADR 0002 (pila: Django + htmx), 0023 (visor por contrato), 0027 §7 (lo no implementado se oculta), 0030 (Mandante), 0035 (capa visual), 0042 (presentación del Mandante) y 0043 (aislamiento); 0037 (Mandante en Topografía) queda **reservado**, sin archivo

## Contexto
- [H] Las únicas rutas HTML con nombre son las del piloto de Topografía; `admin/` está siempre publicado y no hay login HTML.
- [H] El piloto de gestión (ADR 0035 §6) responde 403 a un anónimo y al Mandante (G7).
- [H] Los roles por proyecto y sus alias están en `server/accounts/roles.py`; `topo.ver` existe y `visor.ver` no.
- Se necesita una entrada pública, un mapa de rutas estable y reglas de respuesta que no revelen qué proyectos existen.

## Decisión
1. **Prefijo canónico** `/proyectos/<codigo>/` con rutas con nombre y espacio de nombres por app. Un convertidor `codigo` usa la misma expresión que `Project.codigo`. No hay `/p/` ni alias. Fuera de los `urls.py` no se escriben rutas literales.
2. **Mapa de rutas.** `/` portada con login (plantilla Django; funciona sin JS, escena opcional); `/ingresar/` acepta GET y POST y `/salir/` solo POST (precisión del 2026-12-22, usuario; ficha `docs/ux/FICHA_E31_INGRESO_INICIO.md`); `/inicio/`; `/proyectos/<codigo>/` Resumen; secciones por módulo bajo el prefijo; `/ayuda/…`; `/administracion/avisos/` (solo `is_superuser`). `/buscar/` queda **reservada, oculta hasta que exista su pantalla** (ficha V2 D-N2: la búsqueda se difiere; ver §4).
3. **Códigos HTML.**
   - Anónimo: 302 a `/ingresar/?next=`; con `HX-Request`, 401 y `HX-Redirect`.
   - Proyecto inexistente o no miembro: 404 con cuerpo idéntico.
   - Mandante en una sección que no le corresponde: 404.
   - Interno sin permiso: 403.
   - `admin/` responde 404 salvo con `DEBUG` o `JEJ_ADMIN_DJANGO=1`.
4. **Catálogo único de módulos.** Una sección es visible si y solo si su ruta resuelve y el rol la permite; lo inexistente se oculta (ADR 0027 §7), sin «próximamente» ni «en construcción».
5. **Mandante:** ve Inicio, Resumen (con la banda «Modo lectura · Mandante») y Ayuda. Topografía responde 404 hasta que exista el ADR 0037 (reservado); Documentos responde 404.
6. **Topografía** pasa a visible cuando exista su lista.
7. **Visor.** Queda oculto en el piloto (errata E1, ver «Fuentes no versionadas»). `visor.ver` se agrega a `roles.py` con aprobación humana cuando exista la ruta.
8. **Sesión.** La de los usuarios internos dura 12 h y se cierra al cerrar el navegador (D-E7 de la ficha V2, texto completo), como «política aprobada (FIXTURE operativo)» (errata E3, ver «Fuentes no versionadas»). La sesión del Mandante y la expiración por inactividad quedan abiertas (D4).
9. **Enmiendas.** A ESPEC v01 §3 (el riel global pasa a barra superior más menú por proyecto); al ADR 0035 §6 (G7: el Mandante pasa de 403 a 404; sin sesión, de 403 a 302); a D5 de la portada v2 (la plantilla Django es dueña de la página y la escena se incrusta).

## Enmienda 2026-12-22: barra lateral (usuario; U7 = A)
La barra lateral es común a toda la gestión: plataforma, proyecto y
levantamientos. El selector de proyecto y Ayuda van en ella. Plegada mide
`4.5rem` con ícono y rótulo (antes `3rem`). En el visor no hay barra fija: se
abre con «Menú» y no cambia el tamaño del lienzo. Bajo 960 px es un panel
modal (antes 768 px). Se mantienen §3, §4 y §5. Detalle:
`docs/ux/FICHA_D2_barra_2026-12-22.md`.

## Consecuencias
- Las pruebas del piloto que esperan 403 (anónimo y Mandante) cambian a 302 y 404 y se declaran en el PR.
- `tokens.css` suma dos tokens de tamaño (menú y riel); htmx se vendoriza (ADR 0010, licencias).
- Sin cambios en `contracts/`, kernel ni `geo-core`.
- La URL del piloto de Topografía no cambia.
- Reversible: solo rutas y plantillas.
- Tensión declarada con el ADR 0043 (D1): un Mandante miembro que pide una acción que su rol no permite recibe 404 en el HTML (esta decisión y ADR 0030) y 403 en la API. Es deliberado; el detalle está en el ADR 0043.

## Fuentes no versionadas
- Erratas E1 y E3: `ERRATAS_FICHAS_PILOTO_LAN_2026-12-14.md` (rama `docs-fichas-piloto-lan`, aún no en `main`); NV hasta su fusión.

## Alternativas descartadas
- Prefijo `/p/<codigo>/`: nunca existió en el código.
- 403 para el Mandante (G7 original): confirma que la sección existe.
- Mostrar módulos «en construcción»: contradice el ADR 0027 §7.
- Portada propia de Vite que haga POST a `/ingresar/`: dos documentos y CSRF manual.

## Qué NO se afirma
- Cumplimiento de WCAG 2.2 AA ni uso probado con lector de pantalla.
- «Sin enumeración» más allá de lo que midan las pruebas.
- Que el lienzo WebGL persista entre pantallas (NV: lo mide el spike de la ficha).
- Rendimiento en el equipo p340.
- Que «Disponible» signifique apto para producción: el visor sigue con datos FIXTURE.

## Enmienda 2026-12-24 (usuario; ficha `docs/ux/FICHA_E33_VISTA_MANDANTE.md`): vista del Mandante
Reemplaza en §5 el punto «Mandante».

**Mandante:** ve Inicio, Resumen (con la banda «Modo lectura · Mandante»), **Incidencias compartidas** y Ayuda cuando exista.
1. Incidencias compartidas tiene rutas propias: `seguimiento/compartidas/` y `seguimiento/compartidas/<R-…>/`. Solo muestra incidencias con visibilidad COMPARTIDA_MANDANTE y permite comentar.
2. Los roles internos reciben 404 en esas rutas. El Mandante recibe 404 en las demás rutas de Seguimiento.
3. Sin `JEJ_CLAVE_SEUDONIMO`, la entrada no aparece y las rutas responden 404.
4. Topografía responde 404 hasta que exista el ADR 0037 (reservado). Documentos, avance, bandeja y actividad responden 404.
5. La entrada es del catálogo único (§4) y depende del rol; no agrega acciones a la matriz de permisos.

## Enmienda 2026-12-28 (usuario; encargo 35): rutas de la propia cuenta
Se agregan a §2 `/cuenta/contrasena/`, `/cuenta/segundo-factor/` y `/ingresar/codigo/`. Mientras falte cambiar la clave temporal o activar el segundo factor obligatorio, la sesión solo abre esa pantalla y Salir: el HTML redirige (302; con `HX-Request`, 401 y `HX-Redirect`) y la API responde 403.

## Enmienda 2026-12-28 (usuario; encargo 35-ext): Personas e invitación
Se agregan la sección `/proyectos/<codigo>/personas/` (solo ADMIN; Mandante y no miembro, 404) y la ruta pública `/invitacion/`. El código del enlace llega como `?t=` y de inmediato se redirige a `/invitacion/` sin él. Un enlace que no sirve responde 404 con un único texto.

## Enmienda 2026-12-28 (propuesta con el ADR 0048; no rige hasta que el usuario lo acepte): Archivos 3D
Precisa §7.
1. La pantalla «Archivos 3D» vive en `/proyectos/<codigo>/visor/` y es una entrada del catálogo único (§4).
2. Ven los roles internos que tienen `topo.ver`. El Mandante recibe 404.
3. Publican y organizan carpetas Coordinador, Dirección y Topógrafo. El Modelador publica solo IFC.
4. Cada petición de datos 3D revisa sesión, membresía y rol.
5. `visor.ver` y los permisos de publicación se agregan a `roles.py` con aprobación humana.

## Enmienda 2026-12-30 (usuario; ADR 0054): entrada y navegación de SOFOS Viewer
Vale solo para la aplicación viewer; la plataforma no cambia.
1. Flujo: Ingresar → Inicio → Archivos → Visor. Se parte siempre en Inicio, aunque haya un solo proyecto.
2. Inicio muestra «Por revisar», «Proyectos» y, para Administrador y Publicador, «Por emitir».
3. Menú: Inicio y, por proyecto, Archivos 3D y Personas (solo ADMIN). Pantallas nuevas: Detalle, Emitir y Accesos (desde Personas; solo proyectos donde quien mira es ADMIN).
4. El ingreso es una columna, sin la escena de Levantamiento Digital.
5. Las rutas de otros módulos no existen en el viewer (404).
