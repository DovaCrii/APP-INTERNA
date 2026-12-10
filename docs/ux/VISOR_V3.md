# Visor v3: descripción de la interfaz implementada

Estado: implementado en la rama `encargo-10-visor-v3` (sin push ni PR). Ficha: `docs/ux/FICHA_VISOR_V3.md`. Decisiones: ADR 0027 (propuesto). Informe del encargo y conteos: `docs/INFORME_ENCARGO7.md`. Solo datos sintéticos FIXTURE.

## Regiones (1280×800, densidad compacta)
Título 32 px · cinta de 7 pestañas (28) con banda de herramientas (40; 56 en cómoda) · dock izquierdo 260 · dock derecho 320 · dock inferior 28 plegado / 220 abierto · barra de estado 28 · lienzo como único `1fr`.
Lienzo medido a 1280×800: **692×644** (v2: 760×692). Fracción de la ventana: defecto ≈43,5 %; un dock lateral cerrado ≈63,9 %; modo lienzo ≈80,5 % (la ficha preveía ≈85 %: desviación declarada).

## Cinta
Pestañas Vista, Modelo, Corte, Medir, Boceto, Comparar y Resultados (`role=tablist`), banda `role=toolbar` con tabindex itinerante y desborde a «Más ▾». Todo sale del registro único `src/ui/shell/comandos.ts`.
Botones con ícono y etiqueta; los deshabilitados usan `aria-disabled` y dicen el motivo en el tooltip. Resultados queda vacío con motivo (sin motor hidráulico no hay herramientas).

## Docks
Árbol, Capas y Vistas a la izquierda; Propiedades, Medición y Boceto a la derecha; Tabla, Leyenda y Resultados abajo. Menú «⋯» por dock con «Mover a» y «Ancho» (alternativa sin arrastre). F6 recorre las 7 regiones.
La ubicación elegida con «Mover a» no se persiste (solo memoria de sesión).

## Datos y formato
Propiedades en rejilla por categorías (Identidad, Atributos) con unidades; tabla con filtro, orden (`aria-sort`), conteo «n de N» y estado vacío; IDs largos con truncado medio y tooltip. Formato es-CL (ver adenda de tipografía). Copia técnica con punto decimal.
Barra de estado por segmentos: modo, coordenadas E/N/EL (con botón de copia), snap, EPSG, datum, insignia de georreferencia, selección y modelo.

## Accesibilidad y legibilidad (lo que se mide, no más)
- axe: 0 violaciones en cada pestaña, panel, tooltip, divisor y menú, en compacta y cómoda y ambos temas (`e2e/a11y-v3.spec.ts`).
- Contraste por rol (`test/contraste-roles.test.ts`) y por nodo en el navegador (`e2e/legibilidad.spec.ts`), tamaño mínimo 12 px, pesos permitidos, 0 recortes sin `.trunc` y 0 solapes a 200 %, raíz 150 %, CSS de WCAG 1.4.12 y 1024×768.
- Paleta categórica derivada de Okabe-Ito con ΔE76 >= 10 (FIXTURE) bajo protan/deutan simulados; la leyenda lleva patrón, etiqueta y conteo.
- Estados con ícono y palabra; reglas `forced-colors`; `pointer:coarse` impone 44 px.
- Atajos de una tecla solo con foco en el lienzo (`docs/ux/atajos.md`, generado).

## Límites declarados
No se afirma: «sin regresiones», paridad con productos comerciales, FPS, accesibilidad completa, uso con lector de pantalla, iPad, WCAG AA global, APCA ni aptitud para daltónicos. El visor original no es recuperable (ADR 0023): esto es una reconstrucción por contrato.
Pendiente de revisión de diseño por Opus con la rúbrica de 9 criterios (capturas en `web-viewer/capturas/`, no versionadas).
