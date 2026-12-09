# Especificación UX/UI v01 — Plataforma J.E.J. · Levantamiento Digital LAB

Autoría: investigador UX/UI (subagente `claude-opus-5-5`, medium), 2026-12-09. Solo lectura sobre el repo. Marcas: [H] verificado con fuente · [Hc] contraste calculado (fórmula WCAG 2.2) · [E] estimación · [S] suposición · NV no verificado.
Insumos: CLAUDE.md, plan v2 (§5, §6, §8), README de marca, `spikes/s1/templates/shell.html`, visor README §2.
Fuentes: WCAG 2.2 (REC 2024-12-12) https://www.w3.org/TR/WCAG22/ · Nielsen 10 heurísticas https://www.nngroup.com/articles/ten-usability-heuristics/ · Nielsen 5 usuarios https://www.nngroup.com/articles/why-you-only-need-to-test-with-5-users/ · Carbon espaciado · Fluent 2 layout · htmx `hx-preserve` https://htmx.org/attributes/hx-preserve/ · axe-core (MPL-2.0; detecta ~57 %) · Tabler Icons (MIT) · Lucide (ISC) · Inter (OFL-1.1) · Bits UI (MIT).

## 0. Correcciones al plan §8 y al prototipo S1/S2
1. Reemplazar el "semáforo de certezas" por una **ficha de certezas**: 4 filas con valor, fuente, fecha y estado (`verificado · declarado · sin dato`), en texto + ícono (el semáforo esconde el porqué y falla 1.4.1).
2. Comparación C1: Mayús+clic es solo atajo; agregar botón **"Comparar…"** con selectores A/B y selección por teclado.
3. Visor: ≥80 % del área con paneles plegados; ≥60 % con un panel abierto (PC); en iPad los paneles se superponen sin achicar el lienzo.
4. Diferencias: color **+ forma + texto** (agregado `+` contorno continuo; quitado `−` trazo segmentado/fantasma; modificado `Δ` con flecha); leyenda en texto y tabla vinculada.
5. #2A9D8F solo como relleno/gráfico (3,32:1 [Hc]); para texto usar **#1E7F72** (4,85:1).
6. `shell.html`: **vendorizar** htmx (versión fijada del plan) y three en `static/`; nada desde CDN (CSP, offline).
7. `shell.html`: `aria-current="page"`, `<aside aria-label="Panel de detalle">`, foco visible, tipografía por tokens.
8. Persistencia del lienzo: contenedor con `id` fijo + `hx-preserve`, y que htmx nunca apunte a un ancestro del lienzo (objetivos solo `#panel-*`).
9. Atajos de una letra del visor activos solo con foco en el lienzo y por modo (H choca: ocultar paneles vs plano horizontal en boceto); opción de desactivar (WCAG 2.1.4).

## 1. Principios
1) El dato antes que el adorno (valor+unidad+fuente+fecha; "sin dato" en vez de color). 2) Las cuatro certezas visibles donde se decide (dónde: barra de estado E/N/EL+EPSG/datum+estado georreferencia; cómo es: capa con fecha de captura y precisión; qué es: propiedades con `jej_id` y procedencia; cuándo: los cuatro relojes con procedencia). 3) Nada cambia bajo los pies del usuario (aviso y decisión). 4) Contexto persistente (lienzo, selección y cámara sobreviven; estado en URL). 5) Densidad con jerarquía (modo compacto, atajos, Ctrl+K). 6) Estado del sistema siempre legible (jobs, QA, sync, offline en lugar fijo). 7) Accesible y táctil por defecto (alternativa de teclado y de un solo puntero; tablas = equivalente accesible del lienzo).

## 2. Sistema de diseño mínimo
Un solo `tokens.css` (CSS variables) compartido por Django/htmx y la isla Svelte; sin Tailwind ni librería visual. htmx: elementos nativos (`<dialog>`, `popover`, `<details>`, `<table>`). Svelte 5: Bits UI (headless MIT; soporte Svelte 5 se confirma en S4). Espaciado 2/4/8/12/16/24/32/48; radios 2/4/8; elevación 0/1/2.

