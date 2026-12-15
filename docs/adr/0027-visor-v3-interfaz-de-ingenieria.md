# ADR 0027 — Visor v3: interfaz de aplicación de ingeniería

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: ficha `docs/ux/FICHA_VISOR_V3.md` (Opus 5.5, aprobada por el usuario); `docs/ux/ESPEC_UX_UI_v01.md`; ADR 0024 (tokens y marca), ADR 0023 (visor reconstruido)
- Enmienda: ADR 0024 §5 (fuentes) y §2 (la ESPEC v01 no define los tokens nuevos; cada uno lleva «fuera de ESPEC v01»). ADR 0024 no se edita.

## Contexto
El visor de los encargos 3 y 9 tiene tres columnas fijas (220/300 px) y paneles de texto. La ficha del visor v3 lo convierte en una interfaz de aplicación de ingeniería:
barra de título, cinta de herramientas por pestañas, docks redimensionables, rejilla de propiedades, tabla de datos y barra de estado técnica. El lienzo, el picking y los marcos espaciales
(ADR 0004) no cambian de comportamiento.

## Decisión
1. **Tokens v3** en `tokens.css` (único archivo con literales de color): `--surface-3`, `--hover-bg`, `--sel-bg/--sel-borde`, `--pulsado-bg`, `--tab-activa`, `--divisor(-activo)`, `--tooltip-*`,
   `--zebra`, `--deshabilitado-fg`, `--on-header-muted`, alturas de región/control/fila/cabecera/banda en rem, `--icono`, `--font-mono`, `--elev-pop`. Cada par de texto o de no texto está en
   `test/contraste.test.ts` (fórmula WCAG 2.x sin redondeo; control negativo con un par a 2,85:1).
2. **Densidad**: compacta (control 28, fila 24) y cómoda (36/32) con `html[data-densidad]`; `pointer:coarse` impone 44 px.
3. **Regiones**: título 32 · pestañas de cinta 28 · banda 40 (cómoda 56) · dock izquierdo 260 (200–480) · derecho 320 (260–520) · inferior 28 plegado / 220 abierto · estado 28 · divisores 4 px.
   El lienzo es el único `1fr` (mínimo 320×240). La disposición se guarda en `localStorage["jej.layout/2"]`; un valor inválido vuelve al defecto.
4. **Íconos**: paquete Tabler (MIT) más íconos CAD propios dibujados en la misma rejilla de 24 px, solo trazo, `currentColor`. Versión exacta en `docs/VERSIONES.md`.
5. **Fuentes**: Inter 400/600 y Space Grotesk 700 (ADR 0024) más JetBrains Mono 400 latín (OFL-1.1, `@fontsource`, autoalojada) solo para identificadores y SHA.
6. **Atajos de una tecla solo con foco en el lienzo** (el registro único de comandos genera cinta, tooltips, ayuda y atajos).
7. **Funciones no implementadas, ocultas** (sin botones deshabilitados «próximamente»): incidencias/BCF, Ctrl+K, ventanas flotantes, acople por arrastre, minimapa, selector de color del lienzo.

8. **Tipografía** (enmienda a ADR 0024 §5; detalle en `docs/ux/ADDENDUM_TIPOGRAFIA_v3.md`): escala `--fs-*` en rem (mínimo 12 px), pesos 400/600 de Inter y 700 de Space Grotesk solo en la marca,
   `font-synthesis: none`, sin cursiva ni versalitas; cifras tabulares (`tnum`) en toda columna numérica. Validado por `test/tipografia.test.ts` y `e2e/legibilidad.spec.ts`.
9. **Formato numérico es-CL**: coma decimal, agrupación de miles desde 1.000, «−» U+2212 para negativos, «sin dato» literal. La copia técnica conserva punto decimal y no agrupa miles (`formatoEsCL`, `parsearEsCL`, `textoCopia`).
10. **Estado con ícono y palabra** (Error, Advertencia, Correcto, Información, FIXTURE): el color nunca es la única señal; hay reglas para `forced-colors`.
11. **Paleta categórica derivada de Okabe-Ito** con ajuste de luminancia al 3:1 de ambos temas; distancia mínima entre pares ΔE76 >= 10 (FIXTURE, pendiente de validar por el usuario) en visión normal y simulada protan/deutan (Machado 2009);
    la leyenda lleva patrón, etiqueta y conteo. No se afirma aptitud para daltónicos: se mide una distancia de color simulada.
