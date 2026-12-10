# Ficha: movimiento, portada animada v2 y logo Levantamiento Digital (P2)
Autor: Opus 5.5 (planner), 2026-12-10. Resumen fiel guardado por Sonnet 5.5. Estado: **APROBADA por el usuario con todas las recomendaciones (2026-12-10)**. Implementación pendiente: espera fusión de v3 y mvp-base.

## Alcance
Sistema de movimiento con tokens, revelado del ícono LD (estado final = SVG oficial, byte a byte), lockups, variantes y propuestas de marca, y una lámina técnica sintética que se construye sola, en seis contextos: portada, carga del visor, transición entre módulos, estados vacíos, portada de informe PDF y clip de video. Fuera de alcance: login Django real, motor de informes, cambios al kit de marca, WebGL/Lottie/Rive, `contracts/`, `reglas.py`, `geo-core`.

## Sistema de movimiento (tokens propuestos; ADR de movimiento, número = siguiente libre)
- Easing: estándar `(0.2,0,0.38,0.9)`, entrada `(0,0,0.38,0.9)`, salida `(0.2,0,1,0.9)`, expresiva `(0,0,0.3,1)` (solo marca/intro), trazo `linear` (IBM Carbon).
- Duraciones: micro 70 ms, trazo-hover 240 ms, logo 1200/600 ms, intro 4800 ms (≤ 5 s, WCAG 2.2.2).
- Reglas: solo `opacity`, `transform` y `stroke-dash*`; sin parallax ni cámara; toda animación finita (0 animaciones tras 4850 ms); `fill: backwards`, el estado final es el marcado; reduced-motion o ajuste propio `localStorage["jej.movimiento"]` = 0 animaciones y cuadro final; intro una vez por sesión; esperar `document.fonts.ready` (tope 300 ms); nada solo en movimiento.

## Logo
- Revelado completo (≥96 px, 1200 ms): anillo de captura → punto de control (i=4,j=0) → trazo exterior (567) e interior (493) → relleno → retícula → cota overlay → nube suelta → nube a sólido por columnas → caras → arista → texto del lockup. Overlays en `<svg>` hermano, retirados al terminar; 0 mutaciones sobre el SVG oficial.
- Breve (<96 px, 600 ms). Variante por luminancia del fondo efectivo (sobre `--header` siempre «oscuro»).
- Lockups horizontal/vertical con nombre en texto vivo (Space Grotesk 700); zona de respeto 0,125H; mínimos 32 px pantalla, 12 mm impreso.
- Favicon/PWA desde el SVG oficial; maskable 512 con ícono al 72 %. Video: ícono claro 128 px en (1728,54) al 90 % (D7=a, no sello).
- Mejoras M1–M8 (solo propuestas, kit fuera del repo): aprobadas M1 microícono ≤24 px, M3 ícono en video, M6 id `ld-hx`, M7 `generar_marca.py` reproducible, M8 lockups oficiales (tras D1); M2 monocroma opcional; **M4 rechazada**. Nada se aplica al kit sin autorización explícita (regla 3 raíz).

## Escena «la lámina que se construye»
viewBox 1200×900, sistema local sintético 1 m = 2 px, rótulo «SISTEMA LOCAL SINTÉTICO (FIXTURE) · sin georreferencia». Terreno por función FIXTURE, curvas cada 2 m e índice cada 10 m, hipsometría de 5 bandas, retícula rotulada, nube sintética agrupada en 24 paths, cañería con 5 spools y cotas calculadas, 3 puntos de control, norte, escala gráfica, curva S «AVANCE 4D (ilustrativo)», cajetín en BORRADOR. 0 hex literales en el SVG (clases + tokens). Guion 0–4800 ms: Captura, Superficie, Trazado, Cotas, Georreferencia, Control 4D, Entrega.

## Contextos
Portada 1440×900 (columna login 560 + escena; <1280 escena estática; <1024 sin escena; formulario usable desde t=0); carga del visor honesta (nada <300 ms, barra solo con `Content-Length`, sin animación infinita); transición entre módulos 200 ms fade; estados vacíos estáticos; portada PDF vectorial con «DATOS SINTÉTICOS»; clip 1920×1080 30 fps 210 cuadros (MP4/WebM local, fuera de git).

## Microinteracciones
Tarjeta de módulo: hover 120 ms sin desplazamiento, trazo de acento 240 ms una vez; botón Ingresar con «Ingresando…» y `aria-busy`; error de login sin sacudidas (`role="alert"`, `aria-invalid`, foco a Contraseña, aviso Bloq Mayús). Sin loop de reposo (D2=a).

## Presupuesto (FIXTURE)
SVG ≤ 60 kB gzip y ≤ 900 nodos; JS portada ≤ 6 kB gzip, 0 dependencias; ≤ 120 animaciones simultáneas; 0 long tasks >50 ms (1× y CPU 4×); rAF p95 ≤ 20/34 ms [E]; CLS 0.

## Decisiones aprobadas (recomendadas)
D1 (a) h1 «Plataforma J.E.J.» + lockup LD como firma · D2 (a) sin loop · D3 M1, M3, M6, M7, M8 (M2 opcional, M4 no) · D4 repositorio canónico vigente (confirmar; v3 si es el vigente) · D5 (a) página Vite ahora, plantilla Django después · D6 ADR = siguiente número libre (hoy 0033 lo usa el rescate Aero*; renumerar al construir) · D7 (a) ícono del repo en video · D8 (a) Inter `tabular-nums` · D9 sí, ajuste «Reducir movimiento».

## Tareas T0–T12 (resumen; criterios medibles y controles negativos en la ficha de Opus)
T0 ADR + ficha · T1 tokens y contraste · T2 generador determinista `tools/portada/escena.py` (SHA estable, otra semilla cambia SHA, 0 hex/0 números tipo UTM) · T3 integridad del logo (SHA vs `public/marca`) · T4 motor WAAPI + validador de línea de tiempo (rechaza `Infinity` y fin >4800) · T5 logo animado (0 mutaciones, final idéntico al archivo) · T6 página de portada · T7 accesibilidad y reduced-motion (E2E) · T8 rendimiento · T9 carga honesta · T10 íconos CAD, tarjetas, vacíos · T11 clip de video · T12 portada PDF.

## No afirmar
«sin regresiones»; «cumple WCAG 2.2 AA» (solo criterios probados); «conforme a ISO 129/7200»; «60 fps garantizados»; MP4 idéntico entre máquinas; que la escena sea ingeniería real; cómo animan sus portadas los referentes AEC (no verificado).
