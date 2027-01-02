# ADR 0050 — SOFOS Viewer: identidad, fondo oscuro y distribución del visor en línea

- Estado: aceptado por el usuario el 2026-12-29 (decidido, no implementado)
- Fecha: 2026-12-29
- Origen: ficha de planificación «SOFOS Viewer» (Opus 5.6, 2026-12-29) y decisiones del usuario en el chat del mismo día. La maqueta v4 y las fichas de perfiles y elementos son material de trabajo fuera del repositorio; su aprobación consta en el chat.

## Contexto
El visor en línea (ADR 0048) usa la marca Levantamiento Digital y la paleta D2 (ADR 0046), con barra superior y panel derecho. El usuario aprobó la maqueta v4 y luego pidió que el visor lleve la identidad SOFOS.

## Alcance
Solo la página del visor en línea. No cambian el portal, el visor de diseño, el motor 3D, las rutas, los permisos, los contratos ni los datos. El emisor del segundo factor sigue siendo Levantamiento Digital.

## Decisión
1. **Nombre.** «SOFOS Viewer»: logo SOFOS más «Viewer» en texto; pestaña del navegador «Archivo · SOFOS Viewer»; el regreso al portal nombra «Levantamiento Digital».
2. **Distribución v4**, sin cambios respecto de la aprobada: riel y panel a la izquierda, barra de herramientas abajo, vistas a un clic, propiedades junto al elemento, hoja inferior en teléfono y línea de marco. Se conservan versión, «Copiar enlace» y FIXTURE. **Marca, archivo y FIXTURE no se ocultan** en ningún ancho.
3. **Perfiles y elementos:** aprobados según sus fichas. El perfil muestra solo puntos, sin interpolar. La arquitectura de su cálculo exige un ADR propio antes de programarlo (el ADR 0036 cubre el perfil del trazado, no el de una nube).
4. **Siempre oscuro.** El visor no ofrece «Tema»; el portal conserva su preferencia.
5. **Íconos** marfil, carmesí al activarse. Reemplazan los íconos de color por función de la maqueta v4. En la escena, selección, medida y corte conservan `#FF8A00`, `#FFD166` y `#F08CC8`.
6. **Paleta** (la del coordinado `oscuro` de la identidad). Se declara en `web-viewer/src/ui/tokens.css`, al final, bajo `:root[data-producto="sofos-viewer"]`; el atributo va en `<html>`, porque la escena lee los colores desde la raíz. `tokens.css` sigue siendo el único origen de color.

| Uso | Color |
|---|---|
| Fondo y cabecera / panel / elevado | `#141416` / `#222225` / `#34343A` |
| Texto / secundario | `#F5F3EF` / `#CBC5C2` |
| Divisor decorativo (no identifica controles) | `#414146` |
| Borde de control | `#818189` |
| Botón principal (texto blanco y borde de control) | `#B72E44` |
| Activo: fondo / texto / línea | `#522631` / `#F5F3EF` / `#EF7565` |
| Enlace | `#EF7565` |
| Aviso (siempre con ícono y palabra) | `#F2AE2E` |
| Foco: anillo / halo | `#F5F3EF` / `#141416` |
| Escena | `#262A30` |
| Rampa de altura | `#7A8CF0` `#3FA7E0` `#3CC2A4` `#B5CF4A` `#F6D94C` |

   El rojo de marca `#D44959` queda **solo en el logo**: como texto no llega a 4,5:1.
7. **Letra.** Inter para la interfaz y DejaVu Sans Mono para códigos, coordenadas y cifras, servidas localmente (`@fontsource/inter` y `@fontsource/dejavu-mono` 6.0.1), sin CDN. **DejaVu entra solo con su licencia completa** (ADR 0010); si no se completa, se mantiene IBM Plex Mono.
8. **Logos.** El usuario autorizó publicar en este repositorio el nombre «SOFOS Viewer» y tres logos SVG: el horizontal oscuro (cabecera, 28 px de alto) y los dos símbolos de 16 px (favicon según el tema del navegador; en teléfono, el símbolo ampliado a 28 px con «SOFOS Viewer» en texto). Van en `web-viewer/public/marca/` con `LEEME.md` y SHA-256, y se cargan por URL del mismo origen (la CSP bloquea `data:`).

## Qué reemplaza (solo en el visor en línea)
| ADR | Regla reemplazada |
|---|---|
| 0024 §4 | Selector de tema |
| 0024 §5 | Familias tipográficas |
| 0024 §6 | Se suman los logos SOFOS a la marca publicada |
| 0046 §1 y §2 | Paleta con acento azul e IBM Plex |
| 0046, enmienda 2026-12-23 | «El visor sigue en D2» |