12. **Tooltips propios** (`role=tooltip`, 500 ms con puntero, inmediato con foco, Esc lo cierra, persistente al pasar el puntero encima); sin atributo `title`.
13. **Glosario de la interfaz** (`docs/ux/GLOSARIO_UI.md`) como fuente de los nombres visibles, comprobado por `test/glosario.test.ts`.

14. **Enmienda UX-1 (7d, decisión U5 = 1): modo lienzo con banda de la cinta plegada.** En modo lienzo (H) la banda de la cinta se pliega: queda la fila de pestañas con «Salir del modo lienzo (H)» al extremo derecho.
    Pulsar una pestaña, F10 o Alt despliega la banda superpuesta (`position:absolute`, sin cambiar el tamaño del lienzo); se cierra con Esc, clic fuera o al ejecutar un comando. El dock inferior plegado y la barra de estado se mantienen.
    Medición (E2E, `web-viewer/mediciones/lienzo.json`, no versionada): >= 80,0 % del área de la ventana en las 6 combinaciones (compacta/cómoda × 1280×800, 1920×1080, 1024×768). Reemplaza la aceptación del lienzo de 80,5 % (U2 = A) y los `test.fail` de 7c.
15. **Enmienda U1 → U1 + U6 (7d): gramática numérica de entrada.** Un número admite un solo separador decimal (coma o punto); se rechaza la agrupación de miles («1.234,5», «1,234.5») y, por U6, un solo punto seguido de exactamente 3 dígitos y sin coma («300.010», «1.234»), por ambiguo.
    La misma gramática (`parsearEntrada`/`parsearNumero`) vale en la línea de comandos del boceto y en el panel Corte; lo que se muestra usa coma decimal sin miles en el panel Corte («299990,000»).
16. **Enmienda U6 acotada (7e).** El rechazo por ambiguo de la decisión 15 se limita a lo que puede ser un grupo de miles: `^[-+]?[1-9]\d{0,2}\.\d{3}$` (parte entera de 1 a 3 dígitos, sin cero inicial). Se rechazan «300.010», «1.234», «-1.234», «−1.234», «1 2 3.000», «@5 6 1.500»; se aceptan «0.125», «EL 2242.123», «299990.500», «1234.567», «299990.5», «3.5», «−1,5» (y el panel Corte acepta «299990.123»). «1.234,5» y «1,234.5» siguen rechazados. Motivo: las coordenadas E/N/EL reales (p. ej. 299990.500) quedaban rechazadas aunque no hay ambigüedad.

## Consecuencias
- Efecto sobre coordenadas, unidades y precisión: **ninguno** en el código de escena (no se tocan `geo-core`, `contracts/` ni `reglas.py`). Cambia el tamaño del lienzo (se mide y se declara en cada prueba).
- El lienzo por defecto es menor que en v2 (760×692 a 1280×800); el modo lienzo (H) lo recupera a ≈85 % del área.
- Los E2E que dependían de la posición de paneles se actualizan solo donde la ficha lo manda (UX-1, UX-6b) o donde un componente cambia de región (declarado en `docs/INFORME_ENCARGO7.md`).
- Sin framework de UI: la decisión del spike S4 sigue abierta.
- Límites declarados: no se afirma accesibilidad completa, uso con lector de pantalla, iPad, WCAG AA global ni APCA; el contraste se mide con la fórmula WCAG 2.x y axe cubre solo lo que axe detecta.
- El umbral ΔE76 >= 10 y los presets de ancho de dock (400 izq / 440 der) son FIXTURE o suposición [S] pendientes de validación.

## Alternativas descartadas
- Ventanas flotantes y acople por arrastre: complejidad sin evidencia de uso (queda «Mover a…» con menú, alternativa sin arrastre, WCAG 2.5.7).
- Adoptar un framework o una librería de componentes: contradice ADR 0023 hasta el spike S4.
- Íconos desde CDN o fuentes de íconos: viola «sin CDN».

## Notas
- **Nota D-NUM (§9), 2026-12-14:** por la enmienda D-NUM del ADR 0035 §5, las coordenadas E/N/EL se leen sin separador de miles en las pantallas de gestión («489573,214»). El visor (`formato.ts`) conserva todavía la agrupación de miles descrita en §9 y no se ha adaptado; hasta que se adapte, visor y gestión muestran las coordenadas de forma distinta. La copia técnica no cambia.
