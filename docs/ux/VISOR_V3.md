# Visor v3: descripción de la interfaz implementada

Estado: implementado en la rama `encargo-10-visor-v3` (sin push ni PR), con las correcciones de diseño D-1..D-16 de `docs/ux/FICHA_VISOR_V3_CORRECCIONES.md`. Ficha: `docs/ux/FICHA_VISOR_V3.md`. Decisiones: ADR 0027 (propuesto). Informe del encargo y conteos: `docs/INFORME_ENCARGO7.md`. Solo datos sintéticos FIXTURE.

## Regiones (1280×800, densidad compacta)
Título 32 px · cinta de 7 pestañas (28) con banda de herramientas (40; 56 en cómoda) · dock izquierdo 260 · dock derecho 320 · dock inferior 28 plegado / 220 abierto · barra de estado 28 · lienzo como único `1fr`.
Lienzo medido a 1280×800: **692×644** (v2: 760×692). Fracción de la ventana: defecto ≈43,5 %; un dock lateral cerrado ≈63,9 %; modo lienzo ≈80,5 % (la ficha preveía ≈85 %: desviación declarada).

## Cinta
Pestañas Vista, Modelo, Corte, Medir, Boceto, Comparar y Resultados (`role=tablist`), banda `role=toolbar` con tabindex itinerante y desborde a «Más ▾». Todo sale del registro único `src/ui/shell/comandos.ts`.
Botones con ícono y etiqueta; los deshabilitados usan `aria-disabled` y dicen el motivo en el tooltip. Resultados queda vacío con motivo (sin motor hidráulico no hay herramientas).

## Docks
Árbol, Capas y Vistas a la izquierda; Propiedades, Medición, Corte y Boceto a la derecha; Tabla, Leyenda, Resultados y Mensajes abajo. Las pestañas de dock son una tira (alto = control, activa con barra de 3 px) que no salta de línea: se recorta con «…» y tooltip. El nombre del panel lo da la pestaña; su h2 es solo para lectores y los subtítulos de sección van en 12/600 mayúsculas.
Menú «⋯» por dock con «Mover a» y «Ancho» (presets rotulados «Nombre · N px»; alternativa sin arrastre). F6 recorre las 7 regiones.
La ubicación elegida con «Mover a» se guarda en `localStorage["jej.layout/2"]` (`paneles: {id: región}` solo con los paneles fuera de su dock por defecto) y migra desde `jej.layout/1` conservando los tamaños. ID desconocido, duplicado, región inexistente, rangos fuera de límite o JSON dañado → disposición por defecto con una advertencia en Mensajes. «Restablecer diseño» devuelve los paneles y borra lo guardado.
Dock lateral oculto: riel de 28 px con pestañas verticales (modos «uno» y hojas); bajo 1024 px los docks son hojas medidas contra los bordes reales de la cinta y el dock inferior, con «Cerrar panel», Esc y devolución del foco. En el modo «uno» el dock por defecto es el derecho.
Mensajes: registro en memoria (hasta 500) con filtro, conteo, copiar y limpiar; una región aria-live acotada a 1 s anuncia solo errores y advertencias. Un error de carga se muestra en el lienzo con detalle, «Reintentar» y «Ver mensajes».
Corte es un panel propio del inspector (campos en rejilla etiqueta/campo/unidad); Capas queda solo con capas. El inspector Boceto es una rejilla de parámetros (Snap, Restricción, Pendiente, Ø, Texto de la nota, Ruta activa): Ruta, Nota, Plano, Exportar y Limpiar viven solo en la cinta. La última medición va en tres columnas nombre/valor/unidad y el formato técnico queda plegado en «Vista previa del formato técnico».

## Datos y formato
Propiedades en rejilla por categorías (Identidad, Atributos) con unidades; tabla con filtro, orden (`aria-sort`), conteo «n de N» y estado vacío; IDs largos con truncado medio y tooltip. Formato es-CL (ver adenda de tipografía). Copia técnica con punto decimal.
Barra de estado por segmentos: modo, coordenadas E/N/EL (con botón de copia), snap, EPSG, datum, insignia de georreferencia, selección y modelo. Se adapta a su ancho: bajo 72 rem la selección pasa a ícono + «1 · ID» y el modelo a «v1 · 18 el.»; bajo 48 rem el modelo se reduce a la insignia FIXTURE. Con la cabecera bajo 56 rem, Densidad y Tema pasan al menú «Preferencias» (bajo 40 rem solo ícono).
Controles: casilla propia de 1 rem con borde `--border-strong` (fila de 24 px) y filtro de búsqueda con el estilo de los controles.

## Accesibilidad y legibilidad (lo que se mide, no más)
- axe: 0 violaciones en cada pestaña, panel, tooltip, divisor y menú, en compacta y cómoda y ambos temas (`e2e/a11y-v3.spec.ts`).
- Contraste por rol (`test/contraste-roles.test.ts`) y por nodo en el navegador (`e2e/legibilidad.spec.ts`), tamaño mínimo 12 px, pesos permitidos, 0 recortes sin `.trunc` y 0 solapes a 200 %, raíz 150 %, CSS de WCAG 1.4.12 y 1024×768.
- Paleta categórica derivada de Okabe-Ito con ΔE76 >= 10 (FIXTURE) bajo protan/deutan simulados; la leyenda lleva patrón, etiqueta y conteo.
- Estados con ícono y palabra; reglas `forced-colors`; `pointer:coarse` impone 44 px.
- Atajos de una tecla solo con foco en el lienzo (`docs/ux/atajos.md`, generado).

## Límites declarados
No se afirma: «sin regresiones», paridad con productos comerciales, FPS, accesibilidad completa, uso con lector de pantalla, iPad, WCAG AA global, APCA ni aptitud para daltónicos. El visor original no es recuperable (ADR 0023): esto es una reconstrucción por contrato.
Pendiente de revisión de diseño por Opus con la rúbrica de 9 criterios (capturas en `web-viewer/capturas/`, no versionadas).