## Riesgo aceptado: marca no inscrita
La marca SOFOS **no está inscrita** y **no se han buscado registros existentes**. El repositorio es público y lo publicado no se puede retirar del todo (historial, copias y cachés). El usuario aceptó este riesgo el 2026-12-29. Esta decisión no define una licencia de uso de la marca ni de los logos.

## Consecuencias
- A la fecha de esta decisión no había nada implementado. Logos, fuentes y paleta entraron con V1 (ver la nota de implementación); la distribución sigue sin implementar.
- Contrastes calculados (fórmula WCAG, sin probar en navegador): texto y secundario sobre 7:1 en fondo, panel y elevado; borde de control 4,1:1 en panel y 3,2:1 en elevado; botón principal 6,0:1; enlace 5,6:1 en panel y **4,36:1 sobre elevado**, bajo el mínimo de 4,5:1 para texto. Ese par debe resolverse antes de usar un enlace sobre superficie elevada.
- Riesgos a comprobar: el naranja de selección y el ámbar de aviso se parecen; una nube oscura puede perderse en el fondo (se prueba con una nube real solo en el equipo del usuario); la letra más ancha puede cortar la cabecera.
- Criterios de la implementación: la paleta D2 no cambia sin `data-producto`; cero solicitudes externas y cero errores de CSP.
- Sin efecto en coordenadas, unidades ni precisión. No cambia `contracts/`, `reglas.py` ni `geo-core/`.

## Alternativas descartadas
- La distribución de la maqueta SOFOS (barra arriba y panel derecho): obliga a rediseñar perfil y elementos.
- Agregar los logos al instalar, fuera de Git: el nombre igual quedaría en el código.
- Visor con tema claro y oscuro: dos combinaciones que mantener.

## No decide
La identidad del portal o del producto de escritorio, la inscripción de la marca, las mejoras de uso de medición, identificador y corte, ni el texto del acceso desde el portal.

## Nota de implementación (V1, 2026-12-29)
- **Íconos.** El visor de datos usa los íconos propios de SOFOS, publicados con autorización del usuario (2026-12-29), sin redibujar ni recolorear el archivo. Tabler cubre los faltantes. Un ícono tiene un solo significado. La autorización no concede a terceros licencia sobre la marca ni los íconos. Reemplaza al punto 5 en lo que decía de los íconos de la v4. Archivos y SHA-256 en `web-viewer/src/ui/iconos/sofos/LEEME.md`.
- **Letra.** Inter se copió de los recursos de SOFOS (sin descargas ni `@fontsource/inter`), con `web-viewer/public/licencias/OFL-Inter.txt`. DejaVu Sans Mono **no** entra: la licencia disponible no incluye los avisos de Arev; los códigos y cifras siguen en IBM Plex Mono.
- **Alcance de la monoespaciada.** En el visor de datos, IBM Plex Mono se usa solo para coordenadas, `GlobalId` y SHA (las tablas de Información aún van completas en monoespaciada). El resto va en Inter.
- **Acción principal.** Máximo un botón principal por panel. El primero es «Aplicar» de Corte; las mejoras de uso (V2) suman «Iniciar medición».

## Enmienda 2026-12-30 (usuario; ADR 0054): aplicación independiente
Vale solo para la aplicación viewer; en la plataforma este ADR sigue como está.
1. **Alcance.** Deja de ser «solo la página»: el ingreso y las pantallas del viewer usan la identidad SOFOS y la paleta oscura.
2. **Regreso.** El visor vuelve a «Archivos», no a «Levantamiento Digital», que no se nombra en el viewer.
3. **Emisor del segundo factor.** «SOFOS Viewer».
4. **Rojo de marca (§6).** `#D44959` deja de ser solo del logo: se usa en esquinas, trazos y la tubería, nunca en texto.
5. **Letra (§7).** Los títulos usan Bahnschrift del sistema, sin copiar ni publicar la fuente; en teléfono, Inter. El resto de §7 no cambia.

## Enmienda 2027-01-01 (dueño): marca en el ingreso
Vale solo para las pantallas de entrada y cuenta del viewer (Ingresar, Crear cuenta, Invitación, Código, Contraseña y Segundo factor). Reemplaza en ellas lo que la enmienda anterior decía en el punto 2.
1. **Levantamiento Digital** se nombra, con su ícono de 32 px, al final del panel de esas pantallas. Inicio, el visor y los errores siguen sin nombrarlo. El emisor del segundo factor no cambia.
2. **Encabezado.** El panel lleva el logo horizontal SOFOS (oscuro) y «Viewer»; la ilustración muestra «VIEWER» bajo el logo dibujado (texto superpuesto, sin editar el PNG), desde 1180 × 600.