### Color (contrastes [Hc]; claro / oscuro)
| Token | Claro | Oscuro |
|---|---|---|
| `--bg` | #F5F8FB | #0B1A2E |
| `--surface` | #FFFFFF | #0F2238 |
| `--surface-2` | #EAF4FB | #152B45 |
| `--header` | #0B3D6E (blanco encima 11,01) | #0B2F57 (13,47) |
| `--text` | #1A2B3C (14,44) | #E6EDF3 (13,61 / 14,79) |
| `--text-muted` | #4A5B6E (6,97 / 6,25 en EAF4FB) | #A9B8C8 (7,94 / 7,09) |
| `--text-subtle` | #5B6B7C (5,47 / 4,91 en EAF4FB) | — |
| `--primary` | #1F6FA8 (5,39 blanco; 4,83 EAF4FB) | #58B7E6 (7,14 s/0F2238; 5,99 s/0B2F57) |
| `--accent` (solo gráfico) | #2A9D8F (3,32) | #2A9D8F (4,05 s/0B2F57) |
| `--accent-text` | #1E7F72 (4,85) | #5CC4B6 (7,68) |
| `--border` (decorativo) | #C8D3DE (1,52) | — |
| `--border-strong` (controles, 1.4.11) | #6B7C8F (4,02) | #6F89A3 (4,43 / 3,95) |
| `--focus` | anillo 2 px `--primary` + halo 2 px `--surface` | #58B7E6 |
No usar #58B7E6 sobre claro (2,25) ni #7D8FA3 como borde sobre EAF4FB (2,98).
Estados (siempre ícono + palabra): Error #B42318 s/#FEE4E2 (6,57 / 5,45) · oscuro #F97066 (5,77); Advertencia/No validado #B54708 s/#FEF0C7 (5,43 / 4,78) · oscuro #FDB022 (8,73); Correcto #067647 s/#DCFAE6 (5,69 / 5,11) · oscuro #47CD89 (7,93); Info #175CD3 s/#D1E9FF (5,99 / 4,79) · oscuro #84CAFF (9,09).
Lienzo 3D neutro e independiente del tema: claro #D5DBE1, oscuro #1B1F24 (selector propio). Selección en 3D con **contorno doble** (no solo color). Categorías de diferencias/4D en paleta aparte, con patrón/forma y etiqueta; validar con simulador de daltonismo [E].

### Tipografía
Space Grotesk Bold (OFL) solo marca y H1/H2; **Inter** (OFL-1.1) para UI y datos; coordenadas/cotas/IDs/SHA con `font-variant-numeric: tabular-nums slashed-zero`, alineadas a la derecha. Formato es-CL en pantalla (489.573,214 m); entrada acepta punto o coma; al copiar, formato técnico sin miles (`489573.214`) [E]. Escala 12/13/14/16/20/24/32; interlineado 1,4 (UI) y 1,25 (tablas). Fuentes autoalojadas woff2.

### Densidad
Cómoda: fila y control 36 px; compacta: 28 px; objetivo mínimo ≥24 px (2.5.8); con `pointer:coarse` se fuerza 44 px. `data-density` en `<html>`, guardado por usuario.

### Iconografía
Tabler Icons (MIT, rejilla 24, trazo 2) vía sprite SVG en htmx y `@tabler/icons-svelte-runes` en Svelte; íconos CAD propios en la misma rejilla. Ícono sin texto con `aria-label` + tooltip descartable (1.4.13). Alternativa: Lucide.

### Movimiento y estados
120 ms hover/foco, 200 ms paneles, cámara ≤400 ms; `prefers-reduced-motion` → sin transiciones. Carga: esqueleto si >300 ms; barra con porcentaje y bytes en descargas; chip "QA en curso · 0:42". Vacío: qué es, por qué, acción. Error: qué pasó + qué no se perdió + acción. Offline: banda persistente con contador de bandeja.

