# DESIGN.md: Levantamiento Digital (J.E.J. Ingeniería)

Resumen operativo del diseño aprobado. Si hay diferencias, mandan los ADR 0040 y 0046 y, para el
visor en línea, el 0050.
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
- Un mensaje usa un solo recuadro; no se anidan cajas.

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

## 13. Excepción: SOFOS Viewer (visor en línea, ADR 0050; decidido, no implementado)
- Identidad SOFOS solo en la página del visor; portal y visor de diseño no cambian.
- Siempre oscuro, sin «Tema»; íconos marfil y carmesí al activarse; `--primary` azul no rige aquí.
- Inter y DejaVu Sans Mono (IBM Plex Mono si no se completa la licencia de DejaVu).
- Distribución v4: riel y panel a la izquierda, barra abajo, línea de marco.
- El rojo de marca solo en el logo. Marca, archivo y FIXTURE siempre visibles.
- En el §14, el visor en línea no se revisa en claro.

## 14. Antes de aprobar una pantalla
- [ ] Estados vacío, error, sin permiso, deshabilitado y con textos largos.
- [ ] Claro, oscuro, 1280 px, 360 px, zoom 200 % y teclado.
- [ ] Sin dato, FIXTURE y no verificado se reconocen sin depender del color.
- [ ] Capturas revisadas por Opus.

Fuentes: `docs/adr/` (0040, 0046, 0050), `docs/ux/DISENO_D_2026-12-22.md`, `docs/ux/GLOSARIO_UI.md`.