## 3. Componentes (resumen de comportamiento)
Navegación: riel izquierdo fijo (Inicio, Proyectos, Mis tareas, Notificaciones, Administración), Ctrl+K paleta. Shell de proyecto: cabecera + pestañas (Resumen, Tareas, Visor, Diseño, Incidencias, Documentos, Datos, 4D, Ajustes); `#stage` se monta una vez y se oculta; paneles `#panel-*` con htmx + `hx-push-url`; ≤300 ms. Kanban: mover por arrastre **y** "Mover a…" /teclado; 409 → diálogo de conflicto. Tabla densa: encabezado fijo, filtros y chips, `aria-sort`, acciones por lote, paginación servidor, números tabulares. Formularios: etiqueta visible, error en línea + resumen `role=alert`, unidades como sufijo, autoguardado de borrador, sin entrada redundante (3.3.7). Paneles del visor: izquierda Capas/Vistas/Elementos (lista buscable = equivalente accesible), derecha Propiedades (Técnica · Tareas · Incidencias · Historial), plegables y redimensionables por teclado. **Barra de estado siempre visible:** E/N/EL + EPSG + datum vertical + insignia "Georreferencia NO validada" (ícono+texto, enlace a la ficha) + versión + jobs + sync; coordenadas copiables; anuncio por lector solo a pedido (tecla C). Línea de tiempo del diseño: marcas por DesignVersion, "Comparar…" o Mayús+clic. Comparación: encabezado obligatorio ("A: v34 ↔ B: v35 · tol_pos … (fuente: Parámetros …)"), modos lado a lado / superposición / deslizador / coloreo, tabla vinculada, "qué NO demuestra". 4D: fecha de estado semanal, reproducir por semana, Gantt reducido, curva plan vs real con tabla, alertas, color+patrón+leyenda con conteos. Banda de reserva en 3D con contorno segmentado y rótulo (autor, motivo, vencimiento); "Romper reserva" solo coordinador, con motivo y auditoría. Diff de ChangeSet: operaciones semánticas agrupadas por tramo, clic enfoca en 3D, resumen QA por regla, comentarios por operación. Aviso "versión nueva": toast persistente `role=status` ([Ver cambios] [Cambiar] [Más tarde]); se encola si hay medición/edición en curso. Incidencia: viewpoint + PointZ + `jej_id` + captura; offline a bandeja. Panel AI: apagado por defecto, chips de contexto, referencias abribles, acciones como tarjeta de propuesta con confirmación y auditoría, banda de política de datos.

## 4. Wireframes (ASCII)
Las 6 pantallas (Inicio/Portafolio, Proyecto-Resumen con ficha de certezas, Tablero, Visor geoespacial, Comparación, 4D) están definidas en la entrega del investigador; pendiente volcarlas como HTML estático clicable en la ronda de usabilidad (§8). Estructura clave del Visor: cabecera (línea, versión, Comparar, Boceto, Incidencia +, AI) · izquierda Capas · lienzo 60–80 % con ViewCube y barra CAD · derecha Propiedades · línea de tiempo del diseño plegable · barra de estado fija.

## 5. Flujos críticos
A) **Conflicto 409** en tarea: formulario no se pierde; diálogo con Tu valor / Valor actual / Campo; acciones Usar el mío / Usar el actual / Combinar; foco al diálogo; auditoría; 0 pérdidas en E2E.
B) **Incidencia sin señal (iPad):** banda offline; guardado local con "creada sobre v34"; contador de bandeja; envío automático al reconectar; chip "vigente v35 · el elemento no cambió/cambió"; si falla, queda en bandeja con Reintentar y Exportar a archivo; nunca se borra sin confirmación.
C) **ChangeSet con QA que falla:** QA ≤60 s en segundo plano; fallas con regla, valor y fuente del parámetro; clic enfoca el tramo en 3D; advertencias exigen justificación; "Publicar" deshabilitado **con motivo visible**.
D) **Versión nueva mientras se mide:** SSE anuncia v35; el aviso se encola hasta terminar la medición; "Ver cambios" abre C1 filtrado a la vista; mediciones/bocetos de v34 quedan rotulados con su versión.

## 6. Responsive, táctil, atajos, oscuro
≥1280: riel + 2 paneles; 1024–1279: riel plegado, un panel; 768–1023 (iPad): paneles como hojas superpuestas y barra inferior (Vistas, Capas, Plano, Incidencia). Táctil: 44 px; gestos del visor se conservan; alternativas sin arrastre (cruceta de órbita/desplazamiento/zoom, "Mover a…", entrada numérica en deslizador de comparación y línea 4D). Atajos heredados del visor (Z F 1/2/3/0 P M X H ? D; en boceto A/H/V E/N/Z Tab Backspace Enter Esc) + Ctrl+K, C, flechas (órbita), Mayús+flechas (desplazar), +/−, Alt+1..4, F6 entre regiones; activos solo con foco en el lienzo y desactivables. UI sigue `prefers-color-scheme` con selector manual; el lienzo tiene el suyo; rótulos 3D con halo.

## 7. Accesibilidad WCAG 2.2 AA (criterios a verificar)
1.1.1, 1.3.1, 1.4.1 (color + forma/texto), 1.4.3/1.4.11 (contrastes: prueba unitaria sobre tokens + axe), 1.4.10 (reflow gestión a 320 px; lienzo exento), 1.4.13, 2.1.1/2.1.2, 2.1.4, 2.2.1, 2.4.3/2.4.7, **2.4.11 foco no tapado**, **2.5.7 arrastre**, **2.5.8 objetivo ≥24 px**, **3.2.6 ayuda consistente**, **3.3.7 entrada redundante**, **3.3.8 autenticación accesible**, 3.3.1/3.3.3, 4.1.3 (mensajes de estado). Herramientas: axe-core + `@axe-core/playwright`, Lighthouse a11y, NVDA+Chrome, VoiceOver+Safari iPad, recorrido de teclado. axe no cubre todo: la revisión manual es obligatoria.

## 8. Prueba de usabilidad barata
2 rondas × 5 personas de roles distintos (topógrafo, modelador, coordinador, jefatura, especialista) con rediseño entre rondas [H: Nielsen 2000; con grupos distintos, ~3 por grupo]. Prototipo: HTML estático clicable con `tokens.css` + shell S2 y GLB sintético. Guion 30 min con 7 tareas: (1) hallar lo que vence hoy; (2) ubicar V1, decir coordenadas y si la georreferencia está validada; (3) crear incidencia con captura sobre S14; (4) comparar v34 vs v35 y contar desplazados > tolerancia; (5) mover tarea a "En revisión" sin arrastrar; (6) 4D: spools retrasados al 2026-12-07; (7) resolver 409. Métricas: éxito, tiempo (mediana), errores, SEQ (1–7), SUS (≈68 como referencia: NV). Umbral [E]: ≥4/5 sin ayuda por tarea; tarea 2 ≤60 s; tarea 4 con 0 lecturas erróneas de la leyenda; SUS ≥70 como meta interna.

## 9. Entregables y criterios de aceptación
**P0:** `server/static/css/{tokens,base,components}.css`; `static/fonts/` (Inter, Space Grotesk woff2) y `static/vendor/` (htmx y three fijados; 0 CDN); `templates/base.html` y `templates/proyecto/shell.html` (landmarks, riel, `#toasts` aria-live, paleta Ctrl+K, favicon/PWA con ícono LD; cabecera de proyecto, pestañas, `#stage`, `#panel-izq`, `#panel-der`, `#statusbar`, `#timeline`); parciales `_statusbar`, `_toast`, `_empty`, `_error`, `_conflict_409`, `_tabla`, `_kanban_card`, `_ficha_certezas`; `web-viewer/src/ui/` (Svelte 5 + Bits UI: StatusBar, LayerTree, PropertiesPanel, DesignTimeline) importando el mismo `tokens.css`; `docs/ux/sprite-icons.svg` y `docs/ux/atajos.md`; pruebas `tests/ui/test_contrast.py`, `e2e/a11y.spec.ts`, `e2e/targets.spec.ts`, `e2e/keyboard_viewer.spec.ts`.
**P1:** comparación (4 modos), 4D, diff de ChangeSet, banda de reserva, panel AI (UI apagada), densidad por rol, prototipo de usabilidad y rondas 1–2.
**Aceptación:** contraste 100 % de pares (texto ≥4,5; no texto ≥3) en ambos temas; axe 0 violaciones serious/critical en 6 pantallas y Lighthouse a11y ≥95 (claro y oscuro); 100 % controles ≥24 px y ≥44 px con `pointer:coarse`; las 7 tareas del guion completables sin mouse; F6 recorre 4 regiones; foco nunca tapado; cambio de panel ≤300 ms p95 con lienzo no recreado (`__sceneId` estable en 20 saltos) y memoria ±5 %; densidad compacta ≥25 filas visibles en 1080 p; barra de estado siempre con EPSG y datum vertical e insignia si la georreferencia no está validada (E2E con fixture no validado); offline: banda ≤2 s y 0 pérdidas en 50 incidencias (S5); CSP sin hosts de terceros; con `prefers-reduced-motion` 0 transiciones ≥50 ms.

## NV (sin verificar)
Licencias de Open Props/Primer; SUS ≈68 (fuente devolvió 403); soporte Svelte 5 de Bits UI (decide S4); parciales de plantilla de Django 6; `tnum` en IBM Plex; el ejemplo de EPSG/datum en la barra de estado es [S] y depende de la decisión C-15.
